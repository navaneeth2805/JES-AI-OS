import json
import httpx
import pytest
import app as jes
import hybrid
from test_app import client,new,mock_ollama

@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv('JES_HYBRID','1');monkeypatch.delenv('JES_ACCOUNTS',raising=False)
    for provider,(key,models) in hybrid.PROVIDERS.items():
        monkeypatch.setenv(key,'secret-'+provider);monkeypatch.setenv(models,'test-model')
    monkeypatch.setenv('JES_CLOUD_DAILY_CALLS','10')
    return monkeypatch

@pytest.fixture
def providers(monkeypatch):
    original=httpx.AsyncClient; requests=[]; state={'error':False,'early':False}
    def handler(req):
        requests.append(req)
        if req.url.host=='127.0.0.1':
            return httpx.Response(200,json={'models':[{'name':'qwen3:4b-instruct'}]} if req.url.path=='/api/tags' else {'message':{'content':'Local answer'}})
        if state['error']:return httpx.Response(401,json={'error':'secret-openai'})
        if req.url.host=='api.anthropic.com':
            events=[{'type':'message_start','message':{'usage':{'input_tokens':5}}},{'type':'content_block_delta','delta':{'type':'text_delta','text':'Hello'}},{'type':'message_delta','usage':{'output_tokens':2}},{'type':'message_stop'}]
        elif req.url.host=='generativelanguage.googleapis.com':
            events=[{'candidates':[{'content':{'parts':[{'text':'Hidden','thought':True},{'text':'Hello'}]}}]},{'candidates':[{'finishReason':'STOP'}],'usageMetadata':{'promptTokenCount':5,'candidatesTokenCount':2}}]
        else: events=[{'choices':[{'delta':{'content':'Hello'}}]},{'choices':[{'delta':{},'finish_reason':'stop'}]},{'choices':[],'usage':{'prompt_tokens':5,'completion_tokens':2}}]
        if state['early']:events=events[:1]
        return httpx.Response(200,content=''.join('data: '+json.dumps(e)+'\n\n' for e in events))
    monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    return requests,state

def ask(c,cid,model='openai/test-model',**kwargs):
    return c.post(f'/api/chats/{cid}/generate',json={'content':'Hello','model':model,'cloud_approved':True,**kwargs})

@pytest.mark.parametrize('provider,host', [('openai','api.openai.com'),('anthropic','api.anthropic.com'),('gemini','generativelanguage.googleapis.com'),('grok','api.x.ai')])
def test_provider_stream(client,configured,providers,provider,host):
    requests,_=providers;cid=new(client);r=ask(client,cid,provider+'/test-model'); assert r.status_code==200,r.text
    events=[json.loads(x) for x in r.text.splitlines()];assert events[-1]['status']=='complete';assert ''.join(e['text'] for e in events if e['type']=='token')=='Hello'
    assert len(requests)==1 and requests[0].url.host==host and requests[0].url.scheme=='https'
    assert 'secret-' not in requests[0].url.path and 'secret-' not in requests[0].url.query.decode()
    assert 'secret-' not in r.text
    assert client.get('/api/chats/'+cid).json()['messages'][-1]['model']==provider+'/test-model'
    data=client.get('/api/hybrid/status').json();assert data['usage'][0]['input_tokens']==5 and data['usage'][0]['output_tokens']==2
    assert 'secret-' not in json.dumps(data)

def test_disabled(client,configured,providers):
    configured.setenv('JES_HYBRID','0');cid=new(client);assert ask(client,cid).status_code==403;assert providers[0]==[]
    assert client.get('/api/hybrid/status').json()=={'enabled':False,'models':[]}

def test_approval_and_private_context(client,configured,providers):
    cid=new(client);assert ask(client,cid,cloud_approved=False).status_code==403
    for field,value in [('use_memory',True),('use_knowledge',True),('semantic',True),('image','abc')]:assert ask(client,cid,**{field:value}).status_code==400
    assert ask(client,cid,'openai/not-configured').status_code==400
    assert not providers[0];assert not client.get('/api/chats/'+cid).json()['messages']

def test_daily_quota(client,configured,providers):
    configured.setenv('JES_CLOUD_DAILY_CALLS','1');cid=new(client);assert ask(client,cid).status_code==200;assert ask(client,cid).status_code==429;assert len(providers[0])==1

def test_monthly_quota(client,configured,providers):
    configured.setenv('JES_CLOUD_MONTHLY_CALLS','1');cid=new(client);assert ask(client,cid).status_code==200;assert ask(client,cid).status_code==429

def test_error_and_no_fallback(client,configured,providers):
    reqs,state=providers;state['error']=True;cid=new(client);r=ask(client,cid);assert 'secret-' not in r.text;assert json.loads(r.text.splitlines()[-1])['status']=='error';assert len(reqs)==1 and not jes.active

def test_early_stream(client,configured,providers):
    providers[1]['early']=True;cid=new(client);r=ask(client,cid);assert json.loads(r.text.splitlines()[-1])['status']=='error'

def test_council(client,configured,providers):
    data={'prompt':'Draft project','role':'developer','models':['openai/test-model','anthropic/test-model'],'approve':False}
    assert client.post('/api/hybrid/council',json=data).status_code==403;assert providers[0]==[]
    data['approve']=True;r=client.post('/api/hybrid/council',json=data);assert r.status_code==200,r.text;assert len(r.json()['results'])==2
    assert all(x['status']=='complete' for x in r.json()['results'])
    assert len(client.get('/api/hybrid/status').json()['roles'])==500

def test_council_reserves_before_calls(client,configured,providers):
    configured.setenv('JES_CLOUD_DAILY_CALLS','1');r=client.post('/api/hybrid/council',json={'prompt':'test','models':['openai/test-model','grok/test-model'],'approve':True});assert r.status_code==429 and not providers[0]

def test_shared_mode(configured):
    configured.setenv('JES_ACCOUNTS','1');assert hybrid.configured()==[] and not hybrid.enabled()

def test_local_stays_local(client,configured,mock_ollama):
    cid=new(client);r=ask(client,cid,'qwen3:4b-instruct');assert r.status_code==200;assert all(x.url.host=='127.0.0.1' for x in mock_ollama['requests'])
