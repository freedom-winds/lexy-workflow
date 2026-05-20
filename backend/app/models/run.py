"""Run and NodeRun ORM definitions (req.md sections 7.6, 7.7, 17).

A ``Run`` row captures one execution of a workflow. It stores aggregate stats
(tokens, tool calls, duration) and a top-level status.

A ``NodeRun`` row captures the execution of a single node within a run.
It stores the full audit trail: rendered prompt, model request/response,
tool calls, input, output, and error information.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


def _new_run_id() -> str:
    return f"run_{uuid.uuid4().hex[:12]}"


def _new_node_run_id() -> str:
    return f"nr_{uuid.uuid4().hex[:12]}"


class Run(Base, TimestampMixin):
    """A single execution of a workflow (req.md section 7.6)."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_run_id)
    workflow_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )  # pending | running | paused | success | failed | cancelled

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Aggregate stats
    total_input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tool_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Initial input provided to the workflow
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    # Error summary (top-level)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationship to node runs
    node_runs: Mapped[list["NodeRun"]] = relationship(
        "NodeRun",
        back_populates="run",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="NodeRun.started_at",
    )


class NodeRun(Base, TimestampMixin):
    """Execution record for a single node within a run (req.md section 7.7)."""

    __tablename__ = "node_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_node_run_id)
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    node_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")

    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )  # pending | running | waiting_for_confirmation | success | failed | skipped | cancelled

    # Timing
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Input/Output
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Prompt (for agent nodes)
    rendered_prompt: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Model info (for agent nodes)
    model_provider: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    model_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    model_request: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    model_response: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Token usage
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Tool calls
    tool_calls: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    # Error
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_stack: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationship
    run: Mapped[Run] = relationship("Run", back_populates="node_runs")


__all__ = ["Run", "NodeRun"]
