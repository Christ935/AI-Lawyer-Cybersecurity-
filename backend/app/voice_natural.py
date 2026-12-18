"""Optional local high quality speech. Requires a local Kokoro model; no paid API."""
from __future__ import annotations
import asyncio
import io
import logging
import time
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

from .retrieval import ROOT

_log = logging.getLogger('lexleb.voice')

MODEL_DIR = ROOT / 'models'
MODEL_PATH = MODEL_DIR / 'kokoro-v1.0.int8.onnx'
VOICES_PATH = MODEL_DIR / 'voices-v1.0.bin'


def status() -> dict:
    import importlib.util
    installed = importlib.util.find_spec('kokoro_onnx') is not None and importlib.util.find_spec('soundfile') is not None
    files = MODEL_PATH.is_file() and VOICES_PATH.is_file()
    return {'available':bool(installed and files),'dependencies_installed':bool(installed),
            'model_files_found':bool(files),
            'message':'Local natural voice ready.' if installed and files else 'Optional natural voice needs Kokoro dependencies and model files; see README.md.'}


@lru_cache(maxsize=1)
def get_engine():
    from kokoro_onnx import Kokoro
    return Kokoro(str(MODEL_PATH), str(VOICES_PATH))


@lru_cache(maxsize=32)
def _render_cached(text: str, voice: str) -> bytes:
    import soundfile as sf
    started = time.perf_counter()
    audio, sample_rate = get_engine().create(text, voice=voice, speed=1.0, lang='en-us')
    output = io.BytesIO()
    sf.write(output, audio, sample_rate, format='WAV', subtype='PCM_16')
    seconds = time.perf_counter() - started
    # Never log confidential spoken text.
    _log.info('Kokoro created %s characters in %.2fs', len(text), seconds)
    return output.getvalue()


_voice_lock = asyncio.Lock()


async def warm_up() -> None:
    """Share the synthesis lock with startup loading.

    Without this, GET /voice/warm and the first /voice/speak can both
    enter the functools.lru_cache miss concurrently, loading Kokoro twice.
    """
    async with _voice_lock:
        await asyncio.to_thread(get_engine)


async def synthesize(text: str, voice: str) -> bytes:
    if not status()['available']:
        raise HTTPException(status_code=503,detail='Natural voice not installed. See README.md; browser speech still works.')
    if voice not in {'am_michael','am_adam','af_heart','af_sarah'}:
        raise HTTPException(status_code=422, detail='Unknown voice')

    def build():
        # The cache is local to the current server process. Replaying a spoken
        # takeaway is instant after the first synthesis has completed.
        return _render_cached(text, voice)
    async with _voice_lock:
        try:
            return await asyncio.to_thread(build)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500,detail=f'Natural voice generation failed ({type(exc).__name__}).')
