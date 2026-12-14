import time
import pytest
import app as jes
import computer as comp
from test_app import client
from test_platform import platform,register
P='/api/computer'
@pytest.fixture
def local(client,monkeypatch):
    monkeypatch.setenv('JES_COMPUTER_TOOLS','1');return client

def prepare(c,steps):
    r=c.post(P+'/runs',json={'steps':steps});assert r.status_code==201,r.text;return r.json()['id']
def approve(c,i):return c.post(P+'/runs/'+i+'/approve',json={'approve':True})
def write(name='a.txt',text='മലയാളം'):return {'kind':'file_write','name':name,'text':text}
def listing(c):return approve(c,prepare(c,[{'kind':'file_list'}])).json()['results'][0]['result']['files']

def test_default_disabled(client,monkeypatch):
    monkeypatch.delenv('JES_COMPUTER_TOOLS',raising=False)
    assert not client.get(P+'/status').json()['enabled'];assert client.post(P+'/runs',json={'steps':[write()]}).status_code==403

def test_review_copy_read(local):
    i=prepare(local,[write(),{'kind':'file_copy','name':'a.txt','destination':'b.txt'},{'kind':'file_read','name':'b.txt'}]);assert listing(local)==[]
    assert local.post(P+'/runs/'+i+'/approve',json={'approve':False}).status_code==422
    r=approve(local,i).json();assert r['state']=='complete' and r['results'][2]['result']['content']=='മലയാളം';assert approve(local,i).status_code==409
    with jes.db() as con:assert con.execute('SELECT steps FROM computer_runs WHERE id=?',(i,)).fetchone()[0]=='[]'

def test_rename_delete(local):
    i=prepare(local,[write(),{'kind':'file_rename','name':'a.txt','destination':'b.txt'},{'kind':'file_delete','name':'b.txt'}]);assert approve(local,i).json()['state']=='complete';assert listing(local)==[]

@pytest.mark.parametrize('name',['../x','C:\\test','a/b','CON.txt','x..txt','bad.'])
def test_reject_paths(local,name):assert local.post(P+'/runs',json={'steps':[write(name)]}).status_code==422

def test_unsupported_and_extra(local):
    for step in [{'kind':'shell','command':'whoami'},{'kind':'browser_docs','site':'https://localhost'},{'kind':'python_version','argv':['-c','print(1)']},{'kind':'browser_demo','text':'hello','selector':'#x'}]:assert local.post(P+'/runs',json={'steps':[step]}).status_code==422

def test_fail_stops_and_no_overwrite(local):
    i=prepare(local,[write(),write('A.txt','new'),write('b.txt')]);r=approve(local,i).json();assert r['state']=='failed' and len(r['results'])==2;assert [x['name'] for x in listing(local)]==['a.txt']

def test_pause_cancels_and_resume(local):
    i=prepare(local,[write()]);assert local.post('/api/os/pause',json={'paused':True}).status_code==200;assert approve(local,i).status_code==409
    local.post('/api/os/pause',json={'paused':False});assert approve(local,i).status_code==409;assert listing(local)==[]

def test_expiry_and_optin_recheck(local,monkeypatch):
    i=prepare(local,[write()]);now=time.time();monkeypatch.setattr(comp.time,'time',lambda:now+121);assert approve(local,i).status_code==409
    j=prepare(local,[write()]);monkeypatch.delenv('JES_COMPUTER_TOOLS');assert approve(local,j).status_code==403

def test_cancel(local):
    i=prepare(local,[write()]);assert local.post(P+'/runs/'+i+'/cancel',json={'approve':True}).status_code==200;assert approve(local,i).status_code==409

def test_saved_sequence(local):
    r=local.post(P+'/workflows',json={'name':'Notes','steps':[write()]});assert r.status_code==201;wid=r.json()['id'];assert local.get(P+'/workflows').json()[0]['name']=='Notes'
    i=local.post(P+'/workflows/'+wid+'/prepare',json={}).json()['id'];assert listing(local)==[];assert local.delete(P+'/workflows/'+wid).status_code==200;assert approve(local,i).json()['state']=='complete'

def test_real_fixed_terminal(local):
    r=approve(local,prepare(local,[{'kind':'python_version'}])).json();assert r['state']=='complete' and r['results'][0]['result']['version'].startswith('Python ')

def test_browser_mock_and_limit(local,monkeypatch):
    calls=[];monkeypatch.setattr(comp,'browser_step',lambda s:calls.append(s) or {'preview':s['text']});s={'kind':'browser_demo','text':'Hello'}
    assert local.post(P+'/runs',json={'steps':[s,s]}).status_code==422;i=prepare(local,[s]);assert not calls
    assert approve(local,i).json()['results'][0]['result']['preview']=='Hello';assert len(calls)==1

def test_browser_unavailable(local,monkeypatch):
    monkeypatch.setattr(comp,'browser_ready',lambda:False);r=approve(local,prepare(local,[{'kind':'browser_demo','text':'hello'}])).json();assert r['state']=='failed'

def test_account_disabled(platform,monkeypatch):
    a,b=platform;register(a,'alice');monkeypatch.setenv('JES_COMPUTER_TOOLS','1');assert a.get(P+'/status').json()['enabled'] is False;assert a.post(P+'/runs',json={'steps':[write()]}).status_code==403

def test_ui(client):
    assert 'Computer Studio' in client.get('/').text and client.get('/static/computer.js').status_code==200
