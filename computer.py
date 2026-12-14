"""Phase 16: opt-in, local-only, reviewable computer action sequences.
File operations are confined to a virtual text workspace; browser profiles are ephemeral.
No arbitrary shell, host paths, credentials, or model-triggered execution.
"""
import importlib.util
import html
from html.parser import HTMLParser
import httpx
import json
import os
import subprocess
import sys
import time
import uuid
from typing import Annotated, Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
import autonomous
import tenancy

SCHEMA = '''
CREATE TABLE IF NOT EXISTS computer_files(name TEXT PRIMARY KEY COLLATE NOCASE, content TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS computer_workflows(id TEXT PRIMARY KEY, name TEXT NOT NULL, steps TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS computer_runs(id TEXT PRIMARY KEY, steps TEXT NOT NULL, expires INTEGER NOT NULL, state TEXT NOT NULL, result TEXT NOT NULL DEFAULT '[]');
'''
DOCS={'python':'https://docs.python.org/3/','ollama':'https://docs.ollama.com/'}
DEMO='''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>JES practice workspace</title></head><body><h1>Offline browser practice</h1><label for="note">Practice text</label><input id="note"><button id="preview" type="button">Preview</button><p id="output"></p><script>document.getElementById('preview').onclick=()=>{document.getElementById('output').textContent=document.getElementById('note').value;};</script></body></html>'''

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')

