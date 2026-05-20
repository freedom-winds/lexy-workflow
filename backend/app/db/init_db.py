"""Database initialization helpers.

For MVP we use ``Base.metadata.create_all`` rather than Alembic migrations.
Alembic is wired in (see :mod:`alembic`) and can be enabled later without
changing model code.
"""

from __future__ import annotations

from app.db.base import Base
from app.db.session import engine

# Importing the models package registers all ORM classes with ``Base.metadata``.
from app import models  # noqa: F401  pylint: disable=unused-import


def init_db() -> None:
    """Create any missing tables."""
    Base.metadata.create_all(bind=engine)


__all__ = ["init_db"]
