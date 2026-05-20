"""Test suite for agent_executor.py and node_status.py."""

import sys
sys.path.insert(0, r'f:\projects\lexy_workflow\backend')

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, Optional

from app.executor.node_status import (
    NodeStatus, ErrorPolicy, can_transition, validate_transition,
    is_terminal, InvalidTransitionError,
)
from app.executor.agent_executor import (
    AgentNodeConfig, AgentExecutorDeps, AgentExecutionError,
    HumanConfirmationRequired, NodeRunResult, ToolCallRecord,
    MCPToolRegistry, SkillRegistry, SkillPrompt,
    parse_agent_config, validate_output_schema, execute_agent_node,
)
from app.executor.context import ExecutionContext
from app.executor.prompt_renderer import PromptConfig
from app.adapters.base import ChatResponse, ChatToolCall


# ---- Node Status Machine Tests ----

def test_status_transitions():
    """Test valid and invalid state transitions."""
    # Valid transitions
    assert can_transition(NodeStatus.PENDING, NodeStatus.RUNNING)
    assert can_transition(NodeStatus.PENDING, NodeStatus.SKIPPED)
    assert can_transition(NodeStatus.PENDING, NodeStatus.CANCELLED)
    assert can_transition(NodeStatus.RUNNING, NodeStatus.SUCCESS)
    assert can_transition(NodeStatus.RUNNING, NodeStatus.FAILED)
    assert can_transition(NodeStatus.RUNNING, NodeStatus.WAITING_FOR_CONFIRMATION)
    assert can_transition(NodeStatus.RUNNING, NodeStatus.CANCELLED)
    assert can_transition(NodeStatus.WAITING_FOR_CONFIRMATION, NodeStatus.RUNNING)
    assert can_transition(NodeStatus.WAITING_FOR_CONFIRMATION, NodeStatus.SUCCESS)
    assert can_transition(NodeStatus.WAITING_FOR_CONFIRMATION, NodeStatus.CANCELLED)
    assert can_transition(NodeStatus.FAILED, NodeStatus.RUNNING)  # retry

    # Invalid transitions
    assert not can_transition(NodeStatus.SUCCESS, NodeStatus.RUNNING)
    assert not can_transition(NodeStatus.SUCCESS, NodeStatus.FAILED)
    assert not can_transition(NodeStatus.SKIPPED, NodeStatus.RUNNING)
    assert not can_transition(NodeStatus.CANCELLED, NodeStatus.RUNNING)
    assert not can_transition(NodeStatus.PENDING, NodeStatus.SUCCESS)
    assert not can_transition(NodeStatus.PENDING, NodeStatus.FAILED)

    print("[PASS] test_status_transitions")


def test_terminal_states():
    """Test terminal state detection."""
    assert is_terminal(NodeStatus.SUCCESS)
    assert is_terminal(NodeStatus.SKIPPED)
    assert is_terminal(NodeStatus.CANCELLED)
    assert not is_terminal(NodeStatus.PENDING)
    assert not is_terminal(NodeStatus.RUNNING)
    assert not is_terminal(NodeStatus.WAITING_FOR_CONFIRMATION)
    assert not is_terminal(NodeStatus.FAILED)  # can retry

    print("[PASS] test_terminal_states")


def test_validate_transition_raises():
    """Test that invalid transitions raise InvalidTransitionError."""
    try:
        validate_transition(NodeStatus.SUCCESS, NodeStatus.RUNNING)
        assert False, "Should have raised"
    except InvalidTransitionError as e:
        assert e.current == NodeStatus.SUCCESS
        assert e.target == NodeStatus.RUNNING

    print("[PASS] test_validate_transition_raises")


def test_error_policy_values():
    """Test ErrorPolicy enum values."""
    assert ErrorPolicy.STOP_WORKFLOW.value == "stop_workflow"
    assert ErrorPolicy.CONTINUE.value == "continue"
    assert ErrorPolicy.SKIP_DOWNSTREAM.value == "skip_downstream"
    assert ErrorPolicy.RETRY.value == "retry"

    print("[PASS] test_error_policy_values")


# ---- Parse Config Tests ----

