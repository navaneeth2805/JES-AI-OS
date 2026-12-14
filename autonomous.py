"""Phase 8: bounded, approval-gated local actions and static validation schedules.
No arbitrary shell, host file browsing, external URL input or model-triggered execution.
"""
import json
import os
import platform
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, Field
import advanced
import tenancy

SCHEMA='''
CREATE TABLE IF NOT EXISTS os_settings(id INTEGER PRIMARY KEY CHECK(id=1),paused INTEGER NOT NULL DEFAULT 0);
INSERT OR IGNORE INTO os_settings(id,paused) VALUES(1,0);
CREATE TABLE IF NOT EXISTS os_actions(id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL,actor TEXT NOT NULL,expires INTEGER NOT NULL,status TEXT NOT NULL,result TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS os_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,at INTEGER NOT NULL,actor TEXT NOT NULL,event TEXT NOT NULL,detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS os_schedules(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES coding_projects(id) ON DELETE CASCADE,interval_min INTEGER NOT NULL,next_at INTEGER NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,last_result TEXT NOT NULL DEFAULT '');
'''
KINDS=Literal['project_search','project_validate','open_notepad','open_calculator','open_ollama_docs','open_python_docs']
DESCRIPTIONS={'project_search':'Search saved project file names and text only','project_validate':'Static Python and JSON checks; no generated code execution','open_notepad':'Launch Windows Notepad','open_calculator':'Launch Windows Calculator','open_ollama_docs':'Open official Ollama documentation in the default browser','open_python_docs':'Open official Python documentation in the default browser'}
URLS={'open_ollama_docs':'https://docs.ollama.com/','open_python_docs':'https://docs.python.org/3/'}
APPS={'open_notepad':'notepad.exe','open_calculator':'calc.exe'}
class Prepare(BaseModel):
    kind:KINDS
    project_id:str=Field(default='',max_length=80)
    query:str=Field(default='',max_length=200)
class Approve(BaseModel):approve:Literal[True]
class Pause(BaseModel):paused:bool
class Schedule(BaseModel):
    project_id:str=Field(min_length=1,max_length=80)
    interval_min:int=Field(ge=5,le=10080)
    approve:Literal[True]


def actor():
    if tenancy.enabled():return tenancy.get_identity()['uid']
    return 'local'

def desktop_enabled():return not tenancy.enabled() and os.getenv('JES_DESKTOP_TOOLS')=='1' and platform.system()=='Windows'
def audit(con,who,event,detail):
    con.execute('INSERT INTO os_audit(at,actor,event,detail) VALUES(?,?,?,?)',(int(time.time()),who,event,detail[:500]))
    con.execute('DELETE FROM os_audit WHERE id NOT IN (SELECT id FROM os_audit ORDER BY id DESC LIMIT 500)')
def paused(con):return bool(con.execute('SELECT paused FROM os_settings WHERE id=1').fetchone()[0])
def require_project(con,pid):
    if not con.execute('SELECT 1 FROM coding_projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Project not found.')
def project_rows(con,pid):
    require_project(con,pid)
    return [dict(r) for r in con.execute('SELECT path,content FROM coding_files WHERE project_id=? ORDER BY path',(pid,))]
def validation(rows):
    return {'files':[{'path':r['path'],**advanced.syntax(r['path'],r['content'])} for r in rows], 'execution':'static only'}
def search(rows,query):
    q=query.casefold();found=[]
    for row in rows:
        hits=[{'line':i,'text':line[:200]} for i,line in enumerate(row['content'].splitlines(),1) if q in line.casefold()][:5]
        if q in row['path'].casefold() or hits:found.append({'path':row['path'],'matches':hits})
    return {'matches':found[:30]}
