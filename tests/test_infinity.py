import base64
import io
import json
import zipfile
import httpx
import pytest
import agents, knowledge
from test_app import client
from test_platform import platform,register
P='/api/infinity';MODEL='qwen3:4b-instruct'

def test_catalog(client):
    roles=client.get('/api/agents/catalog').json()['roles'];assert len(roles)==500
    assert len({r['id'] for r in roles if r['id'].startswith('p13-')})==200
    assert len({r['name'] for r in roles if r['id'].startswith('p13-')})==200
    assert 'infinityDialog' in client.get('/').text and client.get('/static/infinity.js').status_code==200

def test_robot(client):
    b={'width':4,'height':4,'start':[0,0],'goal':[3,0],'obstacles':[[1,0],[1,1]]}
    r=client.post(P+'/robot',json=b);assert r.status_code==200,r.text
    d=r.json();assert d['reachable'] and d['moves']==7 and d['sensors'][0]['clear_cells']=={'north':0,'east':0,'south':3,'west':0}
    assert all(p not in b['obstacles'] for p in d['path'])
    assert d['path'][0]==b['start'] and d['path'][-1]==b['goal']
    assert all(sum(abs(x-y) for x,y in zip(p,q))==1 for p,q in zip(d['path'],d['path'][1:]))

def test_robot_unreachable(client):
    b={'width':2,'height':2,'start':[0,0],'goal':[1,1],'obstacles':[[0,1],[1,0]]}
    r=client.post(P+'/robot',json=b).json();assert not r['reachable'] and r['moves'] is None and r['path']==[]
    r=client.post(P+'/robot',json=b|{'goal':[0,0]}).json();assert r['moves']==0

@pytest.mark.parametrize('change',[{'width':21},{'start':[9,0]},{'obstacles':[[0,0]]},{'goal':[-1,0]},{'hardware':True}])
def test_robot_validation(client,change):
    assert client.post(P+'/robot',json={'width':2,'height':2,'start':[0,0],'goal':[1,1]}|change).status_code==422

@pytest.mark.parametrize('kind',['collect','maze'])
def test_game_zip(client,kind):
    r=client.get(P+'/game/'+kind);assert r.status_code==200
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert z.testzip() is None and set(z.namelist())=={'index.html','game.js','style.css','README.txt'}
        assert b'game.js' in z.read('index.html') and b'function move' in z.read('game.js')
    assert client.get(P+'/game/unknown').status_code==422

def create_project(c):
    r=c.post('/api/universal/projects',json={'name':'Test','files':[{'path':'main.py','content':'print(\n'}],'approve':True});assert r.status_code==201,r.text
    return r.json()['id']

def test_repair_review(client,monkeypatch):
    i=create_project(client);calls=[]
    async def mock(base,model,system,data,structured=False):
        calls.append(json.loads(data));return json.dumps({'files':[{'path':'main.py','content':'print(1)\n'}]})
    monkeypatch.setattr(agents,'model_call',mock)
    b={'project_id':i,'path':'main.py','model':MODEL,'instruction':'Fix syntax'}
    assert client.post(P+'/repair',json=b).status_code==422
    r=client.post(P+'/repair',json=b|{'approve':True});assert r.status_code==200,r.text
    d=r.json();assert d['before_check']['status']=='failed' and d['after_check']['status']=='passed' and '+print(1)' in d['diff']
    assert calls[0]['content']=='print(\n' and client.get('/api/advanced/projects/'+i).json()['files'][0]['content']=='print(\n'

@pytest.mark.parametrize('path',['other.py','../x.py'])
def test_repair_wrong_path(client,monkeypatch,path):
    i=create_project(client)
    async def mock(*a,**kw):return json.dumps({'files':[{'path':path,'content':'print(1)'}]})
    monkeypatch.setattr(agents,'model_call',mock)
    assert client.post(P+'/repair',json={'project_id':i,'path':'main.py','model':MODEL,'instruction':'Fix','approve':True}).status_code==422

def test_compare_partial(client,monkeypatch):
    calls=[]
    async def mock(base,model,system,data):
        calls.append(model)
        if model=='other:local':raise agents.WorkflowError('offline')
        return 'answer'
    monkeypatch.setattr(agents,'model_call',mock)
    b={'models':[MODEL,'other:local'],'prompt':'Compare','approve':True}
    assert client.post(P+'/compare',json=b|{'approve':False}).status_code==422
    assert client.post(P+'/compare',json=b|{'models':[MODEL,MODEL]}).status_code==422
    r=client.post(P+'/compare',json=b);assert r.status_code==201,r.text
    d=r.json();assert [x['status'] for x in d['results']]==['complete','failed'] and calls==b['models']
    assert client.get(P+'/comparisons').json()[0]['id']==d['id']
    assert client.delete(P+'/comparisons/'+d['id']).status_code==200

def test_pause(client):
    i=create_project(client);client.post('/api/os/pause',json={'paused':True})
    assert client.post(P+'/compare',json={'models':[MODEL],'prompt':'test','approve':True}).status_code==409
    assert client.post(P+'/repair',json={'project_id':i,'path':'main.py','model':MODEL,'instruction':'Fix','approve':True}).status_code==409

def upload(c,name,text):
    r=c.post('/api/documents',json={'name':name,'data':base64.b64encode(text.encode()).decode()});assert r.status_code==201;return r.json()['id']

def test_search_scope(client):
    a=upload(client,'a.txt','queue programming');b=upload(client,'b.txt','queue private')
    q={'query':'queue','document_ids':[a],'approve':True,'semantic':True}
    r=client.post(P+'/search',json=q);assert r.status_code==200,r.text
    d=r.json();assert d['mode']=='keyword' and d['warning'] and {s['document_id'] for s in d['sources']}=={a}
    assert client.post(P+'/search',json=q|{'document_ids':[]}).status_code==422
    assert client.post(P+'/search',json=q|{'document_ids':['unknown']}).status_code==404

def test_hybrid(client,monkeypatch):
    import app
    a=upload(client,'a.txt','unrelated passage')
    with app.db() as c:c.execute('UPDATE chunks SET embedding=? WHERE document_id=?',('[1,0]',a))
    async def mock(base,texts):return [[1,0]]
    monkeypatch.setattr(knowledge,'embed',mock)
    r=client.post(P+'/search',json={'query':'queue','document_ids':[a],'approve':True,'semantic':True});assert r.status_code==200,r.text
    assert r.json()['mode']=='hybrid' and r.json()['sources'][0]['document_id']==a

def test_isolation(platform,monkeypatch):
    a,b=platform;register(a,'alice');register(b,'bob');i=create_project(a);d=upload(a,'a.txt','private queue')
    async def mock(*args,**kw):return 'private answer'
    monkeypatch.setattr(agents,'model_call',mock)
    r=a.post(P+'/compare',json={'models':[MODEL],'prompt':'private','approve':True});assert r.status_code==201,r.text
    assert b.get(P+'/comparisons').json()==[] and b.delete(P+'/comparisons/'+r.json()['id']).status_code==404
    assert b.post(P+'/repair',json={'project_id':i,'path':'main.py','model':MODEL,'instruction':'Fix','approve':True}).status_code==404
    assert b.post(P+'/search',json={'query':'queue','document_ids':[d],'approve':True}).status_code==404
