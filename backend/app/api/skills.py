"""Skill API endpoints (req.md section 8.6).

GET    /api/skills              - List all skills
GET    /api/skills/{skill_id}   - Get skill detail
POST   /api/skills/{skill_id}/test - Test a skill (placeholder)
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.skills.registry import get_skill_registry

router = APIRouter(prefix="/skills", tags=["skills"])


class SkillSummary(BaseModel):
    id: str
    name: str
    description: str
    recommended_model_capabilities: list[str]
    recommended_mcp_tools: list[str]


class SkillDetail(BaseModel):
    id: str
    name: str
    description: str
    default_system_prompt: str
    default_user_prompt: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    recommended_mcp_tools: list[str]
    recommended_model_capabilities: list[str]
    execution_notes: str


class SkillTestInput(BaseModel):
    input_data: dict[str, Any] = {}


class SkillTestResult(BaseModel):
    skill_id: str
    rendered_system_prompt: str
    rendered_user_prompt: str
    message: str


@router.get("", response_model=list[SkillSummary])
def list_skills() -> list[SkillSummary]:
    """List all available skills."""
    registry = get_skill_registry()
    return [
        SkillSummary(
            id=s.id,
            name=s.name,
            description=s.description,
            recommended_model_capabilities=s.recommended_model_capabilities,
            recommended_mcp_tools=s.recommended_mcp_tools,
        )
        for s in registry.list_all()
    ]


@router.get("/{skill_id}", response_model=SkillDetail)
def get_skill(skill_id: str) -> SkillDetail:
    """Get full detail for a specific skill."""
    registry = get_skill_registry()
    skill = registry.get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_id}' not found")

    return SkillDetail(
        id=skill.id,
        name=skill.name,
        description=skill.description,
        default_system_prompt=skill.default_system_prompt,
        default_user_prompt=skill.default_user_prompt,
        input_schema=skill.input_schema,
        output_schema=skill.output_schema,
        recommended_mcp_tools=skill.recommended_mcp_tools,
        recommended_model_capabilities=skill.recommended_model_capabilities,
        execution_notes=skill.execution_notes,
    )


@router.post("/{skill_id}/test", response_model=SkillTestResult)
def test_skill(skill_id: str, payload: SkillTestInput) -> SkillTestResult:
    """Test a skill by rendering its prompts with provided input data.

    Does not actually call a model — just shows what prompts would be sent.
    """
    registry = get_skill_registry()
    skill = registry.get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_id}' not found")

    # Simple template rendering (replace {key} with values)
    system_prompt = skill.default_system_prompt
    user_prompt = skill.default_user_prompt

    for key, value in payload.input_data.items():
        placeholder = "{" + key + "}"
        str_value = str(value) if not isinstance(value, str) else value
        user_prompt = user_prompt.replace(placeholder, str_value)
        system_prompt = system_prompt.replace(placeholder, str_value)

    return SkillTestResult(
        skill_id=skill_id,
        rendered_system_prompt=system_prompt,
        rendered_user_prompt=user_prompt,
        message="Prompts rendered successfully. In production, these would be sent to the configured model.",
    )


__all__ = ["router"]
