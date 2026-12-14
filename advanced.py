"""Phase 7: workspace-local custom agents, project drafts, research and reminders.
No shell execution, arbitrary URL fetching, or automatic external actions.
"""
import ast
import io
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
import agents
import tenancy
import knowledge

SCHEMA = '''
CREATE TABLE IF NOT EXISTS custom_agents(id TEXT PRIMARY KEY,name TEXT NOT NULL,instructions TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS custom_runs(id TEXT PRIMARY KEY, goal TEXT NOT NULL, model TEXT NOT NULL, outputs TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS coding_projects(id TEXT PRIMARY KEY,name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS coding_files(project_id TEXT REFERENCES coding_projects(id) ON DELETE CASCADE,path TEXT NOT NULL,content TEXT NOT NULL,PRIMARY KEY(project_id,path));
CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY,title TEXT NOT NULL,due TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0);
'''

def uid(): return str(uuid.uuid4())
def clean(s):
    if not s.strip(): raise HTTPException(422,'Text cannot be blank.')
    return s.strip()

def file_path(path):
    parts=path.split('/')
    reserved={'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}
    if len(parts)>8 or len(path)>180 or any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',p) or p in {'.','..'} or p.endswith('.') or p.split('.')[0].upper() in reserved for p in parts):
        raise HTTPException(422,'Use a safe relative file path (letters, digits, dots, underscores and dashes).')
    return '/'.join(parts)

class Name(BaseModel): name:str=Field(min_length=1,max_length=80)
class Custom(Name): instructions:str=Field(min_length=1,max_length=4000)
class Team(BaseModel):
    agent_ids:list[str]=Field(min_length=1,max_length=4)
    goal:str=Field(min_length=1,max_length=4000)
    model:str=Field(min_length=1,max_length=200)
    approve:Literal[True]
class CodeFile(BaseModel):
    path:str=Field(min_length=1,max_length=180)
    content:str=Field(max_length=30000)
class DraftFile(BaseModel):
    path:str=Field(min_length=1,max_length=180)
    goal:str=Field(min_length=1,max_length=4000)
    model:str=Field(min_length=1,max_length=200)
    approve:Literal[True]
class Research(BaseModel):
    query:str=Field(min_length=1,max_length=300)
    language:Literal['en','ml','hi']='en'
    approve:Literal[True]
class Route(BaseModel): task:Literal['general','coding','vision','reasoning']
class Reminder(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    due:datetime

def syntax(path,content):
    try:
        if path.endswith('.py'): ast.parse(content)
        elif path.endswith('.json'): json.loads(content)
        else: return {'status':'unsupported','detail':'Static syntax checks are available for Python and JSON only.'}
        return {'status':'passed','detail':'Parsed successfully; code was not executed.'}
    except (SyntaxError,ValueError,RecursionError) as exc:
        return {'status':'failed','detail':str(exc)[:400]}

async def wikipedia(query,language):
    # Host is selected from a closed enum; no user-supplied URL, cookies or redirects.
    host=f'https://{language}.wikipedia.org'
    params={'action':'query','generator':'search','gsrsearch':query,'gsrnamespace':0,'gsrlimit':5,'prop':'extracts','exintro':1,'explaintext':1,'exsentences':3,'format':'json','formatversion':2}
    async with httpx.AsyncClient(timeout=12,trust_env=False,follow_redirects=False,headers={'User-Agent':'JES-AI/0.7 local personal research client (MediaWiki Action API)'}) as client:
        async with client.stream('GET',host+'/w/api.php',params=params) as res:
            res.raise_for_status();data=bytearray()
            async for chunk in res.aiter_bytes():
                data.extend(chunk)
                if len(data)>500000: raise ValueError('Research response too large')
    raw=json.loads(data)
    if 'error' in raw: raise ValueError('Research provider error')
    pages=raw.get('query',{}).get('pages',[])
    return [{'title':str(p['title'])[:200],'url':f'{host}/?curid={p["pageid"]}','excerpt':str(p.get('extract',''))[:1200]} for p in sorted(pages,key=lambda p:p.get('index',999))[:5] if isinstance(p.get('pageid'),int) and p.get('extract')]

def install(app,db,base):
    def require(con,table,item):
        row=con.execute(f'SELECT * FROM {table} WHERE id=?',(item,)).fetchone()
        if not row: raise HTTPException(404,'Item not found.')
        return row
    def add_file(con,pid,path,content):
        require(con,'coding_projects',pid)
        rows=con.execute('SELECT path FROM coding_files WHERE project_id=?',(pid,)).fetchall()
        for r in rows:
            old=r[0]
            if old.lower()==path.lower() and old!=path or old.lower().startswith(path.lower()+'/') or path.lower().startswith(old.lower()+'/'):
                raise HTTPException(409,'Conflicting project path.')
        if len(rows)>=30 and not any(r[0]==path for r in rows): raise HTTPException(409,'30 files per project.')
        con.execute('INSERT INTO coding_files VALUES(?,?,?) ON CONFLICT(project_id,path) DO UPDATE SET content=excluded.content',(pid,path,content))
    @app.get('/api/advanced/agents')
    def list_agents():
        with db() as con:return [dict(r) for r in con.execute('SELECT * FROM custom_agents ORDER BY rowid DESC')]
    @app.post('/api/advanced/agents',status_code=201)
    def create_agent(body:Custom):
        name,instructions=clean(body.name),clean(body.instructions);i=uid()
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT count(*) FROM custom_agents').fetchone()[0]>=50:raise HTTPException(409,'50 custom agents per workspace.')
            con.execute('INSERT INTO custom_agents VALUES(?,?,?)',(i,name,instructions))
        return {'id':i}
    @app.delete('/api/advanced/agents/{aid}')
    def delete_agent(aid:str):
        with db() as con:
            require(con,'custom_agents',aid);con.execute('DELETE FROM custom_agents WHERE id=?',(aid,))
        return {'ok':True}
    @app.post('/api/advanced/teams')
    async def run_team(body:Team):
        tenancy.require_model(body.model);goal=clean(body.goal)
        if len(set(body.agent_ids))!=len(body.agent_ids):raise HTTPException(422,'Select distinct agents.')
        with db() as con: roles=[dict(require(con,'custom_agents',i)) for i in body.agent_ids]
        outputs=[]
        for role in roles:
            try:
                answer=await agents.model_call(base,body.model,'You are a text-only specialist. Do not claim to execute tools. Role: '+role['instructions'],json.dumps({'goal':goal,'previous_outputs':[dict(o,output=o['output'][:4000]) for o in outputs]},ensure_ascii=False))
                outputs.append({'agent':role['name'],'output':answer,'status':'complete'})
            except agents.WorkflowError as exc:
                outputs.append({'agent':role['name'],'output':str(exc),'status':'failed'});break
        i=uid()
        with db() as con:
            con.execute('INSERT INTO custom_runs(id,goal,model,outputs) VALUES(?,?,?,?)',(i,goal,body.model,json.dumps(outputs,ensure_ascii=False)))
            con.execute('DELETE FROM custom_runs WHERE id NOT IN (SELECT id FROM custom_runs ORDER BY rowid DESC LIMIT 30)')
        return {'id':i,'outputs':outputs}
    @app.get('/api/advanced/teams')
    def runs():
        with db() as con:return [dict(r)|{'outputs':json.loads(r['outputs'])} for r in con.execute('SELECT * FROM custom_runs ORDER BY rowid DESC LIMIT 30')]
    @app.get('/api/advanced/projects')
    def projects():
        with db() as con:return [dict(r) for r in con.execute('SELECT * FROM coding_projects ORDER BY rowid DESC')]
    @app.post('/api/advanced/projects',status_code=201)
    def project(body:Name):
        i=uid();name=clean(body.name)
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT count(*) FROM coding_projects').fetchone()[0]>=20:raise HTTPException(409,'20 projects per workspace.')
            con.execute('INSERT INTO coding_projects VALUES(?,?)',(i,name))
        return {'id':i}
    @app.delete('/api/advanced/projects/{pid}')
    def delete_project(pid:str):
        with db() as con:require(con,'coding_projects',pid);con.execute('DELETE FROM coding_projects WHERE id=?',(pid,))
        return {'ok':True}
    @app.get('/api/advanced/projects/{pid}')
    def files(pid:str):
        with db() as con:
            p=dict(require(con,'coding_projects',pid));p['files']=[dict(r) for r in con.execute('SELECT path,content FROM coding_files WHERE project_id=? ORDER BY path',(pid,))];return p
    @app.post('/api/advanced/projects/{pid}/files')
    def save_file(pid:str,body:CodeFile):
        path=file_path(body.path)
        with db() as con:con.execute('BEGIN IMMEDIATE');add_file(con,pid,path,body.content)
        return {'ok':True,'syntax':syntax(path,body.content)}
    @app.post('/api/advanced/projects/{pid}/draft')
    async def draft(pid:str,body:DraftFile):
        path=file_path(body.path);tenancy.require_model(body.model)
        with db() as con:require(con,'coding_projects',pid)
        try: content=await agents.model_call(base,body.model,'Draft one source file. Return only raw file content, no markdown fences. Do not claim code execution.',json.dumps({'path':path,'goal':clean(body.goal)}))
        except agents.WorkflowError as exc:raise HTTPException(503,str(exc)) from exc
        # Review-only: never overwrite files until user explicitly saves.
        return {'path':path,'content':content,'syntax':syntax(path,content)}
    @app.get('/api/advanced/projects/{pid}/export')
    def export(pid:str):
        with db() as con:
            require(con,'coding_projects',pid);rows=con.execute('SELECT path,content FROM coding_files WHERE project_id=?',(pid,)).fetchall()
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            for row in rows:z.writestr(file_path(row['path']),row['content'])
        return Response(out.getvalue(),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="jes-project.zip"'})
    @app.post('/api/advanced/research')
    async def research(body:Research):
        try: sources=await wikipedia(clean(body.query),body.language)
        except (httpx.HTTPError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,'Wikipedia research unavailable. Try again later.') from exc
        return {'sources':sources,'provider':'Wikipedia','warning':'Encyclopedia extracts only; verify important claims independently.'}
    @app.post('/api/advanced/route')
    async def route(body:Route):
        try:
            async with httpx.AsyncClient(timeout=5,trust_env=False) as c:
                r=await c.get(base+'/api/tags');r.raise_for_status();models=[x['name'] for x in r.json().get('models',[]) if isinstance(x.get('name'),str) and tenancy.model_allowed(x['name']) and 'cloud' not in x['name'].lower() and not x['name'].startswith(knowledge.EMBED_MODEL)]
                if body.task=='vision':
                    eligible=[]
                    for name in models[:16]:
                        try:
                            info=await c.post(base+'/api/show',json={'model':name});info.raise_for_status()
                            if 'vision' in info.json().get('capabilities',[]):eligible.append(name)
                        except (httpx.HTTPError,ValueError):continue
                    models=eligible
        except (httpx.HTTPError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,'Model list unavailable.') from exc
        hints={'coding':('coder','code','qwen'),'reasoning':('deepseek','reason','qwen3'),'general':('qwen3','gemma','llama'),'vision':()}
        preferred=hints[body.task]
        models.sort(key=lambda n:next((i for i,s in enumerate(preferred) if s in n.lower()),len(preferred)))
        return {'model':models[0] if models else None,'reason':'Vision capability verified with Ollama metadata.' if body.task=='vision' else 'Heuristic based on installed model names; not a benchmark.'}
    @app.get('/api/advanced/reminders')
    def reminders():
        with db() as con:return [dict(r) for r in con.execute('SELECT * FROM reminders ORDER BY due')]
    @app.post('/api/advanced/reminders',status_code=201)
    def reminder(body:Reminder):
        if body.due.tzinfo is None or body.due.utcoffset() is None:raise HTTPException(422,'Provide a timezone-aware due time.')
        i=uid();due=body.due.astimezone(timezone.utc).isoformat();title=clean(body.title)
        with db() as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT count(*) FROM reminders').fetchone()[0]>=100:raise HTTPException(409,'100 reminders per workspace.')
            con.execute('INSERT INTO reminders(id,title,due) VALUES(?,?,?)',(i,title,due))
        return {'id':i}
    @app.post('/api/advanced/reminders/{rid}/done')
    def done(rid:str):
        with db() as con:require(con,'reminders',rid);con.execute('UPDATE reminders SET done=1 WHERE id=?',(rid,))
        return {'ok':True}
    @app.delete('/api/advanced/reminders/{rid}')
    def remove_reminder(rid:str):
        with db() as con:require(con,'reminders',rid);con.execute('DELETE FROM reminders WHERE id=?',(rid,))
        return {'ok':True}
