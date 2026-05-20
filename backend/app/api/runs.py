"""Run API endpoints (req.md section 8.4).

GET    /api/runs              - List runs
GET    /api/runs/{run_id}     - Get run detail
POST   /api/runs/{run_id}/cancel  - Cancel a running workflow
POST   /api/runs/{run_id}/retry-failed-node - Retry a failed node
GET    /api/runs/{run_id}/logs - Get full logs for a run
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.run import NodeRun, Run

router = APIRouter(prefix="/runs", tags=["runs"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class RunSummary(BaseModel):
    id: str
    workflow_id: str
    workflow_version: int
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    total_input_tokens: int
    total_output_tokens: int
    total_tool_calls: int
    error: str | None
    created_at: datetime
    node_run_count: int = 0

    class Config:
        from_attributes = True


class NodeRunDetail(BaseModel):
    model_config = {"from_attributes": True, "protected_namespaces": ()}

    id: str
    run_id: str
    node_id: str
    node_type: str
    node_name: str
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    duration_ms: float
    input_data: dict[str, Any]
    output_data: dict[str, Any] | None
    rendered_prompt: dict[str, Any] | None
    model_provider: str
    model_name: str
    model_request: dict[str, Any] | None
    model_response: dict[str, Any] | None
    input_tokens: int
    output_tokens: int
    tool_calls: list[dict[str, Any]]
    error: str | None
    error_stack: str | None


class RunDetail(BaseModel):
    id: str
    workflow_id: str
    workflow_version: int
    status: str
    started_at: datetime | None
    ended_at: datetime | None
    total_input_tokens: int
    total_output_tokens: int
    total_tool_calls: int
    input_data: dict[str, Any]
    error: str | None
    created_at: datetime
    updated_at: datetime
    node_runs: list[NodeRunDetail]

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=list[RunSummary])
def list_runs(
    workflow_id: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[RunSummary]:
    """List runs, optionally filtered by workflow_id or status."""
    query = db.query(Run).order_by(Run.created_at.desc())

    if workflow_id:
        query = query.filter(Run.workflow_id == workflow_id)
    if status:
        query = query.filter(Run.status == status)

    runs = query.offset(offset).limit(limit).all()

    results = []
    for run in runs:
        results.append(RunSummary(
            id=run.id,
            workflow_id=run.workflow_id,
            workflow_version=run.workflow_version,
            status=run.status,
            started_at=run.started_at,
            ended_at=run.ended_at,
            total_input_tokens=run.total_input_tokens,
            total_output_tokens=run.total_output_tokens,
            total_tool_calls=run.total_tool_calls,
            error=run.error,
            created_at=run.created_at,
            node_run_count=len(run.node_runs) if run.node_runs else 0,
        ))
    return results


@router.get("/{run_id}", response_model=RunDetail)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetail:
    """Get full run detail including all node runs."""
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    node_runs = [
        NodeRunDetail(
            id=nr.id,
            run_id=nr.run_id,
            node_id=nr.node_id,
            node_type=nr.node_type,
            node_name=nr.node_name,
            status=nr.status,
            started_at=nr.started_at,
            ended_at=nr.ended_at,
            duration_ms=nr.duration_ms,
            input_data=nr.input_data or {},
            output_data=nr.output_data,
            rendered_prompt=nr.rendered_prompt,
            model_provider=nr.model_provider,
            model_name=nr.model_name,
            model_request=nr.model_request,
            model_response=nr.model_response,
            input_tokens=nr.input_tokens,
            output_tokens=nr.output_tokens,
            tool_calls=nr.tool_calls or [],
            error=nr.error,
            error_stack=nr.error_stack,
        )
        for nr in (run.node_runs or [])
    ]

    return RunDetail(
        id=run.id,
        workflow_id=run.workflow_id,
        workflow_version=run.workflow_version,
        status=run.status,
        started_at=run.started_at,
        ended_at=run.ended_at,
        total_input_tokens=run.total_input_tokens,
        total_output_tokens=run.total_output_tokens,
        total_tool_calls=run.total_tool_calls,
        input_data=run.input_data or {},
        error=run.error,
        created_at=run.created_at,
        updated_at=run.updated_at,
        node_runs=node_runs,
    )


@router.post("/{run_id}/cancel")
def cancel_run(run_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    """Cancel a running or paused workflow run."""
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if run.status not in ("running", "paused", "pending"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel run in status '{run.status}'",
        )

    run.status = "cancelled"
    run.ended_at = datetime.now(timezone.utc)
    db.commit()

    return {"status": "cancelled", "run_id": run_id}


@router.post("/{run_id}/retry-failed-node")
def retry_failed_node(
    run_id: str,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Mark a failed run for retry of its failed node.

    This sets the run status back to 'pending' so the executor can
    pick it up and resume from the failed node.
    """
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if run.status != "failed":
        raise HTTPException(
            status_code=400,
            detail=f"Can only retry failed runs, current status: '{run.status}'",
        )

    # Find the failed node run
    failed_node_runs = [
        nr for nr in (run.node_runs or []) if nr.status == "failed"
    ]
    if not failed_node_runs:
        raise HTTPException(status_code=400, detail="No failed node found in this run")

    # Reset the run status to allow re-execution
    run.status = "pending"
    run.ended_at = None
    db.commit()

    return {
        "status": "pending",
        "run_id": run_id,
        "retry_node_id": failed_node_runs[0].node_id,
    }


@router.get("/{run_id}/logs")
def get_run_logs(run_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Get complete logs for a run in a downloadable format."""
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    logs = {
        "run_id": run.id,
        "workflow_id": run.workflow_id,
        "workflow_version": run.workflow_version,
        "status": run.status,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "ended_at": run.ended_at.isoformat() if run.ended_at else None,
        "total_input_tokens": run.total_input_tokens,
        "total_output_tokens": run.total_output_tokens,
        "total_tool_calls": run.total_tool_calls,
        "input_data": run.input_data,
        "error": run.error,
        "node_runs": [],
    }

    for nr in (run.node_runs or []):
        logs["node_runs"].append({
            "id": nr.id,
            "node_id": nr.node_id,
            "node_type": nr.node_type,
            "node_name": nr.node_name,
            "status": nr.status,
            "started_at": nr.started_at.isoformat() if nr.started_at else None,
            "ended_at": nr.ended_at.isoformat() if nr.ended_at else None,
            "duration_ms": nr.duration_ms,
            "input_data": nr.input_data,
            "output_data": nr.output_data,
            "rendered_prompt": nr.rendered_prompt,
            "model_provider": nr.model_provider,
            "model_name": nr.model_name,
            "model_request": nr.model_request,
            "model_response": nr.model_response,
            "input_tokens": nr.input_tokens,
            "output_tokens": nr.output_tokens,
            "tool_calls": nr.tool_calls,
            "error": nr.error,
            "error_stack": nr.error_stack,
        })

    return logs


__all__ = ["router"]
