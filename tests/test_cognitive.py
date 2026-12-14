import asyncio
import json
import pytest
import agents
import cognitive
import app as jes
from test_app import client
from test_platform import platform,register
P='/api/cognitive'
MODEL='qwen3:4b-instruct'
def step(i,**kw):return {'id':i,'instruction':'Review Python architecture'}|kw
def create(c,steps=None,**kw):return c.post(P+'/runs',json={'goal':'Python architecture','model':MODEL,'steps':steps if steps is not None else [step('a')]}|kw)
def execute(c,i,steps,approve=True):return c.post(f'{P}/runs/{i}/execute',json={'steps':steps,'approve':approve})
def states(r):return {s['id']:s['status'] for s in r['steps']}

def test_catalog_and_ui(client):
    assert len(agents.ROLES)==500 and len({v[0] for k,v in agents.ROLES.items() if k.startswith('p11-')})==100
    assert 'cognitiveDialog' in client.get('/').text
    assert client.get('/static/cognitive.js').status_code==200
    assert client.get('/api/universal/overview').json()['version']=='1.8'

@pytest.mark.parametrize('steps',[
    [step('a',depends_on=['b']),step('b',depends_on=['a'])],
    [step('a',depends_on=['missing'])], [step('a'),step('a')],
    [step('a',depends_on=['a'])], [step('a',when='failure')],
    [step('a',agent='custom')], [step('a',agent='unknown')],
    [step('a',tools=['shell'])], [step('a',depends_on=['b','b']),step('b')]
])
def test_invalid_graph(client,steps):
    assert create(client,steps).status_code==422
    assert client.get(P+'/runs').json()==[]

def test_parallel_and_dependency_gate(client,monkeypatch):
    calls=[]; peak=0; running=0
    async def model(base,model,system,data):
        nonlocal peak,running
        running+=1;peak=max(peak,running);calls.append(json.loads(data));await asyncio.sleep(.02);running-=1
        return 'draft '+str(len(calls))
    monkeypatch.setattr(agents,'model_call',model)
    r=create(client,[step('a'),step('b',agent='p11-engineering-01'),step('c',depends_on=['a','b']),step('d',depends_on=['a'],when='failure')]);assert r.status_code==201,r.text
    i=r.json()['id'];assert [s['ready'] for s in r.json()['steps']]==[True,True,False,False]
    assert execute(client,i,['c']).status_code==409 and execute(client,i,['a'],False).status_code==422 and calls==[]
    assert execute(client,i,['a','a']).status_code==422
    r=execute(client,i,['a','b']);assert r.status_code==200,r.text;assert peak==2
    assert states(r.json())=={'a':'complete','b':'complete','c':'pending','d':'skipped'}
    assert execute(client,i,['a']).status_code==409
    r=execute(client,i,['c']);assert r.status_code==200 and r.json()['finished'];assert {d['id'] for d in calls[-1]['dependencies']}=={'a','b'}
    assert any(x['event']=='cognitive_approved' for x in client.get('/api/os/audit').json())

def test_failure_and_always_branch(client,monkeypatch):
    async def model(base,model,system,data):
        d=json.loads(data)
        if d['instruction']=='fail':raise agents.WorkflowError('model unavailable')
        return 'recovery'
    monkeypatch.setattr(agents,'model_call',model)
    r=create(client,[step('a',instruction='fail'),step('b',depends_on=['a']),step('c',depends_on=['a'],when='failure'),step('d',depends_on=['a','b'],when='always')]);i=r.json()['id']
    r=execute(client,i,['a']).json();assert states(r)=={'a':'failed','b':'skipped','c':'pending','d':'pending'}
    assert r['steps'][2]['ready'] and r['steps'][3]['ready']
    assert execute(client,i,['c','d']).json()['finished']

def test_pause_recovery_delete(client,monkeypatch):
    r=create(client);i=r.json()['id'];calls=[]
    async def model(*args):calls.append(args);return 'ok'
    monkeypatch.setattr(agents,'model_call',model)
    client.post('/api/os/pause',json={'paused':True});assert execute(client,i,['a']).status_code==409 and not calls
    client.post('/api/os/pause',json={'paused':False})
    with jes.db() as c:c.execute("UPDATE cognitive_steps SET status='running' WHERE run_id=?",(i,))
    assert client.post(f'{P}/runs/{i}/recover',json={'approve':False}).status_code==422
    assert client.post(f'{P}/runs/{i}/recover',json={'approve':True}).json()['steps'][0]['status']=='failed'
    assert client.delete(f'{P}/runs/{i}').status_code==200
    assert client.get(f'{P}/runs/{i}').status_code==404

