"""Trusted worker: polls a configured coordinator; sends prompts only to configured Ollama."""
import os, time, socket, asyncio
from urllib.parse import urlsplit
import httpx

def origin(value,internal=False):
    p=urlsplit(value)
    if p.username or p.password or p.query or p.fragment or p.path not in ('','/') or not p.hostname:
        raise ValueError('Use a plain service origin.')
    if p.scheme!='https' and not (p.scheme=='http' and (p.hostname in ('localhost','127.0.0.1','::1') or internal and p.hostname in ('jes','host.docker.internal','ollama'))):raise ValueError('Use HTTPS or a trusted local service.')
    return value.rstrip('/')

async def once(coordinator,ollama,worker):
    r=await ollama.get('/api/tags');r.raise_for_status()
    models=[m['name'] for m in r.json().get('models',[]) if isinstance(m.get('name'),str)][:50]
    if not models:return False
    r=await coordinator.post('/internal/queue/claim',json={'worker':worker,'models':models});r.raise_for_status();job=r.json()['job']
    if not job:return False
    start=time.monotonic();result={}
    try:
        async with asyncio.timeout(120):
            r=await ollama.post('/api/chat',json={'model':job['model'],'stream':False,'messages':[{'role':'system','content':'You are JES AI. Respond accurately, honestly and in the user’s language. Do not claim tool access.'},{'role':'user','content':job['prompt']}],'options':{'num_predict':1800,'num_ctx':8192}});r.raise_for_status();answer=r.json()['message']['content']
            if not isinstance(answer,str) or not answer.strip():raise ValueError('Empty answer')
            result['answer']=answer[:16000]
    except (TimeoutError,httpx.TimeoutException):result['error']='timeout'
    except (httpx.HTTPError,ValueError,KeyError,TypeError):result['error']='inference_failed'
    result.update(lease=job['lease'],seconds=min(180,time.monotonic()-start))
    r=await coordinator.post('/internal/queue/jobs/'+job['id']+'/finish',json=result);r.raise_for_status();return True

async def main():
    internal=os.getenv('JES_TRUST_CONTAINER_NETWORK')=='1'
    server=origin(os.getenv('JES_COORDINATOR','http://127.0.0.1:8765'),internal)
    model=origin(os.getenv('JES_WORKER_OLLAMA_URL','http://127.0.0.1:11434'),internal)
    token=os.getenv('JES_WORKER_TOKEN','')
    if len(token)<32:raise SystemExit('Set JES_WORKER_TOKEN to a random secret of at least 32 characters.')
    worker=os.getenv('JES_WORKER_NAME','worker-'+socket.gethostname()[:40]);print('JES inference worker started.',flush=True)
    async with httpx.AsyncClient(base_url=server,headers={'Authorization':'Bearer '+token},timeout=10,trust_env=False,follow_redirects=False) as c, httpx.AsyncClient(base_url=model,timeout=100,trust_env=False,follow_redirects=False) as o:
        while True:
            try:worked=await once(c,o,worker)
            except (httpx.HTTPError,ValueError,KeyError,TypeError):worked=False;print('Worker request failed; retrying without logging private data.',flush=True)
            await asyncio.sleep(0.2 if worked else 5)
if __name__=='__main__':
    try:asyncio.run(main())
    except KeyboardInterrupt:pass
