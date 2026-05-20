"""Workflow CRUD endpoints under ``/api/workflows``.

Per ``req.md`` section 8.3 we expose:

- ``GET    /api/workflows``                 -> list summaries (home page)
- ``POST   /api/workflows``                 -> create
- ``GET    /api/workflows/{workflow_id}``   -> full definition
- ``PUT    /api/workflows/{workflow_id}``   -> patch (auto bumps version)
- ``DELETE /api/workflows/{workflow_id}``   -> remove

Run-related endpoints (``/run``, ``/debug-node``, ``/import``, ``/export``) are
added in later phases as the executor and import/export pipeline come online.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.workflow import (
    WorkflowCreate,
    WorkflowRead,
    WorkflowSummary,
    WorkflowUpdate,
)
from app.services import workflow_service

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("", response_model=list[WorkflowSummary])
def list_workflows(db: Session = Depends(get_db)) -> list[WorkflowSummary]:
    return workflow_service.list_workflows(db)


@router.post("", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate, db: Session = Depends(get_db)
) -> WorkflowRead:
    return workflow_service.create_workflow(db, payload)


@router.get("/{workflow_id}", response_model=WorkflowRead)
def get_workflow(workflow_id: str, db: Session = Depends(get_db)) -> WorkflowRead:
    workflow = workflow_service.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow_service.serialize_workflow(workflow)


@router.put("/{workflow_id}", response_model=WorkflowRead)
def update_workflow(
    workflow_id: str,
    payload: WorkflowUpdate,
    db: Session = Depends(get_db),
) -> WorkflowRead:
    workflow = workflow_service.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow_service.update_workflow(db, workflow, payload)


@router.post("/import", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def import_workflow(payload: dict, db: Session = Depends(get_db)) -> WorkflowRead:
    """Import a workflow from exported JSON (req.md section 18.2).

    Validates: JSON structure, node types, and creates a new workflow.
    """
    # Validate top-level structure
    errors: list[str] = []
    name = payload.get("name")
    if not name or not isinstance(name, str):
        errors.append("Missing or invalid 'name' field")

    nodes = payload.get("nodes")
    if not isinstance(nodes, list):
        errors.append("Missing or invalid 'nodes' field (must be array)")
    else:
        SUPPORTED_TYPES = {
            "input", "agent", "skill", "mcp_tool", "condition",
            "loop", "transform", "human_review", "file_output", "output",
        }
        for i, node in enumerate(nodes):
            if not isinstance(node, dict):
                errors.append(f"nodes[{i}] is not an object")
                continue
            if "id" not in node:
                errors.append(f"nodes[{i}] missing 'id'")
            if "type" not in node:
                errors.append(f"nodes[{i}] missing 'type'")
            elif node["type"] not in SUPPORTED_TYPES:
                errors.append(
                    f"nodes[{i}] has unsupported type '{node['type']}'"
                )

    edges = payload.get("edges")
    if not isinstance(edges, list):
        errors.append("Missing or invalid 'edges' field (must be array)")
    else:
        for i, edge in enumerate(edges):
            if not isinstance(edge, dict):
                errors.append(f"edges[{i}] is not an object")
                continue
            if "source" not in edge or "target" not in edge:
                errors.append(f"edges[{i}] missing 'source' or 'target'")

    if errors:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(errors),
        )

    # Build WorkflowCreate from the imported data
    from app.schemas.workflow import WorkflowCreate as WfCreate

    wf_create = WfCreate(
        name=name,
        description=payload.get("description", ""),
        nodes=nodes,
        edges=edges,
        variables=payload.get("variables", {}),
    )
    return workflow_service.create_workflow(db, wf_create)


@router.get("/{workflow_id}/export")
def export_workflow(workflow_id: str, db: Session = Depends(get_db)) -> dict:
    """Export workflow as sanitized JSON (req.md section 18.1).

    Strips api_key, api_key_encrypted, and local absolute paths containing
    the OS username from all node fields recursively.
    """
    import os
    import re

    workflow = workflow_service.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf = workflow_service.serialize_workflow(workflow)

    # Collect skills and mcp tools referenced across nodes
    required_skills: list[str] = []
    required_mcp_tools: list[str] = []
    for node in wf.nodes:
        if isinstance(node, dict):
            skills = node.get("skills")
            if isinstance(skills, list):
                required_skills.extend(s for s in skills if s not in required_skills)
            mcp = node.get("mcp_permissions")
            if isinstance(mcp, dict):
                allow = mcp.get("allow")
                if isinstance(allow, list):
                    required_mcp_tools.extend(
                        t for t in allow if t not in required_mcp_tools
                    )

    # Sanitize: remove api_key fields and local user paths
    username = os.environ.get("USERNAME", os.environ.get("USER", ""))
    home_dir = os.path.expanduser("~").replace("\\", "/")

    def sanitize_value(val: object) -> object:
        if isinstance(val, str):
            # Strip absolute paths containing the username
            if username and username in val:
                val = re.sub(
                    r"[A-Za-z]:[/\\](?:Users|home)[/\\]" + re.escape(username) + r"[/\\]?",
                    "<workspace>/",
                    val,
                )
            if home_dir and home_dir in val:
                val = val.replace(home_dir, "<workspace>")
            return val
        if isinstance(val, dict):
            return sanitize_dict(val)
        if isinstance(val, list):
            return [sanitize_value(item) for item in val]
        return val

    def sanitize_dict(d: dict) -> dict:
        result = {}
        for k, v in d.items():
            # Strip any key containing 'api_key'
            if "api_key" in k.lower():
                continue
            result[k] = sanitize_value(v)
        return result

    nodes_export = [
        sanitize_dict(n) if isinstance(n, dict) else n for n in wf.nodes
    ]
    edges_export = [
        sanitize_dict(e) if isinstance(e, dict) else e for e in (wf.edges or [])
    ]
    variables_export = sanitize_dict(wf.variables) if isinstance(wf.variables, dict) else (wf.variables or {})

    export_data = {
        "name": wf.name,
        "description": sanitize_value(wf.description) if wf.description else "",
        "version": wf.version,
        "nodes": nodes_export,
        "edges": edges_export,
        "variables": variables_export,
        "required_skills": required_skills,
        "required_mcp_tools": required_mcp_tools,
        "provider_placeholders": [],
    }
    return export_data


@router.delete(
    "/{workflow_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_workflow(workflow_id: str, db: Session = Depends(get_db)) -> Response:
    workflow = workflow_service.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    workflow_service.delete_workflow(db, workflow)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Template endpoints
# ---------------------------------------------------------------------------

from app.templates import TEMPLATES


@router.post("/from-template", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def create_from_template(
    payload: dict,
    db: Session = Depends(get_db),
) -> WorkflowRead:
    """Create a workflow from a built-in template.

    Body: {"template_id": "ai_video_creation", "name": "My Video Workflow"}
    """
    template_id = payload.get("template_id", "")
    custom_name = payload.get("name")

    if template_id not in TEMPLATES:
        raise HTTPException(
            status_code=404,
            detail=f"Template '{template_id}' not found. Available: {list(TEMPLATES.keys())}",
        )

    template = TEMPLATES[template_id]
    wf_create = WorkflowCreate(
        name=custom_name or template["name"],
        description=template.get("description", ""),
        nodes=template["nodes"],
        edges=template["edges"],
        variables=template.get("variables", {}),
    )
    return workflow_service.create_workflow(db, wf_create)


@router.get("/templates/list")
def list_templates() -> list[dict]:
    """List available workflow templates."""
    return [
        {
            "id": tid,
            "name": t["name"],
            "description": t.get("description", ""),
            "node_count": len(t.get("nodes", [])),
            "edge_count": len(t.get("edges", [])),
        }
        for tid, t in TEMPLATES.items()
    ]


# ---------------------------------------------------------------------------
# Run / Debug endpoints
# ---------------------------------------------------------------------------

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel as _BaseModel

from app.models.run import NodeRun, Run


class _RunInput(_BaseModel):
    input_data: dict[str, Any] = {}
    variables: dict[str, Any] = {}


class _DebugNodeInput(_BaseModel):
    node_id: str
    input_data: dict[str, Any] = {}
    variables: dict[str, Any] = {}


@router.post("/{workflow_id}/run")
async def run_workflow_endpoint(
    workflow_id: str,
    payload: _RunInput,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Trigger a workflow run. Creates a Run record and executes the workflow.

    For MVP this runs synchronously (blocking). A production version would
    dispatch to a background task queue.
    """
    from app.executor.workflow_runner import run_workflow, WorkflowExecutionError
    from app.executor.agent_executor import AgentExecutorDeps

    workflow = workflow_service.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Create Run record
    run_record = Run(
        workflow_id=workflow_id,
        workflow_version=workflow.version,
        status="running",
        started_at=datetime.now(timezone.utc),
        input_data=payload.input_data,
    )
    db.add(run_record)
    db.commit()
    db.refresh(run_record)

    # Execute the workflow
    try:
        run_state = await run_workflow(
            workflow_id=workflow_id,
            nodes=workflow.nodes or [],
            edges=workflow.edges or [],
            initial_input=payload.input_data,
            run_id=run_record.id,
            workflow_version=workflow.version,
            workflow_variables=payload.variables,
        )

        # Update Run record with results
        run_record.status = run_state.status
        run_record.ended_at = datetime.now(timezone.utc)
        run_record.total_input_tokens = run_state.total_input_tokens
        run_record.total_output_tokens = run_state.total_output_tokens
        run_record.total_tool_calls = run_state.total_tool_calls
        if run_state.errors:
            run_record.error = "; ".join(
                e.get("error", "")[:200] for e in run_state.errors[:5]
            )

        # Create NodeRun records
        for node_id, node_result in run_state.node_results.items():
            nr = NodeRun(
                run_id=run_record.id,
                node_id=node_id,
                node_type=getattr(node_result, "node_type", "") if hasattr(node_result, "node_type") else "",
                node_name=getattr(node_result, "node_name", "") if hasattr(node_result, "node_name") else "",
                status=run_state.node_statuses.get(node_id, "unknown").value
                    if hasattr(run_state.node_statuses.get(node_id, ""), "value")
                    else str(run_state.node_statuses.get(node_id, "unknown")),
                started_at=datetime.fromtimestamp(
                    node_result.started_at, tz=timezone.utc
                ) if hasattr(node_result, "started_at") and node_result.started_at else None,
                ended_at=datetime.fromtimestamp(
                    node_result.ended_at, tz=timezone.utc
                ) if hasattr(node_result, "ended_at") and node_result.ended_at else None,
                duration_ms=(
                    (node_result.ended_at - node_result.started_at) * 1000
                    if hasattr(node_result, "started_at") and node_result.started_at and node_result.ended_at
                    else 0.0
                ),
                input_data=node_result.input if hasattr(node_result, "input") else {},
                output_data=node_result.output if hasattr(node_result, "output") else None,
                rendered_prompt=node_result.rendered_prompt if hasattr(node_result, "rendered_prompt") else None,
                model_request=node_result.model_request if hasattr(node_result, "model_request") else None,
                model_response=node_result.model_response if hasattr(node_result, "model_response") else None,
                tool_calls=[
                    {"name": tc.tool_name, "arguments": tc.arguments, "result": tc.result, "error": tc.error}
                    for tc in node_result.tool_calls
                ] if hasattr(node_result, "tool_calls") else [],
                error=node_result.error if hasattr(node_result, "error") else None,
            )
            db.add(nr)

        db.commit()

    except WorkflowExecutionError as e:
        run_record.status = "failed"
        run_record.error = str(e)
        run_record.ended_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "run_id": run_record.id,
            "status": "failed",
            "error": str(e),
        }

    return {
        "run_id": run_record.id,
        "status": run_state.status,
        "total_input_tokens": run_state.total_input_tokens,
        "total_output_tokens": run_state.total_output_tokens,
        "total_tool_calls": run_state.total_tool_calls,
        "errors": run_state.errors[:5] if run_state.errors else [],
    }


