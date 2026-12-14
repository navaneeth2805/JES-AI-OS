import asyncio, concurrent.futures, sqlite3
import pytest, httpx
import enterprise as q
import inference_worker as worker
from queue_backup import copy
from test_app import client
from test_platform import platform,register

TOKEN='a'*48
HEAD={'Authorization':'Bearer '+TOKEN}
MODEL='qwen3:4b-instruct'
@pytest.fixture
def queue(tmp_path,monkeypatch):
    monkeypatch.setenv('JES_QUEUE','1');monkeypatch.setenv('JES_WORKER_TOKEN',TOKEN);monkeypatch.setenv('JES_QUEUE_DB',str(tmp_path/'queue.sqlite3'))
    return tmp_path

def submit(c,text='Hello'):
    r=c.post('/api/enterprise/jobs',json={'model':MODEL,'prompt':text,'approve':True});assert r.status_code==201,r.text;return r.json()
def claim(c,model=MODEL):
    r=c.post('/internal/queue/claim',headers=HEAD,json={'worker':'test-worker','models':[model]});assert r.status_code==200,r.text;return r.json()['job']
def finish(c,j,**kwargs):return c.post('/internal/queue/jobs/'+j['id']+'/finish',headers=HEAD,json={'lease':j['lease'],'seconds':1.2,**kwargs})

def test_disabled(client,monkeypatch):
    monkeypatch.delenv('JES_QUEUE',raising=False);assert client.get('/api/enterprise/status').json()=={'enabled':False};assert client.get('/api/enterprise/jobs').status_code==404

def test_approval_and_allowlist(client,queue):
    for d in [{'model':MODEL,'prompt':'hello','approve':False},{'model':'remote:cloud','prompt':'hello','approve':True},{'model':MODEL,'prompt':'  ','approve':True},{'model':MODEL,'prompt':'hi','approve':True,'url':'https://example.com'}]:assert client.post('/api/enterprise/jobs',json=d).status_code==422

def test_worker_auth(client,queue):
    assert client.post('/internal/queue/claim',json={'worker':'test','models':[MODEL]}).status_code==401
    assert client.post('/internal/queue/claim',headers={'Authorization':'Bearer wrong'},json={'worker':'test','models':[MODEL]}).status_code==401

def test_complete_and_public_fields(client,queue):
    j=submit(client,'മലയാളം');assert claim(client,'wrong') is None
    leased=claim(client);assert leased['prompt']=='മലയാളം' and leased['id']==j['id'];assert claim(client) is None
    assert finish(client,leased,answer='ഉത്തരം').status_code==200
    row=client.get('/api/enterprise/jobs').json()[0];assert row['state']=='complete' and row['answer']=='ഉത്തരം' and 'lease' not in row and 'scope' not in row
    assert finish(client,leased,answer='late').status_code==409
    assert client.delete('/api/enterprise/jobs/'+j['id']).status_code==200

def test_invalid_completion(client,queue):
    submit(client);j=claim(client)
    assert finish(client,j).status_code==422
    assert finish(client,j,answer='x',error='timeout').status_code==422
    bad=j|{'lease':'z'*43};assert finish(client,bad,answer='x').status_code==409
    assert finish(client,j,error='timeout').status_code==200
    assert client.get('/api/enterprise/jobs').json()[0]['state']=='failed'

def test_pause_cancel(client,queue):
    j=submit(client);assert client.post('/api/enterprise/pause',json={'paused':True}).status_code==200
    assert claim(client) is None;assert client.post('/api/enterprise/jobs',json={'model':MODEL,'prompt':'blocked','approve':True}).status_code==409
    assert client.post('/api/enterprise/jobs/'+j['id']+'/cancel',json={}).json()['state']=='cancelled'
    assert client.post('/api/enterprise/pause',json={'paused':False}).status_code==200;assert claim(client) is None

