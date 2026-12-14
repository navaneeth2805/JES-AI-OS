"""Offline encrypted SQLite snapshot. Restores only to a new file; never overwrites."""
import argparse
import getpass
import hashlib
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC=b'JESBACKUP1\0'; LIMIT=128*1024*1024

def key(password,salt):
    if len(password)<12:raise ValueError('Use a backup passphrase of at least 12 characters.')
    return hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1,dklen=32)

def checked(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('SQLite integrity check failed.')

def write_new(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
    except BaseException:Path(path).unlink(missing_ok=True);raise

def encrypt(source,destination,password):
    source=Path(source).resolve();destination=Path(destination)
    if not source.is_file() or source.stat().st_size>LIMIT:raise ValueError('Source must be an existing SQLite file up to 128 MiB.')
    with tempfile.TemporaryDirectory() as temp:
        snap=Path(temp)/'snapshot.sqlite3'
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as a,closing(sqlite3.connect(snap)) as b:a.backup(b)
        checked(snap)
        if snap.stat().st_size>LIMIT:raise ValueError('Snapshot exceeds size limit.')
        salt=os.urandom(16);nonce=os.urandom(12);header=MAGIC+salt+nonce
        write_new(destination,header+AESGCM(key(password,salt)).encrypt(nonce,snap.read_bytes(),header))

def restore(source,destination,password):
    source=Path(source);destination=Path(destination)
    if source.stat().st_size>LIMIT+len(MAGIC)+44:raise ValueError('Backup exceeds size limit.')
    blob=source.read_bytes();n=len(MAGIC)
    if not blob.startswith(MAGIC) or len(blob)<n+44:raise ValueError('Invalid backup format.')
    header=blob[:n+28];data=AESGCM(key(password,blob[n:n+16])).decrypt(blob[n+16:n+28],blob[n+28:],header)
    with tempfile.TemporaryDirectory() as temp:
        snap=Path(temp)/'snapshot.sqlite3';snap.write_bytes(data);checked(snap)
    write_new(destination,data)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('operation',choices=['encrypt','restore']);p.add_argument('source');p.add_argument('destination');a=p.parse_args();pw=getpass.getpass('Backup passphrase: ')
    if a.operation=='encrypt' and pw!=getpass.getpass('Repeat passphrase: '):p.error('Passphrases do not match.')
    try:(encrypt if a.operation=='encrypt' else restore)(a.source,a.destination,pw)
    except Exception as exc:p.exit(1,'Backup operation failed: '+type(exc).__name__+'\n')
    print('Operation complete; SQLite integrity verified.')
