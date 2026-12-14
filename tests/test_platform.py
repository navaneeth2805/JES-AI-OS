import json, sqlite3
import pytest
from fastapi.testclient import TestClient
import app as jes
import tenancy
from test_app import mock_ollama

@pytest.fixture
def platform(tmp_path,monkeypatch):
    monkeypatch.setenv('JES_ACCOUNTS','1');monkeypatch.setenv('JES_OPEN_SIGNUP','1')
    monkeypatch.setenv('JES_PLATFORM_DATA',str(tmp_path/'platform'))
    monkeypatch.setattr(jes,'DB',tmp_path/'legacy.sqlite3');jes.active.clear()
    with TestClient(jes.app) as a, TestClient(jes.app) as b:yield a,b

def register(c,name):
    r=c.post('/api/platform/register',json={'username':name,'password':'test-password-1234'});assert r.status_code==200,r.text
    return sync(c)
def sync(c):
    me=c.get('/api/platform/me').json();c.headers['X-JES-Workspace']=me['workspace'];return me

def switch(c,wid):
    assert c.post('/api/platform/workspaces/'+wid+'/switch',json={}).status_code==200
    return sync(c)

def new(c):
    r=c.post('/api/chats',json={});assert r.status_code==201,r.text;return r.json()['id']

def test_auth_and_passwords(platform):
    a,b=platform
    assert a.get('/api/chats').status_code==401
    assert a.get('/',follow_redirects=False).status_code==303
    me=register(a,'alice');assert me['admin'] and me['owner']
    with tenancy.store() as con:
        u=con.execute('SELECT * FROM users').fetchone();assert u['password']!='test-password-1234' and len(u['salt'])==32
        assert con.execute('SELECT token FROM sessions').fetchone()[0]!=a.cookies.get(tenancy.COOKIE)
    assert a.post('/api/platform/logout',json={}).status_code==200
    assert a.get('/api/chats').status_code==401
    assert a.post('/api/platform/login',json={'username':'alice','password':'bad-password-123'}).status_code==401
    assert a.post('/api/platform/login',json={'username':'alice','password':'test-password-1234'}).status_code==200

def test_workspace_isolation(platform):
    a,b=platform;alice=register(a,'alice');bob=register(b,'bob');cid=new(a)
    a.post('/api/memories',json={'content':'private memory'})
    a.post('/api/studio/examples',json={'prompt':'private prompt','answer':'private answer','language':'en','split':'train'})
    assert b.get('/api/chats').json()==[] and b.get('/api/chats/'+cid).status_code==404
    assert b.get('/api/memories').json()==[] and b.get('/api/studio/examples').json()==[]
    assert b.post('/api/platform/workspaces/'+alice['workspace']+'/switch',json={}).status_code==404
    assert a.get('/api/chats/'+cid).status_code==200

def test_team_permissions(platform):
    a,b=platform;register(a,'alice');register(b,'bob')
    wid=a.post('/api/platform/workspaces',json={'name':'Engineering'}).json()['id'];switch(a,wid)
    cid=new(a);assert a.post('/api/platform/members',json={'username':'bob'}).status_code==200
    switch(b,wid);assert b.get('/api/chats/'+cid).status_code==200
    assert b.post('/api/platform/members',json={'username':'alice'}).status_code==403
    assert b.get('/api/platform/backup').status_code==403
    assert a.delete('/api/platform/members/bob').status_code==200
    assert b.get('/api/chats/'+cid).status_code==401

def test_stale_tab(platform):
    a,_=platform;old=register(a,'alice')['workspace'];wid=a.post('/api/platform/workspaces',json={'name':'Team'}).json()['id'];switch(a,wid)
    assert a.post('/api/chats',json={},headers={'X-JES-Workspace':old}).status_code==409
    assert a.get('/api/chats').json()==[]

def test_api_key_scope_and_revocation(platform):
    a,b=platform;register(a,'alice');cid=new(a)
    key=a.post('/api/platform/keys',json={'name':'test'}).json();b.headers['Authorization']='Bearer '+key['token']
    assert b.get('/api/chats/'+cid).status_code==200
    assert b.get('/api/memories').status_code==403
    assert b.get('/api/platform/me').status_code==403
    assert b.post('/api/chats/'+cid+'/generate',json={'content':'secret','model':'qwen3:4b-instruct','use_memory':True}).status_code==403
    assert a.delete('/api/platform/keys/'+key['id']).status_code==200
    assert b.get('/api/chats').status_code==401

def test_usage_and_admin(platform):
    a,b=platform;me=register(a,'alice');register(b,'bob');new(a)
    assert a.get('/api/platform/me').json()['writes']==1
    assert b.get('/api/platform/admin').status_code==403
    assert a.patch('/api/platform/admin/'+me['workspace'],json={'plan':'team'}).status_code==200
    assert a.get('/api/platform/me').json()['limit']==500
    with tenancy.store() as con:con.execute('UPDATE usage SET writes=500 WHERE wid=?',(me['workspace'],))
    assert a.post('/api/chats',json={}).status_code==429

def test_backup(platform,tmp_path):
    a,b=platform;register(a,'alice');register(b,'bob');cid=new(a);new(b)
    r=a.get('/api/platform/backup');assert r.status_code==200
    p=tmp_path/'backup.sqlite3';p.write_bytes(r.content)
    with sqlite3.connect(p) as con: assert con.execute('SELECT id FROM chats').fetchall()==[(cid,)]

def test_stream_workspace(platform,mock_ollama):
    a,b=platform;register(a,'alice');register(b,'bob');cid=new(a)
    r=a.post('/api/chats/'+cid+'/generate',json={'content':'Hello','model':'qwen3:4b-instruct'})
    assert r.status_code==200 and json.loads(r.text.splitlines()[-1])['status']=='complete'
    assert len(a.get('/api/chats/'+cid).json()['messages'])==2
    assert b.get('/api/chats/'+cid).status_code==404 and not jes.DB.exists()

def test_model_restrictions(platform,mock_ollama):
    a,_=platform;register(a,'alice');cid=new(a)
    assert a.post('/api/chats/'+cid+'/generate',json={'content':'Hello','model':'private:v1'}).status_code==403
    assert a.post('/api/studio/profiles',json={}).status_code==403
    assert a.get('/api/health').json()['models']==['qwen3:4b-instruct']

def test_signup_closed(platform,monkeypatch):
    a,b=platform;monkeypatch.delenv('JES_OPEN_SIGNUP');register(a,'alice')
    assert b.post('/api/platform/register',json={'username':'bob','password':'test-password-1234'}).status_code==403
    assert not b.get('/api/platform/status').json()['registration']

def test_origin_guard(platform):
    a,_=platform;register(a,'alice')
    assert a.post('/api/chats',json={},headers={'Origin':'https://evil.example'}).status_code==403
