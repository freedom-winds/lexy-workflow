"""Prompt template rendering (req.md §10.1, §10.2).

Renders system, user, and negative prompts for AI Agent nodes by
resolving {{variable}} references against the ExecutionContext.

Rendering rules (§10.2):
1. Prompts must be rendered before calling the model.
2. Rendering failure must stop the current node.
3. Rendered prompts must be written into NodeRun.
4. Missing variables must produce a clear error path.
5. Prompt preview must show the rendered result.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.executor.context import ExecutionContext, VariableResolutionError


class PromptRenderError(Exception):
    """Raised when prompt rendering fails."""

    def __init__(self, field: str, path: str, reason: str) -> None:
        self.field = field
        self.path = path
        self.reason = reason
        super().__init__(
            f"Prompt render failed in '{field}': variable '{{{{{path}}}}}' - {reason}"
        )


@dataclass
class RenderedPrompt:
    """The fully rendered prompt ready to send to the model."""

    system: str
    user: str
    negative: str  # appended to system or used as constraint context


@dataclass
class PromptConfig:
    """Raw prompt configuration from the node."""

    system: str = ""
    user_template: str = ""
    negative: str = ""


def render_prompt(
    config: PromptConfig,
    context: ExecutionContext,
    node_input: dict[str, Any] | None = None,
) -> RenderedPrompt:
    """Render all prompt fields by resolving variables.

    Args:
        config: The raw prompt templates from the node configuration.
        context: The execution context with node outputs and variables.
        node_input: Optional resolved input for this specific node
                   (available as direct variable references).

    Returns:
        RenderedPrompt with all variables resolved.

    Raises:
        PromptRenderError: If any variable cannot be resolved.
    """
    try:
        system = context.render_template(config.system) if config.system else ""
    except VariableResolutionError as e:
        raise PromptRenderError("system", e.path, e.reason) from e

    try:
        user = context.render_template(config.user_template) if config.user_template else ""
    except VariableResolutionError as e:
        raise PromptRenderError("user_template", e.path, e.reason) from e

    try:
        negative = context.render_template(config.negative) if config.negative else ""
    except VariableResolutionError as e:
        raise PromptRenderError("negative", e.path, e.reason) from e

    return RenderedPrompt(system=system, user=user, negative=negative)


def preview_prompt(
    config: PromptConfig,
    context: ExecutionContext,
) -> dict[str, str | None]:
    """Preview prompt rendering, returning rendered text or error for each field.

    Unlike render_prompt, this does not raise on failure — it returns
    error messages inline so the UI can show partial previews.

    Returns:
        Dict with keys 'system', 'user', 'negative'. Values are either
        the rendered string or an error message prefixed with '[ERROR] '.
    """
    result: dict[str, str | None] = {}

    for field, template in [
        ("system", config.system),
        ("user", config.user_template),
        ("negative", config.negative),
    ]:
        if not template:
            result[field] = ""
            continue
        try:
            result[field] = context.render_template(template)
        except VariableResolutionError as e:
            result[field] = f"[ERROR] {e}"

    return result
