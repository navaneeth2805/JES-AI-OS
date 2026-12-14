import io,json,zipfile
import httpx
import pytest
import app as jes
import advanced
import agents
from test_app import client,mock_ollama
from test_platform import platform,register

P='/api/advanced'

def create(c,kind,body):
    r=c.post(P+'/'+kind,json=body);assert r.status_code==201,r.text;return r.json()['id']

def test_custom_agents_and_approval(client,monkeypatch):
    calls=[]
    async def call(base,model,system,data,structured=False):
        calls.append((system,json.loads(data)));return 'Result '+str(len(calls))
    monkeypatch.setattr(agents,'model_call',call)
    a=create(client,'agents',{'name':'Architect','instructions':'Design systems'})
    b=create(client,'agents',{'name':'Reviewer','instructions':'Review systems'})
    payload={'agent_ids':[a,b],'goal':'Design a site','model':'local:1'}
    assert client.post(P+'/teams',json=payload).status_code==422 and not calls
    r=client.post(P+'/teams',json=payload|{'approve':True});assert r.status_code==200,r.text
    assert [o['output'] for o in r.json()['outputs']]==['Result 1','Result 2']
    assert calls[1][1]['previous_outputs'][0]['output']=='Result 1'
    assert client.get(P+'/teams').json()[0]['goal']=='Design a site'
    assert client.delete(P+'/agents/'+a).status_code==200
    assert client.post(P+'/teams',json=payload|{'approve':True}).status_code==404

def test_team_failure(client,monkeypatch):
    async def fail(*a,**k):raise agents.WorkflowError('offline')
    monkeypatch.setattr(agents,'model_call',fail)
    a=create(client,'agents',{'name':'a','instructions':'b'})
    r=client.post(P+'/teams',json={'agent_ids':[a],'goal':'test','model':'local:1','approve':True})
    assert r.json()['outputs'][0]['status']=='failed'

def test_project_save_export(client):
    pid=create(client,'projects',{'name':'Demo'});p=P+'/projects/'+pid
    assert client.post(p+'/files',json={'path':'src/main.py','content':'print(1)'}).json()['syntax']['status']=='passed'
    assert client.post(p+'/files',json={'path':'broken.json','content':'{'}).json()['syntax']['status']=='failed'
    assert client.post(p+'/files',json={'path':'index.html','content':'<h1>Hello</h1>'}).json()['syntax']['status']=='unsupported'
    with zipfile.ZipFile(io.BytesIO(client.get(p+'/export').content)) as z:
        assert z.read('src/main.py')==b'print(1)' and z.testzip() is None
    assert client.delete(p).status_code==200 and client.get(p).status_code==404

@pytest.mark.parametrize('path',['../secret','/etc/passwd','C:/a','a\\b','a/../b','NUL.txt','dir//file','foo.'])
def test_path_reject(client,path):
    pid=create(client,'projects',{'name':'Demo'})
    assert client.post(P+'/projects/'+pid+'/files',json={'path':path,'content':'x'}).status_code==422

def test_path_collision(client):
    pid=create(client,'projects',{'name':'Demo'});p=P+'/projects/'+pid+'/files'
    assert client.post(p,json={'path':'src/main.py','content':'x=1'}).status_code==200
    for path in ['SRC/MAIN.py','src','src/main.py/a']:
        assert client.post(p,json={'path':path,'content':'x=2'}).status_code==409

def test_draft_does_not_write(client,monkeypatch):
    async def call(*args,**kwargs):return 'x=2'
    monkeypatch.setattr(agents,'model_call',call)
    pid=create(client,'projects',{'name':'Demo'});p=P+'/projects/'+pid
    client.post(p+'/files',json={'path':'main.py','content':'x=1'})
    assert client.post(p+'/draft',json={'path':'main.py','goal':'Change x','model':'local:1','approve':True}).json()['content']=='x=2'
    assert client.get(p).json()['files'][0]['content']=='x=1'

def test_research_scope(client,monkeypatch):
    original=httpx.AsyncClient;seen=[]
    def handler(req):
        seen.append(req);assert req.url.host=='ml.wikipedia.org' and req.url.params['gsrsearch']=='കേരളം'
        return httpx.Response(200,json={'query':{'pages':[{'pageid':10,'title':'കേരളം','extract':'വിവരണം','index':1}]}})
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    assert client.post(P+'/research',json={'query':'കേരളം','language':'ml'}).status_code==422 and not seen
    r=client.post(P+'/research',json={'query':'കേരളം','language':'ml','approve':True});assert r.status_code==200,r.text
    assert r.json()['sources'][0]['url']=='https://ml.wikipedia.org/?curid=10'

def test_route(client,monkeypatch):
    original=httpx.AsyncClient
    def handler(req):
        if req.url.path=='/api/tags':return httpx.Response(200,json={'models':[{'name':'qwen3:4b'},{'name':'gemma3:4b'},{'name':'qwen-coder:cloud'}]})
        return httpx.Response(200,json={'capabilities':['vision'] if json.loads(req.content)['model']=='gemma3:4b' else ['completion']})
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    assert client.post(P+'/route',json={'task':'coding'}).json()['model']=='qwen3:4b'
    assert client.post(P+'/route',json={'task':'vision'}).json()['model']=='gemma3:4b'

def test_reminders(client):
    assert client.post(P+'/reminders',json={'title':'Test','due':'2026-12-14T10:00:00'}).status_code==422
    i=create(client,'reminders',{'title':'Test','due':'2026-12-14T10:00:00+05:30'})
    assert client.get(P+'/reminders').json()[0]['due']=='2026-12-14T04:30:00+00:00'
    assert client.post(P+'/reminders/'+i+'/done',json={}).status_code==200
    assert client.get(P+'/reminders').json()[0]['done']==1
    assert client.delete(P+'/reminders/'+i).status_code==200

def test_advanced_workspace_isolation(platform):
    a,b=platform;register(a,'alice');register(b,'bob')
    aid=create(a,'agents',{'name':'private','instructions':'private'})
    pid=create(a,'projects',{'name':'private'})
    assert b.get(P+'/agents').json()==[] and b.get(P+'/projects/'+pid).status_code==404
    assert b.get(P+'/projects/'+pid+'/export').status_code==404
    assert b.delete(P+'/agents/'+aid).status_code==404
    assert a.get(P+'/projects/'+pid).status_code==200
    key=a.post('/api/platform/keys',json={'name':'scope'}).json()['token']
    b.headers['Authorization']='Bearer '+key
    assert b.get(P+'/agents').status_code==403

def test_index_advanced(client):
    assert 'advancedDialog' in client.get('/').text
    assert client.get('/static/advanced.js').status_code==200
