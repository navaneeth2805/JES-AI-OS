"""Desktop chat transport. Cookies and workspace state are process-memory only."""
from urllib.parse import urlsplit
import json
import httpx

def server_origin(raw):
    p=urlsplit(raw.strip())
    if not p.hostname or p.username or p.password or p.path not in ('','/') or p.query or p.fragment:
        raise ValueError('Enter a server origin only, such as https://jes.example.org.')
    if p.scheme!='https' and not (p.scheme=='http' and p.hostname in ('localhost','127.0.0.1','::1')):
        raise ValueError('HTTPS is required except on loopback.')
    if any(c.isspace() for c in p.netloc) or '\\' in p.netloc:raise ValueError('Invalid server origin.')
    _=p.port
    return f'{p.scheme}://{p.netloc}'

class Client:
    def __init__(self, origin, transport=None):
        self.origin=server_origin(origin);self.workspace=None
        self.http=httpx.Client(base_url=self.origin,timeout=httpx.Timeout(180,connect=8),follow_redirects=False,trust_env=False,transport=transport)
    def close(self):self.http.close()
    def headers(self):return {'X-JES-Workspace':self.workspace} if self.workspace else {}
    def checked(self,r):
        if r.status_code in (401,409):self.workspace=None
        r.raise_for_status();return r
    def request(self,path,method='GET',data=None):
        if not path.startswith('/api/') or path.startswith('//'):raise ValueError('API path required.')
        return self.checked(self.http.request(method,path,headers=self.headers(),json=data)).json()
    def connect(self):
        cfg=self.request('/api/platform/status')
        if cfg['enabled']:
            me=self.request('/api/platform/me');self.workspace=me['workspace'];return me
        return None
    def login(self,username,password):
        self.request('/api/platform/login','POST',{'username':username,'password':password});return self.connect()
    def logout(self):
        try:self.request('/api/platform/logout','POST',{})
        finally:self.workspace=None;self.http.cookies.clear()
    def stream(self,cid,content,model):
        from uuid import UUID
        cid=str(UUID(cid))
        with self.http.stream('POST',f'/api/chats/{cid}/generate',headers=self.headers(),json={'content':content,'model':model}) as r:
            self.checked(r)
            for line in r.iter_lines():
                if line.strip():yield json.loads(line)
