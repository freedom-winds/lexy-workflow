#!/usr/bin/env bash
# Lexy Workflow Platform - local development launcher (macOS / Linux / WSL)
#
# Prerequisites:
#   - Python 3.11+ with backend/.venv created (cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt)
#   - Node.js 18+ with frontend/node_modules installed (cd frontend && npm install)
#
# Usage:
#   ./dev.sh         Start both backend + frontend; Ctrl+C stops both.

set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[Lexy] Starting backend (uvicorn) on http://127.0.0.1:8000 ..."
(
  cd "$ROOT_DIR/backend"
  source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
  exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
) &
BACKEND_PID=$!

trap 'echo "[Lexy] stopping..."; kill $BACKEND_PID 2>/dev/null; kill $FRONTEND_PID 2>/dev/null; exit 0' INT TERM

sleep 2

echo "[Lexy] Starting frontend (Vite) on http://127.0.0.1:5173 ..."
(
  cd "$ROOT_DIR/frontend"
  exec npm run dev
) &
FRONTEND_PID=$!

echo
echo "[Lexy] Both servers started."
echo "        Backend:  http://127.0.0.1:8000/docs"
echo "        Frontend: http://127.0.0.1:5173"

wait
