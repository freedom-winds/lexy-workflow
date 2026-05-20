"""Workflow ORM definitions.

A ``Workflow`` row stores the canvas-level definition of a flow. ``nodes`` and
``edges`` are JSON columns so the executor can deserialise them directly into
the in-memory shape defined by ``app.schemas.workflow``. ``version`` is bumped
automatically on update so exported JSON carries a stable identifier.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import JSON, Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


def _new_id() -> str:
    return f"wf_{uuid.uuid4().hex[:12]}"


class Workflow(Base, TimestampMixin):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_id)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    nodes: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    edges: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    variables: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


__all__ = ["Workflow"]
