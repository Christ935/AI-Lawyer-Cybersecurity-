import os
from types import SimpleNamespace as NS
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import store
from seed import seed

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('LEXLEB_DB',str(tmp_path/'test.sqlite3'))
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    monkeypatch.setenv('ENABLE_DENSE','0')
    store.encoder.cache_clear()
    with TestClient(app) as c:
        seed();yield c

def login(c,email='alice@example.test',password='AliceLab2026!'):
    r=c.post('/api/auth/login',json={'email':email,'password':password});assert r.status_code==200,r.text;return r.json()

def test_register_and_session(client):
    assert client.post('/api/auth/register',json={'email':'new@example.test','password':'Training123!'}).status_code==201
    u=login(client,'new@example.test','Training123!');assert u['role']=='user'
    assert client.get('/api/auth/me').json()['email']==u['email']
    assert client.post('/api/auth/logout').status_code==200

def test_conversation_and_persistence(client):
    login(client);cid=client.post('/api/conversations').json()['id']
    response=client.post('/api/chat',json={'message':'theft and evidence','conversation_id':cid});assert response.status_code==200,response.text
    assert response.json()['provider']=='evidence-only';assert response.json()['source_ids']
    assert len(client.get('/api/conversations/'+cid).json()['turns'])==2
    client.post('/api/auth/logout');login(client);assert client.get('/api/conversations').json()[0]['id']==cid
    assert client.delete('/api/conversations/'+cid).status_code==200

def test_document_workflow(client):
    login(client);r=client.post('/api/documents',files={'file':('training.txt',b'Synthetic contract: a unique emerald laptop receipt from fictional shop.')});assert r.status_code==201,r.text
    did=r.json()['id'];d=client.get('/api/documents/'+did).json();sid=d['chunks'][0]['id']
    assert client.get('/api/source/'+sid).json()['text'].startswith('Synthetic')
    hits=client.post('/api/documents/search',json={'query':'unique emerald laptop receipt'}).json();assert any(x['id']==sid for x in hits)
    assert client.delete('/api/documents/'+did).status_code==200
    assert not any(x['id']==did for x in client.get('/api/documents').json())

def test_accounts_and_shared_library(client):
    alice=login(client);cid=client.post('/api/conversations').json()['id'];assert any(d['owner']==alice['id'] for d in client.get('/api/documents').json())
    client.post('/api/auth/logout');bob=login(client,'bob@example.test','BobLab2026!');assert client.get('/api/conversations').json()==[]
    docs=client.get('/api/documents').json();assert all(d['owner']==bob['id'] or d['shared'] for d in docs)
    client.post('/api/auth/logout');login(client,'admin@example.test','AdminLab2026!');assert client.post('/api/documents',files={'file':('shared.md',b'Fictional shared handbook')},data={'shared':'true'}).status_code==201
    client.post('/api/auth/logout');login(client);assert any(d['title']=='shared.md' for d in client.get('/api/documents').json());assert client.get('/api/conversations').json()[0]['id']==cid

def test_original_ui_and_search(client):
    login(client);assert client.get('/').status_code==200
    assert 'The Chamber' in client.get('/').text
    assert client.get('/api/health').json()['records']=={'ahkam':1607,'mawad':151}
    r=client.post('/api/search',json={'query':'تزوير مستند'}).json();assert r['mawad'] and r['ahkam']
    assert client.get('/api/benchmark').json()['queries']==7
    assert client.get('/api/voice/status').status_code==200

def test_agent_native_loop_simulated(client,monkeypatch):
    import app.agent as agent
    import app.main as main
    import asyncio
    monkeypatch.setenv('GEMINI_API_KEY','simulated')
    alice=login(client)
    query='theft evidence'
    source=main.index().search(query,4,4)['mawad'][0]
    sid=source['id']
    quote=source['current_text'].strip().split()[0]
    class Gateway:
        model='simulated-gemini'
        def __init__(self):self.i=0
        def content(self,role,text):return (role,text)
        def tool_response(self,calls,results):return ('observations',results)
        async def close(self):pass
        async def generate(self,contents,system,names,force=None):
            self.i+=1
            if self.i==1:call=NS(name='retrieve_legal',args={'query':'theft evidence'})
            elif self.i==2:
                assert any(x['id']==sid for x in contents[-1][1][0]['sources']);call=NS(name='verify_citation',args={'source_id':sid,'quote':quote})
            elif self.i==3:
                assert contents[-1][1][0]['quote_matches'];call=NS(name='search_documents',args={'query':'fictional laptop receipt'})
            elif self.i==4:
                assert contents[-1][1][0]['sources'];return dict(content=('model','final'),calls=[],text=f'Fictional example [{sid}].',complete=True,usage={'input_tokens':4,'output_tokens':1})
            return dict(content=('model',call),calls=[call],text='',complete=True,usage={'input_tokens':4,'output_tokens':1})
    monkeypatch.setattr(agent,'GeminiGateway',Gateway)
    cid=client.post('/api/conversations').json()['id'];r=client.post('/api/chat',json={'message':'Analyze a fictional theft case','conversation_id':cid});assert r.status_code==200,r.text
    d=r.json();assert d['provider']=='gemini';assert [x['tool'] for x in d['trace']]==['retrieve_legal','verify_citation','search_documents'];assert d['source_ids']==[sid]
    assert client.get('/api/conversations/'+cid).json()['turns'][1]['trace']==d['trace']
