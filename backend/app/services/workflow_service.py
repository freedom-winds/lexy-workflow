"""Workflow persistence helpers.

Keeps the canvas-level CRUD logic out of the route handlers and the executor.
``version`` is bumped automatically on every update so exports always carry a
deterministic version number.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.workflow import Workflow
from app.schemas.workflow import (
    WorkflowCreate,
    WorkflowRead,
    WorkflowSummary,
    WorkflowUpdate,
)


def _serialize(workflow: Workflow) -> WorkflowRead:
    return WorkflowRead.model_validate(workflow)


def _summarize(workflow: Workflow) -> WorkflowSummary:
    return WorkflowSummary(
        id=workflow.id,
        name=workflow.name,
        description=workflow.description,
        version=workflow.version,
        enabled=workflow.enabled,
        node_count=len(workflow.nodes or []),
        edge_count=len(workflow.edges or []),
        created_at=workflow.created_at,
        updated_at=workflow.updated_at,
        last_run_status=None,
        last_run_at=None,
    )


def list_workflows(db: Session) -> list[WorkflowSummary]:
    stmt = select(Workflow).order_by(Workflow.updated_at.desc())
    return [_summarize(w) for w in db.scalars(stmt).all()]


def get_workflow(db: Session, workflow_id: str) -> Optional[Workflow]:
    return db.get(Workflow, workflow_id)


def create_workflow(db: Session, payload: WorkflowCreate) -> WorkflowRead:
    workflow = Workflow(
        name=payload.name,
        description=payload.description,
        version=1,
        nodes=list(payload.nodes or []),
        edges=list(payload.edges or []),
        variables=dict(payload.variables or {}),
        enabled=payload.enabled,
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return _serialize(workflow)


def update_workflow(
    db: Session, workflow: Workflow, payload: WorkflowUpdate
) -> WorkflowRead:
    data = payload.model_dump(exclude_unset=True)
    structural_change = False
    if "name" in data:
        workflow.name = data["name"]
    if "description" in data:
        workflow.description = data["description"] or ""
    if "nodes" in data:
        workflow.nodes = list(data["nodes"] or [])
        structural_change = True
    if "edges" in data:
        workflow.edges = list(data["edges"] or [])
        structural_change = True
    if "variables" in data:
        workflow.variables = dict(data["variables"] or {})
        structural_change = True
    if "enabled" in data:
        workflow.enabled = bool(data["enabled"])

    if structural_change:
        workflow.version = (workflow.version or 1) + 1

    db.commit()
    db.refresh(workflow)
    return _serialize(workflow)


def delete_workflow(db: Session, workflow: Workflow) -> None:
    db.delete(workflow)
    db.commit()


def serialize_workflow(workflow: Workflow) -> WorkflowRead:
    """Public alias for the API layer."""
    return _serialize(workflow)


def summarize_workflow(workflow: Workflow) -> WorkflowSummary:
    return _summarize(workflow)


__all__ = [
    "list_workflows",
    "get_workflow",
    "create_workflow",
    "update_workflow",
    "delete_workflow",
    "serialize_workflow",
    "summarize_workflow",
]
