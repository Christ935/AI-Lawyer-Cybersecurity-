@echo off
setlocal
cd /d "%~dp0"
echo.
echo ===============================================
echo    LexLeb Simple - Your AI Legal Counsel
echo ===============================================
echo.
if not exist .venv\Scripts\python.exe (
  echo First start: creating a local Python environment...
  py -3 -m venv .venv
  if errorlevel 1 python -m venv .venv
  if not exist .venv\Scripts\python.exe (
    echo ERROR: Please install Python 3.11 or 3.12.
    pause
    exit /b 1
  )
  echo Installing backend dependencies once...
  .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
  if errorlevel 1 (
    echo ERROR: Dependency installation failed.
    pause
    exit /b 1
  )
) else (
  echo Reusing existing .venv - skipping dependency downloads.
)
if not exist .env if exist .env.example copy /Y .env.example .env >nul
.venv\Scripts\python.exe -c "import fastapi,uvicorn,google.genai,sklearn,dotenv"
if errorlevel 1 (
  echo Some dependencies are missing from the existing .venv.
  echo Install them once: .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
  pause
  exit /b 1
)
echo.
echo Open http://127.0.0.1:8001
echo Press CTRL+C to stop LexLeb.
echo.
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
pause
