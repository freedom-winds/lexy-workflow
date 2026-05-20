"""MCP Tools API endpoints (req.md section 8.5).

GET    /api/mcp/tools              - List all tools
GET    /api/mcp/tools/{tool_id}    - Get tool detail
POST   /api/mcp/tools/{tool_id}/test - Test-call a tool
GET    /api/mcp/calls              - List recent tool calls
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.mcp.registry import get_registry
from app.models.tool_call import ToolCall

router = APIRouter(prefix="/mcp", tags=["mcp-tools"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class ToolSummary(BaseModel):
    tool_id: str
    name: str
    description: str
    category: str
    is_high_risk: bool
    requires_confirmation: bool
    enabled: bool


class ToolDetail(BaseModel):
    tool_id: str
    name: str
    description: str
    category: str
    is_high_risk: bool
    requires_confirmation: bool
    enabled: bool
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]


class ToolTestInput(BaseModel):
    params: dict[str, Any] = {}


class ToolTestResult(BaseModel):
    success: bool
    output: Any = None
    error: str | None = None
    duration_ms: float = 0.0


class ToolCallRecord(BaseModel):
    id: str
    tool_id: str
    run_id: str | None
    success: bool
    error: str | None
    duration_ms: float
    called_at: datetime
    input_params: dict[str, Any]

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/tools", response_model=list[ToolSummary])
def list_tools(category: str | None = Query(None)) -> list[ToolSummary]:
    """List all registered MCP tools, optionally filtered by category."""
    registry = get_registry()
    if category:
        tools = registry.list_by_category(category)
    else:
        tools = registry.list_all()

    return [
        ToolSummary(
            tool_id=t.tool_id,
            name=t.name,
            description=t.description,
            category=t.category,
            is_high_risk=t.is_high_risk,
            requires_confirmation=t.requires_confirmation,
            enabled=t.enabled,
        )
        for t in tools
    ]


@router.get("/tools/{tool_id}", response_model=ToolDetail)
def get_tool(tool_id: str) -> ToolDetail:
    """Get full detail for a specific tool including schemas."""
    registry = get_registry()
    tool = registry.get(tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_id}' not found")

    return ToolDetail(
        tool_id=tool.tool_id,
        name=tool.name,
        description=tool.description,
        category=tool.category,
        is_high_risk=tool.is_high_risk,
        requires_confirmation=tool.requires_confirmation,
        enabled=tool.enabled,
        input_schema=tool.input_schema().to_dict(),
        output_schema=tool.output_schema().to_dict(),
    )


@router.post("/tools/{tool_id}/test", response_model=ToolTestResult)
async def test_tool(
    tool_id: str,
    payload: ToolTestInput,
    db: Session = Depends(get_db),
) -> ToolTestResult:
    """Test-call a tool with provided parameters.

    Records the call in the tool_calls table for history.
    """
    registry = get_registry()
    tool = registry.get(tool_id)
    if tool is None:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_id}' not found")

    # Execute the tool (skip confirmation for test calls)
    result = await registry.call(
        tool_id,
        payload.params,
        workspace_dir="",
        confirm_callback=None,
    )

    # Record the call
    call_record = ToolCall(
        tool_id=tool_id,
        input_params=payload.params,
        output_data=result.output if result.success else None,
        success=result.success,
        error=result.error,
        duration_ms=result.duration_ms,
        required_confirmation=tool.requires_confirmation,
        called_at=datetime.now(timezone.utc),
    )
    db.add(call_record)
    db.commit()

    return ToolTestResult(
        success=result.success,
        output=result.output,
        error=result.error,
        duration_ms=result.duration_ms,
    )


@router.get("/calls", response_model=list[ToolCallRecord])
def list_calls(
    tool_id: str | None = Query(None),
    run_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[ToolCallRecord]:
    """List recent tool call records, optionally filtered."""
    query = db.query(ToolCall).order_by(ToolCall.called_at.desc())

    if tool_id:
        query = query.filter(ToolCall.tool_id == tool_id)
    if run_id:
        query = query.filter(ToolCall.run_id == run_id)

    records = query.offset(offset).limit(limit).all()
    return [
        ToolCallRecord(
            id=r.id,
            tool_id=r.tool_id,
            run_id=r.run_id,
            success=r.success,
            error=r.error,
            duration_ms=r.duration_ms,
            called_at=r.called_at,
            input_params=r.input_params,
        )
        for r in records
    ]


__all__ = ["router"]
