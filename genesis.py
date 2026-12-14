"""Phase 12: local innovation templates, reviewed multi-file drafts and latency probes."""
import json
import time
from typing import Literal
from fastapi import HTTPException
from pydantic import Field, ValidationError
import agents, advanced, cognitive, autonomous, reasoning, knowledge, universal

P='/api/genesis'
SCHEMA='''CREATE TABLE IF NOT EXISTS genesis_probes(id TEXT PRIMARY KEY, result TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);'''
Domain=Literal['software','game','robotics','science','startup']
# All templates produce drafts, no tools, no private context by default.
TEMPLATES={
 'software': [('design','architect','Define requirements, architecture and file manifest.',[]),('risk','security','Review trust boundaries and safe deployment assumptions.',[]),('draft','developer','Draft implementation and setup instructions. Do not claim execution.',['design','risk']),('review','qa','Review draft and specify acceptance tests.',['draft'])],
 'game': [('mechanics','p12-games-01','Design a playable core loop and controls.',[]),('levels','p12-games-02','Draft levels and progression.',[]),('build','developer','Draft browser game code and original placeholder assets.',['mechanics','levels']),('review','p12-games-10','Review gameplay and propose tests.',['build'])],
 'robotics': [('sim','p12-robotics-03','Plan a simulated, low-risk robot prototype.',[]),('safety','p12-robotics-06','Identify physical hazards and emergency stops.',[]),('draft','p12-robotics-04','Draft simulation-only control logic; no physical actuation.',['sim','safety']),('review','qa','Propose simulation acceptance tests.',['draft'])],
 'science': [('hypothesis','p12-research-01','Draft falsifiable hypotheses from supplied information.',[]),('ethics','p12-research-09','Identify ethics, safety and evidence limitations.',[]),('design','p12-research-02','Draft a safe observational or simulated study design.',['hypothesis','ethics']),('review','p12-research-08','Review limitations and evidence requirements.',['design'])],
 'startup': [('problem','p12-startup-01','Draft customer problem interview questions.',[]),('cost','p12-startup-06','State cost assumptions and uncertainty.',[]),('mvp','p12-startup-03','Propose an MVP and validation plan.',['problem','cost']),('review','reviewer','Synthesize roadmap and measurable milestones.',['mvp'])]
}
class Goal(cognitive.Strict):
    domain:Domain
    goal:str=Field(min_length=1,max_length=4000)
    model:str=Field(min_length=1,max_length=160)
class Draft(Goal):
    approve:Literal[True]
class Manifest(cognitive.Strict):
    files:list[universal.File]=Field(min_length=1,max_length=12)
class Probe(cognitive.Strict):
    model:str=Field(min_length=1,max_length=160)
    prompt:str=Field(min_length=1,max_length=1000)
    approve:Literal[True]
class Search(cognitive.Strict):
    query:str=Field(min_length=1,max_length=1000)
    include_memory:bool=False
    include_documents:bool=False
    approve:Literal[True]

def steps(domain):
    return [cognitive.Step(id=i,agent=a,instruction=t,depends_on=d).model_dump() for i,a,t,d in TEMPLATES[domain]]
def checked_files(data):
    try: manifest=Manifest.model_validate_json(data)
    except ValidationError as e:raise HTTPException(422,'Model did not return a valid file manifest.') from e
    seen=[];out=[]
    for f in manifest.files:
        path=advanced.file_path(f.path);key=path.lower()
        if any(key==x or key.startswith(x+'/') or x.startswith(key+'/') for x in seen):raise HTTPException(422,'Conflicting file paths in draft.')
        seen.append(key);out.append({'path':path,'content':f.content,'check':advanced.syntax(path,f.content)})
    return out

