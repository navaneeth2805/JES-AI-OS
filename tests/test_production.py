import asyncio
import sqlite3
import pytest
from starlette.responses import JSONResponse
from production import RequestGuard
from test_app import client
from test_platform import platform,register
import production

@pytest.mark.parametrize('headers,chunks,code', [([], [b'123',b'45'],200),([], [b'123',b'456'],413),([(b'content-length',b'2')],[b'123'],400),([(b'content-length',b'6')],[],413),([(b'content-length',b'-1')],[],400),([(b'content-length',b'2'),(b'content-length',b'2')],[],400)])
def test_body(headers,chunks,code):
    async def run():
        sent=[];messages=[{'type':'http.request','body':c,'more_body':i<len(chunks)-1} for i,c in enumerate(chunks)]
        async def receive():return messages.pop(0)
        async def send(m):sent.append(m)
        async def endpoint(scope,receive,send):
            assert (await receive())['body']==b'12345'
            await JSONResponse({'ok':True})(scope,receive,send)
        await RequestGuard(endpoint,limit=5)({'type':'http','method':'POST','path':'/api/test','headers':headers,'scheme':'http'},receive,send)
        assert sent[0]['status']==code
        assert (b'cache-control',b'no-store') in sent[0]['headers']
    asyncio.run(run())

def test_headers(client):
    for r in [client.get('/'),client.post('/api/chats',content='x'),client.get('/api/production/status')]:
        assert r.headers['referrer-policy']=='no-referrer' and 'form-action' in r.headers['content-security-policy']
        assert r.headers['cache-control']=='no-store'

def test_production_privacy(client):
    r=client.get('/api/production/status');assert r.status_code==200
    assert r.json()['metrics']['requests']>=1 and r.json()['readiness']['blockers']
    assert 'password' not in r.text.lower()

def test_admin_only(platform):
    a,b=platform;register(a,'alice');register(b,'bob')
    assert a.get('/api/production/status').status_code==200
    assert b.get('/api/production/status').status_code==403

def test_first_admin_secret(platform,monkeypatch):
    a,b=platform;monkeypatch.setenv('JES_SETUP_SECRET','s'*40)
    data={'username':'alice','password':'password-123456'}
    assert a.post('/api/platform/register',json=data).status_code==403
    assert a.post('/api/platform/register',json=data|{'setup_secret':'s'*40}).status_code==200
    assert b.post('/api/platform/register',json=data|{'username':'bob'}).status_code==200

def test_hardened_cookie(platform,monkeypatch):
    a,_=platform;monkeypatch.setenv('JES_HARDENED','1');monkeypatch.setenv('JES_SETUP_SECRET','s'*40)
    r=a.post('/api/platform/register',json={'username':'alice','password':'password-123456','setup_secret':'s'*40})
    assert r.status_code==200 and 'Secure' in r.headers['set-cookie']

def test_encrypted_backup(tmp_path):
    pytest.importorskip('cryptography');from encrypted_backup import encrypt,restore
    from cryptography.exceptions import InvalidTag
    source=tmp_path/'source.db';backup=tmp_path/'backup.jes';dest=tmp_path/'restore.db';pw='test-passphrase-123'
    with sqlite3.connect(source) as con:con.execute('CREATE TABLE private (value TEXT)');con.execute('INSERT INTO private VALUES (?)',('secret data',))
    encrypt(source,backup,pw);assert b'secret data' not in backup.read_bytes()
    with pytest.raises(InvalidTag):restore(backup,dest,'wrong-passphrase')
    assert not dest.exists();restore(backup,dest,pw)
    with sqlite3.connect(dest) as con:assert con.execute('SELECT value FROM private').fetchone()==('secret data',)
    with pytest.raises(FileExistsError):restore(backup,dest,pw)
    raw=bytearray(backup.read_bytes());raw[-1]^=1;backup.write_bytes(raw)
    with pytest.raises(InvalidTag):restore(backup,tmp_path/'tamper.db',pw)
