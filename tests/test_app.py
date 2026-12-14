import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import httpx
import pytest
from fastapi.testclient import TestClient
import app as jes

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(jes,'DB',tmp_path/'test.sqlite3')
    jes.active.clear()
    with TestClient(jes.app) as c: yield c

@pytest.fixture
def mock_ollama(monkeypatch):
    original=httpx.AsyncClient
    state={'offline':False,'error':False,'requests':[]}
    def handler(req):
        state['requests'].append(req)
        if state['offline']: raise httpx.ConnectError('offline',request=req)
        if req.url.path=='/api/tags': return httpx.Response(200,json={'models':[{'name':'qwen3:4b-instruct'},{'name':'example:cloud'}]})
        if state['error']:return httpx.Response(500)
        lines=[{'message':{'content':'Hello '}},{'message':{'content':'ലോകം'}},{'done':True}]
        return httpx.Response(200,content='\n'.join(json.dumps(x) for x in lines)+'\n')
    monkeypatch.setattr(jes.httpx,'AsyncClient',lambda **kwargs: original(transport=httpx.MockTransport(handler),**kwargs))
    return state

def new(c):return c.post('/api/chats',json={}).json()['id']
def ask(c,cid,text='Hello',model='qwen3:4b-instruct'):return c.post(f'/api/chats/{cid}/generate',json={'content':text,'model':model})
def test_index(client):
    r=client.get('/');assert r.status_code==200 and 'JES AI' in r.text
    assert 'Content-Security-Policy' in r.headers
    assert client.get('/static/app.js').status_code==200

def test_crud(client):
    cid=new(client);assert client.get('/api/chats').json()[0]['id']==cid
    assert client.patch('/api/chats/'+cid,json={'title':'Study'}).status_code==200
    assert client.get('/api/chats/'+cid).json()['title']=='Study'
    assert client.delete('/api/chats/'+cid).status_code==200
    assert client.get('/api/chats/'+cid).status_code==404

def test_stream_history(client,mock_ollama):
    cid=new(client);r=ask(client,cid);assert r.status_code==200
    events=[json.loads(x) for x in r.text.splitlines()];assert events[-1]=={'type':'done','status':'complete'}
    assert ''.join(x['text'] for x in events if x['type']=='token')=='Hello ലോകം'
    msgs=client.get('/api/chats/'+cid).json()['messages'];assert [m['role'] for m in msgs]==['user','assistant'];assert msgs[1]['content']=='Hello ലോകം'
    assert ask(client,cid,'Next').status_code==200
    payload=json.loads(mock_ollama['requests'][-1].content);assert [m['role'] for m in payload['messages']]==['system','user','assistant','user']
    assert not jes.active

def test_offline(client,mock_ollama):
    mock_ollama['offline']=True;assert not client.get('/api/health').json()['connected']
    cid=new(client);assert ask(client,cid).status_code==503;assert not jes.active
    assert not client.get('/api/chats/'+cid).json()['messages']

def test_error(client,mock_ollama):
    mock_ollama['error']=True;cid=new(client);r=ask(client,cid)
    assert any(json.loads(x)['type']=='error' for x in r.text.splitlines());assert not jes.active

def test_model_validation(client,mock_ollama):
    assert client.get('/api/health').json()['models']==['qwen3:4b-instruct']
    cid=new(client);assert ask(client,cid,model='missing').status_code==400
    assert ask(client,cid,model='example:cloud').status_code==400
    assert ask(client,cid,text='  ').status_code==422
    assert not jes.active

def test_security(client):
    assert client.post('/api/chats',json={},headers={'Origin':'https://evil.example'}).status_code==403
    assert client.post('/api/chats',content='bad').status_code==415
    assert client.get('/',headers={'Host':'evil.example'}).status_code==400
