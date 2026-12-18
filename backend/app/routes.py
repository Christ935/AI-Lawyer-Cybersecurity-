from __future__ import annotations
import io, sqlite3, logging
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File, Form
from pydantic import BaseModel, Field
from . import store

router=APIRouter(prefix='/api'); log=logging.getLogger('lexleb')
COOKIE='lexleb_cyber_session'
class Credentials(BaseModel):
    email:str=Field(min_length=5,max_length=254,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password:str=Field(min_length=8,max_length=128)

def current_user(request:Request):
    user=store.user_for(request.cookies.get(COOKIE))
    if not user:raise HTTPException(401,'Sign in first')
    return user

def require_conversation(user,cid):
    if not store.owned(user['id'],cid):raise HTTPException(404,'Conversation not found')

@router.post('/auth/register',status_code=201)
def register(payload:Credentials):
    try: return store.new_user(payload.email,payload.password)
    except sqlite3.IntegrityError:raise HTTPException(409,'Account already exists')

@router.post('/auth/login')
def login(payload:Credentials,response:Response):
    token=store.login(payload.email,payload.password)
    if not token:raise HTTPException(401,'Invalid credentials')
    response.set_cookie(COOKIE,token,httponly=True,samesite='lax',max_age=86400,path='/')
    user=store.user_for(token);log.info('login user=%s',user['id']);return user

@router.post('/auth/logout')
def logout(request:Request,response:Response):
    store.logout(request.cookies.get(COOKIE));response.delete_cookie(COOKIE,path='/');return {'ok':True}

@router.get('/auth/me')
def me(user=Depends(current_user)):return user

@router.get('/conversations')
def list_chats(user=Depends(current_user)):return store.conversations(user['id'])

@router.post('/conversations',status_code=201)
def create_chat(user=Depends(current_user)):return {'id':store.new_conversation(user['id'])}

@router.get('/conversations/{cid}')
def get_chat(cid:str,user=Depends(current_user)):
    require_conversation(user,cid);return {'id':cid,'turns':store.history(user['id'],cid)}

@router.delete('/conversations/{cid}')
def delete_chat(cid:str,user=Depends(current_user)):
    require_conversation(user,cid)
    with store.db() as c:c.execute('DELETE FROM conversations WHERE id=? AND owner=?',(cid,user['id']))
    return {'ok':True}

@router.get('/documents')
def documents(user=Depends(current_user)):return store.list_documents(user['id'])

@router.post('/documents',status_code=201)
def upload(file:UploadFile=File(...),shared:bool=Form(False),user=Depends(current_user)):
    if shared and user['role']!='admin':raise HTTPException(403,'Only administrators can publish shared documents')
    title=Path(file.filename or 'document').name[:200]; suffix=Path(title).suffix.lower(); body=file.file.read(5*1024*1024+1)
    if len(body)>5*1024*1024:raise HTTPException(413,'Maximum file size is 5 MB')
    try:
        if suffix=='.pdf':
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(body));text='\n\n'.join(p.extract_text() or '' for p in reader.pages[:100])
        elif suffix in ('.txt','.md'):text=body.decode('utf-8-sig')
        else:raise HTTPException(415,'Use PDF, TXT or MD')
    except HTTPException:raise
    except Exception:raise HTTPException(422,'Document could not be read')
    if not text.strip():raise HTTPException(422,'No extractable text (scanned PDFs need OCR first)')
    if len(text)>250000:raise HTTPException(413,'Extracted text exceeds 250,000 characters')
    try:did=store.add_document(user['id'],title,text,shared)
    except ValueError as exc:raise HTTPException(422,str(exc))
    log.info('indexed document=%s owner=%s shared=%s',did,user['id'],shared);return {'id':did,'title':title}

@router.get('/documents/{did}')
def document(did:str,user=Depends(current_user)):
    with store.db() as c:
        doc=c.execute('SELECT * FROM documents WHERE id=? AND (owner=? OR shared=1)',(did,user['id'])).fetchone()
        if not doc:raise HTTPException(404,'Document not found')
        chunks=[dict(r) for r in c.execute('SELECT id,text FROM chunks WHERE document=? ORDER BY rowid',(did,))]
    return {**dict(doc),'chunks':chunks}

@router.delete('/documents/{did}')
def delete_doc(did:str,user=Depends(current_user)):
    if not store.delete_document(user['id'],did):raise HTTPException(404,'Owned document not found')
    log.info('deleted document=%s owner=%s',did,user['id']);return {'ok':True}

class VectorQuery(BaseModel):query:str=Field(min_length=2,max_length=5000)
@router.post('/documents/search')
def vector_search(payload:VectorQuery,user=Depends(current_user)):return store.search_vectors(user['id'],payload.query)
