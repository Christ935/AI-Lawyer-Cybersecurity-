@echo off
setlocal
cd /d "%~dp0"
echo.
echo ===============================================
echo   LexLeb - Complete Lawyer Experience
echo ===============================================
echo.
if not exist "backend\app\analysis.py" (
 echo ERROR: Missing backend\app\analysis.py
 echo Extract the COMPLETE LexLeb ZIP and merge its contents into this folder.
 pause
 exit /b 1
)
if not exist "backend\app\chat.py" (
 echo ERROR: Missing backend\app\chat.py
 pause
 exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
 echo ERROR: Existing .venv not found in this folder.
 echo Run run_windows.bat in this separate edition first.
 echo This launcher never downloads dependencies.
 pause
 exit /b 1
)
if not exist "backend\requirements.txt" (
 echo ERROR: Missing backend\requirements.txt
 pause
 exit /b 1
)
echo Reusing existing .venv (NO dependency reinstall).
echo.
echo Open http://127.0.0.1:8001
echo.
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
if errorlevel 1 (
 echo.
 echo LexLeb failed to start. Check the error above.
)
pause
