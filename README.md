# LexLeb — The Chamber | Cybersecurity course edition

Independent local pre-assessment baseline. This is **not** a vulnerability assessment or a hardened production release. The original Lebanese legal corpus is restored; user accounts and case files are fictional. Do not enter actual private case data. Review the original corpus for personal/private material and confirm permission before sending excerpts to Gemini. Keep the original project separate.

## Windows (Python 3.11 or 3.12 recommended)

This is the complete merged edition, not a patch. Extract the ZIP to a new folder. Keep your API key and any previous course database backed up separately if needed. Open Command Prompt (CMD) in the extracted project root. Python 3.13 may also work if all dependencies install, but was not verified here.

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pip check
copy .env.example .env
```

Open `.env` in your editor. Set `GEMINI_API_KEY` to a key from https://aistudio.google.com/apikey . Keep it out of Git. `GEMINI_MODEL=gemini-3.8-flash` is the configurable default. Leave `WEB_RESEARCH=off` unless public online research is specifically wanted. Gemini receives the synthetic questions and selected excerpts; the API is not offline. Without a key the app runs in explicitly labeled local evidence-browser mode, not simulated AI.

```cmd
cd backend
..\.venv\Scripts\python.exe seed.py
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001 . Check http://127.0.0.1:8001/api/health for 151 mawad and 1607 ahkam records. Swagger: http://127.0.0.1:8001/docs . The Windows batch launcher can install dependencies and start the server, but run `seed.py` once to create demo users. Port 8001 keeps it distinct from the original application's 8000.

## macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cp .env.example .env
# Edit .env before starting.
cd backend
../.venv/bin/python seed.py
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

## Synthetic accounts

The explicit `seed.py` operation is idempotent. Credentials below are for the local classroom instance only. Do not reuse them outside the lab. You can also register via the UI.

| Email | Password | Role |
|---|---|---|
| alice@example.test | AliceLab2026! | user |
| bob@example.test | BobLab2026! | user |
| admin@example.test | AdminLab2026! | admin |

Alice and Bob have separate fictional case files; the admin owns a shared fictional evidence handbook. Users can manage their own files and conversations; administrators may publish shared documents. All accounts may read shared files. The original corpus contains 151 legal articles and 1,607 historical court summaries, with original spreadsheets retained. It is not independently verified as current law. See DATA_AUDIT.md. Do not send records containing private information to Gemini.

## Normal usage

1. Sign in as Alice. Ask a fictional question such as “What evidence matters in the fictional theft case? Search my receipt and compare it with the Lebanese legal corpus.”
2. Open the research activity under a Gemini answer to see actual tool calls, arguments, result IDs, latency and status. This is an action trace, not hidden model reasoning.
3. Click an exhibit to read the cited text. Citation verification checks existence and optional verbatim text; it does not certify legal entailment.
4. Open Case files to create, reopen or delete conversations and upload/read/delete files. Supported uploads: text-based PDF, UTF-8 TXT, Markdown (5 MB, first 100 PDF pages, 250,000 extracted characters). Scanned PDFs need OCR beforehand. Uploaded files are stored as extracted chunks, not original binaries.
5. Sign out and sign in as Bob to use a separate workspace. Sign in as admin to publish a shared training document.
6. To permit online research, set `WEB_RESEARCH=auto` in `.env`, restart and choose Auto or Always in the voice/research settings. The model may call Google Search grounding once per answer; Google can issue multiple searches in that call. Charges and availability depend on your account. Public law and synthetic examples must remain separate.

## Storage and embeddings

SQLite auto-initializes at `instance/lexleb.sqlite3`. It stores accounts, hashed session tokens, conversation messages, traces, file metadata and chunk vectors. SQLite-vec performs exact cosine similarity on persistent float32 vectors; NumPy exact cosine fallback runs if the extension cannot load. The default local embedding is character n-gram hashing, which is lexical, not a pretrained semantic model. Built-in legal retrieval retains original TF-IDF, Arabic normalization, bilingual term expansion and article-number boosts.

Optional multilingual semantic embeddings: **before seeding**, set `ENABLE_DENSE=1`, install `backend/requirements-embeddings.txt` from the root and allow the first model download. This activates Sentence Transformers for document vectors and the original hybrid legal retrieval. If changing models after ingestion, stop the app and select a fresh `LEXLEB_DB` or remove the old *course instance only* after backing it up; re-seed and re-upload. Do not delete the original project's data. One local Uvicorn process is recommended.

## Optional voice

Browser SpeechRecognition and SpeechSynthesis remain available when supported by the browser (browser recognition may use a browser vendor's remote service). For local transcription install `backend/requirements-voice.txt`; first use downloads faster-whisper weights. For optional local Kokoro output install `backend/requirements-natural-voice.txt` and place `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin` in `models/` from the official Kokoro ONNX project (https://github.com/thewh1teagle/kokoro-onnx). Browser voice remains the fallback. The original UI returned complete JSON answers and animated the text afterward; it did not implement token streaming, so this edition retains that behavior.

## Functional verification

From `backend/`, install `pytest` and `httpx` (or install `requirements-dev.txt` from the root), then run `python -m pytest -q`. Tests use temporary databases and simulated model outputs; no real service credentials are used. For live verification with your key, run `python smoke_gemini.py` from `backend/`. This is a normal functional test and may incur API charges. It does not run security scans, exploit attempts or OWASP tests. See `VERIFICATION.md` for actual verification scope and limitations.

## Project scope and references

See `ARCHITECTURE.md` and `CHANGES.md`. The course assessment, findings, fixes and retesting are deliberately separate. Bind only to loopback. The lab is not intended for public deployment or actual legal advice.

Official provider documentation: https://ai.google.dev/gemini-api/docs/models ; https://ai.google.dev/gemini-api/docs/function-calling ; https://ai.google.dev/gemini-api/docs/google-search ; https://github.com/googleapis/python-genai .
