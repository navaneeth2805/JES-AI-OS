"""Phase 14: explicit dataset curation, reference benchmarks and local training records."""
import hashlib
import json
import math
import os
import platform
import re
import time
import uuid
from collections import Counter
from typing import Literal
from fastapi import HTTPException
from pydantic import Field, field_validator
import agents, autonomous, cognitive, modelstudio, tenancy

P='/api/traininglab'
SCHEMA='''CREATE TABLE IF NOT EXISTS lab_benchmarks(id TEXT PRIMARY KEY,result TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS lab_reports(id TEXT PRIMARY KEY,name TEXT NOT NULL UNIQUE,report TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);'''
class Import(cognitive.Strict):
    examples:list[modelstudio.Example]=Field(min_length=1,max_length=500)
    approve:bool=False
class Feedback(cognitive.Strict):
    ids:list[str]=Field(min_length=1,max_length=100)
    language:Literal['en','ml','hi','other']='en'
    approve:bool=False
class Benchmark(cognitive.Strict):
    models:list[str]=Field(min_length=1,max_length=3)
    approve:bool=False
    @field_validator('models')
    @classmethod
    def valid(cls,v):
        if len(set(v))!=len(v):raise ValueError('Choose distinct models.')
        return [modelstudio.local_name(m) for m in v]
class Step(cognitive.Strict):
    epoch:int=Field(ge=1,le=5)
    example:int=Field(ge=1,le=500)
    loss:float=Field(ge=0,allow_inf_nan=False)
class Report(cognitive.Strict):
    config:modelstudio.TrainingConfig
    steps:list[Step]=Field(min_length=1,max_length=2500)
    eval_loss:float|None=Field(default=None,ge=0,allow_inf_nan=False)
    baseline_eval_loss:float|None=Field(default=None,ge=0,allow_inf_nan=False)
    bundle_sha256:str|None=Field(default=None,pattern=r'^[a-f0-9]{64}$')
class ReportImport(cognitive.Strict):
    name:str=Field(pattern=r'^jes-[a-z0-9][a-z0-9-]{0,45}:[a-z0-9][a-z0-9.-]{0,30}$')
    report:Report
    approve:bool=False
class Select(cognitive.Strict):
    name:str=Field(max_length=160)
    approve:bool=False

