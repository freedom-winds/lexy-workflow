"""Pydantic schemas for Workflow resources.

The wire format mirrors ``req.md`` section 7.3 / 7.4 / 7.5: a workflow consists
of nodes and edges, each represented as opaque JSON objects. Strict node-shape
validation is intentionally deferred to the execution engine (Part 4) so the
canvas can persist intermediate / partially configured drafts.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class WorkflowNode(BaseModel):
    """A single node on the canvas.

    Most concrete node types (agent / tool / loop / human_review / output ...)
    use a superset of these fields. We keep the schema permissive here and
    validate per node-type during execution.
    """

    model_config = ConfigDict(extra="allow", protected_namespaces=())

    id: str
    type: str
    name: str = ""
    description: str = ""
    enabled: bool = True
    position: dict[str, Any] = Field(default_factory=lambda: {"x": 0, "y": 0})


class WorkflowEdge(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    source: str
    target: str
    source_handle: Optional[str] = None
    target_handle: Optional[str] = None


class WorkflowBase(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    name: Annotated[str, Field(min_length=1, max_length=256)]
    description: str = ""
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    variables: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class WorkflowCreate(WorkflowBase):
    """Payload accepted by ``POST /api/workflows``."""


class WorkflowUpdate(BaseModel):
    """Patch payload. All fields optional; ``version`` is bumped server-side."""

    model_config = ConfigDict(protected_namespaces=())

    name: Optional[str] = Field(default=None, min_length=1, max_length=256)
    description: Optional[str] = None
    nodes: Optional[list[dict[str, Any]]] = None
    edges: Optional[list[dict[str, Any]]] = None
    variables: Optional[dict[str, Any]] = None
    enabled: Optional[bool] = None


class WorkflowSummary(BaseModel):
    """Compact representation used by the home-page card list."""

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: str
    name: str
    description: str
    version: int
    enabled: bool
    node_count: int
    edge_count: int
    created_at: datetime
    updated_at: datetime
    last_run_status: Optional[str] = None
    last_run_at: Optional[datetime] = None


class WorkflowRead(WorkflowBase):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: str
    version: int
    created_at: datetime
    updated_at: datetime


__all__ = [
    "WorkflowNode",
    "WorkflowEdge",
    "WorkflowBase",
    "WorkflowCreate",
    "WorkflowUpdate",
    "WorkflowSummary",
    "WorkflowRead",
]
