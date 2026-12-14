import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import httpx
import pytest
from fastapi.testclient import TestClient
import app as jes
import modelstudio
import train_model

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(jes,'DB',tmp_path/'test.sqlite3')
    with TestClient(jes.app) as c: yield c

@pytest.fixture
def ollama(monkeypatch):
    original=httpx.AsyncClient;state={'calls':[],'tags':['local:test'],'fail':False}
    def handle(req):
        state['calls'].append(req)
        if req.url.path=='/api/tags':return httpx.Response(200,json={'models':[{'name':m} for m in state['tags']]})
        if state['fail']:return httpx.Response(500)
        data=json.loads(req.content)
        if req.url.path=='/api/create':
            state['tags'].append(data['model']);return httpx.Response(200,json={'status':'success'})
        if data.get('stream'):return httpx.Response(200,text='{"message":{"content":"answer"},"done":true}\n')
        return httpx.Response(200,json={'message':{'content':'  ഉത്തരം  '}})
    monkeypatch.setattr(modelstudio.httpx,'AsyncClient',lambda **kwargs:original(transport=httpx.MockTransport(handle),**kwargs))
    return state

def example(c,prompt='Question',answer='Answer',split='train',language='en'):
    return c.post('/api/studio/examples',json=dict(prompt=prompt,answer=answer,split=split,language=language))
def profile(c,**kwargs):
    return c.post('/api/studio/profiles',json=dict({'name':'jes-test:v1','base':'local:test','system':'My custom style','approve':True},**kwargs))

def test_ui(client):
    assert 'Model studio' in client.get('/').text
    assert client.get('/static/studio.js').status_code==200

def test_dataset_and_split(client):
    r=example(client);assert r.status_code==201
    assert example(client,' question ','Other','eval').status_code==409
    assert example(client,'മലയാളം','ഉത്തരം','eval','ml').status_code==201
    b=client.post('/api/studio/training-bundle',json={}).json()
    assert len(b['train'])==len(b['eval'])==1 and b['eval'][0]['language']=='ml'
    assert client.delete('/api/studio/examples/'+r.json()['id']).status_code==200
    assert client.post('/api/studio/training-bundle',json={}).status_code==422

def test_bad_examples(client):
    assert example(client,'   ').status_code==422
    assert example(client,split='test').status_code==422

def test_training_config(client):
    example(client)
    assert client.post('/api/studio/training-bundle',json={'method':'qlora','device':'cpu'}).status_code==422
    assert client.post('/api/studio/training-bundle',json={'epochs':100}).status_code==422
    assert client.post('/api/studio/training-bundle',json={'method':'qlora','device':'cuda'}).status_code==200

def test_create_approval_and_version(client,ollama):
    assert profile(client,approve=False).status_code==422 and not ollama['calls']
    assert profile(client,name='../other').status_code==422
    assert profile(client,base='model:cloud').status_code==422
    assert profile(client,base='missing:latest').status_code==400
    assert profile(client).status_code==201
    assert json.loads(ollama['calls'][-1].content)['from']=='local:test'
    assert profile(client).status_code==409
    assert client.get('/api/studio/profiles').json()[0]['name']=='jes-test:v1'

def test_create_failure(client,ollama):
    ollama['fail']=True
    assert profile(client).status_code==502
    assert client.get('/api/studio/profiles').json()==[]

def test_existing_external_name(client,ollama):
    ollama['tags'].append('jes-test:v1')
    assert profile(client).status_code==409

def test_custom_profile_chat(client,ollama):
    assert profile(client).status_code==201
    cid=client.post('/api/chats',json={}).json()['id']
    r=client.post(f'/api/chats/{cid}/generate',json={'content':'Hello','model':'jes-test:v1'})
    assert r.status_code==200
    assert 'My custom style' in json.loads(ollama['calls'][-1].content)['messages'][0]['content']

def test_eval_heldout(client,ollama):
    example(client);example(client,'മലയാളം','ഉത്തരം','eval','ml')
    assert client.post('/api/studio/evaluate',json={'model':'local:test'}).status_code==422
    r=client.post('/api/studio/evaluate',json={'model':'local:test','approve':True})
    assert r.status_code==200 and r.json()['result']['passed']==1 and r.json()['result']['total']==1
    assert client.get('/api/studio/evaluations').json()[0]['result']['cases'][0]['prompt']=='മലയാളം'

def test_cli_bundle(client,tmp_path):
    example(client);b=client.post('/api/studio/training-bundle',json={}).json();path=tmp_path/'bundle.json';path.write_text(json.dumps(b))
    assert train_model.load_bundle(path)[1].rank==8
    b['eval']=b['train'];path.write_text(json.dumps(b))
    with pytest.raises(ValueError): train_model.load_bundle(path)

def test_assistant_mask():
    class Fake:
        def apply_chat_template(self,messages,**kw):return [1,2] if len(messages)==1 else [1,2,3,4]
    row={'messages':[{'role':'user','content':'a'},{'role':'assistant','content':'b'}]}
    assert train_model.encode(Fake(),row,10)==([1,2,3,4],[-100,-100,3,4])
    with pytest.raises(ValueError):train_model.encode(Fake(),row,3)
