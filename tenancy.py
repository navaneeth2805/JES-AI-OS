"""Opt-in account mode: isolated workspace databases, sessions and scoped keys."""
import release
import contextvars
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parent
workspace = contextvars.ContextVar('jes_workspace', default=None)
identity = contextvars.ContextVar('jes_identity', default=None)
COOKIE = 'jes_session'
DAY = 86400

def enabled(): return os.getenv('JES_ACCOUNTS') == '1'
def data_root(): return Path(os.getenv('JES_PLATFORM_DATA', str(ROOT/'data'/'platform')))
def allowed_models(): return {s.strip() for s in os.getenv('JES_ALLOWED_MODELS','qwen3:4b-instruct,qwen3:1.7b,gemma3:4b').split(',') if s.strip()}
def model_allowed(name): return workspace.get() is None or name in allowed_models()
def require_model(name):
    if not model_allowed(name): raise HTTPException(403,'Model not enabled for shared workspaces.')
def db_path(default):
    wid=workspace.get()
    return data_root()/'workspaces'/wid/'jes.sqlite3' if wid else default

def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def password_hash(password, salt): return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1,dklen=32).hex()
def new_id(): return uuid.uuid4().hex

@contextmanager
def store():
    root=data_root(); root.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(root/'accounts.sqlite3',timeout=10)
    con.row_factory=sqlite3.Row;con.execute('PRAGMA foreign_keys=ON')
    try:
        con.executescript('''CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, password TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY, name TEXT NOT NULL, owner TEXT NOT NULL REFERENCES users(id), plan TEXT NOT NULL DEFAULT 'free');
        CREATE TABLE IF NOT EXISTS memberships(wid TEXT REFERENCES workspaces(id), uid TEXT REFERENCES users(id), PRIMARY KEY(wid,uid));
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, uid TEXT REFERENCES users(id), wid TEXT REFERENCES workspaces(id), expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS api_keys(id TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL, wid TEXT REFERENCES workspaces(id), uid TEXT REFERENCES users(id), name TEXT NOT NULL, created INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS usage(wid TEXT REFERENCES workspaces(id), day INTEGER NOT NULL, writes INTEGER NOT NULL, PRIMARY KEY(wid,day));
        CREATE TABLE IF NOT EXISTS login_limits(bucket TEXT PRIMARY KEY, window INTEGER NOT NULL, attempts INTEGER NOT NULL);''')
        yield con;con.commit()
    except BaseException: con.rollback();raise
    finally: con.close()

def create_workspace(con, uid, name):
    wid=new_id();con.execute('INSERT INTO workspaces(id,name,owner) VALUES(?,?,?)',(wid,name,uid));con.execute('INSERT INTO memberships VALUES(?,?)',(wid,uid));return wid

def auth(token, key=False):
    if not token or len(token)>200:return None
    with store() as con:
        if key:
            row=con.execute('''SELECT k.uid,k.wid,u.username,u.admin,w.owner,w.plan FROM api_keys k JOIN users u ON u.id=k.uid JOIN workspaces w ON w.id=k.wid JOIN memberships m ON m.uid=k.uid AND m.wid=k.wid WHERE k.token=?''',(digest(token),)).fetchone()
        else:
            row=con.execute('''SELECT s.uid,s.wid,u.username,u.admin,w.owner,w.plan FROM sessions s JOIN users u ON u.id=s.uid JOIN workspaces w ON w.id=s.wid JOIN memberships m ON m.uid=s.uid AND m.wid=s.wid WHERE s.token=? AND s.expires>?''',(digest(token),int(time.time()))).fetchone()
    return dict(row)|{'key':key} if row else None

def charge(wid):
    day=int(time.time())//DAY
    with store() as con:
        con.execute('BEGIN IMMEDIATE')
        plan=con.execute('SELECT plan FROM workspaces WHERE id=?',(wid,)).fetchone()[0]
        limit=release.plan_limit(plan)
        con.execute('INSERT OR IGNORE INTO usage VALUES(?,?,0)',(wid,day))
        cur=con.execute('UPDATE usage SET writes=writes+1 WHERE wid=? AND day=? AND writes<?',(wid,day,limit))
        return bool(cur.rowcount)

