"""Optional personal-mode worker. Start explicitly; Ctrl+C stops it."""
import time
import app
import autonomous
import tenancy
if __name__=='__main__':
    if tenancy.enabled():raise SystemExit('Personal-mode worker only; account workspaces use the manual due-check button.')
    print('JES static validation worker running. Ctrl+C to stop.',flush=True)
    try:
        while True:
            try:
                for i in autonomous.tick(app.db):print('Completed schedule',i,flush=True)
            except Exception as exc:print('Worker check failed:',type(exc).__name__,flush=True)
            time.sleep(15)
    except KeyboardInterrupt:pass