def test_parse_agent_config():
    """Test parsing a full node config dict."""
    node_data = {
        "id": "node_script_writer",
        "type": "agent",
        "name": "Script Writer",
        "description": "Writes video scripts",
        "enabled": True,
        "input_mapping": {
            "task": "{{node_task_understanding.output}}",
            "research": "{{node_research.output}}"
        },
        "prompt": {
            "system": "You are a script writer.",
            "user_template": "Write a script about {{task}}.",
            "negative": "Do not make things up."
        },
        "model_config": {
            "provider_id": "prov_001",
            "model": "gpt-4",
            "temperature": 0.6,
            "top_p": 1,
            "max_tokens": 4096,
            "stream": True,
            "reasoning_enabled": True,
            "reasoning_effort": "medium",
            "thinking_budget_tokens": 4096
        },
        "skills": ["video_script_writing"],
        "mcp_permissions": {
            "allow": ["browser.search"],
            "require_confirmation": ["filesystem.write_file"],
            "max_tool_calls": 5
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "sections": {"type": "array"}
            },
            "required": ["sections"]
        },
        "execution": {
            "timeout_seconds": 300,
            "retry_count": 1,
            "on_error": "stop_workflow"
        }
    }

    config = parse_agent_config(node_data)
    assert config.node_id == "node_script_writer"
    assert config.name == "Script Writer"
    assert config.provider_id == "prov_001"
    assert config.model == "gpt-4"
    assert config.temperature == 0.6
    assert config.max_tokens == 4096
    assert config.reasoning_enabled is True
    assert config.skills == ["video_script_writing"]
    assert config.mcp_allow == ["browser.search"]
    assert config.mcp_require_confirmation == ["filesystem.write_file"]
    assert config.max_tool_calls == 5
    assert config.output_schema is not None
    assert config.on_error == ErrorPolicy.STOP_WORKFLOW
    assert config.prompt.system == "You are a script writer."
    assert config.prompt.user_template == "Write a script about {{task}}."

    print("[PASS] test_parse_agent_config")


def test_parse_agent_config_defaults():
    """Test parsing with minimal data uses sensible defaults."""
    node_data = {"id": "node_minimal"}
    config = parse_agent_config(node_data)
    assert config.node_id == "node_minimal"
    assert config.name == ""
    assert config.temperature == 0.7
    assert config.max_tokens == 4096
    assert config.max_tool_calls == 10
    assert config.on_error == ErrorPolicy.STOP_WORKFLOW

    print("[PASS] test_parse_agent_config_defaults")


# ---- Output Schema Validation Tests ----

def test_validate_output_no_schema():
    """No schema means always valid."""
    ok, err = validate_output_schema({"anything": True}, None)
    assert ok
    assert err == ""

    print("[PASS] test_validate_output_no_schema")


def test_validate_output_required_fields():
    """Missing required field should fail."""
    schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "count": {"type": "number"}
        },
        "required": ["title"]
    }

    ok, err = validate_output_schema({"title": "hello"}, schema)
    assert ok

    ok, err = validate_output_schema({"count": 5}, schema)
    assert not ok
    assert "title" in err

    print("[PASS] test_validate_output_required_fields")


def test_validate_output_type_check():
    """Type mismatch should fail."""
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "number"},
            "items": {"type": "array"},
            "active": {"type": "boolean"}
        },
        "required": []
    }

    # All correct types
    ok, _ = validate_output_schema(
        {"name": "Alice", "age": 30, "items": [1, 2], "active": True}, schema
    )
    assert ok

    # Wrong type for name
    ok, err = validate_output_schema({"name": 123}, schema)
    assert not ok
    assert "string" in err

    # Wrong type for items
    ok, err = validate_output_schema({"items": "not an array"}, schema)
    assert not ok
    assert "array" in err

    print("[PASS] test_validate_output_type_check")


def test_validate_output_json_string():
    """String output should be parsed as JSON if schema exists."""
    schema = {
        "type": "object",
        "properties": {"result": {"type": "string"}},
        "required": ["result"]
    }

    ok, _ = validate_output_schema('{"result": "hello"}', schema)
    assert ok

    ok, err = validate_output_schema("not json", schema)
    assert not ok

    print("[PASS] test_validate_output_json_string")


# ---- Skill Merge Tests ----

