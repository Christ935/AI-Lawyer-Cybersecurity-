"""Local persistence, sessions, and document vectors. Single-process lab application."""
from __future__ import annotations
import os, sqlite3, secrets, hashlib, hmac, time, json, uuid
from contextlib import contextmanager
from pathlib import Path
from functools import lru_cache
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer
from .retrieval import ROOT, normalize

@contextmanager
def db():
    path=Path(os.getenv('LEXLEB_DB') or ROOT/'instance'/'lexleb.sqlite3')
    path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=20); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        with c: yield c
    finally: c.close()

def init():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('user','admin')));
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY,owner TEXT REFERENCES users(id) ON DELETE CASCADE,title TEXT NOT NULL,created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,conversation TEXT REFERENCES conversations(id) ON DELETE CASCADE,role TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,owner TEXT REFERENCES users(id) ON DELETE CASCADE,title TEXT NOT NULL,shared INTEGER NOT NULL DEFAULT 0,created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS chunks(id TEXT PRIMARY KEY,document TEXT REFERENCES documents(id) ON DELETE CASCADE,text TEXT NOT NULL,embedding BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        ''')

def password_hash(password,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

def verify(password,stored):
    return hmac.compare_digest(password_hash(password,stored.split(':')[0]),stored)

def new_user(email,password,role='user'):
    uid=uuid.uuid4().hex
    with db() as c: c.execute('INSERT INTO users VALUES(?,?,?,?)',(uid,email.lower().strip(),password_hash(password),role))
    return {'id':uid,'email':email.lower().strip(),'role':role}

def login(email,password):
    with db() as c:
        row=c.execute('SELECT * FROM users WHERE email=?',(email.lower().strip(),)).fetchone()
        if not row or not verify(password,row['password']): return None
        token=secrets.token_urlsafe(32)
        c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),))
        c.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(token),row['id'],time.time()+86400))
    return token

def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def user_for(token):
    if not token:return None
    with db() as c:
        row=c.execute('SELECT users.id,email,role FROM sessions JOIN users ON users.id=sessions.user_id WHERE token=? AND expires>?',(digest(token),time.time())).fetchone()
    return dict(row) if row else None

def logout(token):
    if token:
        with db() as c:c.execute('DELETE FROM sessions WHERE token=?',(digest(token),))

def new_conversation(owner,title='New conversation'):
    cid=uuid.uuid4().hex
    with db() as c:c.execute('INSERT INTO conversations VALUES(?,?,?,?)',(cid,owner,title,time.time()))
    return cid

def conversations(owner):
    with db() as c:return [dict(r) for r in c.execute('SELECT id,title,created FROM conversations WHERE owner=? ORDER BY created DESC',(owner,))]

def owned(owner,cid):
    with db() as c:return c.execute('SELECT 1 FROM conversations WHERE owner=? AND id=?',(owner,cid)).fetchone() is not None

def history(owner,cid):
    with db() as c:return [json.loads(r['payload']) for r in c.execute('SELECT payload FROM messages JOIN conversations ON conversations.id=messages.conversation WHERE owner=? AND conversation=? ORDER BY messages.id',(owner,cid))]

def save_exchange(owner,cid,message,reply):
    with db() as c:
        if not c.execute('SELECT 1 FROM conversations WHERE id=? AND owner=?',(cid,owner)).fetchone():raise ValueError('Conversation unavailable')
        c.execute('UPDATE conversations SET title=? WHERE id=? AND title=?',(message[:70],cid,'New conversation'))
        for obj in [{'role':'user','content':message},reply]:c.execute('INSERT INTO messages(conversation,role,payload) VALUES(?,?,?)',(cid,obj['role'],json.dumps(obj,ensure_ascii=False)))

@lru_cache(maxsize=1)
def encoder():
    if os.getenv('ENABLE_DENSE','0')=='1':
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(os.getenv('EMBEDDING_MODEL','sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'))
    return HashingVectorizer(n_features=2048,alternate_sign=False,norm='l2',analyzer='char_wb',ngram_range=(3,5),preprocessor=normalize)

def embedding_id(): return os.getenv('EMBEDDING_MODEL','sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2') if os.getenv('ENABLE_DENSE')=='1' else 'hash-char-2048-v1'

def embed(texts):
    enc=encoder()
    values=enc.transform(texts).toarray() if isinstance(enc,HashingVectorizer) else enc.encode(texts,normalize_embeddings=True)
    return np.asarray(values,dtype='<f4')

def add_document(owner,title,text,shared=False):
    did=uuid.uuid4().hex
    text=text.strip(); chunks=[text[i:i+1200] for i in range(0,len(text),1000)]
    if not chunks:raise ValueError('No extractable text')
    vectors=embed(chunks)
    with db() as c:
        old=c.execute("SELECT value FROM settings WHERE key='embedding'").fetchone()
        if old and old['value']!=embedding_id():raise ValueError('Embedding configuration changed; use a fresh instance or reindex.')
        c.execute("INSERT OR IGNORE INTO settings VALUES('embedding',?)",(embedding_id(),))
        c.execute('INSERT INTO documents VALUES(?,?,?,?,?)',(did,owner,title,int(shared),time.time()))
        c.executemany('INSERT INTO chunks VALUES(?,?,?,?)',[(f'doc-{did}-{i+1}',did,t,v.tobytes()) for i,(t,v) in enumerate(zip(chunks,vectors))])
    return did

def list_documents(owner):
    with db() as c:return [dict(r) for r in c.execute('SELECT id,title,owner,shared,created,(SELECT count(*) FROM chunks WHERE document=documents.id) AS chunks FROM documents WHERE owner=? OR shared=1 ORDER BY created DESC',(owner,))]

def delete_document(owner,did):
    with db() as c:return c.execute('DELETE FROM documents WHERE id=? AND owner=?',(did,owner)).rowcount>0

def source(owner,sid):
    with db() as c:
        row=c.execute('SELECT chunks.id,text,title,document,shared FROM chunks JOIN documents ON documents.id=chunks.document WHERE chunks.id=? AND (owner=? OR shared=1)',(sid,owner)).fetchone()
    return dict(row,kind='document') if row else None

def search_vectors(owner,query,k=5):
    q=embed([query])[0]
    if not np.linalg.norm(q):return []
    with db() as c:
        old=c.execute("SELECT value FROM settings WHERE key='embedding'").fetchone()
        if old and old['value']!=embedding_id():raise ValueError('Embedding configuration changed; use a fresh instance.')
        rows=c.execute('SELECT chunks.id,text,title,document,shared,embedding FROM chunks JOIN documents ON documents.id=chunks.document WHERE owner=? OR shared=1',(owner,)).fetchall()
        # sqlite-vec provides cosine distance over persisted float32 vectors. Exact NumPy fallback for offline environments.
        try:
            import sqlite_vec
            c.enable_load_extension(True); sqlite_vec.load(c); c.enable_load_extension(False)
            score=lambda row: 1-float(c.execute('SELECT vec_distance_cosine(?,?)',(row['embedding'],q.tobytes())).fetchone()[0])
        except (ImportError,sqlite3.Error,AttributeError,OSError):
            score=lambda row: float(np.frombuffer(row['embedding'],dtype='<f4')@q)
        ranked=[]
        for row in rows:
            s=score(row)
            if s>0.01:ranked.append(dict(id=row['id'],kind='document',title=row['title'],text=row['text'],document=row['document'],shared=row['shared'],score=round(s,4)))
    return sorted(ranked,key=lambda r:-r['score'])[:k]