def audit(rows):
    counts=Counter((r['split'],r['language']) for r in rows)
    flags=[];seen={};answers={}
    for r in rows:
        key=modelstudio.normalize(r['prompt']);answer=modelstudio.normalize(r['answer'])
        if key in seen:flags.append({'id':r['id'],'reason':'normalized duplicate prompt','other':seen[key]})
        seen[key]=r['id']
        if len(key)<5 or len(answer)<2:flags.append({'id':r['id'],'reason':'very short prompt or answer; review manually'})
        if answer in answers and answers[answer]!=r['split']:flags.append({'id':r['id'],'reason':'same reference answer across splits; review potential overlap'})
        answers[answer]=r['split']
    digest=hashlib.sha256(json.dumps([{k:r[k] for k in ('prompt','answer','split','language')} for r in rows],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return {'total':len(rows),'counts':[{'split':s,'language':l,'count':n} for (s,l),n in sorted(counts.items())],'flags':flags,'dataset_sha256':digest,'note':'Heuristic audit only; review semantics, privacy and factual correctness yourself.'}

def insert(con,items):
    con.execute('BEGIN IMMEDIATE')
    keys={modelstudio.normalize(r[0]) for r in con.execute('SELECT prompt FROM model_examples')}
    if len(keys)+len(items)>500:raise HTTPException(409,'Dataset limit: 500 examples.')
    for item in items:
        key=modelstudio.normalize(item.prompt)
        if key in keys:raise HTTPException(409,'Duplicate normalized prompt; entire import cancelled.')
        keys.add(key)
    for item in items:con.execute('INSERT INTO model_examples VALUES(?,?,?,?,?)',(uuid.uuid4().hex,item.prompt,item.answer,item.language,item.split))
    return {'imported':len(items)}

def score(expected,actual):
    a=modelstudio.normalize(expected);b=modelstudio.normalize(actual)
    # Whitespace-separated tokens preserve Malayalam combining marks.
    x=Counter(a.split());y=Counter(b.split());n=sum((x&y).values())
    return {'exact':a==b,'token_f1':round(2*n/(sum(x.values())+sum(y.values())),4) if x or y else 1.0}

def report_summary(r):
    losses=[x['loss'] for x in r['steps']];base=r.get('baseline_eval_loss');end=r.get('eval_loss')
    return {'steps':len(losses),'first_loss':losses[0],'last_loss':losses[-1],'eval_loss':end,'baseline_eval_loss':base,'eval_loss_delta':round(end-base,6) if base is not None and end is not None else None}

def install(app,db,ollama):
    @app.get(P+'/audit')
    def dataset_audit():
        with db() as c:return audit([dict(r) for r in c.execute('SELECT * FROM model_examples ORDER BY rowid')])
    @app.post(P+'/import',status_code=201)
    def import_rows(body:Import):
        if not body.approve:raise HTTPException(422,'Approve reviewed examples first.')
        with db() as c:return insert(c,body.examples)
    @app.post(P+'/feedback',status_code=201)
    def feedback(body:Feedback):
        if not body.approve or len(set(body.ids))!=len(body.ids):raise HTTPException(422,'Approve distinct feedback records.')
        with db() as c:
            rows=[c.execute('SELECT question,correction FROM reasoning_feedback WHERE id=? AND enabled=1',(i,)).fetchone() for i in body.ids]
            if any(r is None for r in rows):raise HTTPException(404,'Approved correction not found.')
            try:items=[modelstudio.Example(prompt=r[0],answer=r[1],language=body.language,split='train') for r in rows]
            except ValueError as e:raise HTTPException(422,'Correction exceeds dataset limits.') from e
            return insert(c,items)
    @app.get(P+'/hardware')
    def hardware():
        if tenancy.workspace.get() is not None:raise HTTPException(403,'Host hardware is private in account mode.')
        ram=None
        try:
            if hasattr(os,'sysconf'):ram=os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')
            elif os.name=='nt':
                import ctypes
                class Memory(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ('total','avail','page','availpage','virtual','availvirtual','extended')]
                m=Memory();m.length=ctypes.sizeof(m)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):ram=m.total
        except (OSError,ValueError,AttributeError):pass
        return {'os':platform.system(),'logical_cpu':os.cpu_count(),'ram_gib':round(ram/2**30,1) if ram else None,'note':'Host RAM, not available VRAM. Run training_probe.py locally to check PyTorch CUDA support. Start with small weights and short sequences.'}
    @app.post(P+'/benchmark',status_code=201)
    async def benchmark(body:Benchmark):
        if not body.approve:raise HTTPException(422,'Approve held-out evaluation.')
        for m in body.models:tenancy.require_model(m)
        with db() as c:
            if autonomous.paused(c):raise HTTPException(409,'Operations paused.')
            rows=[dict(r) for r in c.execute("SELECT * FROM model_examples WHERE split='eval' ORDER BY rowid")]
        if not 1<=len(rows)<=10:raise HTTPException(422,'Provide 1–10 held-out examples.')
        results=[]
        for model in body.models:
            cases=[]
            for row in rows:
                with db() as c:
                    if autonomous.paused(c):raise HTTPException(409,'Operations paused.')
                t=time.monotonic()
                try:
                    actual=await agents.model_call(ollama,model,'Answer the question directly. Do not invent facts.',row['prompt'])
                    cases.append({'prompt':row['prompt'],'expected':row['answer'],'actual':actual,**score(row['answer'],actual),'seconds':round(time.monotonic()-t,3)})
                except agents.WorkflowError:
                    cases.append({'prompt':row['prompt'],'error':'Local model request failed.'})
            valid=[x for x in cases if 'exact' in x]
            results.append({'model':model,'completed':len(valid),'total':len(rows),'exact_passed':sum(x['exact'] for x in valid),'mean_token_f1':round(sum(x['token_f1'] for x in valid)/len(valid),4) if valid else None,'cases':cases})
        out={'id':uuid.uuid4().hex,'results':results,'note':'Exact match and token overlap are limited reference metrics, not factual verification.'}
        with db() as c:
            c.execute('INSERT INTO lab_benchmarks(id,result) VALUES(?,?)',(out['id'],json.dumps(out,ensure_ascii=False)))
            c.execute('DELETE FROM lab_benchmarks WHERE id NOT IN (SELECT id FROM lab_benchmarks ORDER BY rowid DESC LIMIT 20)')
        return out
    @app.get(P+'/benchmarks')
    def benchmarks():
        with db() as c:return [json.loads(r[0]) for r in c.execute('SELECT result FROM lab_benchmarks ORDER BY rowid DESC')]
    @app.get(P+'/reports')
    def reports():
        with db() as c:return [{'id':r['id'],'name':r['name'],'created':r['created'],'summary':report_summary(json.loads(r['report'])),'report':json.loads(r['report'])} for r in c.execute('SELECT * FROM lab_reports ORDER BY rowid DESC')]
    @app.post(P+'/reports',status_code=201)
    def report(body:ReportImport):
        if not body.approve:raise HTTPException(422,'Approve report import.')
        r=body.report.model_dump()
        if any(s['epoch']>r['config']['epochs'] for s in r['steps']) or (r['config']['method']=='qlora' and r['config']['device']!='cuda'):raise HTTPException(422,'Inconsistent report configuration.')
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM lab_reports WHERE name=?',(body.name,)).fetchone() or c.execute('SELECT count(*) FROM lab_reports').fetchone()[0]>=30:raise HTTPException(409,'Version already exists or report limit reached.')
            i=uuid.uuid4().hex;c.execute('INSERT INTO lab_reports(id,name,report) VALUES(?,?,?)',(i,body.name,json.dumps(r)))
        return {'id':i,'name':body.name,'summary':report_summary(r),'note':'User-imported report; authenticity not independently verified.'}
    @app.delete(P+'/reports/{rid}')
    def delete_report(rid:str):
        with db() as c:
            if not c.execute('DELETE FROM lab_reports WHERE id=?',(rid,)).rowcount:raise HTTPException(404,'Report not found.')
        return {'ok':True}
