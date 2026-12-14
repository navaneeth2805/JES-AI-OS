import pytest
import httpx
import universal
import agents
from test_app import client
from test_platform import platform,register
P='/api/universal'

def template(c,**kw):
    return c.post(P+'/templates',json={'name':'Build','steps':[{'agent':'python','instruction':'Draft source'},{'agent':'test-design','instruction':'Review tests'}]}|kw)
def test_catalog_overview(client):
    data=client.get(P+'/overview').json();assert data['built_in_agents']==500 and data['counts']['universal_templates']==0
    assert len(agents.ROLES)==500
    assert 'universalDialog' in client.get('/').text
    assert client.get('/static/universal.js').status_code==200

def test_reusable_workflow(client):
    t=template(client);assert t.status_code==201,t.text
    i=t.json()['id'];r=client.post(P+'/templates/'+i+'/instantiate',json={'goal':'Build tool','model':'local:test'});assert r.status_code==201,r.text
    assert [s['status'] for s in r.json()['steps']]==['pending','pending']
    rid=r.json()['id'];assert client.get('/api/agents/runs/'+rid).json()['steps'][0]['agent']=='python'
    assert client.post('/api/agents/runs/'+rid+'/steps/0',json={'approve':False}).status_code==422
    assert client.delete(P+'/templates/'+i).status_code==200
    assert client.get('/api/agents/runs/'+rid).status_code==200

@pytest.mark.parametrize('steps',[[{'agent':'fake','instruction':'test'}],[{'agent':'python','instruction':'   '}],[{'agent':'python','instruction':'test','kind':'memory'}],[]])
def test_invalid_template(client,steps):assert template(client,steps=steps).status_code==422

def test_agent_exchange(client):
    config={'version':1,'name':'Tutor','instructions':'Explain Malayalam'}
    assert client.post(P+'/agents/import',json={'config':config,'approve':False}).status_code==422
    assert client.post(P+'/agents/import',json={'config':config|{'tools':['shell']},'approve':True}).status_code==422
    r=client.post(P+'/agents/import',json={'config':config,'approve':True});assert r.status_code==201,r.text
    i=r.json()['id'];assert client.get(P+'/agents/'+i+'/export').json()==config
    assert client.get('/api/advanced/agents').json()[0]['name']=='Tutor'

def test_project_atomic_and_checks(client):
    body={'name':'Sample','approve':True,'files':[{'path':'src/main.py','content':'print(1)'},{'path':'config.json','content':'bad json'}]}
    r=client.post(P+'/projects',json=body);assert r.status_code==201,r.text
    assert [x['status'] for x in r.json()['checks']]==['passed','failed']
    i=r.json()['id'];assert len(client.get('/api/advanced/projects/'+i).json()['files'])==2
    assert client.get('/api/advanced/projects/'+i+'/export').status_code==200
    for files in [[{'path':'../evil.py','content':''}],[{'path':'A.py','content':''},{'path':'a.py','content':''}],[{'path':'src','content':''},{'path':'src/x.py','content':''}]]:
        assert client.post(P+'/projects',json=body|{'files':files}).status_code==422
    assert len(client.get('/api/advanced/projects').json())==1

def test_metrics(client):
    body={'units':100,'price':100,'variable_cost':40,'fixed_cost':2000}
    r=client.post(P+'/metrics',json=body).json();assert (r['revenue'],r['profit'],r['break_even_units'],r['margin_percent'])==(10000,4000,34,40)
    assert client.post(P+'/metrics',json=body|{'units':0}).json()['margin_percent'] is None
    assert client.post(P+'/metrics',json=body|{'price':40}).json()['break_even_units'] is None
    assert client.post(P+'/metrics',json=body|{'units':-1}).status_code==422
    assert client.post(P+'/metrics',json={'units':10,'price':0.3,'variable_cost':0.2,'fixed_cost':1}).json()['break_even_units']==10
    assert client.post(P+'/metrics',json=body|{'price':0.123}).status_code==422

def test_learning(client):
    r=client.post(P+'/learning',json={'title':'AI','tasks':['Python','ML']});assert r.status_code==201
    i=r.json()['id'];assert client.patch(P+'/learning/'+i,json={'index':1,'done':True}).json()['percent']==50
    assert client.patch(P+'/learning/'+i,json={'index':2,'done':True}).status_code==422
    assert client.get(P+'/learning').json()[0]['done']==[1]
    assert client.patch(P+'/learning/'+i,json={'index':1,'done':False}).json()['percent']==0
    assert client.delete(P+'/learning/'+i).status_code==200

def test_research_partial(client,monkeypatch):
    calls=[]
    async def wiki(q,l):calls.append((q,l));return [{'title':'Example','url':'https://en.wikipedia.org/?curid=1','excerpt':'Text'}]
    async def cross(q):calls.append(q);raise httpx.ConnectError('offline')
    monkeypatch.setattr(universal.advanced,'wikipedia',wiki);monkeypatch.setattr(universal,'crossref',cross)
    assert client.post(P+'/research',json={'query':'AI','approve':False}).status_code==422 and not calls
    r=client.post(P+'/research',json={'query':'AI','approve':True}).json()
    assert [p['status'] for p in r['providers']]==['ok','unavailable'] and len(calls)==2

def test_crossref_parse(client,monkeypatch):
    async def wiki(q,l):return []
    monkeypatch.setattr(universal.advanced,'wikipedia',wiki)
    original=httpx.AsyncClient
    def handler(req):
        assert req.url.host=='api.crossref.org' and req.url.params['query.bibliographic']=='AI'
        return httpx.Response(200,json={'message':{'items':[{'DOI':'10.1234/test','title':['Example'],'publisher':'Publisher'},{'DOI':'javascript:bad','title':['Bad']}]}})
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    r=client.post(P+'/research',json={'query':'AI','approve':True}).json();s=r['providers'][1]['sources'];assert len(s)==1 and s[0]['url']=='https://doi.org/10.1234/test'

def test_workspace_isolation(platform):
    a,b=platform;register(a,'alice');register(b,'bob');i=template(a).json()['id']
    a.post(P+'/learning',json={'title':'Private','tasks':['Test']})
    assert b.get(P+'/templates').json()==[] and b.get(P+'/learning').json()==[]
    assert b.post(P+'/templates/'+i+'/instantiate',json={'goal':'Test','model':'qwen3:4b-instruct'}).status_code==404
    assert b.delete(P+'/templates/'+i).status_code==404
