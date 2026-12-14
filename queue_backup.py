"""Offline queue-only backup/restore to a new file (same operation in either direction)."""
import argparse,sqlite3,os
from pathlib import Path
from contextlib import closing

def copy(source,destination):
    source=Path(source).resolve();destination=Path(destination).resolve()
    if not source.is_file() or source==destination:raise ValueError('Existing source and distinct destination required.')
    fd=os.open(destination,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    try:
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as a,closing(sqlite3.connect(destination)) as b:
            a.backup(b)
            if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Integrity check failed.')
            if not {'jobs','queue_pauses'} <= {r[0] for r in b.execute("SELECT name FROM sqlite_master WHERE type='table'")}:raise ValueError('Not a JES queue database.')
    except BaseException:destination.unlink(missing_ok=True);raise
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('destination');a=p.parse_args();copy(a.source,a.destination);print('Queue database copied and integrity checked.')
