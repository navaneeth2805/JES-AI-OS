"""Create a chat and consume its NDJSON stream using a workspace API key.
Run after account-mode server startup and API-key creation. Local loopback only.
Set JES_CHAT_API_KEY through a trusted shell; never commit it.
"""
import os
import sys
import httpx

def main():
    key=os.getenv('JES_CHAT_API_KEY')
    if not key: raise SystemExit('Set JES_CHAT_API_KEY first.')
    prompt=input('Message: ').strip()
    if not prompt: raise SystemExit('Message required.')
    with httpx.Client(base_url='http://127.0.0.1:8765',headers={'Authorization':'Bearer '+key},timeout=180,trust_env=False) as client:
        response=client.post('/api/chats',json={});response.raise_for_status();cid=response.json()['id']
        with client.stream('POST',f'/api/chats/{cid}/generate',json={'content':prompt,'model':os.getenv('JES_CHAT_MODEL','qwen3:4b-instruct')}) as stream:
            stream.raise_for_status()
            import json
            for line in stream.iter_lines():
                if not line:continue
                event=json.loads(line)
                if event['type']=='token': print(event['text'],end='',flush=True)
                elif event['type'] in ('error','notice'): print('\n'+event['text'],file=sys.stderr)
                elif event['type']=='done': print('\nStatus: '+event['status'],file=sys.stderr)
if __name__=='__main__':main()
