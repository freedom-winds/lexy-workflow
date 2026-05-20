"""AI Agent node core execution loop (req.md section 14, items 1-15).

Execution sequence:
  1.  Read input_mapping
  2.  Resolve variables from context
  3.  Render Prompt
  4.  Load enabled Skills
  5.  Merge Skill default Prompt with user Prompt
  6.  Generate tools list from MCP permissions
  7.  Call model
  8.  If model requests tool call, check permissions
  9.  If tool is high-risk, enter human confirmation
  10. Execute tool call
  11. Return tool result to model
  12. Repeat tool call loop until final result or max_tool_calls
  13. Validate output Schema
  14. Write NodeRun
  15. Write result to workflow context
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from app.adapters.base import (
    AdapterContext,
    AdapterError,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    ChatTool,
    ChatToolCall,
    build_context,
    get_adapter,
)
from app.executor.context import ExecutionContext, VariableResolutionError
from app.executor.node_status import ErrorPolicy, NodeStatus
from app.executor.prompt_renderer import (
    PromptConfig,
    PromptRenderError,
    RenderedPrompt,
    render_prompt,
)

LOG = logging.getLogger("lexy.executor.agent")


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


class AgentExecutionError(Exception):
    """Raised when the agent execution loop encounters a fatal error."""

    def __init__(self, message: str, *, phase: str = "", details: Any = None) -> None:
        self.phase = phase
        self.details = details
        super().__init__(message)


class HumanConfirmationRequired(Exception):
    """Raised when a tool call requires human confirmation before proceeding.

    The orchestrator should pause the node (waiting_for_confirmation) and
    resume after the user approves or rejects.
    """

    def __init__(self, tool_call: ChatToolCall, reason: str = "") -> None:
        self.tool_call = tool_call
        self.reason = reason
        super().__init__(f"Human confirmation required for tool: {tool_call.name}")


@dataclass
class ToolCallRecord:
    """Record of a single tool call within the agent loop."""

    tool_name: str
    arguments: dict[str, Any]
    result: Any = None
    error: str | None = None
    duration_ms: float = 0.0
    required_confirmation: bool = False


@dataclass
class NodeRunResult:
    """The complete result of executing an AI Agent node.

    This maps to the NodeRun data structure in req.md section 7.7.
    """

    node_id: str
    status: NodeStatus
    input: dict[str, Any] = field(default_factory=dict)
    rendered_prompt: dict[str, str] = field(default_factory=dict)
    model_request: dict[str, Any] = field(default_factory=dict)
    model_response: dict[str, Any] = field(default_factory=dict)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    output: Any = None
    error: str | None = None
    started_at: float = 0.0
    ended_at: float = 0.0


@dataclass
class AgentNodeConfig:
    """Parsed configuration for an AI Agent node (from req.md section 7.4)."""

    node_id: str
    name: str = ""
    description: str = ""
    enabled: bool = True

    # Input mapping: key -> "{{variable.path}}" expression
    input_mapping: dict[str, str] = field(default_factory=dict)

    # Prompt templates
    prompt: PromptConfig = field(default_factory=PromptConfig)

    # Model configuration
    provider_id: str = ""
    model: str = ""
    temperature: float = 0.7
    top_p: float = 1.0
    max_tokens: int = 4096
    stream: bool = False
    reasoning_enabled: bool = False
    reasoning_effort: str = "medium"
    thinking_budget_tokens: int = 0

    # Skills
    skills: list[str] = field(default_factory=list)

    # MCP permissions
    mcp_allow: list[str] = field(default_factory=list)
    mcp_require_confirmation: list[str] = field(default_factory=list)
    max_tool_calls: int = 10

    # Output schema (JSON Schema for validation)
    output_schema: dict[str, Any] | None = None

    # Execution policy
    timeout_seconds: int = 300
    retry_count: int = 1
    on_error: ErrorPolicy = ErrorPolicy.STOP_WORKFLOW


def parse_agent_config(node_data: dict[str, Any]) -> AgentNodeConfig:
    """Parse a raw node dict into AgentNodeConfig."""
    prompt_raw = node_data.get("prompt") or {}
    model_cfg = node_data.get("model_config") or {}
    mcp_perms = node_data.get("mcp_permissions") or {}
    execution = node_data.get("execution") or {}

    return AgentNodeConfig(
        node_id=node_data["id"],
        name=node_data.get("name", ""),
        description=node_data.get("description", ""),
        enabled=node_data.get("enabled", True),
        input_mapping=node_data.get("input_mapping") or {},
        prompt=PromptConfig(
            system=prompt_raw.get("system", ""),
            user_template=prompt_raw.get("user_template", ""),
            negative=prompt_raw.get("negative", ""),
        ),
        provider_id=model_cfg.get("provider_id", ""),
        model=model_cfg.get("model", ""),
        temperature=model_cfg.get("temperature", 0.7),
        top_p=model_cfg.get("top_p", 1.0),
        max_tokens=model_cfg.get("max_tokens", 4096),
        stream=model_cfg.get("stream", False),
        reasoning_enabled=model_cfg.get("reasoning_enabled", False),
        reasoning_effort=model_cfg.get("reasoning_effort", "medium"),
        thinking_budget_tokens=model_cfg.get("thinking_budget_tokens", 0),
        skills=node_data.get("skills") or [],
        mcp_allow=mcp_perms.get("allow") or [],
        mcp_require_confirmation=mcp_perms.get("require_confirmation") or [],
        max_tool_calls=mcp_perms.get("max_tool_calls", 10),
        output_schema=node_data.get("output_schema"),
        timeout_seconds=execution.get("timeout_seconds", 300),
        retry_count=execution.get("retry_count", 1),
        on_error=ErrorPolicy(execution.get("on_error", "stop_workflow")),
    )


# ---------------------------------------------------------------------------
# Skill integration (placeholder until Phase 6)
# ---------------------------------------------------------------------------


@dataclass
class SkillPrompt:
    """A Skill's default prompt contribution."""

    system_append: str = ""
    user_prepend: str = ""
    output_schema: dict[str, Any] | None = None


