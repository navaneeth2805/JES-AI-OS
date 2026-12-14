import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import httpx
import pytest
from fastapi.testclient import TestClient
import app as jes
import agents

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(jes,'DB',tmp_path/'test.sqlite3')
    with TestClient(jes.app) as c: yield c

@pytest.fixture
def model(monkeypatch):
    original=httpx.AsyncClient
    state={'requests':[],'answer':'A useful draft','fail':False}
    def handler(req):
        state['requests'].append(req)
        if req.url.path=='/api/tags':return httpx.Response(200,json={'models':[{'name':'local:test'}]})
        if state['fail']:return httpx.Response(500)
        return httpx.Response(200,json={'message':{'content':state['answer']}})
    monkeypatch.setattr(agents.httpx,'AsyncClient',lambda **kwargs:original(transport=httpx.MockTransport(handler),**kwargs))
    return state

def step(kind='agent',instruction='Draft a solution',agent='developer'):
    return dict(kind=kind,instruction=instruction,agent=agent)
def create(c,steps,model='local:test'):
    return c.post('/api/agents/runs',json={'goal':'Build a test project','model':model,'steps':steps})
def run(c,rid,idx,approve=True):
    return c.post(f'/api/agents/runs/{rid}/steps/{idx}',json={'approve':approve})

def test_catalog(client):
    catalog=client.get('/api/agents/catalog').json();assert len(catalog['roles'])==500 and len({r['id'] for r in catalog['roles']})==500
    assert len(catalog['tools'])==5
    assert client.get('/static/agents.js').status_code==200
    assert 'Agent studio' in client.get('/').text

def test_plan(client,model):
    model['answer']=json.dumps({'steps':[step(),step(agent='qa')]})
    r=client.post('/api/agents/plan',json={'goal':'Build a site','model':'local:test'});assert r.status_code==200 and len(r.json()['steps'])==2
    assert json.loads(model['requests'][-1].content)['format']=='json'
    assert client.get('/api/agents/runs').json()==[]

def test_plan_rejects_tools_and_invalid(client,model):
    for output in (json.dumps({'steps':[step('memory','')]}),'not json',json.dumps({'steps':[step(agent='unknown')]})):
        model['answer']=output;assert client.post('/api/agents/plan',json={'goal':'Plan','model':'local:test'}).status_code==502

def test_execution_approval_and_order(client,model):
    r=create(client,[step(),step(agent='qa')]);assert r.status_code==201;rid=r.json()['id'];assert not model['requests']
    assert run(client,rid,0,False).status_code==422
    assert run(client,rid,1).status_code==409
    assert not model['requests']
    r=run(client,rid,0);assert r.json()['steps'][0]['status']=='complete';assert run(client,rid,0).status_code==409
    model['answer']='QA review';r=run(client,rid,1);assert r.json()['steps'][1]['output']=='QA review'
    data=json.loads(model['requests'][-1].content);assert 'A useful draft' in data['messages'][1]['content'];assert 'QA Engineer' in data['messages'][0]['content'];assert 'tools' not in data
    assert client.get('/api/agents/runs/'+rid).json()['steps'][1]['status']=='complete'

def test_calculator_and_artifact(client):
    rid=create(client,[step('calculate','(6+2)*3'),step('artifact','result.txt')]).json()['id']
    assert run(client,rid,0).json()['steps'][0]['output']=='24'
    result=run(client,rid,1).json();a=result['artifacts'][0]
    assert client.get(f'/api/agents/runs/{rid}/artifacts/{a["id"]}').json()=={'name':'result.txt','content':'24'}
    assert client.delete('/api/agents/runs/'+rid).status_code==200
    assert client.get(f'/api/agents/runs/{rid}/artifacts/{a["id"]}').status_code==404

@pytest.mark.parametrize('expr',['__import__("os")','2**999999','1/0','[1]*1000000','True','(-1)**0.5'])
def test_calculator_rejects(expr):
    with pytest.raises(agents.WorkflowError): agents.calculate(expr)

def test_tool_validation(client):
    for s in [step('shell','whoami'),step(agent='unknown'),step('artifact','../evil'),step('calculate','')]:assert create(client,[s]).status_code==422
    assert create(client,[step('artifact','name.txt')]).status_code==422
    assert create(client,[step()],model='example:cloud').status_code==400
    assert create(client,[step()]*9).status_code==422

def test_memory_approval_and_knowledge(client,model):
    with jes.db() as con:
        con.execute("INSERT INTO memories(id,content) VALUES('id','Malayalam study preferences')")
    rid=create(client,[step('memory',''),step('knowledge','networking'),step()]).json()['id']
    assert run(client,rid,2).status_code==409
    assert 'Malayalam' in run(client,rid,0).json()['steps'][0]['output']
    assert run(client,rid,1).json()['steps'][1]['output']=='[]'
    run(client,rid,2);assert 'Malayalam' in json.loads(model['requests'][-1].content)['messages'][1]['content']

def test_failed_step_blocks_following(client,model):
    rid=create(client,[step(),step()]).json()['id'];model['fail']=True
    assert run(client,rid,0).json()['steps'][0]['status']=='failed';assert run(client,rid,1).status_code==409

def test_mcp_adapter_approval(client,monkeypatch):
    called=[]
    async def mock(text):called.append(text);return '{"words":2}'
    monkeypatch.setattr(agents,'mcp_stats',mock)
    rid=create(client,[step('mcp_text_stats','Hello world')]).json()['id'];assert not called
    assert run(client,rid,0,False).status_code==422 and not called
    assert run(client,rid,0).json()['steps'][0]['output']=='{"words":2}' and called==['Hello world']

def test_migration_preserves_chat(client):
    cid=client.post('/api/chats',json={}).json()['id'];create(client,[step()]);assert client.get('/api/chats/'+cid).status_code==200

def test_cross_origin_agent_execution(client):
    rid=create(client,[step('calculate','2+2')]).json()['id']
    response=client.post(f'/api/agents/runs/{rid}/steps/0',json={'approve':True},headers={'Origin':'https://evil.example'});assert response.status_code==403
    assert client.get('/api/agents/runs/'+rid).json()['steps'][0]['status']=='pending'
