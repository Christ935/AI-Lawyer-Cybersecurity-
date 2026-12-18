"""LexLeb FastAPI service. All user-provided data stays local except prompts sent to Gemini when enabled."""
from __future__ import annotations

import asyncio
import os
import tempfile
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .agent import run_agent
from . import store
from .routes import router, current_user, require_conversation
from fastapi import Depends
import logging
from contextlib import asynccontextmanager
from .voice_natural import status as voice_status, synthesize as synthesize_voice, warm_up as warm_voice_engine
from fastapi.responses import Response
from .retrieval import LegalIndex, ROOT

load_dotenv(ROOT / '.env')
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
@asynccontextmanager
async def lifespan(app):
    store.init()
    yield
app = FastAPI(lifespan=lifespan,title="LexLeb API", version="2.0.0", description="Lebanese legal research course baseline with synthetic case files")
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173','http://127.0.0.1:5173',
                                                    'http://localhost:8000','http://127.0.0.1:8000','http://localhost:8001','http://127.0.0.1:8001'],
                   allow_credentials=True, allow_methods=['*'], allow_headers=['*'])


app.include_router(router)

@lru_cache(maxsize=1)
def index() -> LegalIndex:
    return LegalIndex()


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=6000)
    mawad_k: int = Field(default=5, ge=1, le=10)
    ahkam_k: int = Field(default=5, ge=1, le=10)


class HistoryTurn(BaseModel):
    role: str
    content: str


class InvestigationRequest(SearchRequest):
    mode: str = Field(default='neutral', pattern=r'^(neutral|defense|prosecution|debate)$')
    history: list[HistoryTurn] = Field(default_factory=list, max_length=10)


def serialize_source(r: dict, full: bool = False) -> dict:
    out = {k: v for k, v in r.items() if k in ('id','kind','score','law_name','article_number',
            'start_date','article_url','ruling_number','ruling_year','ruling_date','court_name',
            'clean_keywords','page','excel_row')}
    if r.get('kind') == 'mawad' or r['id'].startswith('mawad'):
        out['snippet'] = r.get('current_text', r.get('full_text',''))[:550]
        if full:
            out['text'] = r.get('full_text','')
            out['current_excerpt'] = r.get('current_text', '')
    else:
        out['snippet'] = r.get('clean_text','')[:550]
        if full:
            out['text'] = r.get('clean_text','')
    return out


def serialize_results(results: dict) -> dict:
    return {"mawad": [serialize_source(r) for r in results['mawad']],
            "ahkam": [serialize_source(r) for r in results['ahkam']],
            "links": results['links']}


@app.get('/api/health')
def health():
    idx=index()
    return {"ok": True, "gemini_configured": bool(os.getenv('GEMINI_API_KEY')),
            "records": {"ahkam": len(idx.ahkam.rows), "mawad": len(idx.mawad.rows)},
            "retrieval":"hybrid dense + lexical" if idx.dense is not None else "local lexical TF-IDF (optional dense embeddings)",
            "privacy_note":"Gemini requests transmit synthetic case text and retrieved snippets to Google when configured.", "model":os.getenv("GEMINI_MODEL","gemini-3.8-flash"), "synthetic":False, "synthetic_case_data_only":True, "online_research":os.getenv("WEB_RESEARCH","off")!="off"}


@app.get('/api/stats')
def stats():
    return index().stats()


@app.get('/api/benchmark')
def benchmark():
    # Small, handcrafted retrieval regression set, not a legal-accuracy metric.
    from evaluate import QUESTIONS
    idx=index()
    output=[]
    for item in QUESTIONS:
        expected=set(item['expected_articles'])
        baseline={r['article_number'] for r in idx.mawad.search(item['query'],5)}
        enhanced={r['article_number'] for r in idx.search(item['query'],5,5)['mawad']}
        output.append({'query':item['query'],
                       'baseline_recall_at_5':round(len(expected&baseline)/len(expected),3),
                       'enhanced_recall_at_5':round(len(expected&enhanced)/len(expected),3)})
    return {'queries':len(output),
            'baseline_recall_at_5':round(sum(x['baseline_recall_at_5'] for x in output)/len(output),3),
            'enhanced_recall_at_5':round(sum(x['enhanced_recall_at_5'] for x in output)/len(output),3),
            'examples':output,
            'warning':'Seven curated retrieval prompts with article-number references; not legal accuracy or independent validation.'}


@app.get('/api/examples')
def examples():
    return [
        {"label":"Forgery & disputed documents", "query":"A person allegedly used a forged property power of attorney without knowing it was fake. What legal articles and similar rulings should be reviewed?"},
        {"label":"Theft with a weapon", "query":"شخص متهم بالسرقة تحت التهديد بالسلاح لكن لا يوجد شهود مباشرون. ما المواد والأحكام التي قد تكون ذات صلة؟"},
        {"label":"Fraudulent property sale", "query":"A seller is accused of using deceptive claims to sell property they had no right to transfer. Explore relevant fraud articles and similar criminal court decisions."},
        {"label":"Counterfeit currency", "query":"اتهم شخص بحيازة أوراق نقدية مزورة ولكن لم يثبت أنه قام بتزويرها أو كان يعلم أنها مزورة. ما المراجع الممكنة؟"},
    ]


