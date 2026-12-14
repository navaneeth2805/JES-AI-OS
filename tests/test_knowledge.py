import base64, io, json, sqlite3
import httpx
from docx import Document
from pypdf import PdfWriter
from test_app import client, mock_ollama, new, ask
import app as jes
import knowledge as k

def upload(c,name,raw):
    return c.post('/api/documents',json={'name':name,'data':base64.b64encode(raw).decode()})

def search(c,q,**kw):return c.post('/api/knowledge/search',json={'query':q,**kw}).json()

def test_memory_crud_and_opt_in(client,mock_ollama):
    m=client.post('/api/memories',json={'content':'Explain in Malayalam'}).json(); assert client.get('/api/memories').json()[0]['content']=='Explain in Malayalam'
    assert client.patch('/api/memories/'+m['id'],json={'content':'Prefer short Malayalam answers'}).status_code==200
    cid=new(client);ask(client,cid);assert 'Prefer short' not in mock_ollama['requests'][-1].content.decode()
    r=client.post(f'/api/chats/{cid}/generate',json={'content':'Next','model':'qwen3:4b-instruct','use_memory':True});assert r.status_code==200
    assert 'Prefer short Malayalam answers' in mock_ollama['requests'][-1].content.decode()
    assert client.delete('/api/memories/'+m['id']).status_code==200
    assert not client.get('/api/memories').json()

def test_document_keyword_and_scope(client):
    d=upload(client,'../../notes.txt',b'Neural networks use gradient descent.').json(); e=upload(client,'other.md',b'Neural networks use activation functions.').json()
    assert d['name']=='notes.txt'
    assert len(search(client,'neural networks')['sources'])==2
    assert [x['document_id'] for x in search(client,'neural',document_ids=[e['id']])['sources']]==[e['id']]
    assert client.delete('/api/documents/'+d['id']).status_code==200
    assert not search(client,'gradient descent')['sources']

def test_docx_and_pdf_validation(client):
    doc=Document();doc.add_paragraph('Kerala rainfall data');b=io.BytesIO();doc.save(b)
    assert upload(client,'notes.docx',b.getvalue()).status_code==201
    assert search(client,'rainfall')['sources'][0]['location']=='Document text'
    p=PdfWriter();p.add_blank_page(width=200,height=200);b=io.BytesIO();p.write(b)
    assert upload(client,'scan.pdf',b.getvalue()).status_code==422
    # Construct a small text PDF without a report generation dependency.
    from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject
    p=PdfWriter();page=p.add_blank_page(width=200,height=200)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):p._add_object(font)})})
    stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 10 100 Td (Solar energy) Tj ET');page[NameObject('/Contents')]=p._add_object(stream)
    b=io.BytesIO();p.write(b);assert upload(client,'solar.pdf',b.getvalue()).status_code==201
    assert search(client,'solar')['sources'][0]['location']=='Page 1'

def test_invalid_files(client):
    assert upload(client,'bad.exe',b'abc').status_code==415
    assert upload(client,'bad.pdf',b'bad').status_code==422
    assert upload(client,'empty.txt',b'  ').status_code==422
    assert client.post('/api/documents',json={'name':'a.txt','data':'!!!'}).status_code==422
    assert client.post('/api/memories',json={'content':'  '}).status_code==422

def test_rag_sources_saved(client,mock_ollama):
    d=upload(client,'notes.txt',b'JES uses a fictional example called blue comet.').json();cid=new(client)
    ask(client,cid,'blue comet');assert b'fictional example' not in mock_ollama['requests'][-1].content
    r=client.post(f'/api/chats/{cid}/generate',json={'content':'blue comet','model':'qwen3:4b-instruct','use_knowledge':True});events=[json.loads(l) for l in r.text.splitlines()]
    assert events[0]['type']=='sources' and events[0]['sources'][0]['label']=='S1'
    assert 'fictional example' in mock_ollama['requests'][-1].content.decode()
    saved=client.get('/api/chats/'+cid).json()['messages'][-1]['sources'];assert saved[0]['document_id']==d['id']
    client.delete('/api/documents/'+d['id']);assert client.get('/api/chats/'+cid).json()['messages'][-1]['sources']==saved

def test_hybrid_and_fallback(client,monkeypatch):
    d=upload(client,'travel.txt',b'Automobile transport').json()
    async def fake(base,texts):return [[1.0,0.0] for _ in texts]
    monkeypatch.setattr(k,'embed',fake)
    assert client.post('/api/documents/'+d['id']+'/embed',json={}).status_code==200
    assert client.get('/api/documents').json()[0]['embedded']==1
    res=search(client,'car',semantic=True);assert res['mode']=='hybrid' and res['sources'][0]['document_id']==d['id']
    async def bad(base,texts):raise httpx.ConnectError('offline')
    monkeypatch.setattr(k,'embed',bad)
    res=search(client,'automobile',semantic=True);assert res['mode']=='keyword' and res['warning'] and res['sources']

def test_embedding_api(monkeypatch):
    import asyncio
    original=httpx.AsyncClient
    def handle(req):
        assert req.url.path=='/api/embed';assert json.loads(req.content)['model']=='nomic-embed-text'
        return httpx.Response(200,json={'embeddings':[[3,4]]})
    monkeypatch.setattr(k.httpx,'AsyncClient',lambda **kw:original(transport=httpx.MockTransport(handle),**kw))
    assert asyncio.run(k.embed('http://127.0.0.1:11434',['hi']))==[[.6,.8]]

def test_migration(client):
    with sqlite3.connect(jes.DB) as c:
        c.executescript("CREATE TABLE chats(id TEXT PRIMARY KEY,title TEXT NOT NULL,updated TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE messages(id INTEGER PRIMARY KEY, chat_id TEXT REFERENCES chats(id) ON DELETE CASCADE, role TEXT NOT NULL, content TEXT NOT NULL, model TEXT, status TEXT DEFAULT 'complete');INSERT INTO chats(id,title) VALUES('old','Old chat');INSERT INTO messages(chat_id,role,content) VALUES('old','user','Keep this');")
    assert client.get('/api/chats/old').json()['messages'][0]['content']=='Keep this'
    assert client.get('/api/documents').json()==[]

def test_malayalam_search(client):
    assert upload(client,'ml.txt','കേരളം മഴ കാലാവസ്ഥ'.encode()).status_code==201
    assert search(client,'കാലാവസ്ഥ')['sources']
