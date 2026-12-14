"""Local setup checks. Does not print environment values, tokens or user data."""
import argparse
import importlib.util
import json
import shutil
import sys
from urllib.request import build_opener, ProxyHandler
from release import VERSION


def diagnose():
    checks = [{'name':'Python 3.11+', 'ok':sys.version_info >= (3,11), 'required':True}]
    for module in ('fastapi','uvicorn','httpx','pypdf','docx','PIL'):
        checks.append({'name':module,'ok':importlib.util.find_spec(module) is not None,'required':True})
    for command in ('ffmpeg','espeak-ng'):
        checks.append({'name':command,'ok':shutil.which(command) is not None,'required':False})
    for module in ('cryptography','faster_whisper','playwright','tkinter'):
        checks.append({'name':module,'ok':importlib.util.find_spec(module) is not None,'required':False})
    models=[]; connected=False
    try:
        with build_opener(ProxyHandler({})).open('http://127.0.0.1:11434/api/tags',timeout=2) as response:
            data=json.loads(response.read(1024*1024))
            models=[m['name'] for m in data.get('models',[]) if isinstance(m,dict) and isinstance(m.get('name'),str) and 'cloud' not in m['name'].lower()]
            connected=True
    except (OSError,ValueError,TypeError,AttributeError):pass
    return {'version':VERSION,'checks':checks,'core_dependencies_ready':all(c['ok'] for c in checks if c['required']), 'local_ollama_reachable':connected,'local_models':models}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args()
    report=diagnose();print(json.dumps(report,indent=2));sys.exit(0 if report['core_dependencies_ready'] else 1)
