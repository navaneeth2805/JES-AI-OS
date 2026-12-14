"""Opt-in persistent inference queue. Workers are trusted infrastructure, not user agents."""
import os, sqlite3, time, uuid, secrets, hmac
from pathlib import Path
from contextlib import contextmanager
from typing import Literal
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict
import tenancy

LEASE=180
MAX_ATTEMPTS=3
SCHEMA='''CREATE TABLE IF NOT EXISTS jobs(
 id TEXT PRIMARY KEY, scope TEXT NOT NULL, model TEXT NOT NULL, prompt TEXT NOT NULL,
 state TEXT NOT NULL, created INTEGER NOT NULL, updated INTEGER NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0, lease TEXT, expires INTEGER, worker TEXT,
 answer TEXT, error TEXT, seconds REAL);
 CREATE INDEX IF NOT EXISTS job_pick ON jobs(state,created);
 CREATE INDEX IF NOT EXISTS job_scope ON jobs(scope,created);
 CREATE TABLE IF NOT EXISTS queue_pauses(scope TEXT PRIMARY KEY, paused INTEGER NOT NULL);'''

def enabled(): return os.getenv('JES_QUEUE')=='1'
def path(): return Path(os.getenv('JES_QUEUE_DB',str(tenancy.data_root()/'queue.sqlite3')))
def scope(): return tenancy.workspace.get() or 'personal'
def models(): return sorted(m for m in tenancy.allowed_models() if not m.endswith(':cloud') and '-cloud' not in m and not m.startswith('nomic-embed'))
def require_enabled():
    if not enabled(): raise HTTPException(404,'Enterprise queue is disabled.')
@contextmanager
def store():
    p=path();p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p,timeout=10);c.row_factory=sqlite3.Row
    try:
        c.executescript(SCHEMA);c.execute('BEGIN IMMEDIATE');yield c;c.commit()
    except BaseException:c.rollback();raise
    finally:c.close()
def paused(c,s):
    r=c.execute('SELECT paused FROM queue_pauses WHERE scope=?',(s,)).fetchone();return bool(r and r[0])
def expire(c,now):
    c.execute("""UPDATE jobs SET state=CASE WHEN attempts>=? THEN 'failed' ELSE 'queued' END,
        error=CASE WHEN attempts>=? THEN 'Worker lease expired repeatedly.' ELSE NULL END,
        lease=NULL,expires=NULL,worker=NULL,updated=? WHERE state='running' AND expires<=?""",(MAX_ATTEMPTS,MAX_ATTEMPTS,now,now))
def public(row):
    return {k:row[k] for k in ('id','model','prompt','state','created','updated','attempts','answer','error','seconds')}
def owned(c,i):
    r=c.execute('SELECT * FROM jobs WHERE id=? AND scope=?',(i,scope())).fetchone()
    if not r:raise HTTPException(404,'Job not found.')
    return r
class Strict(BaseModel): model_config=ConfigDict(extra='forbid')
class Job(Strict):
    model:str=Field(min_length=1,max_length=200)
    prompt:str=Field(min_length=1,max_length=12000)
    approve:Literal[True]
class Pause(Strict): paused:bool
class Claim(Strict):
    worker:str=Field(pattern=r'^[A-Za-z0-9_.-]{1,64}$')
    models:list[str]=Field(min_length=1,max_length=50)
class Finish(Strict):
    lease:str=Field(min_length=32,max_length=128)
    answer:str|None=Field(default=None,max_length=16000)
    error:Literal['inference_failed','model_unavailable','timeout']|None=None
    seconds:float=Field(ge=0,le=180,allow_inf_nan=False)

def authenticate(request):
    require_enabled()
    token=os.getenv('JES_WORKER_TOKEN','');header=request.headers.get('Authorization','')
    if len(token)<32 or len(header)>512 or not hmac.compare_digest(header.encode(),('Bearer '+token).encode()):
        raise HTTPException(401,'Worker authentication required.')

