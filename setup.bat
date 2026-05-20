@echo off
REM Lexy Workflow Platform - first-time local install (Windows).
REM
REM Creates backend/.venv, installs Python deps, runs Alembic head if needed,
REM then installs frontend dependencies. Idempotent - safe to re-run.

setlocal

set ROOT=%~dp0

echo [Lexy] Setting up backend Python environment...
pushd "%ROOT%backend" || goto :fail
if not exist .venv (
    python -m venv .venv || goto :fail
)
.venv\Scripts\python.exe -m pip install --upgrade pip || goto :fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto :fail
.venv\Scripts\python.exe -c "from app.db.init_db import init_db; init_db(); print('db initialized')" || goto :fail
popd

echo.
echo [Lexy] Installing frontend dependencies...
pushd "%ROOT%frontend" || goto :fail
call npm install || goto :fail
popd

echo.
echo [Lexy] Setup complete. Run dev.bat to start both servers.
goto :eof

:fail
echo [Lexy] Setup failed.
exit /b 1
