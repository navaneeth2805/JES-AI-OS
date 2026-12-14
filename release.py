"""Public release metadata; no user data, secrets, or billing operations."""
from pathlib import Path
from fastapi.responses import FileResponse

VERSION = '2.1.0-rc.1'
PLANS = {'free': 100, 'pro': 250, 'team': 500, 'enterprise': 1000}
BLOCKERS = ['Independent security review and dependency audit', 'Live Ollama quality and concurrent inference benchmarks', 'Windows/macOS and signed Android/iOS qualification', 'HTTPS and Docker deployment verification', 'Active-data encryption policy and full recovery drills', 'Billing, legal/privacy review, and operational support']

def plan_limit(name):
    return PLANS.get(name, PLANS['free'])

def info():
    return {'name':'JES AI OS', 'version':VERSION, 'stage':'release candidate', 'public_launch_ready':False,
            'billing_enabled':False, 'plans':[{'id':k,'daily_workspace_writes':v} for k,v in PLANS.items()],
            'release_gates':BLOCKERS.copy()}

def install(app):
    @app.get('/product')
    def product():
        return FileResponse(Path(__file__).parent/'static'/'product.html')
    @app.get('/api/release')
    def release_info():
        return info()