Name=Annotated[str, Field(min_length=1,max_length=80,pattern=r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')]
Text=Annotated[str, Field(max_length=32000)]
class Write(Strict):
    kind:Literal['file_write']; name:Name; text:Text
    @field_validator('name')
    @classmethod
    def name_check(cls,v):
        if '..' in v or v.endswith('.') or v.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:raise ValueError('Unsafe filename.')
        return v
class Read(Strict):
    kind:Literal['file_read']; name:Name
    _name=field_validator('name')(Write.name_check.__func__)
class Delete(Read):
    kind:Literal['file_delete']
class Copy(Strict):
    kind:Literal['file_copy']; name:Name; destination:Name
    _names=field_validator('name','destination')(Write.name_check.__func__)
class Rename(Copy):
    kind:Literal['file_rename']
class ListFiles(Strict):kind:Literal['file_list']
class Diagnostic(Strict):kind:Literal['python_version']
class Validate(Strict):kind:Literal['project_validate'];project_id:str=Field(min_length=1,max_length=80)
class BrowserDemo(Strict):kind:Literal['browser_demo'];text:str=Field(max_length=500)
class BrowserDocs(Strict):kind:Literal['browser_docs'];site:Literal['python','ollama']
Step=Annotated[Write|Read|Delete|Copy|Rename|ListFiles|Diagnostic|Validate|BrowserDemo|BrowserDocs,Field(discriminator='kind')]
class Sequence(Strict):steps:list[Step]=Field(min_length=1,max_length=4)
class Workflow(Sequence):name:str=Field(min_length=1,max_length=80)
class Approval(Strict):approve:Literal[True]


def enabled():return not tenancy.enabled() and os.getenv('JES_COMPUTER_TOOLS')=='1'
def require_enabled():
    if not enabled():raise HTTPException(403,'Computer Studio requires opt-in single-user mode.')
def require_ready(con):
    require_enabled()
    if autonomous.paused(con):raise HTTPException(409,'Computer tools are paused.')
def browser_ready():return importlib.util.find_spec('playwright') is not None

class VisibleText(HTMLParser):
    def __init__(self):super().__init__();self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ('script','style') and self.hidden:self.hidden-=1
    def handle_data(self,data):
        if not self.hidden and data.strip():self.parts.append(data.strip())

def fetch_docs(site):
    # No redirects, cookies, user-controlled URL, proxy or browser network access.
    try:
        with httpx.Client(timeout=5,trust_env=False,follow_redirects=False) as c:
            with c.stream('GET',DOCS[site],headers={'Accept':'text/html','Accept-Encoding':'identity'}) as r:
                if r.status_code!=200 or 'text/html' not in r.headers.get('content-type','').lower():raise ValueError('Documentation page unavailable.')
                data=bytearray();deadline=time.monotonic()+10
                for chunk in r.iter_bytes(chunk_size=8192):
                    if time.monotonic()>deadline:raise ValueError('Documentation request exceeded time limit.')
                    data.extend(chunk)
                    if len(data)>256*1024:break
        parser=VisibleText();parser.feed(bytes(data[:256*1024]).decode('utf-8',errors='replace'));return ' '.join(parser.parts)[:4000]
    except httpx.HTTPError as exc:raise ValueError('Documentation request failed.') from exc

def browser_step(step):
    if not browser_ready():raise ValueError('Install optional Playwright dependencies and Chromium first.')
    from playwright.sync_api import sync_playwright, Error
    demo=step['kind']=='browser_demo'
    excerpt=None if demo else fetch_docs(step['site'])
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,chromium_sandbox=True,timeout=8000)
            try:
                ctx=browser.new_context(accept_downloads=False,service_workers='block',java_script_enabled=demo,permissions=[])
                try:
                    ctx.route('**/*',lambda route:route.abort())
                    page=ctx.new_page();page.set_default_timeout(3000);page.set_default_navigation_timeout(8000)
                    if demo:
                        page.set_content(DEMO,wait_until='domcontentloaded');page.get_by_label('Practice text').fill(step['text']);page.get_by_role('button',name='Preview').click();return {'title':page.title(),'preview':page.locator('#output').inner_text(),'mode':'offline practice'}
                    page.set_content('<!doctype html><title>Read-only documentation</title><pre>'+html.escape(excerpt)+'</pre>');return {'url':DOCS[step['site']],'title':page.title(),'excerpt':page.locator('pre').inner_text(),'mode':'read-only documentation snapshot'}
                finally:ctx.close()
            finally:browser.close()
    except Error as exc:raise ValueError('Browser operation failed. Check Chromium installation, sandbox and network access.') from exc

def read_file(con,name):
    row=con.execute('SELECT name,content FROM computer_files WHERE name=?',(name,)).fetchone()
    if not row:raise ValueError('File not found.')
    return dict(row)
def insert_file(con,name,text):
    if con.execute('SELECT 1 FROM computer_files WHERE name=?',(name,)).fetchone():raise ValueError('Destination already exists; overwrite is disabled.')
    if con.execute('SELECT count(*) FROM computer_files').fetchone()[0]>=40:raise ValueError('40 file limit reached.')
    con.execute('INSERT INTO computer_files VALUES(?,?)',(name,text))

def run_step(con,s):
    kind=s['kind']
    if kind=='file_write':insert_file(con,s['name'],s['text']);return {'name':s['name'],'created':True}
    if kind=='file_read':return read_file(con,s['name'])
    if kind=='file_delete':
        row=read_file(con,s['name']);con.execute('DELETE FROM computer_files WHERE name=?',(row['name'],));return {'deleted':row['name']}
    if kind=='file_list':return {'files':[dict(r) for r in con.execute('SELECT name,length(content) AS characters FROM computer_files ORDER BY name')]}
    if kind=='file_copy':
        row=read_file(con,s['name']);insert_file(con,s['destination'],row['content']);return {'copied':s['destination']}
    if kind=='file_rename':
        row=read_file(con,s['name'])
        if con.execute('SELECT 1 FROM computer_files WHERE name=?',(s['destination'],)).fetchone():raise ValueError('Destination already exists.')
        con.execute('UPDATE computer_files SET name=? WHERE name=?',(s['destination'],row['name']));return {'renamed':s['destination']}
    if kind=='project_validate':return autonomous.validation(autonomous.project_rows(con,s['project_id']))
    if kind=='python_version':
        r=subprocess.run([sys.executable,'-I','-S','--version'],shell=False,capture_output=True,text=True,timeout=5,check=True);return {'version':(r.stdout or r.stderr).strip()[:200]}
    if kind in ('browser_demo','browser_docs'):return browser_step(s)
    raise ValueError('Unsupported operation.')

def prepare(con,steps):
    require_ready(con);now=int(time.time());aid=str(uuid.uuid4())
    con.execute("UPDATE computer_runs SET state='expired',steps='[]' WHERE state='pending' AND expires<=?",(now,))
    con.execute("DELETE FROM computer_runs WHERE state!='pending' AND id NOT IN (SELECT id FROM computer_runs ORDER BY rowid DESC LIMIT 30)")
    if con.execute("SELECT count(*) FROM computer_runs WHERE state='pending'").fetchone()[0]>=10:raise HTTPException(409,'Too many pending reviews.')
    if sum(s['kind'].startswith('browser_') for s in steps)>1:raise HTTPException(422,'At most one browser operation per sequence.')
    for s in steps:
        if s['kind']=='project_validate':autonomous.require_project(con,s['project_id'])
    con.execute('INSERT INTO computer_runs(id,steps,expires,state) VALUES(?,?,?,?)',(aid,json.dumps(steps,ensure_ascii=False),now+120,'pending'))
    autonomous.audit(con,'local','computer_prepared',aid)
    return {'id':aid,'steps':steps,'expires':now+120}

def install(app,db):
    @app.get('/api/computer/status')
    def status():
        if not enabled():return {'enabled':False,'browser_package':False,'paused':False}
        with db() as con:return {'enabled':True,'browser_package':browser_ready(),'paused':autonomous.paused(con)}
    @app.get('/api/computer/workflows')
    def workflows():
        require_enabled()
        with db() as con:return [dict(r)|{'steps':json.loads(r['steps'])} for r in con.execute('SELECT * FROM computer_workflows ORDER BY rowid DESC')]
    @app.post('/api/computer/workflows',status_code=201)
    def save(body:Workflow):
        require_enabled();i=str(uuid.uuid4());steps=[s.model_dump() for s in body.steps]
        if sum(s['kind'].startswith('browser_') for s in steps)>1:raise HTTPException(422,'At most one browser operation per sequence.')
        with db() as con:
            con.execute('BEGIN IMMEDIATE');require_ready(con)
            if con.execute('SELECT count(*) FROM computer_workflows').fetchone()[0]>=30:raise HTTPException(409,'30 workflow limit reached.')
            con.execute('INSERT INTO computer_workflows VALUES(?,?,?)',(i,body.name,json.dumps(steps,ensure_ascii=False)));autonomous.audit(con,'local','computer_workflow_saved',i)
        return {'id':i}
    @app.delete('/api/computer/workflows/{wid}')
    def delete(wid:str):
        require_enabled()
        with db() as con:
            if not con.execute('DELETE FROM computer_workflows WHERE id=?',(wid,)).rowcount:raise HTTPException(404,'Workflow not found.')
        return {'ok':True}
    @app.post('/api/computer/workflows/{wid}/prepare',status_code=201)
    def prepare_saved(wid:str):
        require_enabled()
        with db() as con:
            con.execute('BEGIN IMMEDIATE');row=con.execute('SELECT steps FROM computer_workflows WHERE id=?',(wid,)).fetchone()
            if not row:raise HTTPException(404,'Workflow not found.')
            return prepare(con,json.loads(row[0]))
    @app.post('/api/computer/runs',status_code=201)
    def create(body:Sequence):
        require_enabled()
        with db() as con:con.execute('BEGIN IMMEDIATE');return prepare(con,[s.model_dump() for s in body.steps])
    @app.post('/api/computer/runs/{aid}/approve')
    def execute(aid:str,body:Approval):
        require_enabled()
        with db() as con:
            con.execute('BEGIN IMMEDIATE');require_ready(con)
            row=con.execute('SELECT * FROM computer_runs WHERE id=?',(aid,)).fetchone()
            if not row:raise HTTPException(404,'Review not found.')
            if row['state']!='pending' or row['expires']<=int(time.time()):raise HTTPException(409,'Review expired or already consumed.')
            results=[];state='complete'
            for s in json.loads(row['steps']):
                try:results.append({'kind':s['kind'],'result':run_step(con,s),'status':'complete'})
                except (HTTPException,ValueError,OSError,subprocess.SubprocessError) as exc:
                    results.append({'kind':s['kind'],'error':str(getattr(exc,'detail',exc))[:250],'status':'failed'});state='failed';break
            con.execute("UPDATE computer_runs SET state=?,result='[]',steps='[]' WHERE id=?",(state,aid));autonomous.audit(con,'local','computer_'+state,aid)
            return {'id':aid,'state':state,'results':results}
    @app.post('/api/computer/runs/{aid}/cancel')
    def cancel(aid:str,body:Approval):
        require_enabled()
        with db() as con:
            if not con.execute("UPDATE computer_runs SET state='cancelled',steps='[]' WHERE id=? AND state='pending'",(aid,)).rowcount:raise HTTPException(409,'No pending review.')
            autonomous.audit(con,'local','computer_cancelled',aid)
        return {'ok':True}
    @app.get('/api/computer/history')
    def history():
        require_enabled()
        with db() as con:return [dict(r) for r in con.execute('SELECT id,state,expires FROM computer_runs ORDER BY rowid DESC LIMIT 30')]