@app.post('/api/search')
def search(payload: SearchRequest, user=Depends(current_user)):
    return serialize_results(index().search(payload.query, payload.mawad_k, payload.ahkam_k))


@app.post('/api/investigate')
async def analyze(payload: InvestigationRequest, user=Depends(current_user)):
    try:
        generated=await run_agent(payload.query,[t.model_dump() for t in payload.history],index(),user['id'],mode=payload.mode)
    except Exception as exc:
        logging.getLogger('lexleb').warning('investigate failed: %s',type(exc).__name__)
        raise HTTPException(502,'Gemini investigation failed; check configuration and connectivity.')
    results=generated.pop('evidence');results['links']=index().link_sources(results['mawad'],results['ahkam'])
    return {**generated,**serialize_results(results),'documents':results['documents'],'mode':payload.mode,'disclaimer':'Historical legal research with synthetic case files; not legal advice.'}

@app.get('/api/source/{source_id}')
def source(source_id: str,user=Depends(current_user)):
    if source_id.startswith('doc-'):
        doc=store.source(user['id'],source_id)
        if doc:return doc
    else:
        doc=index().source(source_id)
        if doc:return serialize_source(doc,full=True)
    raise HTTPException(404,'Source not found')

@app.post('/api/transcribe')
async def transcribe(file: UploadFile = File(...),user=Depends(current_user)):
    """Optional fully-local Whisper. First use downloads the selected model unless cached."""
    limit = 12 * 1024 * 1024
    body = await file.read(limit + 1)
    if len(body) > limit:
        raise HTTPException(status_code=413, detail='Audio file exceeds 12 MB')
    if not body:
        raise HTTPException(status_code=400, detail='Empty audio upload')
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise HTTPException(status_code=503, detail='Local Whisper not installed. Use the browser speech recognition fallback, or install backend/requirements-voice.txt.')
    if not hasattr(app.state, 'whisper_model'):
        try:
            app.state.whisper_model = await asyncio.to_thread(
                WhisperModel, os.getenv('WHISPER_MODEL','base'), device='cpu', compute_type='int8')
        except Exception:
            raise HTTPException(status_code=503, detail='Whisper model could not be loaded. It may need a first-run download.')
    with tempfile.NamedTemporaryFile(suffix=Path(file.filename or 'audio.webm').suffix or '.webm', delete=False) as temp:
        temp.write(body)
        audio_path=temp.name
    try:
        def run():
            segments, _ = app.state.whisper_model.transcribe(audio_path, beam_size=3, vad_filter=True)
            return ' '.join(x.text.strip() for x in segments).strip()
        transcript = await asyncio.to_thread(run)
        return {"text": transcript, "engine":"faster-whisper-local"}
    finally:
        Path(audio_path).unlink(missing_ok=True)


# Simpler conversational interface: existing /api/investigate remains for backward compatibility.
class ChatRequest(BaseModel):
    message: str = Field(min_length=2, max_length=5000)
    conversation_id: str
    research: str = Field(default="off", pattern=r"^(auto|off|always)$")

@app.post('/api/chat')
async def chat(payload: ChatRequest,user=Depends(current_user)):
    require_conversation(user,payload.conversation_id)
    history=store.history(user['id'],payload.conversation_id)
    try:
        result=await run_agent(payload.message,history,index(),user['id'],payload.research)
    except Exception as exc:
        logging.getLogger('lexleb').warning('chat failed: %s',type(exc).__name__)
        raise HTTPException(502,'Gemini conversation failed; check API key, model, billing and connection.')
    result.pop('evidence',None)
    result.update(source_ids=result.get('citations_used',[]),disclaimer='Historical legal research with synthetic case files. Not legal advice. Online sources, if any, are separate.')
    reply={'role':'assistant','content':result['answer'],'spoken':result['spoken_answer'],'source_ids':result['source_ids'],'external_sources':result['external_sources'],'usage':result['usage'],'model':result['model'],'trace':result['trace'],'disclaimer':result['disclaimer']}
    store.save_exchange(user['id'],payload.conversation_id,payload.message,reply)
    logging.getLogger('lexleb').info('chat owner=%s conversation=%s tools=%s provider=%s',user['id'],payload.conversation_id,len(result['trace']),result['provider'])
    return result

@app.get('/api/voice/status')
def voice_health():
    return voice_status()


@app.get('/api/voice/warm')
async def warm_voice(user=Depends(current_user)):
    """Load the local ONNX voice once in background so the first utterance starts sooner."""
    if not voice_status()['available']:
        return {'ok': False}
    try:
        await warm_voice_engine()
        return {'ok': True}
    except Exception:
        return {'ok': False}


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1,max_length=480)
    voice: str = Field(default='am_michael')


@app.post('/api/voice/speak')
async def voice_speak(payload: SpeechRequest,user=Depends(current_user)):
    sound = await synthesize_voice(payload.text,payload.voice)
    return Response(content=sound,media_type='audio/wav',headers={'Cache-Control':'no-store'})


# Packaged release can serve built Vite assets via port 8000. In development, run Vite separately.
_frontend = ROOT / 'frontend'
if (_frontend / 'index.html').is_file():
    from fastapi.staticfiles import StaticFiles
    app.mount('/', StaticFiles(directory=str(_frontend), html=True), name='frontend')
