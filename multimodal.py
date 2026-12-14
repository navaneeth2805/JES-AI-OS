"""Local-only media helpers. No audio is retained by this application."""
import base64
import binascii
import io
import os
import threading
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError

ROOT = Path(__file__).resolve().parent
SPEECH_DIR = Path(os.getenv('JES_WHISPER_DIR', str(ROOT / 'models' / 'whisper-base')))
_lock = threading.Lock()
_model = None

class MediaError(ValueError): pass
class SpeechUnavailable(RuntimeError): pass
class SpeechBusy(RuntimeError): pass

def decode(value, limit):
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise MediaError('Invalid base64 media.') from exc
    if not raw or len(raw) > limit:
        raise MediaError('Media is empty or exceeds the size limit.')
    return raw

def normalize_image(value):
    raw = decode(value, 4*1024*1024)
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or getattr(im,'is_animated',False):
                raise MediaError('Use a static JPEG, PNG or WebP image.')
            if im.width * im.height > 16_000_000:
                raise MediaError('Image exceeds 16 megapixels.')
            im = ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((1600,1600))
            out = io.BytesIO(); im.save(out, format='JPEG', quality=86)
            return base64.b64encode(out.getvalue()).decode('ascii')
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise MediaError('Invalid or unsupported image.') from exc

def speech_ready():
    from importlib.util import find_spec
    return find_spec('faster_whisper') is not None and all((SPEECH_DIR / x).is_file() for x in ('model.bin','config.json','tokenizer.json'))

def transcribe(value, language, timed=False):
    global _model
    raw = decode(value, 4*1024*1024)
    if not speech_ready(): raise SpeechUnavailable('Install the optional local speech model using setup-voice.cmd or the README.')
    if not _lock.acquire(blocking=False): raise SpeechBusy('Speech engine is busy.')
    try:
        import av
        import numpy as np
        from faster_whisper import WhisperModel
        # Bound decoded audio before inference, even for highly compressed input.
        samples=[]; total=0
        try:
            with av.open(io.BytesIO(raw)) as container:
                if not container.streams.audio: raise MediaError('No audio track.')
                resampler=av.AudioResampler(format='s16',layout='mono',rate=16000)
                for frame in container.decode(audio=0):
                    for output in resampler.resample(frame):
                        total+=output.samples
                        if total>16000*65: raise MediaError('Audio must be 65 seconds or shorter.')
                        samples.append(output.to_ndarray().flatten())
                for output in resampler.resample(None):
                    total+=output.samples
                    if total>16000*65: raise MediaError('Audio must be 65 seconds or shorter.')
                    samples.append(output.to_ndarray().flatten())
        except (av.FFmpegError, OSError, ValueError) as exc:
            if isinstance(exc, MediaError): raise
            raise MediaError('Invalid or unsupported audio recording.') from exc
        if not samples: raise MediaError('Empty audio recording.')
        audio=np.concatenate(samples).astype('float32')/32768.0
        if _model is None:
            _model=WhisperModel(str(SPEECH_DIR),device='cpu',compute_type='int8',local_files_only=True)
        segments, info=_model.transcribe(audio,language=None if language=='auto' else language,beam_size=1,vad_filter=True,condition_on_previous_text=False)
        segments=list(segments)
        result={'text':' '.join(s.text.strip() for s in segments).strip(),'language':info.language}
        if timed:
            cues=[];end=0
            for s in segments:
                start=max(end,round(s.start*1000));stop=min(60000,round(s.end*1000))
                if stop>start and s.text.strip():
                    cues.append({'start_ms':start,'end_ms':stop,'text':s.text.strip()[:500]});end=stop
            result['cues']=cues[:100]
        return result
    finally: _lock.release()
