#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
if [ ! -f .env ]; then cp .env.example .env; fi
echo 'Open http://127.0.0.1:8001 in your browser.'
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
