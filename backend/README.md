# Lexy Workflow Backend

FastAPI + SQLAlchemy backend for the Lexy local AI workflow orchestration platform.

## Requirements

- Python 3.11
- pip

## Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

## Run

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Then:

- API root:    http://127.0.0.1:8000/
- Health:      http://127.0.0.1:8000/api/health
- OpenAPI doc: http://127.0.0.1:8000/docs

## Configuration

Edit `backend/config.yaml` or set environment variables prefixed with `LEXY_`.
Important settings:

- `workspace_dir` — sandbox root for all filesystem / shell operations.
- `data_dir`      — local data directory (SQLite db, encryption key).
- `database_url`  — SQLAlchemy URL, defaults to SQLite.
- `cors_origins`  — frontend origins allowed to call the API.

## Tests

```bash
pytest
```
