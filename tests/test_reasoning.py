import json,base64
import httpx
import pytest
import app as jes
import agents
from test_app import client
from test_platform import platform,register
P='/api/reasoning'
M='qwen3:4b-instruct'
R='gemma3:4b'

@pytest.fixture
def engine(monkeypatch):
    calls=[];state={'fail_at':None,'answer':None}
    original=httpx.AsyncClient
    def handler(req):
        assert req.url.path=='/api/tags'
        return httpx.Response(200,json={'models':[{'name':R},{'name':M},{'name':'qwen:cloud'},{'name':'nomic-embed-text:latest'}]})
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    async def call(base,model,system,data,structured=False):
        calls.append((model,system,data))
        if state['fail_at']==len(calls):raise agents.WorkflowError('offline')
        return state['answer'] or 'Output '+str(len(calls))
    monkeypatch.setattr(agents,'model_call',call)
    return calls,state

def solve(c,**kwargs):return c.post(P+'/solve',json={'question':'What is 2+2?','approve':True}|kwargs)
def create(c,path,body):
    r=c.post(P+path,json=body);assert r.status_code==201,r.text;return r.json()['id']

def test_approval_and_review(client,engine):
    calls,_=engine
    assert solve(client,approve=False).status_code==422 and not calls
    r=solve(client,reviewer=R,calculation='2+2');assert r.status_code==200,r.text
    x=r.json();assert x['model']==M and x['answer']=='Output 3'
    assert [c[0] for c in calls]==[M,R,M]
    assert json.loads(calls[1][2])['draft']=='Output 1'
    assert json.loads(calls[2][2])['critique']=='Output 2'
    assert x['context']['arithmetic']['result']=='4'
    assert client.get(P+'/runs').json()[0]['id']==x['id']
    assert client.delete(P+'/runs/'+x['id']).status_code==200
    assert client.get(P+'/runs').json()==[]

def test_incomplete_run(client,engine):
    calls,state=engine;state['fail_at']=2
    r=solve(client).json();assert r['status']=='incomplete' and r['answer'] is None and len(r['stages'])==1 and len(calls)==2
    assert client.get(P+'/runs').json()[0]['result']['error']=='offline'

@pytest.mark.parametrize('kwargs,expected',[({'model':'qwen:cloud'},422),({'model':'not-installed:1'},400),({'calculation':'__import__("os")'},422),({'question':'  '},422)])
def test_invalid(client,engine,kwargs,expected):
    assert solve(client,**kwargs).status_code==expected and not engine[0]

def test_feedback_opt_in_and_revocation(client,engine):
    x=solve(client).json();body={'run_id':x['id'],'correction':'Use arithmetic','approve':True}
    assert client.post(P+'/feedback',json=body|{'approve':False}).status_code==422
    fid=create(client,'/feedback',body)
    assert solve(client).json()['context']=={}
    assert solve(client,question='  WHAT IS 2+2? ',use_feedback=True).json()['context']['feedback'][0]['correction']=='Use arithmetic'
    assert solve(client,question='Different question',use_feedback=True).json()['context']['feedback']==[]
    assert client.patch(P+'/feedback/'+fid,json={'enabled':False}).status_code==200
    assert solve(client,use_feedback=True).json()['context']['feedback']==[]
    assert client.delete(P+'/feedback/'+fid).status_code==200

def test_graph_and_document_context(client,engine):
    a=create(client,'/nodes',{'label':'കേരളം','description':'State'})
    b=create(client,'/nodes',{'label':'India','description':'Country'})
    assert client.post(P+'/nodes',json={'label':'India '}).status_code==409
    edge=create(client,'/edges',{'source':a,'target':b,'relation':'part of'})
    assert client.post(P+'/edges',json={'source':a,'target':a,'relation':'self'}).status_code==422
    assert client.post(P+'/edges',json={'source':a,'target':b,'relation':'part of'}).status_code==409
    r=solve(client,question='കേരളം',use_graph=True).json();assert r['context']['graph']['edges'][0]=={'source':'കേരളം','target':'India','relation':'part of'}
    assert solve(client,question='കേരളം').json()['context']=={}
    assert client.delete(P+'/nodes/'+a).status_code==200 and client.get(P+'/graph').json()['edges']==[]

def test_document_context(client,engine):
    with jes.db() as con:
        con.execute('INSERT INTO documents(id,name,bytes) VALUES(?,?,?)',('d','Notes',15));con.execute('INSERT INTO chunks(document_id,location,content) VALUES(?,?,?)',('d','Page 1','Photosynthesis uses light.'))
    r=solve(client,question='Explain photosynthesis',use_knowledge=True).json();assert r['context']['documents'][0]['location']=='Page 1'
    assert 'Photosynthesis uses light.' in engine[0][0][2]
    assert solve(client,question='Explain photosynthesis').json()['context']=={}

def test_benchmarks_no_reference_leakage(client,engine):
    calls,state=engine;state['answer']='  FOUR '
    for split,prompt,answer in [('eval','secret question','four'),('train','training question','training reference')]:
        assert client.post('/api/studio/examples',json={'prompt':prompt,'answer':answer,'split':split}).status_code==201
    assert client.post(P+'/benchmarks',json={'models':[M,R],'approve':False}).status_code==422
    r=client.post(P+'/benchmarks',json={'models':[M,R],'approve':True});assert r.status_code==200,r.text
    assert [c[2] for c in calls]==['secret question']*2
    assert all(s['correct']==s['total']==1 for s in r.json()['scores'])
    assert client.get(P+'/benchmarks').json()[0]['id']==r.json()['id']
    assert client.delete(P+'/benchmarks/'+r.json()['id']).status_code==200

def test_benchmark_failure(client,engine):
    calls,state=engine;state['fail_at']=1
    for i in range(2):assert client.post('/api/studio/examples',json={'prompt':f'q{i}','answer':'a','split':'eval'}).status_code==201
    s=client.post(P+'/benchmarks',json={'models':[M],'approve':True}).json()['scores'][0]
    assert s['correct']==0 and s['total']==2 and s['attempted']==1 and s['details'][0]['error']=='offline'

def test_workspace_isolation(platform,engine):
    a,b=platform;register(a,'alice');register(b,'bob')
    nid=create(a,'/nodes',{'label':'private'});rid=solve(a).json()['id']
    fid=create(a,'/feedback',{'run_id':rid,'correction':'private','approve':True})
    assert b.get(P+'/graph').json()['nodes']==[] and b.get(P+'/runs').json()==[] and b.get(P+'/feedback').json()==[]
    assert b.delete(P+'/nodes/'+nid).status_code==404 and b.delete(P+'/runs/'+rid).status_code==404
    assert b.patch(P+'/feedback/'+fid,json={'enabled':False}).status_code==404
    assert b.post(P+'/feedback',json={'run_id':rid,'correction':'x','approve':True}).status_code==404
    assert solve(b,model='local:1').status_code==403

def test_static_ui(client):
    r=client.get('/');assert 'reasonDialog' in r.text and '/static/reasoning.js' in r.text
    assert client.get('/static/reasoning.js').status_code==200
