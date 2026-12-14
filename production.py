"""Phase 19: bounded HTTP inputs, privacy-minimized process metrics and release checks."""
import os
import time
import threading
from collections import Counter, deque
from starlette.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from fastapi import HTTPException
import tenancy

MAX_BODY = 7 * 1024 * 1024
_lock = threading.Lock()
_counts = Counter()
_recent = deque(maxlen=500)

def metrics():
    with _lock:
        times = sorted(_recent)
        def pct(p): return round(times[min(len(times)-1, int((len(times)-1)*p))], 2) if times else None
        return {'requests':sum(_counts.values()), 'status_classes':dict(_counts), 'sample_size':len(times), 'p50_ms':pct(.5), 'p95_ms':pct(.95), 'scope':'process-local aggregate; resets on restart'}

class RequestGuard:
    def __init__(self, app, limit=MAX_BODY): self.app, self.limit = app, limit
    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http': return await self.app(scope, receive, send)
        start=time.perf_counter(); status=None
        async def secured_send(message):
            nonlocal status
            if message['type']=='http.response.start':
                status=message['status']; headers=MutableHeaders(scope=message)
                headers['X-Content-Type-Options']='nosniff'
                headers['X-Frame-Options']='DENY'
                headers['Referrer-Policy']='no-referrer'
                headers['Permissions-Policy']='camera=(self), microphone=(self), geolocation=()'
                headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
                if scope['path'].startswith(('/api/','/internal/')) or scope['path'] in ('/','/account'): headers['Cache-Control']='no-store'
                if os.getenv('JES_HARDENED')=='1' and scope.get('scheme')=='https': headers['Strict-Transport-Security']='max-age=31536000'
            await send(message)
        async def reject(code, detail): await JSONResponse({'detail':detail},code)(scope,receive,secured_send)
        try:
            lengths=[v for k,v in scope['headers'] if k.lower()==b'content-length']
            declared=None
            if lengths:
                if len(lengths)!=1 or not lengths[0].isdigit() or len(lengths[0])>12: return await reject(400,'Invalid content length.')
                declared=int(lengths[0])
                if declared>self.limit:return await reject(413,'Request too large.')
            if scope['method'] not in ('GET','HEAD','OPTIONS'):
                body=bytearray()
                while True:
                    msg=await receive()
                    if msg['type']=='http.disconnect':return
                    chunk=msg.get('body',b'')
                    if len(body)+len(chunk)>self.limit:return await reject(413,'Request too large.')
                    body.extend(chunk)
                    if not msg.get('more_body',False):break
                if declared is not None and declared!=len(body):return await reject(400,'Content length mismatch.')
                replayed=False
                async def replay():
                    nonlocal replayed
                    if not replayed:
                        replayed=True
                        return {'type':'http.request','body':bytes(body),'more_body':False}
                    return await receive()
                await self.app(scope,replay,secured_send)
            else: await self.app(scope,receive,secured_send)
        finally:
            with _lock:
                _counts[str(status//100)+'xx' if status else 'aborted']+=1
                _recent.append((time.perf_counter()-start)*1000)

def checks():
    hardened=os.getenv('JES_HARDENED')=='1'
    hosts=os.getenv('JES_ALLOWED_HOSTS','localhost,127.0.0.1,[::1],testserver').split(',')
    return {'hardened_mode':hardened,'checks':[
        {'name':'Account mode','ok':tenancy.enabled()},
        {'name':'Secure session cookie','ok':os.getenv('JES_SECURE_COOKIE')=='1' or hardened},
        {'name':'Explicit host allowlist','ok':all('*' not in h and h.strip() for h in hosts)},
        {'name':'Closed public registration','ok':os.getenv('JES_OPEN_SIGNUP')!='1'},
        {'name':'First-admin setup secret configured','ok':len(os.getenv('JES_SETUP_SECRET',''))>=32},
        {'name':'Desktop automation disabled','ok':not any(os.getenv(x)=='1' for x in ('JES_DESKTOP','JES_COMPUTER_TOOLS','JES_DESKTOP_TOOLS'))},
        {'name':'Hardened deployment flag','ok':hardened}],
        'blockers':['Independent security audit','Live Ollama load test','Verified HTTPS reverse proxy','Encryption at rest and tested offsite backups','Windows/mobile release qualification']}

def install(app):
    @app.get('/api/production/status')
    def status():
        if tenancy.enabled():tenancy.get_identity(admin=True)
        return {'readiness':checks(),'metrics':metrics()}
