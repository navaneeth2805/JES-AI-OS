from fastapi.testclient import TestClient
import app as jes
import release
import tenancy
from test_platform import platform, register


def test_public_release(platform):
    a,_=platform
    result=a.get('/api/release')
    assert result.status_code==200 and result.headers['cache-control']=='no-store'
    body=result.json();assert body['version']==release.VERSION and body['public_launch_ready'] is False and body['billing_enabled'] is False
    assert set(body)=={'name','version','stage','public_launch_ready','billing_enabled','plans','release_gates'}
    assert a.get('/product').status_code==200
    assert a.get('/static/product.js').status_code==200
    assert a.get('/api/chats').status_code==401


def test_plan_limits(platform):
    a,b=platform;register(a,'alice');register(b,'bob')
    wid=a.get('/api/platform/me').json()['workspace']
    for plan,limit in release.PLANS.items():
        assert a.patch('/api/platform/admin/'+wid,json={'plan':plan}).status_code==200
        assert a.get('/api/platform/me').json()['limit']==limit
    assert b.patch('/api/platform/admin/'+wid,json={'plan':'enterprise'}).status_code==403
    assert a.patch('/api/platform/admin/'+wid,json={'plan':'unlimited'}).status_code==422


def test_pro_quota_enforced(platform):
    a,_=platform;register(a,'alice');wid=a.get('/api/platform/me').json()['workspace']
    assert a.patch('/api/platform/admin/'+wid,json={'plan':'pro'}).status_code==200
    assert a.post('/api/chats',json={}).status_code==201
    with tenancy.store() as con:con.execute('UPDATE usage SET writes=249 WHERE wid=?',(wid,))
    assert a.post('/api/chats',json={}).status_code==201
    assert a.post('/api/chats',json={}).status_code==429


def test_catalog_compatibility():
    assert release.plan_limit('free')==100 and release.plan_limit('team')==500
    assert release.plan_limit('unknown')==100


def test_local_product_and_release(monkeypatch):
    monkeypatch.delenv('JES_ACCOUNTS',raising=False)
    with TestClient(jes.app) as c:
        assert '2.0' in c.get('/product').text
        assert c.get('/api/release').json()['billing_enabled'] is False
        assert c.get('/api/platform/me').status_code==404


def test_doctor_no_secret(monkeypatch):
    import doctor
    monkeypatch.setenv('JES_WORKER_TOKEN','DO-NOT-LEAK-TEST')
    def unavailable(*a,**kw): raise OSError('not reachable')
    monkeypatch.setattr(doctor,'build_opener',unavailable)
    info=doctor.diagnose();assert info['local_ollama_reachable'] is False
    assert 'DO-NOT-LEAK-TEST' not in str(info)
