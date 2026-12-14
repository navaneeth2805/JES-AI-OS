"""Bounded local document extraction, memory and hybrid retrieval."""
import base64
import binascii
import io
import json
import math
import re
import sqlite3
import uuid
import zipfile
from collections import Counter
from pathlib import PurePath

import httpx
from fastapi import HTTPException

MAX_BYTES = 5 * 1024 * 1024
MAX_CHUNKS = 150
EMBED_MODEL = 'nomic-embed-text'
SCHEMA = '''
CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY, content TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, name TEXT NOT NULL, bytes INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, location TEXT NOT NULL, content TEXT NOT NULL, embedding TEXT);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);
CREATE TABLE IF NOT EXISTS message_sources(message_id INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE, data TEXT NOT NULL);
'''

def words(s):
    # Unicode letters/marks/numbers, including Malayalam combining marks.
    import unicodedata
    clean = ''.join(c if unicodedata.category(c)[0] in 'LMN' else ' ' for c in s.casefold())
    return [w for w in clean.split() if len(w)>1 and w not in {'the','a','an','is','of','to','in','and','what','how','for','this','it'}]

def lexical(query, value):
    q=set(words(query)); counts=Counter(words(value))
    return sum(1+math.log(counts[w]) for w in q if counts[w]) / max(1, math.sqrt(len(q)))

def extract(name, encoded):
    name = PurePath(name.replace('\\','/')).name.strip()
    if not name or len(name)>180: raise HTTPException(422,'Invalid file name.')
    try: raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error): raise HTTPException(422,'Invalid file data.')
    if not raw or len(raw)>MAX_BYTES: raise HTTPException(413,'File must be between 1 byte and 5 MiB.')
    ext=PurePath(name).suffix.lower(); sections=[]
    try:
        if ext in {'.txt','.md','.csv','.json'}:
            sections=[('Text',raw.decode('utf-8-sig'))]
        elif ext=='.pdf':
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(raw))
            if reader.is_encrypted: raise ValueError('Encrypted PDF')
            if len(reader.pages)>100: raise ValueError('PDF exceeds 100 pages')
            total=0
            for i,p in enumerate(reader.pages,1):
                text=p.extract_text() or ''; total+=len(text)
                if total>150000: raise ValueError('Extracted text exceeds 150,000 characters')
                sections.append((f'Page {i}',text))
        elif ext=='.docx':
            from docx import Document
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                entries=z.infolist()
                if len(entries)>2000 or sum(x.file_size for x in entries)>25*1024*1024: raise ValueError('Expanded DOCX too large')
            d=Document(io.BytesIO(raw))
            sections=[('Document text','\n'.join(p.text for p in d.paragraphs))]
            for i,t in enumerate(d.tables,1): sections.append((f'Table {i}','\n'.join(' | '.join(c.text for c in r.cells) for r in t.rows)))
        else: raise HTTPException(415,'Supported: PDF, DOCX, TXT, Markdown, CSV and JSON.')
    except HTTPException: raise
    except Exception as e: raise HTTPException(422,'Unable to extract text. Check file format, size, encryption or encoding.') from e
    if sum(len(t) for _,t in sections)>150000: raise HTTPException(413,'Extracted text exceeds 150,000 characters.')
    chunks=[]
    for loc,text in sections:
        text=re.sub(r'\s+',' ',text).strip()
        if not text: continue
        start=0
        while start<len(text):
            end=min(start+1000,len(text))
            if end<len(text):
                split=text.rfind(' ',start+650,end)
                if split>start: end=split
            chunks.append((loc,text[start:end].strip()))
            if end==len(text): break
            start=end-120
    if not chunks: raise HTTPException(422,'No extractable text. Scanned PDFs need OCR before upload.')
    if len(chunks)>MAX_CHUNKS: raise HTTPException(413,'Document exceeds 150 text chunks; split it into smaller files.')
    return name,len(raw),chunks

async def embed(base, texts):
    async with httpx.AsyncClient(timeout=httpx.Timeout(90,connect=3),trust_env=False) as c:
        # Ollama /api/embed only uses the named local model; no auto-pull.
        r=await c.post(base+'/api/embed',json={'model':EMBED_MODEL,'input':texts,'truncate':True});r.raise_for_status()
        vectors=r.json()['embeddings']
        if len(vectors)!=len(texts): raise ValueError('Embedding count mismatch')
        normalized=[]
        for v in vectors:
            if not isinstance(v,list) or not 1<=len(v)<=4096: raise ValueError('Invalid vector')
            norm=math.sqrt(sum(float(x)**2 for x in v))
            if not math.isfinite(norm) or norm==0: raise ValueError('Invalid vector')
            normalized.append([float(x)/norm for x in v])
        if len({len(v) for v in normalized})!=1: raise ValueError('Vector dimensions differ')
        return normalized

def rank(rows, query, vector=None, limit=5):
    scored=[]
    for r in rows:
        lex=lexical(query,r['name']+' '+r['content']); sem=None
        if vector is not None and r['embedding']:
            stored=json.loads(r['embedding'])
            if len(stored)==len(vector): sem=sum(a*b for a,b in zip(vector,stored))
        score=(lex/(1+lex))*.65 + max(0,sem or 0)*.35
        if lex>0 or (sem is not None and sem>=.35): scored.append((score,r['id'],r))
    scored.sort(key=lambda x:(-x[0],x[1]))
    return [{'label':f'S{i}','document_id':r['document_id'],'name':r['name'],'location':r['location'],'excerpt':r['content']} for i,(_,__,r) in enumerate(scored[:limit],1)]

def candidates(con, document_ids=None):
    sql='SELECT chunks.*,documents.name FROM chunks JOIN documents ON documents.id=chunks.document_id'
    if document_ids:
        sql+=' WHERE document_id IN ('+','.join('?' for _ in document_ids)+')'
    return [dict(r) for r in con.execute(sql,document_ids or [])]
