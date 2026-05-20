"""Non-agent node executors (req.md sections 13, 15).

Implements execution logic for:
  - Loop node: iterates over a collection, executing tools per item
  - Condition node: evaluates an expression and routes to true/false branch
  - Transform node: applies a data transformation expression
  - File output node: writes content to a file in workspace_dir
  - Input node: passes through initial workflow input
  - Output node: collects final workflow outputs
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from app.executor.context import ExecutionContext, VariableResolutionError
from app.executor.node_status import NodeStatus

LOG = logging.getLogger("lexy.executor.nodes")


# ---------------------------------------------------------------------------
# Shared result type
# ---------------------------------------------------------------------------


@dataclass
class NodeExecutionResult:
    """Result of executing any non-agent node."""

    node_id: str
    status: NodeStatus
    output: Any = None
    error: str | None = None
    started_at: float = 0.0
    ended_at: float = 0.0


# ---------------------------------------------------------------------------
# Input Node
# ---------------------------------------------------------------------------


async def execute_input_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
) -> NodeExecutionResult:
    """Input node simply passes through the workflow's initial input.

    The input node's output is whatever was provided as the workflow input.
    """
    node_id = node_config["id"]
    result = NodeExecutionResult(node_id=node_id, status=NodeStatus.RUNNING, started_at=time.time())

    try:
        # The input node's output is the initial workflow input
        output = context.get_node_output("input")
        if output is None:
            output = {}

        # If the node has an output_schema with specific fields, filter
        output_schema = node_config.get("output_schema")
        if output_schema and isinstance(output, dict):
            # Pass through all fields from input
            pass

        result.output = output
        result.status = NodeStatus.SUCCESS
        context.set_node_output(node_id, output)

    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Input node '%s' failed: %s", node_id, e)

    result.ended_at = time.time()
    return result


# ---------------------------------------------------------------------------
# Output Node
# ---------------------------------------------------------------------------


async def execute_output_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
) -> NodeExecutionResult:
    """Output node collects fields from upstream nodes into a final result.

    Config expects a `field_mapping` dict like:
      {"video_path": "{{node_video_export.output.video_path}}", ...}
    """
    node_id = node_config["id"]
    result = NodeExecutionResult(node_id=node_id, status=NodeStatus.RUNNING, started_at=time.time())

    try:
        field_mapping = node_config.get("field_mapping") or node_config.get("input_mapping") or {}
        output: dict[str, Any] = {}

        for field_name, expr in field_mapping.items():
            try:
                resolved = context.resolve_input_mapping({field_name: expr})
                output[field_name] = resolved[field_name]
            except VariableResolutionError:
                # If a field can't be resolved, include None
                output[field_name] = None
                LOG.warning("Output node '%s': field '%s' could not be resolved", node_id, field_name)

        result.output = output
        result.status = NodeStatus.SUCCESS
        context.set_node_output(node_id, output)

    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Output node '%s' failed: %s", node_id, e)

    result.ended_at = time.time()
    return result


# ---------------------------------------------------------------------------
# Condition Node
# ---------------------------------------------------------------------------


async def execute_condition_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
) -> NodeExecutionResult:
    """Condition node evaluates an expression and outputs a routing decision.

    Config:
      expression: str - a simple expression to evaluate (supports basic comparisons)
      true_target: str - node_id to route to if true
      false_target: str - node_id to route to if false

    Output:
      {"result": bool, "target": str}
    """
    node_id = node_config["id"]
    result = NodeExecutionResult(node_id=node_id, status=NodeStatus.RUNNING, started_at=time.time())

    try:
        expression = node_config.get("expression", "true")
        true_target = node_config.get("true_target", "")
        false_target = node_config.get("false_target", "")

        # Resolve any variables in the expression
        try:
            resolved_expr = context.render_template(expression)
        except VariableResolutionError:
            resolved_expr = expression

        # Evaluate the expression safely
        eval_result = _safe_eval_condition(resolved_expr)

        target = true_target if eval_result else false_target
        output = {"result": eval_result, "target": target}

        result.output = output
        result.status = NodeStatus.SUCCESS
        context.set_node_output(node_id, output)

    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Condition node '%s' failed: %s", node_id, e)

    result.ended_at = time.time()
    return result


def _safe_eval_condition(expr: str) -> bool:
    """Safely evaluate a condition expression.

    Supports:
      - "true" / "false" literals
      - Simple comparisons: "x == y", "x != y", "x > y", "x < y"
      - Numeric comparisons
      - String equality
    """
    expr = expr.strip().lower()

    if expr in ("true", "1", "yes"):
        return True
    if expr in ("false", "0", "no", ""):
        return False

    # Try numeric comparison
    for op in ("==", "!=", ">=", "<=", ">", "<"):
        if op in expr:
            parts = expr.split(op, 1)
            if len(parts) == 2:
                left = parts[0].strip()
                right = parts[1].strip()
                try:
                    left_val = float(left) if _is_numeric(left) else left.strip('"\'')
                    right_val = float(right) if _is_numeric(right) else right.strip('"\'')
                    if op == "==":
                        return left_val == right_val
                    elif op == "!=":
                        return left_val != right_val
                    elif op == ">=":
                        return left_val >= right_val
                    elif op == "<=":
                        return left_val <= right_val
                    elif op == ">":
                        return left_val > right_val
                    elif op == "<":
                        return left_val < right_val
                except (ValueError, TypeError):
                    return str(left_val) == str(right_val) if op == "==" else str(left_val) != str(right_val)
            break

    # Default: truthy check
    return bool(expr)


def _is_numeric(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Loop Node
# ---------------------------------------------------------------------------


async def execute_loop_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
    tool_executor: Any = None,
) -> NodeExecutionResult:
    """Loop node iterates over a collection, optionally calling tools per item.

    Config:
      loop_over: str - variable path expression for the collection (e.g. "{{node_x.output.items}}")
      tools: list[str] - tool names to call per iteration
      max_iterations: int - safety limit
      item_variable: str - name to use for current item in context (default: "item")

    Output:
      {"results": [...], "count": int}
    """
    node_id = node_config["id"]
    result = NodeExecutionResult(node_id=node_id, status=NodeStatus.RUNNING, started_at=time.time())

    try:
        loop_over_expr = node_config.get("loop_over", "")
        tools = node_config.get("tools") or []
        max_iterations = node_config.get("max_iterations", 100)

        # Resolve the collection to iterate over
        collection = _resolve_loop_collection(loop_over_expr, context)

        if not isinstance(collection, list):
            raise ValueError(f"loop_over must resolve to a list, got {type(collection).__name__}")

        # Limit iterations
        if len(collection) > max_iterations:
            LOG.warning(
                "Loop node '%s': collection has %d items, limiting to %d",
                node_id, len(collection), max_iterations,
            )
            collection = collection[:max_iterations]

        results: list[Any] = []

        for i, item in enumerate(collection):
            iteration_result: dict[str, Any] = {"index": i, "item": item}

            # Execute tools for this iteration
            if tools and tool_executor:
                for tool_name in tools:
                    try:
                        tool_result = await tool_executor.execute_tool(
                            tool_name, {"item": item, "index": i}
                        )
                        iteration_result[f"tool_{tool_name}"] = tool_result
                    except Exception as e:
                        iteration_result[f"tool_{tool_name}_error"] = str(e)
                        LOG.warning(
                            "Loop node '%s' iteration %d tool '%s' failed: %s",
                            node_id, i, tool_name, e,
                        )
            else:
                # Without tool executor, just collect items
                iteration_result["output"] = item

            results.append(iteration_result)

        output = {"results": results, "count": len(results)}
        result.output = output
        result.status = NodeStatus.SUCCESS
        context.set_node_output(node_id, output)

    except VariableResolutionError as e:
        result.status = NodeStatus.FAILED
        result.error = f"Cannot resolve loop collection: {e}"
        LOG.error("Loop node '%s' failed: %s", node_id, e)
    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Loop node '%s' failed: %s", node_id, e)

    result.ended_at = time.time()
    return result


def _resolve_loop_collection(expr: str, context: ExecutionContext) -> Any:
    """Resolve a loop_over expression to a collection."""
    import re
    # Check if it's a {{path}} expression
    match = re.fullmatch(r"\{\{\s*([\w.]+)\s*\}\}", expr.strip())
    if match:
        return context.resolve_path(match.group(1))

    # Try as a direct JSON array
    try:
        parsed = json.loads(expr)
        if isinstance(parsed, list):
            return parsed
    except json.JSONDecodeError:
        pass

    # Try resolving as a template
    rendered = context.render_template(expr)
    try:
        parsed = json.loads(rendered)
        if isinstance(parsed, list):
            return parsed
    except json.JSONDecodeError:
        pass

    raise VariableResolutionError(expr, "Cannot resolve to a list")


# ---------------------------------------------------------------------------
# Transform Node
# ---------------------------------------------------------------------------


async def execute_transform_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
) -> NodeExecutionResult:
    """Transform node applies a data transformation.

    Config:
      expression: str - a transformation expression or JSON template
      input_mapping: dict - variables to resolve before transform
      output_schema: dict - expected output shape

    The transform node resolves input_mapping, then applies the expression.
    If expression is a JSON template with {{vars}}, it renders them.
    """
    node_id = node_config["id"]
    result = NodeExecutionResult(node_id=node_id, status=NodeStatus.RUNNING, started_at=time.time())

    try:
        expression = node_config.get("expression", "")
        input_mapping = node_config.get("input_mapping") or {}

        # Resolve inputs
        resolved_inputs: dict[str, Any] = {}
        if input_mapping:
            resolved_inputs = context.resolve_input_mapping(input_mapping)

        # Apply transformation
        if expression:
            # Try to render as a template
            try:
                rendered = context.render_template(expression)
                # Try to parse as JSON
                try:
                    output = json.loads(rendered)
                except json.JSONDecodeError:
                    output = {"text": rendered}
            except VariableResolutionError:
                # If template rendering fails, use resolved inputs as output
                output = resolved_inputs
        else:
            # No expression: pass through resolved inputs
            output = resolved_inputs

        result.output = output
        result.status = NodeStatus.SUCCESS
        context.set_node_output(node_id, output)

    except VariableResolutionError as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Transform node '%s' failed: %s", node_id, e)
    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Transform node '%s' failed: %s", node_id, e)

    result.ended_at = time.time()
    return result


# ---------------------------------------------------------------------------
# File Output Node
# ---------------------------------------------------------------------------


async def execute_file_output_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
    workspace_dir: str = "",
) -> NodeExecutionResult:
    """File output node writes content to a file within workspace_dir.

    Config:
      path: str - relative file path (within workspace_dir)
      content_source: str - variable path expression for content
      format: str - "text" | "json" (default: "text")

    Output:
      {"file_path": str, "bytes_written": int}
    """
    import os
    from pathlib import Path

    node_id = node_config["id"]
    result = NodeExecutionResult(node_id=node_id, status=NodeStatus.RUNNING, started_at=time.time())

    try:
        path_template = node_config.get("path", "")
        content_source = node_config.get("content_source", "")
        output_format = node_config.get("format", "text")

        if not path_template:
            raise ValueError("File output node requires a 'path' configuration")

        # Resolve path template
        try:
            file_path = context.render_template(path_template)
        except VariableResolutionError:
            file_path = path_template

        # Resolve content
        if content_source:
            try:
                content = context.resolve_input_mapping({"content": content_source})["content"]
            except VariableResolutionError as e:
                raise ValueError(f"Cannot resolve content_source: {e}") from e
        else:
            content = ""

        # Ensure path is within workspace_dir
        if workspace_dir:
            workspace = Path(workspace_dir).resolve()
            target = (workspace / file_path).resolve()
            if not str(target).startswith(str(workspace)):
                raise ValueError(f"Path '{file_path}' escapes workspace_dir")
            full_path = target
        else:
            full_path = Path(file_path)

        # Create parent directories
        full_path.parent.mkdir(parents=True, exist_ok=True)

        # Write content
        if output_format == "json":
            if isinstance(content, (dict, list)):
                content_str = json.dumps(content, ensure_ascii=False, indent=2)
            else:
                content_str = str(content)
        else:
            content_str = str(content) if not isinstance(content, str) else content

        full_path.write_text(content_str, encoding="utf-8")
        bytes_written = len(content_str.encode("utf-8"))

        output = {"file_path": str(full_path), "bytes_written": bytes_written}
        result.output = output
        result.status = NodeStatus.SUCCESS
        context.set_node_output(node_id, output)

    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("File output node '%s' failed: %s", node_id, e)

    result.ended_at = time.time()
    return result


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------


async def execute_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
    *,
    tool_executor: Any = None,
    workspace_dir: str = "",
) -> NodeExecutionResult:
    """Dispatch execution to the appropriate node executor based on type.

    Args:
        node_config: The node configuration dict (must have 'id' and 'type').
        context: The workflow execution context.
        tool_executor: Optional MCP tool executor for loop nodes.
        workspace_dir: Workspace directory for file operations.

    Returns:
        NodeExecutionResult with status and output.
    """
    node_type = node_config.get("type", "unknown")

    if node_type == "input":
        return await execute_input_node(node_config, context)
    elif node_type == "output":
        return await execute_output_node(node_config, context)
    elif node_type == "condition":
        return await execute_condition_node(node_config, context)
    elif node_type == "loop":
        return await execute_loop_node(node_config, context, tool_executor)
    elif node_type == "transform":
        return await execute_transform_node(node_config, context)
    elif node_type == "file_output":
        return await execute_file_output_node(node_config, context, workspace_dir)
    else:
        return NodeExecutionResult(
            node_id=node_config.get("id", "unknown"),
            status=NodeStatus.FAILED,
            error=f"Unknown node type: {node_type}",
            started_at=time.time(),
            ended_at=time.time(),
        )


__all__ = [
    "NodeExecutionResult",
    "execute_condition_node",
    "execute_file_output_node",
    "execute_input_node",
    "execute_loop_node",
    "execute_node",
    "execute_output_node",
    "execute_transform_node",
]
