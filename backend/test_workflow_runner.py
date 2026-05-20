"""Test workflow runner with error handling policies."""
import sys
sys.path.insert(0, r'f:\projects\lexy_workflow\backend')

import asyncio
from app.executor.workflow_runner import (
    WorkflowRunState, WorkflowExecutionError,
    apply_error_policy, run_workflow,
)
from app.executor.node_status import NodeStatus, ErrorPolicy
from app.executor.context import ExecutionContext
from app.executor.dag import build_dag, ExecutionDAG


def test_error_policy_stop():
    dag = build_dag(
        [{"id": "a", "type": "input"}, {"id": "b", "type": "output"}],
        [{"source": "a", "target": "b"}],
    )
    state = WorkflowRunState(run_id="r1", workflow_id="w1")
    state.node_statuses = {"a": NodeStatus.PENDING, "b": NodeStatus.PENDING}

    action = apply_error_policy("a", "some error", ErrorPolicy.STOP_WORKFLOW, 1, 0, dag, state)
    assert action == "stop"
    assert state.status == "failed"
    assert len(state.errors) == 1
    print("[PASS] error_policy_stop")


def test_error_policy_continue():
    dag = build_dag(
        [{"id": "a", "type": "input"}, {"id": "b", "type": "output"}],
        [{"source": "a", "target": "b"}],
    )
    state = WorkflowRunState(run_id="r1", workflow_id="w1")
    state.node_statuses = {"a": NodeStatus.PENDING, "b": NodeStatus.PENDING}

    action = apply_error_policy("a", "non-fatal", ErrorPolicy.CONTINUE, 1, 0, dag, state)
    assert action == "continue"
    assert state.status == "running"  # Not failed
    print("[PASS] error_policy_continue")


def test_error_policy_skip_downstream():
    dag = build_dag(
        [{"id": "a", "type": "input"}, {"id": "b", "type": "transform"}, {"id": "c", "type": "output"}],
        [{"source": "a", "target": "b"}, {"source": "b", "target": "c"}],
    )
    state = WorkflowRunState(run_id="r1", workflow_id="w1")
    state.node_statuses = {"a": NodeStatus.PENDING, "b": NodeStatus.PENDING, "c": NodeStatus.PENDING}

    action = apply_error_policy("a", "error", ErrorPolicy.SKIP_DOWNSTREAM, 1, 0, dag, state)
    assert action == "skip_downstream"
    assert state.node_statuses["b"] == NodeStatus.SKIPPED
    assert state.node_statuses["c"] == NodeStatus.SKIPPED
    print("[PASS] error_policy_skip_downstream")


def test_error_policy_retry():
    dag = build_dag(
        [{"id": "a", "type": "input"}],
        [],
    )
    state = WorkflowRunState(run_id="r1", workflow_id="w1")
    state.node_statuses = {"a": NodeStatus.PENDING}

    # First retry
    action = apply_error_policy("a", "err", ErrorPolicy.RETRY, 3, 0, dag, state)
    assert action == "retry"

    # Second retry
    action = apply_error_policy("a", "err", ErrorPolicy.RETRY, 3, 1, dag, state)
    assert action == "retry"

    # Third retry (exhausted)
    action = apply_error_policy("a", "err", ErrorPolicy.RETRY, 3, 3, dag, state)
    assert action == "stop"
    assert state.status == "failed"
    print("[PASS] error_policy_retry")


def test_run_simple_workflow():
    """Test a simple input -> transform -> output workflow."""
    nodes = [
        {"id": "node_input", "type": "input"},
        {"id": "node_transform", "type": "transform", "input_mapping": {"topic": "{{input.user_request}}"}},
        {"id": "node_output", "type": "output", "field_mapping": {"result": "{{node_transform.topic}}"}},
    ]
    edges = [
        {"source": "node_input", "target": "node_transform"},
        {"source": "node_transform", "target": "node_output"},
    ]
    initial_input = {"user_request": "Make a video about AI"}

    state = asyncio.run(run_workflow(
        workflow_id="wf1",
        nodes=nodes,
        edges=edges,
        initial_input=initial_input,
        run_id="run_test_1",
    ))

    assert state.status == "success"
    assert state.node_statuses["node_input"] == NodeStatus.SUCCESS
    assert state.node_statuses["node_transform"] == NodeStatus.SUCCESS
    assert state.node_statuses["node_output"] == NodeStatus.SUCCESS
    print("[PASS] run_simple_workflow")


