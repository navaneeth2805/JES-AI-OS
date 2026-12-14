import base64
import json
import pytest
import agents
import genesis
from test_app import client
from test_platform import platform,register
P='/api/genesis'
MODEL='qwen3:4b-instruct'

def payload(**kw):return {'domain':'software','goal':'Build a small notes app','model':MODEL}|kw

def test_catalog_ui(client):
    assert len(agents.ROLES)==500
    assert len([k for k in agents.ROLES if k.startswith('p12-')])==100
    assert 'genesisDialog' in client.get('/').text
    assert client.get('/static/genesis.js').status_code==200
    assert client.get('/api/universal/overview').json()['version']=='1.8'

@pytest.mark.parametrize('domain',['software','game','robotics','science','startup'])
def test_domain_pending(client,domain):
    r=client.post(P+'/plan',json=payload(domain=domain));assert r.status_code==201,r.text
    d=r.json();assert len(d['steps'])==4 and sum(s['ready'] for s in d['steps'])==2
    assert all(not s['use_memory'] and not s['use_documents'] for s in d['steps'])
    assert client.get('/api/cognitive/runs/'+d['id']).status_code==200
    assert client.post('/api/cognitive/runs/'+d['id']+'/execute',json={'steps':[d['steps'][0]['id']],'approve':False}).status_code==422

def test_reviewed_draft(client,monkeypatch):
    calls=[]
    async def mock(base,model,system,data,structured=False):
        calls.append((model,structured,json.loads(data)))
        return json.dumps({'files':[{'path':'main.py','content':'print(1)'},{'path':'bad.json','content':'{'},{'path':'README.md','content':'Draft'}]})
    monkeypatch.setattr(agents,'model_call',mock)
    assert client.post(P+'/draft',json=payload()).status_code==422
    r=client.post(P+'/draft',json=payload(approve=True));assert r.status_code==200,r.text
    assert calls==[(MODEL,True,{'domain':'software','goal':'Build a small notes app'})]
    files=r.json()['files'];assert [f['check']['status'] for f in files]==['passed','failed','unsupported']
    assert client.get('/api/advanced/projects').json()==[]
    saved=client.post('/api/universal/projects',json={'name':'Notes','files':[{k:f[k] for k in ('path','content')} for f in files],'approve':True});assert saved.status_code==201,saved.text
    assert client.get('/api/advanced/projects/'+saved.json()['id']+'/export').status_code==200

@pytest.mark.parametrize('files',[[{'path':'../escape.py','content':''}],[{'path':'A.py','content':''},{'path':'a.py','content':''}],[{'path':'a','content':''},{'path':'a/b','content':''}],[{'path':'CON.txt','content':''}],[{'path':'a.py','content':'','execute':True}]])
def test_reject_unsafe_manifest(client,monkeypatch,files):
    async def mock(*a,**k):return json.dumps({'files':files})
    monkeypatch.setattr(agents,'model_call',mock)
    assert client.post(P+'/draft',json=payload(approve=True)).status_code==422
    assert client.get('/api/advanced/projects').json()==[]

def test_probe_and_pause(client,monkeypatch):
    async def mock(*a,**k):return 'sample'
    monkeypatch.setattr(agents,'model_call',mock)
    b={'model':MODEL,'prompt':'Test','approve':True}
    assert client.post(P+'/probe',json=b|{'approve':False}).status_code==422
    r=client.post(P+'/probe',json=b);assert r.status_code==201,r.text
    d=r.json();assert d['seconds']>=0 and d['characters']==6
    assert client.get(P+'/probes').json()[0]['id']==d['id']
    assert client.post('/api/os/pause',json={'paused':True}).status_code==200
    assert client.post(P+'/probe',json=b).status_code==409
    assert client.post(P+'/draft',json=payload(approve=True)).status_code==409
    assert client.delete(P+'/probes/'+d['id']).status_code==200

def test_context_opt_in(client):
    assert client.post('/api/cognitive/memory',json={'kind':'semantic','content':'Python notes memory','approve':True}).status_code==201
    assert client.post('/api/documents',json={'name':'notes.txt','data':base64.b64encode(b'Python notes document').decode()}).status_code==201
    b={'query':'Python','approve':True}
    r=client.post(P+'/search',json=b).json();assert r['memory']==[] and r['documents']==[]
    r=client.post(P+'/search',json=b|{'include_memory':True,'include_documents':True});assert r.status_code==200,r.text
    assert len(r.json()['memory'])==1 and r.json()['documents'][0]['name']=='notes.txt'

def test_model_failure(client,monkeypatch):
    async def mock(*a,**k):raise agents.WorkflowError('offline')
    monkeypatch.setattr(agents,'model_call',mock)
    assert client.post(P+'/draft',json=payload(approve=True)).status_code==503
    assert client.post(P+'/probe',json={'model':MODEL,'prompt':'Test','approve':True}).status_code==503
    assert client.get(P+'/probes').json()==[]

def test_workspace_isolation(platform,monkeypatch):
    a,b=platform;register(a,'alice');register(b,'bob')
    async def mock(*a,**k):return 'private'
    monkeypatch.setattr(agents,'model_call',mock)
    # Shared mode restricts models to its configured local allowlist.
    r=a.post(P+'/probe',json={'model':MODEL,'prompt':'Private prompt','approve':True});assert r.status_code==201,r.text
    i=r.json()['id'];assert b.get(P+'/probes').json()==[] and b.delete(P+'/probes/'+i).status_code==404
    assert a.get(P+'/probes').json()[0]['id']==i
