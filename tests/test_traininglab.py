import pytest
import agents
import traininglab as lab
from test_app import client
from test_platform import platform,register
P='/api/traininglab'; M='qwen3:4b-instruct'
def row(p='What is a stack?',a='LIFO',split='train',lang='en'):
    return {'prompt':p,'answer':a,'split':split,'language':lang}
def imp(c,rows,approve=True):return c.post(P+'/import',json={'examples':rows,'approve':approve})
def test_ui(client):
    assert 'labDialog' in client.get('/').text and client.get('/static/traininglab.js').status_code==200
def test_import_audit(client):
    assert imp(client,[row()],False).status_code==422
    assert imp(client,[row(),row('മലയാളം','ഉത്തരം','eval','ml')]).status_code==201
    d=client.get(P+'/audit').json();assert d['total']==2 and len(d['dataset_sha256'])==64 and len(d['counts'])==2
    assert client.get(P+'/audit').json()==d
    assert len(client.post('/api/studio/training-bundle',json={}).json()['eval'])==1
def test_atomic_duplicate(client):
    assert imp(client,[row()]).status_code==201
    assert imp(client,[row('New prompt'),row(' WHAT IS A STACK? ',split='eval')]).status_code==409
    assert client.get(P+'/audit').json()['total']==1
    assert imp(client,[row('x'),row('X')]).status_code==409
def test_invalid_import(client):
    assert imp(client,[row(' ')]).status_code==422
    assert imp(client,[row(split='test')]).status_code==422
def test_feedback(client):
    import app
    with app.db() as c:c.executemany('INSERT INTO reasoning_feedback VALUES(?,?,?,?)',[('a','Question A','Correction A',1),('b','Question B','Correction B',0)])
    assert client.post(P+'/feedback',json={'ids':['a','b'],'approve':True}).status_code==404
    assert client.get(P+'/audit').json()['total']==0
    assert client.post(P+'/feedback',json={'ids':['a'],'approve':False}).status_code==422
    assert client.post(P+'/feedback',json={'ids':['a'],'approve':True}).status_code==201
    assert client.get('/api/studio/examples').json()[0]['split']=='train'
def test_score():
    assert lab.score('A B B','a b')['token_f1']==.8
    assert lab.score('ഉത്തരം','  ഉത്തരം ')['exact']
    assert lab.score('a','b')['token_f1']==0

def test_benchmark(client,monkeypatch):
    calls=[]
    async def fake(base,model,system,data):
        calls.append(data)
        if model=='other:local':raise agents.WorkflowError('offline')
        return '56'
    monkeypatch.setattr(agents,'model_call',fake)
    assert imp(client,[row(),row('7 times 8','56','eval')]).status_code==201
    assert client.post(P+'/benchmark',json={'models':[M],'approve':False}).status_code==422
    r=client.post(P+'/benchmark',json={'models':[M,'other:local'],'approve':True});assert r.status_code==201,r.text
    d=r.json()['results'];assert d[0]['exact_passed']==1 and d[1]['completed']==0 and d[1]['mean_token_f1'] is None
    assert calls==['7 times 8']*2 and len(client.get(P+'/benchmarks').json())==1

def test_benchmark_validation(client):
    assert client.post(P+'/benchmark',json={'models':[M,M],'approve':True}).status_code==422
    assert client.post(P+'/benchmark',json={'models':[M],'approve':True}).status_code==422
    client.post('/api/os/pause',json={'paused':True})
    assert client.post(P+'/benchmark',json={'models':[M],'approve':True}).status_code==409

def report():return {'name':'jes-test:v1','approve':True,'report':{'config':{},'steps':[{'epoch':1,'example':1,'loss':2},{'epoch':1,'example':2,'loss':1}],'baseline_eval_loss':2,'eval_loss':1.5}}
def test_report(client):
    b=report();assert client.post(P+'/reports',json=b|{'approve':False}).status_code==422
    r=client.post(P+'/reports',json=b);assert r.status_code==201,r.text
    assert r.json()['summary']['eval_loss_delta']==-.5
    assert client.post(P+'/reports',json=b).status_code==409
    assert client.get(P+'/reports').json()[0]['report']['steps'][1]['loss']==1
    assert client.delete(P+'/reports/'+r.json()['id']).status_code==200
    assert client.get(P+'/reports').json()==[]
@pytest.mark.parametrize('change',[{'loss':-1},{'epoch':2},{'example':501}])
def test_report_invalid(client,change):
    b=report();b['report']['steps'][0].update(change);assert client.post(P+'/reports',json=b).status_code==422

def test_hardware(client):
    assert 'logical_cpu' in client.get(P+'/hardware').json()
def test_workspace(platform):
    a,b=platform;register(a,'alice');register(b,'bob');assert imp(a,[row()]).status_code==201
    r=a.post(P+'/reports',json=report());assert r.status_code==201,r.text
    assert b.get(P+'/audit').json()['total']==0 and b.get(P+'/reports').json()==[]
    assert b.delete(P+'/reports/'+r.json()['id']).status_code==404
    assert b.get(P+'/hardware').status_code==403
