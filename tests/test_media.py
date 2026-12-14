import base64, io, json
from PIL import Image
import httpx
import pytest
from test_app import client, new, mock_ollama
import app as jes
import multimodal as media

def picture(fmt='PNG'):
    f=io.BytesIO(); Image.new('RGB',(30,40),'blue').save(f,fmt); return base64.b64encode(f.getvalue()).decode()

def test_image_normalization():
    out=media.normalize_image(picture())
    with Image.open(io.BytesIO(base64.b64decode(out))) as im: assert im.format=='JPEG' and im.size==(30,40)
    with pytest.raises(media.MediaError): media.normalize_image('not base64')
    with pytest.raises(media.MediaError): media.normalize_image(picture('GIF'))

def vision_mock(monkeypatch,capabilities):
    orig=httpx.AsyncClient; requests=[]
    def handler(req):
        requests.append(req)
        if req.url.path=='/api/tags': return httpx.Response(200,json={'models':[{'name':'gemma3:4b'}]})
        if req.url.path=='/api/show': return httpx.Response(200,json={'capabilities':capabilities})
        return httpx.Response(200,content='{"message":{"content":"Blue image"}}\n{"done":true}\n')
    monkeypatch.setattr(jes.httpx,'AsyncClient',lambda **kw:orig(transport=httpx.MockTransport(handler),**kw));return requests

def test_vision_history_and_cascade(client,monkeypatch):
    reqs=vision_mock(monkeypatch,['completion','vision']);cid=new(client)
    p={'content':'Describe image','model':'gemma3:4b','image':picture()}
    r=client.post(f'/api/chats/{cid}/generate',json=p);assert r.status_code==200 and 'Blue image' in r.text
    data=json.loads(reqs[-1].content);assert data['messages'][-1]['images']==[media.normalize_image(p['image'])]
    msg=client.get('/api/chats/'+cid).json()['messages'][0];assert msg['image']==media.normalize_image(p['image'])
    r=client.post(f'/api/chats/{cid}/generate',json={'content':'Next','model':'gemma3:4b'});assert r.status_code==200
    assert not any('images' in m for m in json.loads(reqs[-1].content)['messages'])
    client.delete('/api/chats/'+cid)
    with jes.db() as con: assert con.execute('SELECT count(*) FROM message_images').fetchone()[0]==0

def test_nonvision_and_invalid_image(client,monkeypatch):
    vision_mock(monkeypatch,['completion']);cid=new(client)
    p={'content':'Describe','model':'gemma3:4b','image':picture()}
    assert client.post(f'/api/chats/{cid}/generate',json=p).status_code==400
    p['image']='bad';assert client.post(f'/api/chats/{cid}/generate',json=p).status_code==422
    assert client.get('/api/chats/'+cid).json()['messages']==[] and not jes.active

def test_voice_endpoint(client,monkeypatch):
    monkeypatch.setattr(media,'speech_ready',lambda:True)
    monkeypatch.setattr(media,'transcribe',lambda d,l:{'text':'നമസ്കാരം','language':l})
    assert client.get('/api/voice/status').json()=={'ready':True}
    assert client.post('/api/voice/transcribe',json={'data':'AA==','language':'ml'}).json()['text']=='നമസ്കാരം'
    assert client.post('/api/voice/transcribe',json={'data':'AA==','language':'invalid'}).status_code==422
    assert client.post('/api/voice/transcribe',json={'data':'AA=='},headers={'Origin':'https://evil.test'}).status_code==403

@pytest.mark.parametrize('error,code',[(media.MediaError,422),(media.SpeechUnavailable,503),(media.SpeechBusy,409)])
def test_voice_errors(client,monkeypatch,error,code):
    def fail(*args): raise error('test error')
    monkeypatch.setattr(media,'transcribe',fail)
    assert client.post('/api/voice/transcribe',json={'data':'AA=='}).status_code==code

def test_actual_voice_decode_validation():
    with pytest.raises(media.MediaError): media.transcribe('invalid!', 'auto')
