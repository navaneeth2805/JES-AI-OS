"""Phase 15: bounded media library, storyboard drafts and opt-in local editing.
No user-defined executable, filter, path, network URL or automatic model execution.
"""
import base64, io, json, shutil, subprocess, tempfile, uuid, wave, threading
from pathlib import Path
from typing import Literal
from PIL import Image, ImageOps
from fastapi import HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, ConfigDict, ValidationError, model_validator
import agents, autonomous, tenancy, multimodal

P='/api/creative'
SCHEMA='''CREATE TABLE IF NOT EXISTS creative_assets(id TEXT PRIMARY KEY,name TEXT NOT NULL,kind TEXT NOT NULL,content BLOB NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS creative_boards(id TEXT PRIMARY KEY,data TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);'''
MAX_INPUT=4*1024*1024; MAX_OUTPUT=12*1024*1024; QUOTA=64*1024*1024
TYPES={'image':'image/jpeg','audio':'audio/wav','video':'video/mp4','subtitle':'application/x-subrip'}
EXT={'image':'.jpg','audio':'.wav','video':'.mp4','subtitle':'.srt'}
LOCK=threading.Lock()
class Strict(BaseModel):model_config=ConfigDict(extra='forbid')
class Import(Strict):
    name:str=Field(min_length=1,max_length=100)
    kind:Literal['image','audio','video']
    data:str=Field(min_length=1,max_length=5592410)
    approve:Literal[True]
class Crop(Strict):
    asset_id:str
    ratio:Literal['9:16','16:9','1:1']='9:16'
    approve:Literal[True]
class Cue(Strict):
    start_ms:int=Field(ge=0,le=60000)
    end_ms:int=Field(ge=1,le=60000)
    text:str=Field(min_length=1,max_length=500)
    @model_validator(mode='after')
    def valid(self):
        if self.end_ms<=self.start_ms or not self.text.strip() or '\x00' in self.text:raise ValueError('Invalid cue.')
        return self
class Subtitles(Strict):
    cues:list[Cue]=Field(min_length=1,max_length=100)
    approve:Literal[True]
class Board(Strict):
    goal:str=Field(min_length=1,max_length=2000)
    model:str=Field(min_length=1,max_length=200)
    language:Literal['en','ml','hi']='en'
    ratio:Literal['9:16','16:9','1:1']='9:16'
    scenes:int=Field(ge=1,le=8,default=4)
    duration:int=Field(ge=5,le=60,default=30)
    approve:Literal[True]
class Scene(Strict):
    visual:str=Field(min_length=1,max_length=1200)
    narration:str=Field(min_length=1,max_length=1000)
    image_prompt:str=Field(min_length=1,max_length=1200)
    video_prompt:str=Field(min_length=1,max_length=1200)
class Draft(Strict):scenes:list[Scene]=Field(min_length=1,max_length=8)
class Montage(Strict):
    images:list[str]=Field(min_length=1,max_length=6)
    seconds:int=Field(ge=1,le=8,default=3)
    ratio:Literal['9:16','16:9','1:1']='9:16'
    audio_id:str|None=None
    approve:Literal[True]
class AssetAction(Strict):
    asset_id:str
    approve:Literal[True]
class Transcribe(AssetAction):language:Literal['auto','en','ml','hi']='auto'
class Narrate(Strict):
    text:str=Field(min_length=1,max_length=600)
    language:Literal['en','ml','hi']='en'
    approve:Literal[True]
class Trim(AssetAction):
    start_ms:int=Field(ge=0,le=59000)
    end_ms:int=Field(ge=1,le=60000)
    @model_validator(mode='after')
    def valid(self):
        if self.end_ms<=self.start_ms:raise ValueError('Invalid trim interval.')
        return self

def ensure(con):
    if autonomous.paused(con):raise HTTPException(409,'JES is paused.')
def personal():
    if tenancy.enabled():raise HTTPException(403,'Native media tools require single-user mode.')
def executable(name):
    p=shutil.which(name)
    if not p:raise HTTPException(503,f'{name} is not installed on PATH.')
    return p

def command(name,args,timeout=45,stdin=None):
    try:
        result=subprocess.run([executable(name),*args],input=stdin,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=True, shell=False)
        return result.stdout
    except (subprocess.SubprocessError,OSError) as e:raise HTTPException(422,'Local media processing failed or timed out.') from e

