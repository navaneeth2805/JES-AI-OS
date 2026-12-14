"""Opt-in, single-user cloud inference. Fixed HTTPS destinations; no key persistence."""
import asyncio
import datetime as dt
import json
import os
import re
import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field
import tenancy

PROVIDERS = {'openai': ('OPENAI_API_KEY','JES_OPENAI_MODELS'), 'anthropic': ('ANTHROPIC_API_KEY','JES_ANTHROPIC_MODELS'), 'gemini': ('GEMINI_API_KEY','JES_GEMINI_MODELS'), 'grok': ('XAI_API_KEY','JES_GROK_MODELS')}
SCHEMA = '''CREATE TABLE IF NOT EXISTS hybrid_usage(id INTEGER PRIMARY KEY, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, provider TEXT NOT NULL, model TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER, status TEXT NOT NULL DEFAULT 'reserved');'''
MODEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}')

def enabled(): return os.getenv('JES_HYBRID') == '1' and not tenancy.enabled() and tenancy.workspace.get() is None

def configured():
    if not enabled(): return []
    return [f'{p}/{m}' for p,(key,models) in PROVIDERS.items() if os.getenv(key) for m in dict.fromkeys(x.strip() for x in os.getenv(models,'').split(',')) if MODEL.fullmatch(m)]

def is_cloud(model): return '/' in model and model.split('/',1)[0] in PROVIDERS

def require(model):
    if not enabled(): raise HTTPException(403,'Cloud providers are disabled. Start personal hybrid mode.')
    if model not in configured(): raise HTTPException(400,'Cloud model is not configured.')
    return model.split('/',1)

def limits():
    def integer(name,default,high):
        try: return max(1,min(high,int(os.getenv(name,str(default)))))
        except ValueError: return default
    return integer('JES_CLOUD_DAILY_CALLS',20,1000),integer('JES_CLOUD_MONTHLY_CALLS',200,10000),integer('JES_CLOUD_MAX_OUTPUT',2048,8192)

def reserve(db, models):
    for model in models: require(model)
    daily,monthly,_=limits(); now=dt.datetime.now(dt.timezone.utc); day=now.strftime('%Y-%m-%d'); month=day[:7]
    with db() as con:
        con.execute('BEGIN IMMEDIATE')
        counts=[con.execute('SELECT count(*) FROM hybrid_usage WHERE created LIKE ?', (prefix+'%',)).fetchone()[0] for prefix in (day,month)]
        if counts[0]+len(models)>daily or counts[1]+len(models)>monthly: raise HTTPException(429,'Local cloud request allowance exhausted. No provider request sent.')
        return [con.execute('INSERT INTO hybrid_usage(provider,model) VALUES(?,?)',tuple(m.split('/',1))).lastrowid for m in models]

def record(db, rid, usage, status):
    with db() as con: con.execute('UPDATE hybrid_usage SET input_tokens=?,output_tokens=?,status=? WHERE id=?',(usage.get('input'),usage.get('output'),status,rid))

def request_for(model,messages):
    p,m=require(model); key=os.environ[PROVIDERS[p][0]]; cap=limits()[2]
    if p in ('openai','grok'):
        url={'openai':'https://api.openai.com/v1/chat/completions','grok':'https://api.x.ai/v1/chat/completions'}[p]
        payload={'model':m,'messages':messages,'stream':True,'stream_options':{'include_usage':True}}
        payload['max_completion_tokens' if p=='openai' else 'max_tokens']=cap
        if p=='openai': payload['store']=False
        return url,{'Authorization':'Bearer '+key},payload
    system='\n'.join(x['content'] for x in messages if x['role']=='system'); turns=[x for x in messages if x['role']!='system']
    if p=='anthropic':
        return 'https://api.anthropic.com/v1/messages',{'x-api-key':key,'anthropic-version':'2023-06-01'},{'model':m,'system':system,'messages':turns,'max_tokens':cap,'stream':True}
    return f'https://generativelanguage.googleapis.com/v1beta/models/{m}:streamGenerateContent?alt=sse',{'x-goog-api-key':key},{'systemInstruction':{'parts':[{'text':system}]},'contents':[{'role':'model' if x['role']=='assistant' else 'user','parts':[{'text':x['content']}]} for x in turns],'generationConfig':{'maxOutputTokens':cap}}

def update_usage(usage, data, mapping):
    for source,dest in mapping.items():
        v=data.get(source)
        if isinstance(v,int) and not isinstance(v,bool) and v>=0: usage[dest]=v

