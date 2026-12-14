import pytest, httpx, json
from clients.transport import Client,server_origin
from test_app import client, mock_ollama, new, ask
from test_platform import platform, register, sync

@pytest.mark.parametrize('url',['http://192.168.1.2:8765','https://a:b@host','https://host/path','https://host?x=1','file:///tmp','https://host/#a'])
def test_unsafe_server_origins(url):
    with pytest.raises(ValueError):server_origin(url)

def test_server_origin():
    assert server_origin('http://127.0.0.1:8765/')=='http://127.0.0.1:8765'
    assert server_origin('https://jes.example.org')=='https://jes.example.org'

def test_transport_stream_and_scope():
    seen=[]
    def handler(req):
        seen.append(req)
        if req.url.path.endswith('/status'):return httpx.Response(200,json={'enabled':True})
        if req.url.path.endswith('/me'):return httpx.Response(200,json={'workspace':'workspace-a'})
        return httpx.Response(200,content='{"type":"token","text":"hi"}\n{"type":"done","status":"complete"}\n')
    c=Client('https://jes.example.org',httpx.MockTransport(handler))
    try:
        assert c.connect()['workspace']=='workspace-a'
        assert list(c.stream('a2f3a239-93d3-4d41-9001-9fc315c9ce16','hello','model'))[-1]['status']=='complete'
        assert seen[-1].headers['X-JES-Workspace']=='workspace-a'
    finally:c.close()

def test_transport_no_redirect():
    seen=[]
    def handler(req):seen.append(req);return httpx.Response(302,headers={'Location':'https://other.example.org'})
    c=Client('https://jes.example.org',httpx.MockTransport(handler))
    try:
        with pytest.raises(httpx.HTTPStatusError):c.login('a','secret')
        assert len(seen)==1
    finally:c.close()

def test_transport_stale_workspace():
    c=Client('https://jes.example.org',httpx.MockTransport(lambda req:httpx.Response(409)))
    c.workspace='old'
    try:
        with pytest.raises(httpx.HTTPStatusError):c.request('/api/chats')
        assert c.workspace is None
    finally:c.close()

def test_companion_shell_and_assets(client):
    base='/static/companion/'
    r=client.get(base+'index.html');assert r.status_code==200 and 'JES AI Companion' in r.text
    manifest=client.get(base+'manifest.webmanifest').json();assert manifest['scope']=='./'
    for file in ('companion.js','companion.css','sw.js','icon-192.png','icon-512.png'):assert client.get(base+file).status_code==200
    assert client.get('/api/chats').headers['Cache-Control']=='no-store'

def test_device_sync(platform,mock_ollama):
    a,b=platform;me=register(a,'deviceowner');cid=new(a);assert ask(a,cid,'Hello').status_code==200
    assert b.post('/api/platform/login',json={'username':'deviceowner','password':'test-password-1234'}).status_code==200
    assert sync(b)['workspace']==me['workspace'];assert b.get('/api/chats/'+cid).json()['messages'][0]['content']=='Hello'
    assert b.post('/api/platform/logout',json={}).status_code==200
    assert b.get('/api/chats/'+cid).status_code==401
    assert a.get('/api/chats/'+cid).status_code==200