def install(app,db,base):
    @app.get(P+'/templates')
    def templates():return {d:steps(d) for d in TEMPLATES}
    @app.post(P+'/plan',status_code=201)
    def plan(body:Goal):
        reasoning.valid_model(body.model);goal=advanced.clean(body.goal);i=advanced.uid();ss=steps(body.domain)
        with db() as c:
            c.execute('BEGIN IMMEDIATE');cognitive.cap(c,'cognitive_runs',50)
            c.execute('INSERT INTO cognitive_runs(id,goal,model,plan) VALUES(?,?,?,?)',(i,goal,body.model,json.dumps(ss)))
            c.executemany('INSERT INTO cognitive_steps(run_id,step_id) VALUES(?,?)',[(i,s['id']) for s in ss]);return cognitive.read(c,i)
    @app.post(P+'/draft')
    async def draft(body:Draft):
        reasoning.valid_model(body.model);goal=advanced.clean(body.goal)
        with db() as c:
            if autonomous.paused(c):raise HTTPException(409,'Actions paused.')
            autonomous.audit(c,autonomous.actor(),'genesis_draft_approved',body.domain)
        try:
            raw=await agents.model_call(base,body.model,'Return only JSON {"files":[{"path":"README.md","content":"..."}]}. Draft at most 12 small files. Use safe relative paths. Never execute code, access external services, add secrets or claim testing. Robotics and science are simulation or observational planning only.',json.dumps({'domain':body.domain,'goal':goal},ensure_ascii=False),structured=True)
        except agents.WorkflowError as e:raise HTTPException(503,str(e)) from e
        return {'files':checked_files(raw),'note':'Unsaved model-generated draft. Review before importing. Static checks only; no execution.'}
    @app.post(P+'/probe',status_code=201)
    async def probe(body:Probe):
        reasoning.valid_model(body.model);q=advanced.clean(body.prompt)
        with db() as c:
            if autonomous.paused(c):raise HTTPException(409,'Actions paused.')
            cognitive.cap(c,'genesis_probes',50)
            autonomous.audit(c,autonomous.actor(),'genesis_probe_approved',body.model)
        start=time.perf_counter()
        try: answer=await agents.model_call(base,body.model,'Answer the supplied test prompt concisely. No tools.',q)
        except agents.WorkflowError as e:raise HTTPException(503,str(e)) from e
        elapsed=time.perf_counter()-start;i=advanced.uid();r={'model':body.model,'prompt':q,'answer':answer,'seconds':round(elapsed,4),'characters':len(answer),'method':'End-to-end wall time including model availability check; not token throughput or memory usage.'}
        with db() as c:
            c.execute('BEGIN IMMEDIATE');cognitive.cap(c,'genesis_probes',50);c.execute('INSERT INTO genesis_probes(id,result) VALUES(?,?)',(i,json.dumps(r,ensure_ascii=False)))
        return {'id':i,**r}
    @app.get(P+'/probes')
    def probes():
        with db() as c:return [{'id':r['id'],**json.loads(r['result'])} for r in c.execute('SELECT * FROM genesis_probes ORDER BY rowid DESC')]
    @app.delete(P+'/probes/{i}')
    def delete(i:str):
        with db() as c:cognitive.get(c,'genesis_probes',i);c.execute('DELETE FROM genesis_probes WHERE id=?',(i,))
        return {'ok':True}
    @app.post(P+'/search')
    def search(body:Search):
        q=advanced.clean(body.query)
        with db() as c:
            memory=cognitive.memory_search(c,q) if body.include_memory else []
            docs=[]
            if body.include_documents:
                rows=[dict(r) for r in c.execute('SELECT chunks.*,documents.name AS document_name FROM chunks JOIN documents ON chunks.document_id=documents.id')]
                ranked=sorted(((knowledge.lexical(q,r['content']),r) for r in rows),key=lambda x:-x[0]);docs=[r for score,r in ranked if score>0][:5]
                docs=[{'document_id':r['document_id'],'name':r['document_name'],'location':r['location'],'text':r['content'][:1500]} for r in docs]
        return {'memory':memory,'documents':docs,'note':'Local keyword search. No model or internet call.'}
