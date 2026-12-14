"""Phase 10: workspace-local workflow templates, configuration exchange, research,
project manifests, deterministic business metrics and learning checklists."""
import asyncio
import json
from decimal import Decimal, ROUND_CEILING
import re
from urllib.parse import quote
from typing import Literal
import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict
import advanced
import agents
import tenancy

SCHEMA='''CREATE TABLE IF NOT EXISTS universal_templates(id TEXT PRIMARY KEY,name TEXT NOT NULL,steps TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS universal_learning(id TEXT PRIMARY KEY,title TEXT NOT NULL,tasks TEXT NOT NULL,done TEXT NOT NULL DEFAULT '[]');'''
class Strict(BaseModel): model_config=ConfigDict(extra='forbid')
class TemplateStep(Strict):
    agent:str=Field(max_length=80)
    instruction:str=Field(min_length=1,max_length=4000)
class Template(Strict):
    name:str=Field(min_length=1,max_length=80)
    steps:list[TemplateStep]=Field(min_length=1,max_length=8)
class Instantiate(Strict):
    goal:str=Field(min_length=1,max_length=8000)
    model:str=Field(min_length=1,max_length=200)
class AgentConfig(Strict):
    version:Literal[1]=1
    name:str=Field(min_length=1,max_length=80)
    instructions:str=Field(min_length=1,max_length=4000)
class AgentImport(Strict):
    config:AgentConfig
    approve:Literal[True]
class Research(Strict):
    query:str=Field(min_length=1,max_length=300)
    language:Literal['en','ml','hi']='en'
    approve:Literal[True]
class File(Strict):
    path:str=Field(min_length=1,max_length=180)
    content:str=Field(max_length=30000)
class Project(Strict):
    name:str=Field(min_length=1,max_length=80)
    files:list[File]=Field(min_length=1,max_length=30)
    approve:Literal[True]
class Metrics(Strict):
    units:int=Field(ge=0,le=10**8)
    price:Decimal=Field(ge=0,le=10**9,decimal_places=2,allow_inf_nan=False)
    variable_cost:Decimal=Field(ge=0,le=10**9,decimal_places=2,allow_inf_nan=False)
    fixed_cost:Decimal=Field(ge=0,le=10**12,decimal_places=2,allow_inf_nan=False)
class Learning(Strict):
    title:str=Field(min_length=1,max_length=100)
    tasks:list[str]=Field(min_length=1,max_length=30)
class Progress(Strict):
    index:int=Field(ge=0,le=29)
    done:bool

async def crossref(query):
    async with httpx.AsyncClient(timeout=12,trust_env=False,follow_redirects=False,headers={'User-Agent':'JES-AI/1.0 local research preview'}) as c:
        async with c.stream('GET','https://api.crossref.org/works',params={'query.bibliographic':query,'rows':5,'select':'DOI,title,publisher,published'}) as r:
            r.raise_for_status(); raw=bytearray()
            async for chunk in r.aiter_bytes():
                raw.extend(chunk)
                if len(raw)>500000:raise ValueError('Response limit')
    result=[]
    for item in json.loads(raw)['message']['items'][:5]:
        doi=item.get('DOI','');titles=item.get('title',[])
        if not isinstance(doi,str) or not re.fullmatch(r'10\.\d{4,9}/[^\s<>]+',doi) or not titles:continue
        result.append({'title':str(titles[0])[:300],'url':'https://doi.org/'+quote(doi,safe='/'),'excerpt':str(item.get('publisher',''))[:200],'kind':'bibliographic metadata only'})
    return result

