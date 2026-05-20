"""Workflow execution context and input_mapping resolution (req.md §13.1, §10.1).

The ExecutionContext holds the output of each completed node and provides
variable resolution for input_mapping and Prompt templates.

Supported variable paths (req.md §10.1):
  {{input.user_request}}
  {{node_task_understanding.output.topic}}
  {{node_research.output.summary}}
  {{workflow.variables.style}}
"""

from __future__ import annotations

import re
from typing import Any


# Regex for {{path.to.value}} variable references
_VAR_PATTERN = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


class VariableResolutionError(Exception):
    """Raised when a variable path cannot be resolved."""

    def __init__(self, path: str, reason: str) -> None:
        self.path = path
        self.reason = reason
        super().__init__(f"Cannot resolve variable '{{{{{path}}}}}': {reason}")


class ExecutionContext:
    """Holds runtime state for a single workflow run.

    Stores node outputs and workflow variables, and provides methods
    to resolve variable references in input_mapping and Prompt templates.
    """

    def __init__(
        self,
        workflow_variables: dict[str, Any] | None = None,
        initial_input: dict[str, Any] | None = None,
    ) -> None:
        self._node_outputs: dict[str, Any] = {}
        self._workflow_variables: dict[str, Any] = workflow_variables or {}
        # The "input" namespace is the workflow's initial input (from the input node)
        if initial_input:
            self._node_outputs["input"] = initial_input

    def set_node_output(self, node_id: str, output: Any) -> None:
        """Store the output of a completed node."""
        self._node_outputs[node_id] = output

    def get_node_output(self, node_id: str) -> Any:
        """Get the stored output of a node. Returns None if not yet executed."""
        return self._node_outputs.get(node_id)

    def has_node_output(self, node_id: str) -> bool:
        """Check if a node has produced output."""
        return node_id in self._node_outputs

    def resolve_path(self, path: str) -> Any:
        """Resolve a dot-separated variable path.

        Supported root namespaces:
          - input.*          -> initial workflow input
          - node_<id>.*      -> specific node's data (usually .output.*)
          - workflow.variables.* -> workflow-level variables

        Args:
            path: Dot-separated path like "node_research.output.summary"

        Returns:
            The resolved value.

        Raises:
            VariableResolutionError: If the path cannot be resolved.
        """
        parts = path.split(".")
        if not parts:
            raise VariableResolutionError(path, "empty path")

        root = parts[0]

        # workflow.variables.x
        if root == "workflow" and len(parts) >= 2 and parts[1] == "variables":
            obj: Any = self._workflow_variables
            for part in parts[2:]:
                if isinstance(obj, dict) and part in obj:
                    obj = obj[part]
                else:
                    raise VariableResolutionError(
                        path, f"key '{part}' not found in workflow variables"
                    )
            return obj

        # input.x or node_xxx.output.y
        if root in self._node_outputs:
            obj = self._node_outputs[root]
            for part in parts[1:]:
                if isinstance(obj, dict) and part in obj:
                    obj = obj[part]
                elif hasattr(obj, part):
                    obj = getattr(obj, part)
                else:
                    raise VariableResolutionError(
                        path, f"key '{part}' not found in node '{root}' output"
                    )
            return obj

        # Try treating the whole first segment as a node id (e.g. "node_research")
        # that hasn't produced output yet
        raise VariableResolutionError(
            path, f"node '{root}' has not produced output yet"
        )

    def resolve_input_mapping(
        self, mapping: dict[str, str]
    ) -> dict[str, Any]:
        """Resolve an input_mapping dict where values are variable path expressions.

        Args:
            mapping: Dict like {"task": "{{node_input.output.user_request}}"}

        Returns:
            Dict with resolved values.

        Raises:
            VariableResolutionError: If any variable cannot be resolved.
        """
        result: dict[str, Any] = {}
        for key, expr in mapping.items():
            # Check if the value is a simple {{path}} reference
            match = _VAR_PATTERN.fullmatch(expr.strip())
            if match:
                result[key] = self.resolve_path(match.group(1))
            else:
                # It might be a string with embedded variables — resolve all
                result[key] = self.render_template(expr)
        return result

    def render_template(self, template: str) -> str:
        """Render a template string, replacing all {{path}} references.

        Args:
            template: String with {{variable}} placeholders.

        Returns:
            Rendered string with variables replaced by their string values.

        Raises:
            VariableResolutionError: If any variable cannot be resolved.
        """

        def replacer(match: re.Match[str]) -> str:
            path = match.group(1).strip()
            value = self.resolve_path(path)
            if isinstance(value, str):
                return value
            # For non-string values, use JSON-like representation
            import json

            try:
                return json.dumps(value, ensure_ascii=False)
            except (TypeError, ValueError):
                return str(value)

        return _VAR_PATTERN.sub(replacer, template)

    def get_all_outputs(self) -> dict[str, Any]:
        """Get all node outputs (for debugging / logging)."""
        return dict(self._node_outputs)