def test_memory_and_per_step_optin(client,monkeypatch):
    m={'kind':'semantic','content':'Python architecture uses FastAPI','approve':True}
    assert client.post(P+'/memory',json=m|{'approve':False}).status_code==422
    i=client.post(P+'/memory',json=m).json()['id'];assert len(client.post(P+'/memory/search',json={'query':'Python architecture'}).json())==1
    seen=[]
    async def model(base,model,system,data):seen.append((system,json.loads(data)));return 'ok'
    monkeypatch.setattr(agents,'model_call',model)
    r=create(client,[step('a'),step('b',agent='custom',custom_role='Malayalam tutor',use_memory=True)]);rid=r.json()['id'];assert execute(client,rid,['a','b']).status_code==200
    assert seen[0][1]['references']=={} and seen[1][1]['references']['memory'][0]['id']==i
    assert seen[1][1]['specialist_focus']=='Malayalam tutor' and 'Malayalam tutor' not in seen[1][0]
    assert client.patch(P+'/memory/'+i,json={'enabled':False}).status_code==200
    assert client.post(P+'/memory/search',json={'query':'Python architecture'}).json()==[]
    assert client.delete(P+'/memory/'+i).status_code==200

def test_reference_checker(client):
    r=client.post(P+'/evidence',json={'sources':[{'id':'S1','excerpt':'A source'}],'claims':[{'claim':'a','citations':['S1']},{'claim':'b','citations':['S2']},{'claim':'c','citations':[]}]});assert r.status_code==200,r.text
    assert [s['status'] for s in r.json()['claims']]==['references_present','invalid_reference','missing']
    assert 'not establish' in r.json()['note']

def test_assessment_and_evaluation(client,monkeypatch):
    r=client.post(P+'/assessment',json={'topic':'Python','expected':'Hello World','answer':' hello  WORLD ','approve':True});assert r.json()['score']==100
    assert client.post(P+'/assessment',json={'topic':'Python','expected':'Answer','answer':'wrong','approve':True}).json()['score']==0
    calls=[]
    async def model(base,model,system,data):calls.append(data);return 'Paris'
    monkeypatch.setattr(agents,'model_call',model)
    b={'question':'Capital of France?','expected':'Paris','model':MODEL,'approve':True}
    assert client.post(P+'/evaluation',json=b|{'approve':False}).status_code==422 and not calls
    r=client.post(P+'/evaluation',json=b);assert r.status_code==201,r.text;assert r.json()['score']==100 and calls==[b['question']]
    assert len(client.get(P+'/evaluation').json())==1
    assert client.delete(P+'/evaluation/'+r.json()['id']).status_code==200

def test_budget_heuristic(client,monkeypatch):
    async def installed(base):return ['qwen3:4b-instruct','qwen3:32b','custom:latest']
    monkeypatch.setattr(cognitive.reasoning,'installed',installed)
    r=client.post(P+'/route',json={'mode':'coding','memory_gib':8}).json();assert r['recommended']=='qwen3:4b-instruct' and r['models'][1]['within_budget'] is False and r['models'][2]['within_budget'] is None

def test_workspace_isolation(platform):
    a,b=platform;register(a,'alice');register(b,'bob');r=create(a);assert r.status_code==201,r.text;i=r.json()['id'];m=a.post(P+'/memory',json={'kind':'episodic','content':'Private event','approve':True}).json()['id']
    assert b.get(P+'/runs').json()==[] and b.get(P+'/memory').json()==[]
    assert b.get(P+'/runs/'+i).status_code==404 and execute(b,i,['a']).status_code==404
    assert b.delete(P+'/memory/'+m).status_code==404
    assert create(a,model='not-allowed:1b').status_code==403

def test_document_context_is_opt_in(client,monkeypatch):
    from test_knowledge import upload
    doc=upload(client,'python.txt',b'Python architecture can use a modular router.').json()
    calls=[]
    async def model(base,model,system,data):calls.append(json.loads(data));return 'draft'
    monkeypatch.setattr(agents,'model_call',model)
    r=create(client,[step('a'),step('b',use_documents=True)]);assert r.status_code==201,r.text
    assert execute(client,r.json()['id'],['a','b']).status_code==200
    assert calls[0]['references']=={}
    assert calls[1]['references']['documents'][0]['document_id']==doc['id']