def ff(args):return command('ffmpeg',['-hide_banner','-loglevel','error','-nostdin','-y','-threads','1','-filter_threads','1','-filter_complex_threads','1',*args])
def probe(path):
    raw=command('ffprobe',['-v','error','-protocol_whitelist','file,pipe','-f','mov','-show_entries','format=duration:stream=codec_type,width,height','-of','json',str(path)],10)
    try:
        d=json.loads(raw);duration=float(d['format']['duration']);streams=d['streams'];video=[s for s in streams if s['codec_type']=='video'];
        if not 0<duration<=60 or len(video)!=1 or not 0<video[0]['width']*video[0]['height']<=3840*2160:raise ValueError()
        return {'duration':duration,'width':video[0]['width'],'height':video[0]['height']}
    except (ValueError,KeyError,TypeError,OverflowError) as e:raise HTTPException(422,'Use an MP4 video up to 60 seconds and 4K.') from e

def audio_info(raw):
    try:
        with wave.open(io.BytesIO(raw),'rb') as w:
            n=w.getnframes();rate=w.getframerate();channels=w.getnchannels();width=w.getsampwidth()
            if channels not in (1,2) or width!=2 or not 8000<=rate<=48000 or not 0<n<=rate*60 or len(w.readframes(n))!=n*channels*width:raise ValueError()
            return {'duration':n/rate,'rate':rate,'channels':channels}
    except (wave.Error,EOFError,ValueError) as e:raise HTTPException(422,'Use a valid 16-bit PCM WAV, mono/stereo, up to 60 seconds.') from e

def clean_name(name):
    # Display name only; generated download filenames never use supplied paths.
    name=name.strip()
    if not name or any(ord(c)<32 for c in name) or '/' in name or '\\' in name:raise HTTPException(422,'Use a plain asset name.')
    return name

def insert(con,name,kind,raw):
    con.execute('BEGIN IMMEDIATE')
    ensure(con)
    count,total=con.execute('SELECT count(*),coalesce(sum(length(content)),0) FROM creative_assets').fetchone()
    if not raw or len(raw)>MAX_OUTPUT or count>=50 or total+len(raw)>QUOTA:raise HTTPException(413,'Media library limit: 50 assets / 64 MiB, 12 MiB per generated asset.')
    aid=str(uuid.uuid4());con.execute('INSERT INTO creative_assets(id,name,kind,content) VALUES(?,?,?,?)',(aid,clean_name(name),kind,raw));return {'id':aid,'name':name,'kind':kind,'bytes':len(raw)}

def asset(con,aid,kind=None):
    r=con.execute('SELECT * FROM creative_assets WHERE id=?',(aid,)).fetchone()
    if not r or (kind and r['kind']!=kind):raise HTTPException(404,'Matching asset not found.')
    return r

def size(ratio):return {'9:16':(540,960),'16:9':(960,540),'1:1':(720,720)}[ratio]
def crop(raw,ratio):
    with Image.open(io.BytesIO(raw)) as im:
        output=io.BytesIO();ImageOps.fit(im.convert('RGB'),size(ratio)).save(output,'JPEG',quality=90);return output.getvalue()

def srt(cues):
    def stamp(ms):
        s,ms=divmod(ms,1000);m,s=divmod(s,60);h,m=divmod(m,60);return f'{h:02}:{m:02}:{s:02},{ms:03}'
    end=0;lines=[]
    for i,c in enumerate(cues,1):
        if c.start_ms<end:raise HTTPException(422,'Subtitle cues must be ordered and non-overlapping.')
        end=c.end_ms;txt='\n'.join(line.strip() for line in c.text.splitlines() if line.strip())
        # SRT is delivered as attachment; strip markup to keep cues plain text.
        txt=txt.replace('<','＜').replace('>','＞')
        lines.append(f'{i}\n{stamp(c.start_ms)} --> {stamp(c.end_ms)}\n{txt}\n')
    return ('\n'.join(lines)+'\n').encode('utf-8')