def get_identity(owner=False, admin=False):
    obj=identity.get()
    if not obj or obj['key']: raise HTTPException(401,'Sign in using your account.')
    if owner and obj['owner']!=obj['uid']: raise HTTPException(403,'Workspace owner required.')
    if admin and not obj['admin']: raise HTTPException(403,'Platform administrator required.')
    return obj

def limit_login(request):
    # Global per-client cap; deployments behind a proxy must configure trusted proxy headers.
    bucket=(request.client.host if request.client else 'unknown');now=int(time.time())//300
    with store() as con:
        con.execute('BEGIN IMMEDIATE')
        con.execute('DELETE FROM login_limits WHERE window<?',(now-1,))
        con.execute('INSERT INTO login_limits VALUES(?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=CASE WHEN window=excluded.window THEN attempts+1 ELSE 1 END,window=excluded.window',(bucket,now))
        n=con.execute('SELECT attempts FROM login_limits WHERE bucket=?',(bucket,)).fetchone()[0]
    if n>20:raise HTTPException(429,'Too many account attempts. Try again later.')

class Credentials(BaseModel):
    username:str=Field(min_length=3,max_length=40)
    password:str=Field(min_length=12,max_length=128)
    setup_secret:str=Field(default="",max_length=256)
class Name(BaseModel): name:str=Field(min_length=1,max_length=80)
class Member(BaseModel): username:str=Field(min_length=3,max_length=40)
class Plan(BaseModel): plan:str=Field(pattern='^(free|pro|team|enterprise)$')

PUBLIC={'/api/release','/api/platform/status','/api/platform/login','/api/platform/register'}
async def guard(request, call_next):
    path=request.url.path
    if not enabled():
        if path.startswith('/api/platform/') and path!='/api/platform/status':return JSONResponse({'detail':'Account mode is disabled.'},404)
        return await call_next(request)
    if path in PUBLIC or path=='/account' or path.startswith('/static/'):
        return await call_next(request)
    if path=='/' or path.startswith('/api/'):
        header=request.headers.get('authorization','');key=header.startswith('Bearer ')
        obj=await run_in_threadpool(auth,header[7:] if key else request.cookies.get(COOKIE),key)
        if not obj:return RedirectResponse('/account',303) if path=='/' else JSONResponse({'detail':'Sign in required.'},401)
        # Pin browser requests to the workspace shown in that tab. A switch in another tab
        # must not silently redirect an upload, read or generation to different data.
        if not key and path.startswith('/api/') and path not in {'/api/platform/me','/api/platform/logout'}:
            if request.headers.get('x-jes-workspace') != obj['wid']:
                return JSONResponse({'detail':'Workspace changed or missing. Reload this page.'},409)
        if key and not (path=='/api/health' or path=='/api/chats' or path.startswith('/api/chats/')):return JSONResponse({'detail':'API key is scoped to chat only.'},403)
        if path=='/api/studio/profiles' and request.method=='POST':return JSONResponse({'detail':'Shared model creation is disabled in account mode. Use single-user mode.'},403)
        if request.method not in ('GET','HEAD','OPTIONS') and not path.startswith('/api/platform/'):
            if not await run_in_threadpool(charge,obj['wid']):return JSONResponse({'detail':'Daily workspace write allowance reached.'},429)
        a=workspace.set(obj['wid']);b=identity.set(obj)
        try:
            response=await call_next(request);response.headers['Cache-Control']='no-store';return response
        finally:identity.reset(b);workspace.reset(a)
    return await call_next(request)

