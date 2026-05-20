"""Skill data structure (req.md §11.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Skill:
    """A Skill is a capability package with prompts, schemas, and recommendations."""

    id: str
    name: str
    description: str
    default_system_prompt: str = ""
    default_user_prompt: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    recommended_mcp_tools: list[str] = field(default_factory=list)
    recommended_model_capabilities: list[str] = field(default_factory=list)
    execution_notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "default_system_prompt": self.default_system_prompt,
            "default_user_prompt": self.default_user_prompt,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "recommended_mcp_tools": self.recommended_mcp_tools,
            "recommended_model_capabilities": self.recommended_model_capabilities,
            "execution_notes": self.execution_notes,
        }


__all__ = ["Skill"]