def test_skill_merge_prompts():
    """Test that skill prompts are correctly merged."""
    from app.executor.agent_executor import _merge_skill_prompts, SkillPrompt, SkillRegistry
    from app.executor.prompt_renderer import RenderedPrompt

    class TestSkillRegistry(SkillRegistry):
        def load_skill(self, skill_id):
            if skill_id == "test_skill":
                return SkillPrompt(
                    system_append="[Skill System] You are a specialized agent.",
                    user_prepend="[Skill Context] Follow these guidelines:",
                )
            return None

    config = AgentNodeConfig(
        node_id="test",
        skills=["test_skill"],
    )
    rendered = RenderedPrompt(
        system="Base system prompt.",
        user="User request here.",
        negative="Do not do X.",
    )
    registry = TestSkillRegistry()

    final_system, final_user = _merge_skill_prompts(config, rendered, registry)

    assert "Base system prompt." in final_system
    assert "[Skill System] You are a specialized agent." in final_system
    assert "[Constraints]" in final_system
    assert "Do not do X." in final_system

    assert "[Skill Context] Follow these guidelines:" in final_user
    assert "User request here." in final_user

    print("[PASS] test_skill_merge_prompts")


# ---- Agent Execution Test (Mock Adapter) ----

class MockProvider:
    """Minimal mock of Provider ORM."""
    def __init__(self):
        self.type = "openai_compatible"
        self.base_url = "http://localhost:11434/v1"
        self.timeout_seconds = 120
        self.extra_headers = {}


class MockAdapter:
    """Mock adapter that returns a fixed response."""
    type_name = "openai_compatible"

    def __init__(self, response_text="Mock response", tool_calls=None):
        self._response_text = response_text
        self._tool_calls = tool_calls or []
        self._call_count = 0

    async def chat(self, ctx, request, *, model_record=None):
        self._call_count += 1
        # On second call (after tool), return no tool calls
        if self._call_count > 1:
            return ChatResponse(
                text=self._response_text,
                finish_reason="stop",
                tool_calls=[],
                usage={"prompt_tokens": 10, "completion_tokens": 20},
                raw={},
            )
        return ChatResponse(
            text=self._response_text,
            finish_reason="stop" if not self._tool_calls else "tool_calls",
            tool_calls=self._tool_calls,
            usage={"prompt_tokens": 10, "completion_tokens": 20},
            raw={},
        )


async def test_execute_agent_simple():
    """Test simple agent execution without tools."""
    import app.adapters.base as base_mod
    import app.executor.agent_executor as agent_mod

    # Monkey-patch get_adapter in BOTH modules
    mock_adapter = MockAdapter(response_text="Hello from mock model")
    original_get_adapter = base_mod.get_adapter
    original_agent_get_adapter = agent_mod.get_adapter

    def mock_get_adapter(provider_type):
        return mock_adapter

    base_mod.get_adapter = mock_get_adapter
    agent_mod.get_adapter = mock_get_adapter

    try:
        config = AgentNodeConfig(
            node_id="test_node",
            name="Test Node",
            provider_id="prov_001",
            model="test-model",
            prompt=PromptConfig(
                system="You are helpful.",
                user_template="Hello world",
            ),
        )

        context = ExecutionContext(initial_input={"request": "test"})
        deps = AgentExecutorDeps(
            get_provider=lambda pid: (MockProvider(), "fake-key"),
            get_model=lambda pid, mname: None,
        )

        result = await execute_agent_node(config, context, deps)

        assert result.status == NodeStatus.SUCCESS
        assert result.node_id == "test_node"
        assert result.output is not None
        assert "text" in result.output
        assert result.output["text"] == "Hello from mock model"
        assert result.error is None
        assert result.started_at > 0
        assert result.ended_at >= result.started_at
        assert result.rendered_prompt["system"] == "You are helpful."
        assert result.rendered_prompt["user"] == "Hello world"

        # Check context was updated
        node_output = context.get_node_output("test_node")
        assert node_output is not None
        assert node_output["text"] == "Hello from mock model"

        print("[PASS] test_execute_agent_simple")
    finally:
        base_mod.get_adapter = original_get_adapter
        agent_mod.get_adapter = original_agent_get_adapter