def montage(images,audio,ratio,seconds):
    with tempfile.TemporaryDirectory(prefix='jes-media-') as tmp:
        p=Path(tmp);w,h=size(ratio);args=[]
        for i,raw in enumerate(images):
            path=p/f'{i}.jpg';path.write_bytes(crop(raw,ratio));args+=['-protocol_whitelist','file,pipe','-loop','1','-framerate','24','-t',str(seconds),'-i',str(path)]
        if audio is not None:
            path=p/'voice.wav';path.write_bytes(audio);args+=['-protocol_whitelist','file,pipe','-f','wav','-i',str(path)]
        if len(images)>1:args+=['-filter_complex',''.join(f'[{i}:v]' for i in range(len(images)))+f'concat=n={len(images)}:v=1:a=0[v]','-map','[v]']
        else:args+=['-map','0:v:0']
        if audio is not None:args+=['-map',f'{len(images)}:a:0','-af','apad','-c:a','aac','-b:a','96k']
        else:args+=['-an']
        out=p/'output.mp4';args+=['-t',str(len(images)*seconds),'-s',f'{w}x{h}','-c:v','libx264','-threads','2','-preset','ultrafast','-crf','27','-pix_fmt','yuv420p','-movflags','+faststart','-fs',str(MAX_OUTPUT),str(out)]
        ff(args);info=probe(out)
        if abs(info['duration']-len(images)*seconds)>.25:raise HTTPException(422,'Video was truncated; reduce duration or asset complexity.')
        return out.read_bytes()

def native_job(fn):
    personal()
    if not LOCK.acquire(blocking=False):raise HTTPException(409,'Another media task is running.')
    try:return fn()
    finally:LOCK.release()