def test_run_workflow_with_failure_stop():
    """Test workflow stops when a node fails with stop_workflow policy."""
    nodes = [
        {"id": "n1", "type": "input"},
        {"id": "n2", "type": "transform", "input_mapping": {"x": "{{nonexistent.var}}"},
         "execution": {"on_error": "stop_workflow"}},
        {"id": "n3", "type": "output", "field_mapping": {}},
    ]
    edges = [
        {"source": "n1", "target": "n2"},
        {"source": "n2", "target": "n3"},
    ]

    state = asyncio.run(run_workflow(
        workflow_id="wf2",
        nodes=nodes,
        edges=edges,
        initial_input={"data": "test"},
        run_id="run_test_2",
    ))

    assert state.status == "failed"
    assert state.node_statuses["n2"] == NodeStatus.FAILED
    assert state.node_statuses["n3"] == NodeStatus.CANCELLED
    print("[PASS] run_workflow_with_failure_stop")


def test_run_workflow_with_failure_continue():
    """Test workflow continues when a node fails with continue policy."""
    nodes = [
        {"id": "n1", "type": "input"},
        {"id": "n2", "type": "transform", "input_mapping": {"x": "{{nonexistent.var}}"},
         "execution": {"on_error": "continue"}},
        {"id": "n3", "type": "output", "field_mapping": {}},
    ]
    edges = [
        {"source": "n1", "target": "n2"},
        {"source": "n2", "target": "n3"},
    ]

    state = asyncio.run(run_workflow(
        workflow_id="wf3",
        nodes=nodes,
        edges=edges,
        initial_input={"data": "test"},
        run_id="run_test_3",
    ))

    # Status is failed because n2 failed (even though we continued)
    assert state.status == "failed"
    assert state.node_statuses["n2"] == NodeStatus.FAILED
    # But n3 still executed
    assert state.node_statuses["n3"] == NodeStatus.SUCCESS
    print("[PASS] run_workflow_with_failure_continue")


def test_run_workflow_cycle_detection():
    """Test that cyclic workflows are rejected."""
    nodes = [
        {"id": "a", "type": "input"},
        {"id": "b", "type": "transform"},
    ]
    edges = [
        {"source": "a", "target": "b"},
        {"source": "b", "target": "a"},
    ]

    try:
        asyncio.run(run_workflow(
            workflow_id="wf_cycle",
            nodes=nodes,
            edges=edges,
            initial_input={},
        ))
        assert False, "Should have raised"
    except WorkflowExecutionError as e:
        assert "cycle" in str(e).lower()
        print("[PASS] run_workflow_cycle_detection")


def test_run_workflow_human_review_pauses():
    """Test that human review node pauses the workflow."""
    nodes = [
        {"id": "n1", "type": "input"},
        {"id": "n2", "type": "human_review", "source_node": "n1"},
        {"id": "n3", "type": "output", "field_mapping": {}},
    ]
    edges = [
        {"source": "n1", "target": "n2"},
        {"source": "n2", "target": "n3"},
    ]

    state = asyncio.run(run_workflow(
        workflow_id="wf_hr",
        nodes=nodes,
        edges=edges,
        initial_input={"user_request": "test"},
        run_id="run_hr",
    ))

    assert state.status == "paused"
    assert state.paused_node_id == "n2"
    assert state.pending_review is not None
    assert state.node_statuses["n2"] == NodeStatus.WAITING_FOR_CONFIRMATION
    # n3 should still be pending (not executed yet)
    assert state.node_statuses["n3"] == NodeStatus.PENDING
    print("[PASS] run_workflow_human_review_pauses")


if __name__ == "__main__":
    test_error_policy_stop()
    test_error_policy_continue()
    test_error_policy_skip_downstream()
    test_error_policy_retry()
    test_run_simple_workflow()
    test_run_workflow_with_failure_stop()
    test_run_workflow_with_failure_continue()
    test_run_workflow_cycle_detection()
    test_run_workflow_human_review_pauses()
    print("\n=== ALL WORKFLOW RUNNER TESTS PASSED ===")