async def test_execute_agent_with_variables():
    """Test agent execution with input_mapping variable resolution."""
    import app.adapters.base as base_mod
    import app.executor.agent_executor as agent_mod

    mock_adapter = MockAdapter(response_text='{"summary": "AI is great"}')
    original_get_adapter = base_mod.get_adapter
    original_agent_get_adapter = agent_mod.get_adapter
    base_mod.get_adapter = lambda pt: mock_adapter
    agent_mod.get_adapter = lambda pt: mock_adapter

    try:
        context = ExecutionContext(initial_input={"topic": "AI"})
        context.set_node_output("node_research", {"output": {"data": "research data"}})

        config = AgentNodeConfig(
            node_id="test_summarizer",
            provider_id="prov_001",
            model="test-model",
            input_mapping={
                "topic": "{{input.topic}}",
                "data": "{{node_research.output.data}}",
            },
            prompt=PromptConfig(
                system="You are a summarizer.",
                user_template="Summarize {{input.topic}}: {{node_research.output.data}}",
            ),
            output_schema={
                "type": "object",
                "properties": {"summary": {"type": "string"}},
                "required": ["summary"],
            },
        )

        deps = AgentExecutorDeps(
            get_provider=lambda pid: (MockProvider(), "fake-key"),
            get_model=lambda pid, mname: None,
        )

        result = await execute_agent_node(config, context, deps)

        assert result.status == NodeStatus.SUCCESS
        assert result.input["topic"] == "AI"
        assert result.input["data"] == "research data"
        assert result.output["summary"] == "AI is great"
        assert result.rendered_prompt["user"] == "Summarize AI: research data"

        print("[PASS] test_execute_agent_with_variables")
    finally:
        base_mod.get_adapter = original_get_adapter
        agent_mod.get_adapter = original_agent_get_adapter


async def test_execute_agent_schema_validation_failure():
    """Test that schema validation failure correctly fails the node."""
    import app.adapters.base as base_mod
    import app.executor.agent_executor as agent_mod

    mock_adapter = MockAdapter(response_text="Just plain text, not JSON")
    original_get_adapter = base_mod.get_adapter
    original_agent_get_adapter = agent_mod.get_adapter
    base_mod.get_adapter = lambda pt: mock_adapter
    agent_mod.get_adapter = lambda pt: mock_adapter

    try:
        config = AgentNodeConfig(
            node_id="test_schema_fail",
            provider_id="prov_001",
            model="test-model",
            prompt=PromptConfig(user_template="Generate JSON"),
            output_schema={
                "type": "object",
                "properties": {"required_field": {"type": "string"}},
                "required": ["required_field"],
            },
        )

        context = ExecutionContext()
        deps = AgentExecutorDeps(
            get_provider=lambda pid: (MockProvider(), "fake-key"),
            get_model=lambda pid, mname: None,
        )

        try:
            result = await execute_agent_node(config, context, deps)
            assert False, "Should have raised AgentExecutionError"
        except AgentExecutionError as e:
            assert "schema_validation" in e.phase
            print("[PASS] test_execute_agent_schema_validation_failure")
    finally:
        base_mod.get_adapter = original_get_adapter
        agent_mod.get_adapter = original_agent_get_adapter


async def test_execute_agent_no_provider():
    """Test that missing provider fails gracefully."""
    config = AgentNodeConfig(
        node_id="test_no_provider",
        provider_id="prov_missing",
        model="test-model",
        prompt=PromptConfig(user_template="Hello"),
    )

    context = ExecutionContext()
    deps = AgentExecutorDeps()  # No get_provider set

    try:
        await execute_agent_node(config, context, deps)
        assert False, "Should have raised"
    except AgentExecutionError as e:
        assert "provider" in str(e).lower() or "model_call" in e.phase

    print("[PASS] test_execute_agent_no_provider")


# ---- Run all tests ----

def main():
    # Synchronous tests
    test_status_transitions()
    test_terminal_states()
    test_validate_transition_raises()
    test_error_policy_values()
    test_parse_agent_config()
    test_parse_agent_config_defaults()
    test_validate_output_no_schema()
    test_validate_output_required_fields()
    test_validate_output_type_check()
    test_validate_output_json_string()
    test_skill_merge_prompts()

    # Async tests
    asyncio.run(test_execute_agent_simple())
    asyncio.run(test_execute_agent_with_variables())
    asyncio.run(test_execute_agent_schema_validation_failure())
    asyncio.run(test_execute_agent_no_provider())

    print("\n=== ALL TESTS PASSED ===")


if __name__ == "__main__":
    main()
