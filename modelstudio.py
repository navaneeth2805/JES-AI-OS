"""Local model profiles, explicit training examples and reproducible text evaluation."""
import asyncio
import json
import re
import time
import unicodedata
import uuid
from typing import Literal
import httpx
import tenancy
from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator

SCHEMA = '''CREATE TABLE IF NOT EXISTS model_examples(id TEXT PRIMARY KEY, prompt TEXT NOT NULL UNIQUE, answer TEXT NOT NULL, language TEXT NOT NULL, split TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS model_profiles(name TEXT PRIMARY KEY, base TEXT NOT NULL, system TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS model_evaluations(id TEXT PRIMARY KEY, model TEXT NOT NULL, result TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);'''
NAME = re.compile(r'jes-[a-z0-9][a-z0-9-]{0,45}:[a-z0-9][a-z0-9.-]{0,30}')
BASE = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,150}')

def local_name(value):
    if not BASE.fullmatch(value) or 'cloud' in value.lower() or '..' in value or value.startswith('nomic-embed'):
        raise ValueError('Choose an installed local text model.')
    return value

class Example(BaseModel):
    prompt: str = Field(min_length=1,max_length=4000)
    answer: str = Field(min_length=1,max_length=8000)
    language: Literal['en','ml','hi','other']='en'
    split: Literal['train','eval']='train'
    @field_validator('prompt','answer')
    @classmethod
    def clean(cls,value):
        value=unicodedata.normalize('NFC',value.strip())
        if not value: raise ValueError('Text cannot be blank.')
        return value

class Profile(BaseModel):
    name: str = Field(max_length=80)
    base: str = Field(max_length=160)
    system: str = Field(min_length=1,max_length=4000)
    approve: bool=False
    quantize: Literal['none','q4_K_M','q8_0']='none'
    @field_validator('name')
    @classmethod
    def validate_name(cls,value):
        if not NAME.fullmatch(value): raise ValueError('Use a versioned name such as jes-personal:v1.')
        return value
    @field_validator('base')
    @classmethod
    def validate_base(cls,value): return local_name(value)
    @field_validator('system')
    @classmethod
    def clean(cls,value):
        if not value.strip(): raise ValueError('Instructions cannot be blank.')
        return value.strip()

class Evaluate(BaseModel):
    model: str=Field(max_length=160)
    approve: bool=False
    match: Literal['exact','contains']='exact'
    @field_validator('model')
    @classmethod
    def validate_model(cls,value): return local_name(value)

class TrainingConfig(BaseModel):
    method: Literal['lora','qlora']='lora'
    device: Literal['cpu','cuda']='cpu'
    epochs: int=Field(default=1,ge=1,le=5)
    rank: int=Field(default=8,ge=2,le=32)
    max_length: int=Field(default=512,ge=64,le=2048)
    learning_rate: float=Field(default=0.0002,gt=0,le=0.01)


def normalize(value): return ' '.join(unicodedata.normalize('NFC',value).casefold().split())

def training_bundle(rows,config):
    if config.method=='qlora' and config.device!='cuda': raise HTTPException(422,'QLoRA requires a compatible CUDA environment in this implementation.')
    train=[r for r in rows if r['split']=='train']; evaluation=[r for r in rows if r['split']=='eval']
    if not train: raise HTTPException(422,'Add at least one training example.')
    def convert(items): return [{'messages':[{'role':'user','content':r['prompt']},{'role':'assistant','content':r['answer']}], 'language':r['language']} for r in items]
    return {'format':'jes-training-v1','config':config.model_dump(),'train':convert(train),'eval':convert(evaluation)}

