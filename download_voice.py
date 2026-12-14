"""Explicit online setup step; never called by the chat server."""
from huggingface_hub import snapshot_download
from multimodal import SPEECH_DIR
snapshot_download('Systran/faster-whisper-base',local_dir=str(SPEECH_DIR))
print('Local multilingual speech model installed:', SPEECH_DIR)