def test_running_cannot_delete_or_cancel(client,queue):
    j=submit(client);claim(client)
    assert client.delete('/api/enterprise/jobs/'+j['id']).status_code==409
    assert client.post('/api/enterprise/jobs/'+j['id']+'/cancel',json={}).status_code==409

def test_lease_expiry_and_retries(client,queue):
    submit(client);first=claim(client)
    for attempt in range(3):
        with q.store() as c:c.execute('UPDATE jobs SET expires=0 WHERE state="running"')
        assert finish(client,first,answer='stale').status_code==409
        new=claim(client)
        if attempt<2:assert new and new['lease']!=first['lease']
        else:assert new is None
    assert client.get('/api/enterprise/jobs').json()[0]['state']=='failed'

def test_two_workers_one_claim(client,queue):
    submit(client)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:claim(client),range(2)))
    assert sum(x is not None for x in results)==1

def test_workspace_isolation(platform,queue):
    a,b=platform;register(a,'queuealice');register(b,'queuebob');j=submit(a)
    assert b.get('/api/enterprise/jobs').json()==[]
    assert b.post('/api/enterprise/jobs/'+j['id']+'/cancel',json={}).status_code==404
    b.post('/api/enterprise/pause',json={'paused':True});assert claim(a)['id']==j['id']

def test_api_keys_cannot_access_queue(platform,queue):
    a,b=platform;register(a,'queueowner');key=a.post('/api/platform/keys',json={'name':'chat'}).json()['token'];b.headers['Authorization']='Bearer '+key
    assert b.get('/api/enterprise/jobs').status_code==403

def test_queue_backup(client,queue):
    j=submit(client);dest=queue/'backup.sqlite3';copy(q.path(),dest)
    with sqlite3.connect(dest) as c:assert c.execute('SELECT id FROM jobs').fetchone()[0]==j['id']
    with pytest.raises(FileExistsError):copy(q.path(),dest)

def test_worker_transport():
    calls=[]
    def handler(r):
        import json
        calls.append((r.url.path,json.loads(r.content) if r.content else None));p=r.url.path
        if p=='/api/tags':return httpx.Response(200,json={'models':[{'name':MODEL}]})
        if p.endswith('/claim'):return httpx.Response(200,json={'job':{'id':'x','model':MODEL,'prompt':'hello','lease':'z'*43}})
        if p=='/api/chat':return httpx.Response(200,json={'message':{'content':'answer'}})
        return httpx.Response(200,json={'ok':True})
    async def run():
        t=httpx.MockTransport(handler)
        async with httpx.AsyncClient(base_url='https://coordinator.test',transport=t) as c,httpx.AsyncClient(base_url='http://localhost:11434',transport=t) as o:assert await worker.once(c,o,'worker1')
    asyncio.run(run());assert calls[-1][1]['answer']=='answer';assert calls[2][1]['messages'][1]['content']=='hello'

def test_worker_origin():
    assert worker.origin('http://127.0.0.1:8765')=='http://127.0.0.1:8765'
    assert worker.origin('https://example.org')=='https://example.org'
    for u in ['http://example.org','https://u:p@example.org','https://example.org/path','file:///tmp']:
        with pytest.raises(ValueError):worker.origin(u)

def test_worker_coordinator_integration(client,queue):
    import app as jes
    j=submit(client,'test prompt')
    def model(r):
        if r.url.path=='/api/tags':return httpx.Response(200,json={'models':[{'name':MODEL}]})
        return httpx.Response(200,json={'message':{'content':'integrated result'}})
    async def run():
        async with httpx.AsyncClient(base_url='http://testserver',transport=httpx.ASGITransport(app=jes.app),headers=HEAD) as c,httpx.AsyncClient(base_url='http://localhost:11434',transport=httpx.MockTransport(model)) as o:
            assert await worker.once(c,o,'integration-worker')
            assert not await worker.once(c,o,'integration-worker')
    asyncio.run(run());row=client.get('/api/enterprise/jobs').json()[0];assert row['id']==j['id'] and row['answer']=='integrated result'
