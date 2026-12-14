"""Read-only local PyTorch capability probe. Does not install or train anything."""
import json
import platform
import os

def probe():
    result={'platform':platform.system(),'logical_cpu':os.cpu_count(),'torch':None,'cuda':False,'devices':[]}
    try:import torch
    except ImportError:return result|{'note':'Install optional training dependencies first.'}
    result['torch']=torch.__version__;result['cuda']=torch.cuda.is_available()
    if result['cuda']:
        for i in range(torch.cuda.device_count()):
            p=torch.cuda.get_device_properties(i);result['devices'].append({'index':i,'name':p.name,'vram_gib':round(p.total_memory/2**30,2)})
    return result|{'note':'Total device VRAM does not guarantee a model will fit.'}
if __name__=='__main__':print(json.dumps(probe(),indent=2))
