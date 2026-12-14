import time
import pytest
import app as jes
import autonomous as os8
from test_app import client
from test_platform import platform,register,switch
P='/api/os'

def project(c):
    p=c.post('/api/advanced/projects',json={'name':'Demo'}).json()['id']
    c.post('/api/advanced/projects/'+p+'/files',json={'path':'main.py','content':'raise RuntimeError("Never execute")\n# hello'})
    c.post('/api/advanced/projects/'+p+'/files',json={'path':'bad.json','content':'{'})
    return p

def prepare(c,kind,p='',query=''):
    r=c.post(P+'/actions',json={'kind':kind,'project_id':p,'query':query});assert r.status_code==201,r.text;return r.json()['id']
def approve(c,i):return c.post(P+'/actions/'+i+'/approve',json={'approve':True})

def test_approval_static_only(client):
    p=project(client);i=prepare(client,'project_validate',p)
    assert client.post(P+'/actions/'+i+'/approve',json={}).status_code==422
    r=approve(client,i);assert r.status_code==200,r.text
    assert r.json()['result']['files'][1]['status']=='passed'
    assert r.json()['result']['files'][0]['status']=='failed'
    assert approve(client,i).status_code==409
    assert {x['event'] for x in client.get(P+'/audit').json()}=={'prepared','complete'}

def test_search(client):
    i=prepare(client,'project_search',project(client),'HELLO');r=approve(client,i).json()['result'];assert r['matches'][0]['matches'][0]['line']==2

def test_expiry(client,monkeypatch):
    i=prepare(client,'project_validate',project(client));now=time.time();monkeypatch.setattr(os8.time,'time',lambda:now+180)
    assert approve(client,i).status_code==409

def test_pause(client):
    p=project(client);i=prepare(client,'project_validate',p)
    assert client.post(P+'/pause',json={'paused':True}).status_code==200
    assert approve(client,i).status_code==409
    assert client.post(P+'/actions',json={'kind':'project_validate','project_id':p}).status_code==409
    client.post(P+'/pause',json={'paused':False});assert approve(client,i).status_code==409

def test_disabled_and_closed_enum(client,monkeypatch):
    monkeypatch.delenv('JES_DESKTOP_TOOLS',raising=False)
    assert client.post(P+'/actions',json={'kind':'open_calculator'}).status_code==403
    assert client.post(P+'/actions',json={'kind':'shell','query':'whoami'}).status_code==422

def test_windows_mock(client,monkeypatch):
    monkeypatch.setenv('JES_DESKTOP_TOOLS','1');monkeypatch.setattr(os8.platform,'system',lambda:'Windows');calls=[]
    monkeypatch.setattr(os8.subprocess,'Popen',lambda argv,**kwargs:calls.append((argv,kwargs)))
    i=prepare(client,'open_calculator');assert not calls
    assert approve(client,i).json()['status']=='complete';assert len(calls)==1 and calls[0][1]['shell'] is False
    assert approve(client,i).status_code==409 and len(calls)==1

def test_desktop_recheck(client,monkeypatch):
    monkeypatch.setenv('JES_DESKTOP_TOOLS','1');monkeypatch.setattr(os8.platform,'system',lambda:'Windows')
    i=prepare(client,'open_notepad');monkeypatch.delenv('JES_DESKTOP_TOOLS');assert approve(client,i).json()['status']=='failed'

def test_schedule_due_pause_and_delete(client,monkeypatch):
    p=project(client);body={'project_id':p,'interval_min':5,'approve':True}
    assert client.post(P+'/schedules',json=body|{'approve':False}).status_code==422
    i=client.post(P+'/schedules',json=body).json()['id'];assert client.post(P+'/tick',json={'approve':True}).json()['completed']==[]
    now=time.time();monkeypatch.setattr(os8.time,'time',lambda:now+301)
    client.post(P+'/pause',json={'paused':True});assert os8.tick(jes.db)==[]
    client.post(P+'/pause',json={'paused':False});assert os8.tick(jes.db)==[i];assert os8.tick(jes.db)==[]
    assert 'static only' in client.get(P+'/schedules').json()[0]['last_result']
    assert client.delete(P+'/schedules/'+i).status_code==200

def test_project_deleted(client):
    p=project(client);i=prepare(client,'project_validate',p);client.post(P+'/schedules',json={'project_id':p,'interval_min':5,'approve':True});client.delete('/api/advanced/projects/'+p)
    assert approve(client,i).json()['status']=='failed';assert client.get(P+'/schedules').json()==[]

def test_workspace_actor_isolation(platform,monkeypatch):
    a,b=platform;me=register(a,'alice');register(b,'bob');p=project(a);i=prepare(a,'project_validate',p)
    assert approve(b,i).status_code==404 and b.get(P+'/audit').json()==[]
    a.post('/api/platform/members',json={'username':'bob'});switch(b,me['workspace'])
    assert approve(b,i).status_code==404;assert b.post(P+'/pause',json={'paused':True}).status_code==403
    monkeypatch.setenv('JES_DESKTOP_TOOLS','1');monkeypatch.setattr(os8.platform,'system',lambda:'Windows')
    assert a.post(P+'/actions',json={'kind':'open_calculator'}).status_code==403
    assert approve(a,i).status_code==200

def test_ui(client):
    assert 'Autonomous studio' in client.get('/').text and client.get('/static/autonomous.js').status_code==200