def install(app,db,ollama):
    @app.get(P+'/status')
    def status():return {'native_enabled':not tenancy.enabled(),'ffmpeg':not tenancy.enabled() and bool(shutil.which('ffmpeg') and shutil.which('ffprobe')),'narration':not tenancy.enabled() and bool(shutil.which('espeak-ng') or shutil.which('espeak')),'whisper':multimodal.speech_ready(),'image_generation':False,'video_generation':False}
    @app.get(P+'/assets')
    def assets():
        with db() as c:return [dict(r) for r in c.execute('SELECT id,name,kind,length(content) bytes,created FROM creative_assets ORDER BY rowid DESC')]
    @app.post(P+'/assets',status_code=201)
    def upload(b:Import):
        name=clean_name(b.name)
        with db() as c:ensure(c)
        try:raw=multimodal.decode(b.data,MAX_INPUT)
        except multimodal.MediaError as e:raise HTTPException(422,str(e)) from e
        if b.kind=='image':
            try:raw=base64.b64decode(multimodal.normalize_image(b.data))
            except multimodal.MediaError as e:raise HTTPException(422,str(e)) from e
        elif b.kind=='audio':audio_info(raw)
        else:
            def validate():
                with tempfile.TemporaryDirectory() as d:
                    p=Path(d)/'clip.mp4';p.write_bytes(raw);probe(p)
            native_job(validate)
        with db() as c:return insert(c,name,b.kind,raw)
    @app.get(P+'/assets/{aid}/download')
    def download(aid:str):
        with db() as c:r=asset(c,aid);return Response(r['content'],media_type=TYPES[r['kind']],headers={'Content-Disposition':f'attachment; filename="jes-{r["id"]}{EXT[r["kind"]]}"','Cache-Control':'no-store'})
    @app.delete(P+'/assets/{aid}')
    def delete(aid:str):
        with db() as c:asset(c,aid);c.execute('DELETE FROM creative_assets WHERE id=?',(aid,));return {'ok':True}
    @app.post(P+'/crop',status_code=201)
    def crop_asset(b:Crop):
        with db() as c:ensure(c);raw=asset(c,b.asset_id,'image')['content']
        result=crop(raw,b.ratio)
        with db() as c:return insert(c,'Reframed image','image',result)
    @app.post(P+'/subtitles',status_code=201)
    def subtitles(b:Subtitles):
        with db() as c:return insert(c,'Subtitles','subtitle',srt(b.cues))
    @app.post(P+'/trim',status_code=201)
    def trim(b:Trim):
        with db() as c:ensure(c);raw=asset(c,b.asset_id,'audio')['content']
        info=audio_info(raw)
        if b.end_ms>info['duration']*1000:raise HTTPException(422,'Trim exceeds audio duration.')
        with wave.open(io.BytesIO(raw),'rb') as w:
            start=b.start_ms*w.getframerate()//1000;end=b.end_ms*w.getframerate()//1000;w.setpos(start);frames=w.readframes(end-start);params=w.getparams()
        result=io.BytesIO()
        with wave.open(result,'wb') as w:w.setparams(params);w.writeframes(frames)
        with db() as c:return insert(c,'Trimmed narration','audio',result.getvalue())
    @app.post(P+'/montage',status_code=201)
    def make_montage(b:Montage):
        with db() as c:ensure(c);images=[asset(c,x,'image')['content'] for x in b.images];audio=asset(c,b.audio_id,'audio')['content'] if b.audio_id else None
        raw=native_job(lambda:montage(images,audio,b.ratio,b.seconds))
        with db() as c:return insert(c,'Image montage','video',raw)
    @app.post(P+'/snapshot',status_code=201)
    def snapshot(b:AssetAction):
        with db() as c:ensure(c);raw=asset(c,b.asset_id,'video')['content']
        def extract():
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/'clip.mp4';out=Path(d)/'frame.jpg';p.write_bytes(raw);probe(p);ff(['-protocol_whitelist','file,pipe','-f','mov','-i',str(p),'-frames:v','1','-vf','scale=960:960:force_original_aspect_ratio=decrease',str(out)]);return out.read_bytes()
        image=native_job(extract)
        with db() as c:return insert(c,'Video first frame','image',image)
    @app.post(P+'/narrate',status_code=201)
    def narrate(b:Narrate):
        with db() as c:ensure(c)
        def synth():
            exe='espeak-ng' if shutil.which('espeak-ng') else 'espeak'
            with tempfile.TemporaryDirectory() as d:
                out=Path(d)/'voice.wav';command(exe,['-v',b.language,'-s','155','-w',str(out),'--stdin'],20,b.text.encode('utf-8'));raw=out.read_bytes();audio_info(raw);return raw
        raw=native_job(synth)
        with db() as c:return insert(c,'Synthetic narration','audio',raw)
    @app.post(P+'/transcribe',status_code=201)
    def transcribe(b:Transcribe):
        with db() as c:ensure(c);raw=asset(c,b.asset_id,'audio')['content']
        personal()
        try:result=multimodal.transcribe(base64.b64encode(raw).decode(),b.language,timed=True);cues=[Cue.model_validate(x) for x in result['cues']]
        except (multimodal.MediaError,ValidationError) as e:raise HTTPException(422,'Audio or timed transcript is invalid.') from e
        except multimodal.SpeechBusy as e:raise HTTPException(409,str(e)) from e
        except Exception as e:raise HTTPException(503,'Local transcription unavailable. Install Whisper and check the audio.') from e
        if not cues:raise HTTPException(422,'No speech detected.')
        with db() as c:out=insert(c,'Automatic subtitles','subtitle',srt(cues))
        return {**out,'text':result['text'],'language':result['language']}
    @app.post(P+'/storyboards',status_code=201)
    async def board(b:Board):
        with db() as c:ensure(c)
        if b.duration<b.scenes:raise HTTPException(422,'Allow at least one second per scene.')
        try:
            output=await agents.model_call(ollama,b.model,'Return only JSON {"scenes":[{"visual":"...","narration":"...","image_prompt":"...","video_prompt":"..."}]}. Draft media prompts and narration only; do not claim to generate media. Use the requested narration language and exact scene count.',json.dumps({'goal':b.goal,'language':b.language,'ratio':b.ratio,'scenes':b.scenes,'duration_seconds':b.duration},ensure_ascii=False),True);draft=Draft.model_validate_json(output)
            if len(draft.scenes)!=b.scenes:raise ValueError()
        except (agents.WorkflowError,ValidationError,ValueError) as e:raise HTTPException(422,'Model did not return a valid storyboard. Try again with a local model.') from e
        record={'id':str(uuid.uuid4()),'goal':b.goal,'language':b.language,'ratio':b.ratio,'duration':b.duration,'scenes':[dict(s.model_dump(),start_ms=1000*b.duration*i//b.scenes,end_ms=1000*b.duration*(i+1)//b.scenes) for i,s in enumerate(draft.scenes)]}
        with db() as c:
            c.execute('BEGIN IMMEDIATE');ensure(c)
            if c.execute('SELECT count(*) FROM creative_boards').fetchone()[0]>=30:raise HTTPException(409,'Storyboard limit reached.')
            c.execute('INSERT INTO creative_boards(id,data) VALUES(?,?)',(record['id'],json.dumps(record,ensure_ascii=False)))
        return record
    @app.get(P+'/storyboards')
    def boards():
        with db() as c:return [json.loads(r['data']) for r in c.execute('SELECT data FROM creative_boards ORDER BY rowid DESC')]
    @app.delete(P+'/storyboards/{bid}')
    def delete_board(bid:str):
        with db() as c:
            if not c.execute('DELETE FROM creative_boards WHERE id=?',(bid,)).rowcount:raise HTTPException(404,'Storyboard not found.')
        return {'ok':True}