def launch(kind):
    if not desktop_enabled():raise HTTPException(403,'Desktop tools require opt-in Windows single-user mode.')
    if kind in URLS:
        os.startfile(URLS[kind]);return {'status':'launch requested','target':URLS[kind]}
    if kind in APPS:
        exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/APPS[kind]
        subprocess.Popen([str(exe)],shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return {'status':'launch requested','target':APPS[kind]}
    raise HTTPException(422,'Unsupported desktop action.')

def tick(db):
    """One transaction: execute at most 3 due static checks; no external side effects."""
    now=int(time.time());done=[]
    with db() as con:
        con.execute('BEGIN IMMEDIATE')
        if paused(con):return []
        rows=con.execute('SELECT * FROM os_schedules WHERE enabled=1 AND next_at<=? ORDER BY next_at LIMIT 3',(now,)).fetchall()
        for row in rows:
            result=validation(project_rows(con,row['project_id']))
            con.execute('UPDATE os_schedules SET next_at=?,last_result=? WHERE id=?',(now+row['interval_min']*60,json.dumps(result,ensure_ascii=False),row['id']))
            audit(con,'scheduler','schedule_completed',row['id']);done.append(row['id'])
    return done

def install(app,db):
    @app.get('/api/os/status')
    def status():
        with db() as con:return {'paused':paused(con),'desktop_enabled':desktop_enabled(),'account_mode':tenancy.enabled(),'actions':DESCRIPTIONS}
    @app.post('/api/os/pause')
    def pause(body:Pause):
        who=actor()
        if tenancy.enabled():tenancy.get_identity(owner=True)
        with db() as con:
            con.execute('BEGIN IMMEDIATE');con.execute('UPDATE os_settings SET paused=? WHERE id=1',(int(body.paused),))
            if body.paused:
                con.execute("UPDATE os_actions SET status='cancelled' WHERE status='pending'")
                con.execute("UPDATE computer_runs SET state='cancelled',steps='[]' WHERE state='pending'")
            audit(con,who,'paused' if body.paused else 'resumed','Workspace tools')
        return {'paused':body.paused}
    @app.post('/api/os/actions',status_code=201)
    def prepare(body:Prepare):
        who=actor();now=int(time.time());i=str(uuid.uuid4())
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            if paused(con):raise HTTPException(409,'Tools paused.')
            if body.kind.startswith('open_') and not desktop_enabled():raise HTTPException(403,'Desktop tools disabled.')
            if body.kind.startswith('project_'):require_project(con,body.project_id)
            if body.kind=='project_search' and not body.query.strip():raise HTTPException(422,'Search query required.')
            if body.kind!='project_search' and body.query:raise HTTPException(422,'Unexpected query.')
            if body.kind.startswith('open_') and body.project_id:raise HTTPException(422,'Unexpected project.')
            con.execute("UPDATE os_actions SET status='expired' WHERE status='pending' AND expires<=?",(now,))
            con.execute("DELETE FROM os_actions WHERE status!='pending' AND id NOT IN (SELECT id FROM os_actions ORDER BY rowid DESC LIMIT 200)")
            if con.execute("SELECT count(*) FROM os_actions WHERE status='pending'").fetchone()[0]>=20:raise HTTPException(409,'Too many pending actions.')
            payload={'project_id':body.project_id,'query':body.query.strip()}
            con.execute('INSERT INTO os_actions(id,kind,payload,actor,expires,status) VALUES(?,?,?,?,?,?)',(i,body.kind,json.dumps(payload),who,now+120,'pending'))
            audit(con,who,'prepared',body.kind+' '+i)
        return {'id':i,'kind':body.kind,'description':DESCRIPTIONS[body.kind],'payload':payload,'expires':now+120}
    @app.post('/api/os/actions/{aid}/approve')
    def execute(aid:str,body:Approve):
        who=actor()
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            row=con.execute('SELECT * FROM os_actions WHERE id=? AND actor=?',(aid,who)).fetchone()
            if not row:raise HTTPException(404,'Action not found.')
            if paused(con) or row['status']!='pending' or row['expires']<=int(time.time()):raise HTTPException(409,'Action expired, cancelled, consumed or paused.')
            kind=row['kind'];p=json.loads(row['payload'])
            # Hold workspace transaction across bounded action to serialize emergency pause and approval.
            try:
                if kind=='project_validate':result=validation(project_rows(con,p['project_id']))
                elif kind=='project_search':result=search(project_rows(con,p['project_id']),p['query'])
                else:result=launch(kind)
                state='complete'
            except (HTTPException,OSError,ValueError) as exc:
                result={'error':str(getattr(exc,'detail',exc))[:300]};state='failed'
            con.execute('UPDATE os_actions SET status=?,result=? WHERE id=?',(state,json.dumps(result,ensure_ascii=False),aid))
            audit(con,who,state,kind+' '+aid)
        return {'id':aid,'status':state,'result':result}
    @app.get('/api/os/audit')
    def events():
        with db() as con:return [dict(r) for r in con.execute('SELECT at,actor,event,detail FROM os_audit ORDER BY id DESC LIMIT 100')]
    @app.get('/api/os/schedules')
    def schedules():
        with db() as con:return [dict(r) for r in con.execute('SELECT * FROM os_schedules ORDER BY next_at')]
    @app.post('/api/os/schedules',status_code=201)
    def schedule(body:Schedule):
        who=actor();i=str(uuid.uuid4())
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            if paused(con):raise HTTPException(409,'Tools paused.')
            require_project(con,body.project_id)
            if con.execute('SELECT count(*) FROM os_schedules').fetchone()[0]>=20:raise HTTPException(409,'20 schedules per workspace.')
            con.execute('INSERT INTO os_schedules(id,project_id,interval_min,next_at) VALUES(?,?,?,?)',(i,body.project_id,body.interval_min,int(time.time())+body.interval_min*60));audit(con,who,'schedule_created',i)
        return {'id':i}
    @app.delete('/api/os/schedules/{sid}')
    def delete_schedule(sid:str):
        with db() as con:
            if not con.execute('DELETE FROM os_schedules WHERE id=?',(sid,)).rowcount:raise HTTPException(404,'Schedule not found.')
            audit(con,actor(),'schedule_deleted',sid)
        return {'ok':True}
    @app.post('/api/os/tick')
    def run_due(body:Approve):return {'completed':tick(db)}
