"""Run a bounded concurrent loopback HTTP probe; does not call AI models or write data."""
import argparse, asyncio, statistics, time, json
from urllib.parse import urlsplit
import httpx

async def probe(url, count=100, concurrency=8):
    u=urlsplit(url)
    if u.scheme!='http' or u.hostname not in ('127.0.0.1','localhost','::1') or u.username or u.password or u.path not in ('','/') or u.query or u.fragment:raise ValueError('Loopback HTTP base URL only.')
    if not 1<=count<=1000 or not 1<=concurrency<=32:raise ValueError('Use 1–1000 requests and 1–32 concurrent connections.')
    sem=asyncio.Semaphore(concurrency);times=[];codes={};start=time.perf_counter()
    async with httpx.AsyncClient(timeout=10,trust_env=False,follow_redirects=False) as c:
        async def once():
            async with sem:
                t=time.perf_counter()
                try:code=str((await c.get(url.rstrip('/')+'/api/platform/status')).status_code)
                except httpx.HTTPError:code='transport_error'
                codes[code]=codes.get(code,0)+1;times.append((time.perf_counter()-t)*1000)
        await asyncio.gather(*(once() for _ in range(count)))
    elapsed=time.perf_counter()-start;times.sort()
    return {'requests':count,'concurrency':concurrency,'status_counts':codes,'elapsed_seconds':round(elapsed,3),'requests_per_second':round(count/elapsed,2),'p50_ms':round(statistics.median(times),2),'p95_ms':round(times[int((len(times)-1)*.95)],2),'endpoint':'/api/platform/status','note':'HTTP overhead only; no model inference'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default='http://127.0.0.1:8765');p.add_argument('--requests',type=int,default=100);p.add_argument('--concurrency',type=int,default=8);a=p.parse_args();print(json.dumps(asyncio.run(probe(a.url,a.requests,a.concurrency)),indent=2))