def install(app):
    @app.get('/api/enterprise/status')
    def status():
        if not enabled():return {'enabled':False}
        with store() as c:
            expire(c,int(time.time()))
            counts={r[0]:r[1] for r in c.execute('SELECT state,count(*) FROM jobs WHERE scope=? GROUP BY state',(scope(),))}
            return {'enabled':True,'paused':paused(c,scope()),'models':models(),'counts':counts,'worker_configured':len(os.getenv('JES_WORKER_TOKEN',''))>=32}
    @app.get('/api/enterprise/jobs')
    def jobs():
        require_enabled()
        with store() as c:
            expire(c,int(time.time()));return [public(r) for r in c.execute('SELECT * FROM jobs WHERE scope=? ORDER BY created DESC,rowid DESC',(scope(),))]
    @app.post('/api/enterprise/jobs',status_code=201)
    def submit(body:Job):
        require_enabled();prompt=body.prompt.strip()
        if not prompt or body.model not in models():raise HTTPException(422,'Provide a prompt and an enabled local model.')
        now=int(time.time());i=uuid.uuid4().hex
        with store() as c:
            if paused(c,scope()):raise HTTPException(409,'Queue paused.')
            if c.execute('SELECT count(*) FROM jobs WHERE scope=?',(scope(),)).fetchone()[0]>=30 or c.execute('SELECT count(*) FROM jobs').fetchone()[0]>=500:raise HTTPException(409,'Queue storage limit reached; delete completed jobs.')
            c.execute('INSERT INTO jobs(id,scope,model,prompt,state,created,updated) VALUES(?,?,?,?,?,?,?)',(i,scope(),body.model,prompt,'queued',now,now));return public(owned(c,i))
    @app.post('/api/enterprise/pause')
    def pause(body:Pause):
        require_enabled()
        with store() as c:c.execute('INSERT INTO queue_pauses VALUES(?,?) ON CONFLICT(scope) DO UPDATE SET paused=excluded.paused',(scope(),int(body.paused)))
        return {'paused':body.paused}
    @app.post('/api/enterprise/jobs/{i}/cancel')
    def cancel(i:str):
        require_enabled()
        with store() as c:
            expire(c,int(time.time()));r=owned(c,i)
            if r['state']!='queued':raise HTTPException(409,'Only queued jobs can be cancelled.')
            c.execute("UPDATE jobs SET state='cancelled',updated=? WHERE id=?",(int(time.time()),i));return public(owned(c,i))
    @app.delete('/api/enterprise/jobs/{i}')
    def delete(i:str):
        require_enabled()
        with store() as c:
            r=owned(c,i)
            if r['state'] not in ('complete','failed','cancelled'):raise HTTPException(409,'Cancel or finish job first.')
            c.execute('DELETE FROM jobs WHERE id=?',(i,))
        return {'ok':True}
    @app.post('/internal/queue/claim')
    def claim(body:Claim,request:Request):
        authenticate(request);allowed=sorted(set(body.models)&set(models()));now=int(time.time())
        if not allowed:return {'job':None}
        with store() as c:
            expire(c,now)
            placeholders=','.join('?' for _ in allowed)
            r=c.execute(f"SELECT * FROM jobs j WHERE state='queued' AND model IN ({placeholders}) AND NOT EXISTS(SELECT 1 FROM queue_pauses p WHERE p.scope=j.scope AND p.paused=1) ORDER BY created,rowid LIMIT 1",allowed).fetchone()
            if not r:return {'job':None}
            lease=secrets.token_urlsafe(32)
            c.execute("UPDATE jobs SET state='running',attempts=attempts+1,lease=?,expires=?,worker=?,updated=? WHERE id=?",(lease,now+LEASE,body.worker,now,r['id']))
            return {'job':{'id':r['id'],'model':r['model'],'prompt':r['prompt'],'lease':lease,'expires':now+LEASE}}
    @app.post('/internal/queue/jobs/{i}/finish')
    def finish(i:str,body:Finish,request:Request):
        authenticate(request)
        if (body.answer is None)==(body.error is None) or (body.answer is not None and not body.answer.strip()):raise HTTPException(422,'Provide exactly one answer or error.')
        now=int(time.time())
        with store() as c:
            r=c.execute('SELECT * FROM jobs WHERE id=?',(i,)).fetchone()
            if not r or r['state']!='running' or r['expires']<=now or not hmac.compare_digest(r['lease'].encode(),body.lease.encode()):raise HTTPException(409,'Lease expired or invalid.')
            c.execute('UPDATE jobs SET state=?,answer=?,error=?,seconds=?,lease=NULL,expires=NULL,worker=NULL,updated=? WHERE id=?',('failed' if body.error else 'complete',body.answer,body.error,body.seconds,now,i))
        return {'ok':True}
