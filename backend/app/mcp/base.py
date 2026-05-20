"""Base classes for MCP tools (req.md section 12).

Every built-in tool inherits from ``McpTool`` and declares its schema
(input/output JSON Schema), risk level, and whether it requires human
confirmation by default.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolSchema:
    """JSON Schema description for a tool's input or output."""

    properties: dict[str, Any] = field(default_factory=dict)
    required: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": self.properties,
            "required": self.required,
        }


@dataclass
class ToolCallResult:
    """Result of a single tool invocation."""

    success: bool
    output: Any = None
    error: str | None = None
    duration_ms: float = 0.0


class McpTool(ABC):
    """Abstract base class for all MCP tools."""

    # Subclasses must set these
    tool_id: str = ""
    name: str = ""
    description: str = ""
    category: str = ""  # browser, filesystem, http, shell, image, tts, video, code
    is_high_risk: bool = False
    requires_confirmation: bool = False
    enabled: bool = True

    @abstractmethod
    def input_schema(self) -> ToolSchema:
        """Return the JSON Schema for this tool's input."""
        ...

    @abstractmethod
    def output_schema(self) -> ToolSchema:
        """Return the JSON Schema for this tool's output."""
        ...

    @abstractmethod
    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        """Execute the tool with the given parameters.

        kwargs may include:
          - workspace_dir: str — sandbox directory for file operations
          - confirm_callback: callable — for high-risk confirmation
        """
        ...

    def to_dict(self) -> dict[str, Any]:
        """Serialize tool metadata for API responses."""
        return {
            "tool_id": self.tool_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "is_high_risk": self.is_high_risk,
            "requires_confirmation": self.requires_confirmation,
            "enabled": self.enabled,
            "input_schema": self.input_schema().to_dict(),
            "output_schema": self.output_schema().to_dict(),
        }


__all__ = ["McpTool", "ToolCallResult", "ToolSchema"]