async def stream(model,messages,usage):
    url,headers,payload=request_for(model,messages); provider=model.split('/',1)[0]; done=False
    # Do not retry or automatically fall back to a paid endpoint. Never show upstream bodies or keys.
    try:
        async with asyncio.timeout(240):
            async with httpx.AsyncClient(timeout=httpx.Timeout(120,connect=10),trust_env=False,follow_redirects=False) as client:
                async with client.stream('POST',url,headers=headers,json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith('data:'): continue
                        raw=line[5:].strip()
                        if raw=='[DONE]': done=True; break
                        obj=json.loads(raw)
                        if obj.get('error') or obj.get('type')=='error': raise RuntimeError('Provider error')
                        if provider in ('openai','grok'):
                            update_usage(usage,obj.get('usage') or {},{'prompt_tokens':'input','completion_tokens':'output'})
                            for choice in obj.get('choices',[]):
                                token=choice.get('delta',{}).get('content')
                                if isinstance(token,str) and token: yield token
                                if choice.get('finish_reason'): done=True
                        elif provider=='anthropic':
                            update_usage(usage,obj.get('message',{}).get('usage') or obj.get('usage') or {},{'input_tokens':'input','output_tokens':'output'})
                            if obj.get('type')=='content_block_delta' and obj.get('delta',{}).get('type')=='text_delta':
                                token=obj['delta'].get('text','')
                                if token: yield token
                            if obj.get('type')=='message_stop': done=True; break
                        else:
                            update_usage(usage,obj.get('usageMetadata') or {},{'promptTokenCount':'input','candidatesTokenCount':'output'})
                            for c in obj.get('candidates',[]):
                                for part in c.get('content',{}).get('parts',[]):
                                    if not part.get('thought') and isinstance(part.get('text'),str): yield part['text']
                                if c.get('finishReason'): done=True
                    if not done: raise RuntimeError('Incomplete provider response')
    except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError,TimeoutError) as exc:
        raise RuntimeError('Cloud request failed. Check provider key, model ID, quota and network.') from exc

class StudioInput(BaseModel):
    prompt: str=Field(min_length=1,max_length=12000)
    models: list[str]=Field(min_length=1,max_length=3)
    role: str=Field(default='planner',max_length=100)
    approve: bool=False

def install(app,db,base):
    import agents
    @app.get('/api/hybrid/status')
    def status():
        if not enabled(): return {'enabled':False,'models':[]}
        daily,monthly,output=limits()
        with db() as con:
            rows=[dict(r) for r in con.execute('SELECT provider,model,count(*) AS calls,sum(input_tokens) AS input_tokens,sum(output_tokens) AS output_tokens FROM hybrid_usage GROUP BY provider,model')]
        return {'enabled':True,'models':configured(),'limits':{'daily_calls':daily,'monthly_calls':monthly,'max_output_tokens':output},'usage':rows,'roles':[{'id':k,'name':v[0]} for k,v in agents.ROLES.items()]}
    @app.post('/api/hybrid/council')
    async def council(body:StudioInput):
        if not enabled() or not body.approve: raise HTTPException(403,'Explicit cloud approval required.')
        if body.role not in agents.ROLES or len(set(body.models))!=len(body.models): raise HTTPException(422,'Choose a valid role and distinct models.')
        cloud=[m for m in body.models if is_cloud(m)]
        if not cloud: raise HTTPException(400,'Use the local Agent Studio for local-only work.')
        # Reserve the entire batch before any data is transmitted. Each model gets only the entered prompt.
        ids=iter(reserve(db,cloud)); results=[]
        for model in body.models:
            system='Act as '+agents.ROLES[body.role][0]+'. '+agents.ROLES[body.role][1]+' Do not claim to have used tools.'
            if is_cloud(model):
                rid=next(ids); usage={}; state='error'; chunks=[]
                try:
                    async for token in stream(model,[{'role':'system','content':system},{'role':'user','content':body.prompt}],usage): chunks.append(token)
                    state='complete' if chunks else 'error'
                except RuntimeError: pass
                finally: record(db,rid,usage,state)
                results.append({'model':model,'status':state,'text':''.join(chunks),'usage':usage})
            else:
                try: text=await agents.model_call(base,model,system,body.prompt); results.append({'model':model,'status':'complete','text':text})
                except agents.WorkflowError: results.append({'model':model,'status':'error','text':'Local model unavailable.'})
        return {'results':results}