@router.post("/{workflow_id}/debug-node")
async def debug_node_endpoint(
    workflow_id: str,
    payload: _DebugNodeInput,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Execute a single node in isolation for debugging.

    Runs the specified node with the provided input_data as context,
    without executing the full workflow.
    """
    from app.executor.context import ExecutionContext
    from app.executor.node_executors import execute_node
    from app.executor.agent_executor import (
        AgentExecutorDeps, execute_agent_node, parse_agent_config,
    )

    workflow = workflow_service.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Find the target node
    target_node = None
    for node in (workflow.nodes or []):
        if node.get("id") == payload.node_id:
            target_node = node
            break

    if target_node is None:
        raise HTTPException(
            status_code=404,
            detail=f"Node '{payload.node_id}' not found in workflow",
        )

    # Create a context with the provided input
    context = ExecutionContext(
        workflow_variables=payload.variables,
        initial_input=payload.input_data,
    )

    node_type = target_node.get("type", "unknown")

    try:
        if node_type == "agent":
            config = parse_agent_config(target_node)
            # For debug, we don't have real provider deps
            result = {"error": "Agent debug requires provider configuration (not yet wired)"}
        else:
            result_obj = await execute_node(target_node, context)
            result = {
                "node_id": result_obj.node_id,
                "status": result_obj.status.value if hasattr(result_obj.status, "value") else str(result_obj.status),
                "output": result_obj.output,
                "error": result_obj.error,
            }
    except Exception as e:
        result = {"error": str(e), "node_id": payload.node_id, "status": "failed"}

    return result


__all__ = ["router"]