def register(app,db,ollama):
    lock=asyncio.Lock()
    async def installed(client,name):
        tenancy.require_model(name)
        r=await client.get(ollama+'/api/tags');r.raise_for_status()
        tags={m['name'] for m in r.json().get('models',[])}
        if name not in tags: raise HTTPException(400,'Model must already be installed locally.')
        return tags
    @app.get('/api/studio/examples')
    def examples():
        with db() as con: return [dict(r) for r in con.execute('SELECT * FROM model_examples ORDER BY rowid')]
    @app.post('/api/studio/examples',status_code=201)
    def add_example(body:Example):
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT count(*) FROM model_examples').fetchone()[0]>=500: raise HTTPException(409,'Dataset limit: 500 examples.')
            if any(normalize(r[0])==normalize(body.prompt) for r in con.execute('SELECT prompt FROM model_examples')): raise HTTPException(409,'Duplicate prompt; avoid train/evaluation leakage.')
            eid=str(uuid.uuid4());con.execute('INSERT INTO model_examples VALUES(?,?,?,?,?)',(eid,body.prompt,body.answer,body.language,body.split))
        return {'id':eid,**body.model_dump()}
    @app.delete('/api/studio/examples/{eid}')
    def delete_example(eid:str):
        with db() as con:
            if not con.execute('DELETE FROM model_examples WHERE id=?',(eid,)).rowcount: raise HTTPException(404,'Example not found.')
        return {'ok':True}
    @app.post('/api/studio/training-bundle')
    def bundle(body:TrainingConfig): return training_bundle(examples(),body)
    @app.get('/api/studio/profiles')
    def profiles():
        with db() as con: return [dict(r) for r in con.execute('SELECT * FROM model_profiles ORDER BY rowid DESC')]
    @app.post('/api/studio/profiles',status_code=201)
    async def create(body:Profile):
        if not body.approve: raise HTTPException(422,'Explicit model creation approval is required.')
        async with lock:
            with db() as con:
                if con.execute('SELECT 1 FROM model_profiles WHERE name=?',(body.name,)).fetchone(): raise HTTPException(409,'Version already exists. Choose a new version.')
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(600,connect=5),trust_env=False) as client:
                    tags=await installed(client,body.base)
                    if body.name in tags: raise HTTPException(409,'Model already exists in Ollama.')
                    payload={'model':body.name,'from':body.base,'system':body.system,'stream':False}
                    if body.quantize!='none': payload['quantize']=body.quantize
                    r=await client.post(ollama+'/api/create',json=payload);r.raise_for_status()
                    if r.json().get('status')!='success': raise HTTPException(502,'Ollama did not confirm creation.')
            except (httpx.HTTPError,ValueError,KeyError,TypeError) as e: raise HTTPException(502,'Local model creation failed. Check Ollama and base/quantization compatibility.') from e
            with db() as con: con.execute('INSERT INTO model_profiles(name,base,system) VALUES(?,?,?)',(body.name,body.base,body.system))
        return {'name':body.name,'base':body.base,'system':body.system,'kind':'configured base model, not weight training'}
    @app.get('/api/studio/evaluations')
    def evaluations():
        with db() as con: return [dict(r)|{'result':json.loads(r['result'])} for r in con.execute('SELECT * FROM model_evaluations ORDER BY rowid DESC LIMIT 20')]
    @app.post('/api/studio/evaluate')
    async def evaluate(body:Evaluate):
        if not body.approve: raise HTTPException(422,'Approve local evaluation first.')
        rows=[r for r in examples() if r['split']=='eval']
        if not rows or len(rows)>20: raise HTTPException(422,'Provide 1–20 evaluation examples.')
        async with lock:
            results=[]
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(120,connect=5),trust_env=False) as client:
                    await installed(client,body.model)
                    with db() as con: profile=con.execute('SELECT system FROM model_profiles WHERE name=?',(body.model,)).fetchone()
                    for row in rows:
                        start=time.monotonic();messages=[{'role':'user','content':row['prompt']}]
                        if profile: messages.insert(0,{'role':'system','content':profile['system']})
                        r=await client.post(ollama+'/api/chat',json={'model':body.model,'messages':messages,'stream':False,'options':{'temperature':0,'num_predict':512}});r.raise_for_status()
                        answer=r.json()['message']['content'];expected=normalize(row['answer']);actual=normalize(answer)
                        results.append({'prompt':row['prompt'],'expected':row['answer'],'actual':answer[:12000],'pass':expected==actual if body.match=='exact' else expected in actual,'seconds':round(time.monotonic()-start,3)})
            except (httpx.HTTPError,ValueError,KeyError,TypeError) as e: raise HTTPException(502,'Local evaluation failed; no completed benchmark saved.') from e
            result={'match':body.match,'passed':sum(r['pass'] for r in results),'total':len(results),'cases':results};eid=str(uuid.uuid4())
            with db() as con:
                con.execute('INSERT INTO model_evaluations(id,model,result) VALUES(?,?,?)',(eid,body.model,json.dumps(result,ensure_ascii=False)))
                con.execute('DELETE FROM model_evaluations WHERE id NOT IN (SELECT id FROM model_evaluations ORDER BY rowid DESC LIMIT 20)')
        return {'id':eid,'model':body.model,'result':result}