def install(app, init_db):
    @app.get('/account')
    def account_page():return FileResponse(ROOT/'static'/'account.html',headers={'Cache-Control':'no-store'})
    @app.get('/api/platform/status')
    def status():
        if not enabled():return {'enabled':False}
        with store() as con: first=not con.execute('SELECT 1 FROM users LIMIT 1').fetchone()
        return {'enabled':True,'registration':first or os.getenv('JES_OPEN_SIGNUP')=='1'}
    def session(con,uid,wid):
        token=secrets.token_urlsafe(32);now=int(time.time())
        con.execute('DELETE FROM sessions WHERE expires<=?',(now,));con.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(token),uid,wid,now+7*DAY))
        response=JSONResponse({'ok':True});response.set_cookie(COOKIE,token,httponly=True,samesite='strict',secure=os.getenv('JES_SECURE_COOKIE')=='1' or os.getenv('JES_HARDENED')=='1',max_age=7*DAY,path='/');response.headers['Cache-Control']='no-store';return response
    @app.post('/api/platform/register')
    def register(body:Credentials,request:Request):
        limit_login(request);username=body.username.strip().lower()
        if not re.fullmatch(r'[a-z0-9_.-]{3,40}',username):raise HTTPException(422,'Use 3–40 letters, numbers, dots, dashes or underscores.')
        salt=secrets.token_hex(16);hashed=password_hash(body.password,salt)
        with store() as con:
            con.execute('BEGIN IMMEDIATE');first=not con.execute('SELECT 1 FROM users LIMIT 1').fetchone()
            if first and (os.getenv('JES_HARDENED')=='1' or os.getenv('JES_SETUP_SECRET')):
                secret=os.getenv('JES_SETUP_SECRET','')
                if len(secret)<32 or not hmac.compare_digest(secret.encode(),body.setup_secret.encode()):raise HTTPException(403,'Valid first-admin setup secret required.')
            if not first and os.getenv('JES_OPEN_SIGNUP')!='1':raise HTTPException(403,'Registration closed.')
            uid=new_id()
            try:con.execute('INSERT INTO users VALUES(?,?,?,?,?)',(uid,username,salt,hashed,int(first)))
            except sqlite3.IntegrityError:raise HTTPException(409,'Username unavailable.')
            wid=create_workspace(con,uid,'Personal workspace');return session(con,uid,wid)
    @app.post('/api/platform/login')
    def login(body:Credentials,request:Request):
        limit_login(request)
        with store() as con:
            row=con.execute('SELECT * FROM users WHERE username=?',(body.username.strip().lower(),)).fetchone()
            actual=password_hash(body.password,row['salt'] if row else '00'*16)
            if not row or not hmac.compare_digest(actual,row['password']):raise HTTPException(401,'Invalid credentials.')
            wid=con.execute('SELECT id FROM workspaces WHERE owner=? ORDER BY rowid LIMIT 1',(row['id'],)).fetchone()[0]
            return session(con,row['id'],wid)
    @app.post('/api/platform/logout')
    def logout(request:Request):
        get_identity()
        with store() as con:con.execute('DELETE FROM sessions WHERE token=?',(digest(request.cookies.get(COOKIE,'')),))
        response=JSONResponse({'ok':True});response.delete_cookie(COOKIE,path='/',secure=os.getenv('JES_SECURE_COOKIE')=='1' or os.getenv('JES_HARDENED')=='1',httponly=True,samesite='strict');return response
    @app.get('/api/platform/me')
    def me():
        obj=get_identity()
        with store() as con:
            workspaces=[dict(r) for r in con.execute('SELECT w.id,w.name,w.plan,w.owner FROM workspaces w JOIN memberships m ON m.wid=w.id WHERE m.uid=? ORDER BY w.rowid',(obj['uid'],))]
            row=con.execute('SELECT writes FROM usage WHERE wid=? AND day=?',(obj['wid'],int(time.time())//DAY)).fetchone()
            members=[r[0] for r in con.execute('SELECT u.username FROM users u JOIN memberships m ON m.uid=u.id WHERE m.wid=? ORDER BY u.username',(obj['wid'],))]
        return {'username':obj['username'],'workspace':obj['wid'],'owner':obj['owner']==obj['uid'],'admin':bool(obj['admin']),'workspaces':workspaces,'members':members,'writes':row[0] if row else 0,'limit':release.plan_limit(obj['plan'])}
    @app.post('/api/platform/workspaces')
    def create(body:Name):
        obj=get_identity();name=body.name.strip()
        if not name:raise HTTPException(422,'Name required.')
        with store() as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT count(*) FROM workspaces WHERE owner=?',(obj['uid'],)).fetchone()[0]>=10:raise HTTPException(409,'Workspace limit reached.')
            return {'id':create_workspace(con,obj['uid'],name)}
    @app.post('/api/platform/workspaces/{wid}/switch')
    def switch(wid:str,request:Request):
        obj=get_identity()
        with store() as con:
            if not con.execute('SELECT 1 FROM memberships WHERE wid=? AND uid=?',(wid,obj['uid'])).fetchone():raise HTTPException(404,'Workspace not found.')
            con.execute('UPDATE sessions SET wid=? WHERE token=?',(wid,digest(request.cookies[COOKIE])))
        return {'ok':True}
    @app.post('/api/platform/members')
    def add_member(body:Member):
        obj=get_identity(owner=True)
        with store() as con:
            row=con.execute('SELECT id FROM users WHERE username=?',(body.username.strip().lower(),)).fetchone()
            if not row:raise HTTPException(404,'Account not found.')
            con.execute('INSERT OR IGNORE INTO memberships VALUES(?,?)',(obj['wid'],row[0]))
        return {'ok':True}
    @app.delete('/api/platform/members/{username}')
    def remove_member(username:str):
        obj=get_identity(owner=True)
        with store() as con:
            row=con.execute('SELECT id FROM users WHERE username=?',(username,)).fetchone()
            if not row or row[0]==obj['uid']:raise HTTPException(400,'Cannot remove owner or unknown member.')
            con.execute('DELETE FROM memberships WHERE wid=? AND uid=?',(obj['wid'],row[0]));con.execute('DELETE FROM api_keys WHERE wid=? AND uid=?',(obj['wid'],row[0]));con.execute('DELETE FROM sessions WHERE wid=? AND uid=?',(obj['wid'],row[0]))
        return {'ok':True}
    @app.get('/api/platform/keys')
    def keys():
        obj=get_identity(owner=True)
        with store() as con:return [dict(r) for r in con.execute('SELECT id,name,created FROM api_keys WHERE wid=?',(obj['wid'],))]
    @app.post('/api/platform/keys')
    def create_key(body:Name):
        obj=get_identity(owner=True);token='jes_'+secrets.token_urlsafe(32);kid=new_id()
        with store() as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT count(*) FROM api_keys WHERE wid=?',(obj['wid'],)).fetchone()[0]>=10:raise HTTPException(409,'API key limit reached.')
            con.execute('INSERT INTO api_keys VALUES(?,?,?,?,?,?)',(kid,digest(token),obj['wid'],obj['uid'],body.name,int(time.time())))
        return {'id':kid,'token':token}
    @app.delete('/api/platform/keys/{kid}')
    def revoke(kid:str):
        obj=get_identity(owner=True)
        with store() as con:con.execute('DELETE FROM api_keys WHERE id=? AND wid=?',(kid,obj['wid']))
        return {'ok':True}
    @app.get('/api/platform/admin')
    def admin():
        get_identity(admin=True)
        with store() as con:return {'users':con.execute('SELECT count(*) FROM users').fetchone()[0],'workspaces':[dict(r) for r in con.execute('SELECT w.id,w.name,w.plan,COALESCE(u.writes,0) AS writes FROM workspaces w LEFT JOIN usage u ON u.wid=w.id AND u.day=? ORDER BY w.rowid',(int(time.time())//DAY,))]}
    @app.patch('/api/platform/admin/{wid}')
    def set_plan(wid:str,body:Plan):
        get_identity(admin=True)
        with store() as con:
            if not con.execute('UPDATE workspaces SET plan=? WHERE id=?',(body.plan,wid)).rowcount:raise HTTPException(404,'Workspace not found.')
        return {'ok':True}
    @app.get('/api/platform/backup')
    def backup():
        obj=get_identity(owner=True)
        fd,name=tempfile.mkstemp(suffix='.sqlite3');os.close(fd)
        try:
            # Finish schema initialization before backing up via SQLite online backup.
            with init_db():pass
            src=sqlite3.connect(db_path(None));dst=sqlite3.connect(name)
            try:src.backup(dst)
            finally:dst.close();src.close()
        except BaseException:os.unlink(name);raise
        return FileResponse(name,filename='jes-workspace-'+obj['wid']+'.sqlite3',media_type='application/octet-stream',background=BackgroundTask(os.unlink,name),headers={'Cache-Control':'no-store'})
