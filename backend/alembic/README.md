# Alembic Migrations

This project uses Alembic for schema migrations. SQLite is the default driver,
and migrations are written with `render_as_batch=True` so SQLite can perform
ALTER TABLE operations.

## Generate a new revision

```bash
cd backend
.venv\Scripts\activate
alembic revision --autogenerate -m "describe change"
```

## Apply migrations

```bash
alembic upgrade head
```

## Switch to PostgreSQL later

Set the environment variable `LEXY_DATABASE_URL=postgresql+psycopg://user:pass@host/db`
or change `database_url` in `backend/config.yaml`. `env.py` reads the URL from
`app.core.config.get_settings()` at runtime.