class SkillRegistry:
    """Registry for loading Skill definitions.

    This is a placeholder that will be replaced with the full Skill system
    in Phase 6. For now it returns empty prompts.
    """

    def load_skill(self, skill_id: str) -> SkillPrompt | None:
        """Load a skill by ID. Returns None if not found."""
        # Phase 6 will implement the full skill registry
        LOG.debug("Skill '%s' requested but skill system not yet implemented", skill_id)
        return None


# Global skill registry instance (will be replaced in Phase 6)
_skill_registry = SkillRegistry()


def get_skill_registry() -> SkillRegistry:
    """Get the global skill registry."""
    return _skill_registry


# ---------------------------------------------------------------------------
# MCP Tool integration (placeholder until Phase 5)
# ---------------------------------------------------------------------------


class MCPToolRegistry:
    """Registry for MCP tools available to agent nodes.

    Placeholder until Phase 5 implements the full MCP tool framework.
    """

    def get_tools_for_node(
        self, allow_list: list[str]
    ) -> list[ChatTool]:
        """Get ChatTool definitions for the allowed tool names."""
        # Phase 5 will implement the full tool registry
        LOG.debug("MCP tools requested: %s (not yet implemented)", allow_list)
        return []

    def is_high_risk(self, tool_name: str) -> bool:
        """Check if a tool requires human confirmation."""
        # Default high-risk tools per req.md
        HIGH_RISK_DEFAULTS = {
            "filesystem.write_file",
            "shell.exec",
            "http.post",
        }
        return tool_name in HIGH_RISK_DEFAULTS

    async def execute_tool(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> Any:
        """Execute a tool and return its result."""
        # Phase 5 will implement actual tool execution
        raise AgentExecutionError(
            f"Tool '{tool_name}' execution not yet implemented",
            phase="tool_execution",
        )


_mcp_registry = MCPToolRegistry()


def get_mcp_registry() -> MCPToolRegistry:
    """Get the global MCP tool registry."""
    return _mcp_registry


# ---------------------------------------------------------------------------
# Output schema validation
# ---------------------------------------------------------------------------


def validate_output_schema(output: Any, schema: dict[str, Any] | None) -> tuple[bool, str]:
    """Validate output against a JSON Schema.

    Returns (is_valid, error_message). If schema is None, always valid.
    Uses a lightweight check: verifies required fields and basic types.
    A full jsonschema validator can be added later.
    """
    if schema is None:
        return True, ""

    if not isinstance(output, dict):
        # Try to parse as JSON if it's a string
        if isinstance(output, str):
            try:
                output = json.loads(output)
            except json.JSONDecodeError:
                return False, "Output is not valid JSON"
        else:
            return False, f"Expected object output, got {type(output).__name__}"

    # Check required fields
    required = schema.get("required", [])
    properties = schema.get("properties", {})

    for field_name in required:
        if field_name not in output:
            return False, f"Missing required field: '{field_name}'"

    # Basic type checking for present fields
    for field_name, field_schema in properties.items():
        if field_name not in output:
            continue
        value = output[field_name]
        expected_type = field_schema.get("type")
        if expected_type == "string" and not isinstance(value, str):
            return False, f"Field '{field_name}' should be string, got {type(value).__name__}"
        elif expected_type == "number" and not isinstance(value, (int, float)):
            return False, f"Field '{field_name}' should be number, got {type(value).__name__}"
        elif expected_type == "integer" and not isinstance(value, int):
            return False, f"Field '{field_name}' should be integer, got {type(value).__name__}"
        elif expected_type == "boolean" and not isinstance(value, bool):
            return False, f"Field '{field_name}' should be boolean, got {type(value).__name__}"
        elif expected_type == "array" and not isinstance(value, list):
            return False, f"Field '{field_name}' should be array, got {type(value).__name__}"
        elif expected_type == "object" and not isinstance(value, dict):
            return False, f"Field '{field_name}' should be object, got {type(value).__name__}"

    return True, ""


# ---------------------------------------------------------------------------
# Core execution loop
# ---------------------------------------------------------------------------


@dataclass
class AgentExecutorDeps:
    """Dependencies injected into the agent executor.

    This allows testing without real DB/network calls.
    """

    # Provider lookup: provider_id -> (Provider ORM, decrypted api_key)
    get_provider: Any = None  # Callable[[str], tuple[Provider, str]]
    # Model lookup: provider_id + model_name -> Model ORM
    get_model: Any = None  # Callable[[str, str], Model | None]
    # Skill registry
    skill_registry: SkillRegistry = field(default_factory=get_skill_registry)
    # MCP tool registry
    mcp_registry: MCPToolRegistry = field(default_factory=get_mcp_registry)


async def execute_agent_node(
    config: AgentNodeConfig,
    context: ExecutionContext,
    deps: AgentExecutorDeps,
) -> NodeRunResult:
    """Execute an AI Agent node following req.md section 14 steps 1-15.

    Args:
        config: Parsed agent node configuration.
        context: The workflow execution context with upstream outputs.
        deps: Injectable dependencies for provider/model/tool access.

    Returns:
        NodeRunResult with the complete execution record.

    Raises:
        HumanConfirmationRequired: If a tool call needs human approval.
        AgentExecutionError: If a fatal error occurs.
    """
    result = NodeRunResult(
        node_id=config.node_id,
        status=NodeStatus.RUNNING,
        started_at=time.time(),
    )

    try:
        # --- Step 1-2: Read input_mapping and resolve variables ---
        resolved_input = _resolve_input(config, context)
        result.input = resolved_input

        # --- Step 3: Render Prompt ---
        rendered = _render_prompts(config, context)
        result.rendered_prompt = {
            "system": rendered.system,
            "user": rendered.user,
            "negative": rendered.negative,
        }

        # --- Step 4-5: Load Skills and merge prompts ---
        final_system, final_user = _merge_skill_prompts(
            config, rendered, deps.skill_registry
        )

        # --- Step 6: Generate tools list from MCP permissions ---
        tools = deps.mcp_registry.get_tools_for_node(config.mcp_allow)

        # --- Step 7: Build and send initial model request ---
        messages = _build_initial_messages(final_system, final_user, rendered.negative)
        chat_request = _build_chat_request(config, messages, tools)
        result.model_request = chat_request.model_dump()

        # Get provider and adapter
        if deps.get_provider is None:
            raise AgentExecutionError(
                "No provider lookup configured", phase="model_call"
            )
        provider, api_key = deps.get_provider(config.provider_id)
        model_record = None
        if deps.get_model:
            model_record = deps.get_model(config.provider_id, config.model)

        adapter = get_adapter(provider.type)
        adapter_ctx = build_context(provider, api_key)

        # --- Steps 7-12: Model call + tool loop ---
        response = await _run_model_loop(
            adapter=adapter,
            adapter_ctx=adapter_ctx,
            chat_request=chat_request,
            model_record=model_record,
            config=config,
            deps=deps,
            result=result,
        )

        result.model_response = response.model_dump()

        # --- Step 13: Validate output schema ---
        output = _extract_output(response, config)
        is_valid, validation_error = validate_output_schema(output, config.output_schema)
        if not is_valid:
            raise AgentExecutionError(
                f"Output schema validation failed: {validation_error}",
                phase="schema_validation",
                details={"output": output, "error": validation_error},
            )

        result.output = output
        result.status = NodeStatus.SUCCESS

        # --- Step 15: Write result to workflow context ---
        context.set_node_output(config.node_id, output)

    except HumanConfirmationRequired:
        result.status = NodeStatus.WAITING_FOR_CONFIRMATION
        result.ended_at = time.time()
        raise
    except AgentExecutionError as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Agent node '%s' failed at phase '%s': %s", config.node_id, e.phase, e)
        raise
    except VariableResolutionError as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Agent node '%s' variable resolution failed: %s", config.node_id, e)
        raise AgentExecutionError(str(e), phase="input_resolution") from e
    except PromptRenderError as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Agent node '%s' prompt render failed: %s", config.node_id, e)
        raise AgentExecutionError(str(e), phase="prompt_render") from e
    except AdapterError as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.error("Agent node '%s' adapter error: %s", config.node_id, e)
        raise AgentExecutionError(str(e), phase="model_call") from e
    except Exception as e:
        result.status = NodeStatus.FAILED
        result.error = str(e)
        LOG.exception("Agent node '%s' unexpected error", config.node_id)
        raise AgentExecutionError(
            f"Unexpected error: {e}", phase="unknown"
        ) from e
    finally:
        result.ended_at = time.time()

    return result


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _resolve_input(
    config: AgentNodeConfig, context: ExecutionContext
) -> dict[str, Any]:
    """Step 1-2: Read input_mapping and resolve variables."""
    if not config.input_mapping:
        return {}
    return context.resolve_input_mapping(config.input_mapping)


def _render_prompts(
    config: AgentNodeConfig, context: ExecutionContext
) -> RenderedPrompt:
    """Step 3: Render prompt templates."""
    return render_prompt(config.prompt, context)


def _merge_skill_prompts(
    config: AgentNodeConfig,
    rendered: RenderedPrompt,
    skill_registry: SkillRegistry,
) -> tuple[str, str]:
    """Steps 4-5: Load Skills and merge their prompts with user prompts.

    Skill system prompt is appended to the rendered system prompt.
    Skill user prepend is prepended to the rendered user prompt.

    Returns:
        (final_system, final_user) merged prompt strings.
    """
    system_parts = [rendered.system] if rendered.system else []
    user_parts = []

    for skill_id in config.skills:
        skill = skill_registry.load_skill(skill_id)
        if skill is None:
            LOG.warning("Skill '%s' not found, skipping", skill_id)
            continue
        if skill.system_append:
            system_parts.append(skill.system_append)
        if skill.user_prepend:
            user_parts.append(skill.user_prepend)

    user_parts.append(rendered.user)

    # Append negative prompt as constraint to system if present
    if rendered.negative:
        system_parts.append(f"\n[Constraints]\n{rendered.negative}")

    final_system = "\n\n".join(p for p in system_parts if p)
    final_user = "\n\n".join(p for p in user_parts if p)

    return final_system, final_user


def _build_initial_messages(
    system: str, user: str, negative: str
) -> list[ChatMessage]:
    """Build the initial message list for the model call."""
    messages: list[ChatMessage] = []
    # User message is always present
    if user:
        messages.append(ChatMessage(role="user", content=user))
    else:
        messages.append(ChatMessage(role="user", content=""))
    return messages


def _build_chat_request(
    config: AgentNodeConfig,
    messages: list[ChatMessage],
    tools: list[ChatTool],
) -> ChatRequest:
    """Build a ChatRequest from the agent config and messages."""
    return ChatRequest(
        model=config.model,
        messages=messages,
        system=None,  # system is passed separately below
        temperature=config.temperature,
        top_p=config.top_p,
        max_tokens=config.max_tokens,
        stream=False,  # executor always uses non-streaming
        tools=tools,
        tool_choice="auto" if tools else None,
        reasoning_enabled=config.reasoning_enabled,
        reasoning_effort=config.reasoning_effort,
        thinking_budget_tokens=config.thinking_budget_tokens,
    )


async def _run_model_loop(
    adapter: Any,
    adapter_ctx: AdapterContext,
    chat_request: ChatRequest,
    model_record: Any,
    config: AgentNodeConfig,
    deps: AgentExecutorDeps,
    result: NodeRunResult,
) -> ChatResponse:
    """Steps 7-12: Call model, handle tool calls in a loop.

    Repeats until:
      - Model returns a final text response (no tool calls)
      - max_tool_calls is reached
      - A tool requires human confirmation (raises HumanConfirmationRequired)
    """
    # Set system prompt on the request
    system_prompt = result.rendered_prompt.get("system", "")
    negative = result.rendered_prompt.get("negative", "")
    # Merge system + negative as constraints
    system_parts = [system_prompt]
    if negative:
        system_parts.append(f"\n[Constraints]\n{negative}")
    chat_request.system = "\n\n".join(p for p in system_parts if p) or None

    tool_call_count = 0
    conversation_messages = list(chat_request.messages)

    while True:
        # Update messages in request
        chat_request.messages = conversation_messages

        # Call the model
        response = await adapter.chat(
            adapter_ctx, chat_request, model_record=model_record
        )

        # If no tool calls, we're done
        if not response.tool_calls:
            return response

        # Process each tool call
        for tool_call in response.tool_calls:
            tool_call_count += 1

            # Check max_tool_calls limit
            if tool_call_count > config.max_tool_calls:
                LOG.warning(
                    "Node '%s' reached max_tool_calls (%d), stopping loop",
                    config.node_id,
                    config.max_tool_calls,
                )
                return response

            # Step 8: Permission check
            if tool_call.name not in config.mcp_allow:
                LOG.warning(
                    "Tool '%s' not in allow list for node '%s', skipping",
                    tool_call.name,
                    config.node_id,
                )
                # Add error result to conversation
                conversation_messages.append(
                    ChatMessage(
                        role="assistant",
                        content=response.text or "",
                    )
                )
                conversation_messages.append(
                    ChatMessage(
                        role="tool",
                        content=json.dumps(
                            {"error": f"Tool '{tool_call.name}' is not permitted"},
                            ensure_ascii=False,
                        ),
                        tool_call_id=tool_call.id,
                    )
                )
                continue

            # Step 9: High-risk tool confirmation
            requires_confirmation = (
                tool_call.name in config.mcp_require_confirmation
                or deps.mcp_registry.is_high_risk(tool_call.name)
            )

            if requires_confirmation:
                # Record the tool call before raising
                record = ToolCallRecord(
                    tool_name=tool_call.name,
                    arguments=tool_call.arguments,
                    required_confirmation=True,
                )
                result.tool_calls.append(record)
                raise HumanConfirmationRequired(
                    tool_call,
                    reason=f"Tool '{tool_call.name}' requires human confirmation",
                )

            # Step 10: Execute tool
            record = ToolCallRecord(
                tool_name=tool_call.name,
                arguments=tool_call.arguments,
            )
            start_time = time.time()
            try:
                tool_result = await deps.mcp_registry.execute_tool(
                    tool_call.name, tool_call.arguments
                )
                record.result = tool_result
            except Exception as e:
                record.error = str(e)
                tool_result = {"error": str(e)}
            record.duration_ms = (time.time() - start_time) * 1000
            result.tool_calls.append(record)

            # Step 11: Return tool result to model
            conversation_messages.append(
                ChatMessage(
                    role="assistant",
                    content=response.text or "",
                )
            )
            tool_result_str = (
                json.dumps(tool_result, ensure_ascii=False)
                if not isinstance(tool_result, str)
                else tool_result
            )
            conversation_messages.append(
                ChatMessage(
                    role="tool",
                    content=tool_result_str,
                    tool_call_id=tool_call.id,
                )
            )

        # If we processed all tool calls and hit max, return last response
        if tool_call_count >= config.max_tool_calls:
            return response

        # Step 12: Loop back to call model again with tool results


def _extract_output(response: ChatResponse, config: AgentNodeConfig) -> Any:
    """Extract structured output from the model response.

    If output_schema is defined, attempts to parse the response text as JSON.
    Otherwise returns the raw text.
    """
    text = response.text.strip()

    if config.output_schema is None:
        return {"text": text} if text else {}

    # Try to extract JSON from the response
    # Models often wrap JSON in ```json ... ``` blocks
    json_text = text
    if "```json" in json_text:
        start = json_text.index("```json") + 7
        end = json_text.index("```", start)
        json_text = json_text[start:end].strip()
    elif "```" in json_text:
        start = json_text.index("```") + 3
        end = json_text.index("```", start)
        json_text = json_text[start:end].strip()

    try:
        return json.loads(json_text)
    except json.JSONDecodeError:
        # If the whole text is not JSON, wrap it
        return {"text": text}


__all__ = [
    "AgentExecutionError",
    "AgentExecutorDeps",
    "AgentNodeConfig",
    "HumanConfirmationRequired",
    "MCPToolRegistry",
    "NodeRunResult",
    "SkillPrompt",
    "SkillRegistry",
    "ToolCallRecord",
    "execute_agent_node",
    "get_mcp_registry",
    "get_skill_registry",
    "parse_agent_config",
    "validate_output_schema",
]
