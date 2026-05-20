@echo off
REM Lexy Workflow Platform - local development launcher (Windows)
REM
REM Prerequisites:
REM   - Python 3.11+ with backend/.venv created (cd backend && python -m venv .venv && .venv\Scripts\pip install -r requirements.txt)
REM   - Node.js 18+ with frontend/node_modules installed (cd frontend && npm install)
REM
REM Usage:
REM   dev.bat         Start both backend + frontend in parallel
REM   dev.bat stop    Kill all node.exe and uvicorn processes

setlocal

if "%1"=="stop" goto :stop

echo [Lexy] Starting backend (uvicorn) on http://127.0.0.1:8000 ...
start "Lexy Backend" /min cmd /c "cd /d %~dp0backend && .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 2 /nobreak >nul

echo [Lexy] Starting frontend (Vite) on http://127.0.0.1:5173 ...
start "Lexy Frontend" /min cmd /c "cd /d %~dp0frontend && npm run dev"

echo.
echo [Lexy] Both servers started in background windows.
echo        Backend:  http://127.0.0.1:8000/docs
echo        Frontend: http://127.0.0.1:5173
echo.
echo To stop: dev.bat stop
goto :eof

:stop
echo [Lexy] Stopping all node.exe and Python uvicorn processes...
taskkill /f /im node.exe /t 2>nul
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do taskkill /f /pid %%a 2>nul
echo [Lexy] Stopped.
goto :eof
