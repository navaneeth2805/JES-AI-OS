import base64, io, json, shutil, wave
import pytest
from PIL import Image
import creative as lab
import agents, multimodal
from test_app import client
from test_platform import platform,register
P='/api/creative';M='qwen3:4b-instruct'
def image(color='blue'):
    b=io.BytesIO();Image.new('RGB',(30,40),color).save(b,'PNG');return b.getvalue()
def audio():
    b=io.BytesIO()
    with wave.open(b,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0\0'*8000)
    return b.getvalue()
def upload(c,raw,kind='image',name='asset',approve=True):return c.post(P+'/assets',json={'name':name,'kind':kind,'data':base64.b64encode(raw).decode(),'approve':approve})
def post(c,path,**kwargs):return c.post(P+path,json={'approve':True,**kwargs})
def getraw(c,aid):return c.get(P+'/assets/'+aid+'/download').content
def test_ui(client):
    assert 'creativeDialog' in client.get('/').text and client.get('/static/creative.js').status_code==200
    assert 'ffmpeg' in client.get(P+'/status').json()
def test_upload_crop_delete(client):
    a=upload(client,image());assert a.status_code==201,a.text;aid=a.json()['id']
    r=post(client,'/crop',asset_id=aid,ratio='9:16');assert r.status_code==201,r.text
    with Image.open(io.BytesIO(getraw(client,r.json()['id']))) as im:assert im.size==(540,960)
    assert len(client.get(P+'/assets').json())==2
    assert client.delete(P+'/assets/'+aid).status_code==200
    assert client.get(P+'/assets/'+aid+'/download').status_code==404
@pytest.mark.parametrize('raw,kind,name,approve',[(b'bad','image','asset',True),(b'bad','audio','asset',True),(image(),'image','../bad',True),(image(),'image','asset',False)])
def test_reject(client,raw,kind,name,approve):
    assert upload(client,raw,kind,name,approve).status_code==422
    assert client.get(P+'/assets').json()==[]
def test_audio_trim(client):
    r=upload(client,audio(),'audio');assert r.status_code==201,r.text;aid=r.json()['id']
    r=post(client,'/trim',asset_id=aid,start_ms=100,end_ms=600);assert r.status_code==201,r.text
    assert lab.audio_info(getraw(client,r.json()['id']))['duration']==.5
    assert post(client,'/trim',asset_id=aid,start_ms=1,end_ms=1001).status_code==422
    assert post(client,'/trim',asset_id=aid,start_ms=600,end_ms=100).status_code==422
def test_subtitles(client):
    cues=[{'start_ms':0,'end_ms':1000,'text':'നമസ്കാരം'},{'start_ms':1000,'end_ms':2000,'text':'<b>Hello</b>'}]
    r=post(client,'/subtitles',cues=cues);assert r.status_code==201,r.text
    s=getraw(client,r.json()['id']).decode();assert '00:00:00,000 --> 00:00:01,000' in s and 'നമസ്കാരം' in s and '<b>' not in s
    cues[1]['start_ms']=900;assert post(client,'/subtitles',cues=cues).status_code==422
def test_storyboard(client,monkeypatch):
    async def fake(*args):return json.dumps({'scenes':[dict(visual='Lake',narration='നമസ്കാരം',image_prompt='Lake still',video_prompt='Slow pan')]*3})
    monkeypatch.setattr(agents,'model_call',fake)
    r=post(client,'/storyboards',goal='Reel',model=M,language='ml',scenes=3,duration=10);assert r.status_code==201,r.text
    s=r.json()['scenes'];assert s[0]['start_ms']==0 and s[1]['start_ms']==3333 and s[-1]['end_ms']==10000
    assert len(client.get(P+'/storyboards').json())==1
    assert post(client,'/storyboards',goal='Reel',model=M,scenes=4).status_code==422
    assert client.delete(P+'/storyboards/'+r.json()['id']).status_code==200

def test_transcribe(client,monkeypatch):
    def fake(data,language,timed=False):
        assert timed and language=='ml';return {'language':'ml','text':'നമസ്കാരം','cues':[{'start_ms':0,'end_ms':1000,'text':'നമസ്കാരം'}]}
    monkeypatch.setattr(multimodal,'transcribe',fake)
    a=upload(client,audio(),'audio').json();r=post(client,'/transcribe',asset_id=a['id'],language='ml');assert r.status_code==201,r.text
    assert 'നമസ്കാരം' in getraw(client,r.json()['id']).decode()
def test_pause(client):
    client.post('/api/os/pause',json={'paused':True});assert upload(client,image()).status_code==409
    assert post(client,'/subtitles',cues=[dict(start_ms=0,end_ms=100,text='Hi')]).status_code==409
@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='requires local FFmpeg')
def test_real_montage_snapshot(client,tmp_path):
    ids=[upload(client,image(c)).json()['id'] for c in ['blue','red']];wav=upload(client,audio(),'audio').json()['id']
    r=post(client,'/montage',images=ids,seconds=1,ratio='9:16',audio_id=wav);assert r.status_code==201,r.text
    raw=getraw(client,r.json()['id']);f=tmp_path/'v.mp4';f.write_bytes(raw);info=lab.probe(f);assert info['width']==540 and info['height']==960 and abs(info['duration']-2)<.1
    p=post(client,'/snapshot',asset_id=r.json()['id']);assert p.status_code==201,p.text
    with Image.open(io.BytesIO(getraw(client,p.json()['id']))) as im:assert im.size==(540,960)
    assert upload(client,raw,'video').status_code==201
    assert upload(client,b'bad','video').status_code==422
@pytest.mark.skipif(not (shutil.which('espeak') or shutil.which('espeak-ng')),reason='requires local eSpeak')
def test_real_narration(client):
    r=post(client,'/narrate',text='Hello from JES',language='en');assert r.status_code==201,r.text
    assert lab.audio_info(getraw(client,r.json()['id']))['duration']>0

def test_workspace(platform):
    a,b=platform;register(a,'alice');register(b,'bob');aid=upload(a,image()).json()['id'];assert b.get(P+'/assets').json()==[]
    assert b.get(P+'/assets/'+aid+'/download').status_code==404
    assert b.delete(P+'/assets/'+aid).status_code==404
    assert post(a,'/montage',images=[aid]).status_code==403
    assert post(a,'/narrate',text='Hello').status_code==403

def test_quota(client,monkeypatch):
    monkeypatch.setattr(lab,'QUOTA',1);assert upload(client,image()).status_code==413
    assert client.get(P+'/assets').json()==[]