def install(app,db):
    P='/api/universal'
    def require(con,table,i):
        r=con.execute(f'SELECT * FROM {table} WHERE id=?',(i,)).fetchone()
        if not r:raise HTTPException(404,'Item not found.')
        return r
    def cap(con,table,n):
        if con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]>=n:raise HTTPException(409,'Workspace limit reached.')
    @app.get(P+'/overview')
    def overview():
        with db() as c:
            counts={t:c.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in ['chats','documents','custom_agents','coding_projects','universal_templates','universal_learning']}
        return {'version':'1.8','built_in_agents':len(agents.ROLES),'counts':counts}
    @app.get(P+'/templates')
    def templates():
        with db() as c:return [dict(r)|{'steps':json.loads(r['steps'])} for r in c.execute('SELECT * FROM universal_templates ORDER BY rowid DESC')]
    @app.post(P+'/templates',status_code=201)
    def template(body:Template):
        name=advanced.clean(body.name);steps=[agents.Step(agent=s.agent,instruction=s.instruction).model_dump() for s in body.steps] if all(s.agent in agents.ROLES and s.instruction.strip() for s in body.steps) else None
        if steps is None:raise HTTPException(422,'Unknown role or blank instruction.')
        i=advanced.uid()
        with db() as c:
            c.execute('BEGIN IMMEDIATE');cap(c,'universal_templates',50);c.execute('INSERT INTO universal_templates VALUES(?,?,?)',(i,name,json.dumps(steps)))
        return {'id':i}
    @app.delete(P+'/templates/{i}')
    def delete_template(i:str):
        with db() as c:require(c,'universal_templates',i);c.execute('DELETE FROM universal_templates WHERE id=?',(i,))
        return {'ok':True}
    @app.post(P+'/templates/{i}/instantiate',status_code=201)
    def instantiate(i:str,body:Instantiate):
        tenancy.require_model(body.model)
        if body.model.endswith(':cloud') or '-cloud' in body.model or body.model.startswith('nomic-embed-text'):raise HTTPException(422,'Use a local chat model.')
        rid=advanced.uid();goal=advanced.clean(body.goal)
        with db() as c:
            c.execute('BEGIN IMMEDIATE');t=require(c,'universal_templates',i);cap(c,'agent_runs',100);steps=json.loads(t['steps'])
            c.execute('INSERT INTO agent_runs(id,goal,model,plan) VALUES(?,?,?,?)',(rid,goal,body.model,json.dumps(steps)))
            c.executemany('INSERT INTO agent_steps(run_id,idx) VALUES(?,?)',[(rid,j) for j in range(len(steps))]);return agents.get_run(c,rid)
    @app.get(P+'/agents/{i}/export')
    def export_agent(i:str):
        with db() as c:r=require(c,'custom_agents',i);return {'version':1,'name':r['name'],'instructions':r['instructions']}
    @app.post(P+'/agents/import',status_code=201)
    def import_agent(body:AgentImport):
        i=advanced.uid();name=advanced.clean(body.config.name);instructions=advanced.clean(body.config.instructions)
        with db() as c:
            c.execute('BEGIN IMMEDIATE');cap(c,'custom_agents',50);c.execute('INSERT INTO custom_agents VALUES(?,?,?)',(i,name,instructions))
        return {'id':i}
    @app.post(P+'/research')
    async def research(body:Research):
        q=advanced.clean(body.query)
        async def fetch(label,call):
            try:return {'provider':label,'status':'ok','sources':await asyncio.wait_for(call,20)}
            except (httpx.HTTPError,ValueError,KeyError,TypeError,TimeoutError,AttributeError,IndexError):return {'provider':label,'status':'unavailable','sources':[]}
        results=await asyncio.gather(fetch('Wikipedia',advanced.wikipedia(q,body.language)),fetch('Crossref',crossref(q)))
        return {'providers':results,'note':'Compare sources manually. Crossref results are bibliographic metadata, not full-text evidence. No claim is verified automatically.'}
    @app.post(P+'/projects',status_code=201)
    def project(body:Project):
        name=advanced.clean(body.name);files=[];seen=[]
        for f in body.files:
            path=advanced.file_path(f.path);key=path.lower()
            if any(key==x or key.startswith(x+'/') or x.startswith(key+'/') for x in seen):raise HTTPException(422,'Conflicting file paths.')
            seen.append(key);files.append((path,f.content))
        i=advanced.uid()
        with db() as c:
            c.execute('BEGIN IMMEDIATE');cap(c,'coding_projects',20);c.execute('INSERT INTO coding_projects VALUES(?,?)',(i,name));c.executemany('INSERT INTO coding_files VALUES(?,?,?)',[(i,p,t) for p,t in files])
        return {'id':i,'checks':[{'path':p,**advanced.syntax(p,t)} for p,t in files]}
    @app.post(P+'/metrics')
    def metrics(b:Metrics):
        revenue=b.units*b.price;unit_contribution=b.price-b.variable_cost;profit=b.units*unit_contribution-b.fixed_cost
        return {'revenue':float(revenue),'variable_cost':float(b.units*b.variable_cost),'fixed_cost':float(b.fixed_cost),'profit':float(profit),'margin_percent':float(round(100*profit/revenue,2)) if revenue else None,'break_even_units':int((b.fixed_cost/unit_contribution).to_integral_value(rounding=ROUND_CEILING)) if unit_contribution>0 else None,'note':'Scenario estimate, excluding taxes and other unlisted costs. Use one currency and at most two decimal places.'}
    @app.get(P+'/learning')
    def learning():
        with db() as c:return [dict(r)|{'tasks':json.loads(r['tasks']),'done':json.loads(r['done'])} for r in c.execute('SELECT * FROM universal_learning ORDER BY rowid DESC')]
    @app.post(P+'/learning',status_code=201)
    def plan(body:Learning):
        title=advanced.clean(body.title)
        if any(len(t)>300 or not t.strip() for t in body.tasks):raise HTTPException(422,'Tasks must contain 1–300 characters.')
        i=advanced.uid()
        with db() as c:c.execute('BEGIN IMMEDIATE');cap(c,'universal_learning',30);c.execute('INSERT INTO universal_learning(id,title,tasks) VALUES(?,?,?)',(i,title,json.dumps([t.strip() for t in body.tasks])))
        return {'id':i}
    @app.patch(P+'/learning/{i}')
    def progress(i:str,body:Progress):
        with db() as c:
            c.execute('BEGIN IMMEDIATE');r=require(c,'universal_learning',i);tasks=json.loads(r['tasks']);done=set(json.loads(r['done']))
            if body.index>=len(tasks):raise HTTPException(422,'Unknown task.')
            if body.done:done.add(body.index)
            else:done.discard(body.index)
            c.execute('UPDATE universal_learning SET done=? WHERE id=?',(json.dumps(sorted(done)),i))
        return {'done':sorted(done),'percent':round(100*len(done)/len(tasks))}
    @app.delete(P+'/learning/{i}')
    def delete_learning(i:str):
        with db() as c:require(c,'universal_learning',i);c.execute('DELETE FROM universal_learning WHERE id=?',(i,))
        return {'ok':True}
