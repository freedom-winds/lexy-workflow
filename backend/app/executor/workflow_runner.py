"""Workflow execution orchestrator (req.md sections 13.1-13.4).

Coordinates the execution of a complete workflow:
  1. Builds DAG from nodes and edges
  2. Validates the graph (no cycles, valid references)
  3. Executes nodes in topological order
  4. Applies error handling policies (stop/continue/skip_downstream/retry)
  5. Manages node status transitions
  6. Handles human review pauses
  7. Records execution results
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app.executor.agent_executor import (
    AgentExecutionError,
    AgentExecutorDeps,
    AgentNodeConfig,
    HumanConfirmationRequired,
    NodeRunResult,
    execute_agent_node,
    parse_agent_config,
)
from app.executor.context import ExecutionContext
from app.executor.dag import CycleDetectedError, ExecutionDAG, build_dag
from app.executor.human_review import (
    HumanReviewPending,
    HumanReviewState,
    execute_human_review_node,
)
from app.executor.node_executors import (
    NodeExecutionResult,
    execute_node,
)
from app.executor.node_status import ErrorPolicy, NodeStatus, is_terminal

LOG = logging.getLogger("lexy.executor.runner")


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class WorkflowRunState:
    """Complete state of a workflow run."""

    run_id: str
    workflow_id: str
    workflow_version: int = 1
    status: str = "running"  # running | paused | success | failed | cancelled
    started_at: float = 0.0
    ended_at: float = 0.0

    # Per-node status tracking
    node_statuses: dict[str, NodeStatus] = field(default_factory=dict)
    node_results: dict[str, Any] = field(default_factory=dict)

    # Execution context
    context: ExecutionContext | None = None

    # Pause state (for human review)
    paused_node_id: str | None = None
    pending_review: HumanReviewState | None = None
    pending_confirmation: Any = None  # tool call awaiting confirmation

    # Error tracking
    errors: list[dict[str, Any]] = field(default_factory=list)

    # Stats
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tool_calls: int = 0


class WorkflowExecutionError(Exception):
    """Raised when the workflow cannot be executed."""

    def __init__(self, message: str, *, node_id: str = "") -> None:
        self.node_id = node_id
        super().__init__(message)


# ---------------------------------------------------------------------------
# Error handling policy implementation
# ---------------------------------------------------------------------------


def apply_error_policy(
    failed_node_id: str,
    error: str,
    policy: ErrorPolicy,
    retry_count: int,
    current_retries: int,
    dag: ExecutionDAG,
    run_state: WorkflowRunState,
) -> str:
    """Apply the error handling policy for a failed node.

    Args:
        failed_node_id: The node that failed.
        error: Error message.
        policy: The node's error policy.
        retry_count: Max retries configured.
        current_retries: How many retries have been attempted.
        dag: The execution DAG.
        run_state: Current run state.

    Returns:
        Action to take: "stop" | "continue" | "skip_downstream" | "retry"
    """
    if policy == ErrorPolicy.STOP_WORKFLOW:
        run_state.status = "failed"
        run_state.errors.append({
            "node_id": failed_node_id,
            "error": error,
            "policy": "stop_workflow",
        })
        LOG.info("Node '%s' failed with stop_workflow policy, halting run", failed_node_id)
        return "stop"

    elif policy == ErrorPolicy.RETRY:
        if current_retries < retry_count:
            LOG.info(
                "Node '%s' failed, retrying (%d/%d)",
                failed_node_id, current_retries + 1, retry_count,
            )
            return "retry"
        else:
            # Exhausted retries, treat as stop
            run_state.status = "failed"
            run_state.errors.append({
                "node_id": failed_node_id,
                "error": error,
                "policy": "retry_exhausted",
                "retries": current_retries,
            })
            LOG.info("Node '%s' exhausted retries (%d), halting run", failed_node_id, retry_count)
            return "stop"

    elif policy == ErrorPolicy.CONTINUE:
        run_state.errors.append({
            "node_id": failed_node_id,
            "error": error,
            "policy": "continue",
        })
        LOG.info("Node '%s' failed with continue policy, proceeding", failed_node_id)
        return "continue"

    elif policy == ErrorPolicy.SKIP_DOWNSTREAM:
        # Mark all downstream nodes as skipped
        _mark_downstream_skipped(failed_node_id, dag, run_state)
        run_state.errors.append({
            "node_id": failed_node_id,
            "error": error,
            "policy": "skip_downstream",
        })
        LOG.info("Node '%s' failed with skip_downstream policy", failed_node_id)
        return "skip_downstream"

    return "stop"


def _mark_downstream_skipped(
    node_id: str, dag: ExecutionDAG, run_state: WorkflowRunState
) -> None:
    """Recursively mark all downstream nodes as skipped."""
    dag_node = dag.nodes.get(node_id)
    if not dag_node:
        return
    for downstream_id in dag_node.downstream:
        if run_state.node_statuses.get(downstream_id) == NodeStatus.PENDING:
            run_state.node_statuses[downstream_id] = NodeStatus.SKIPPED
            _mark_downstream_skipped(downstream_id, dag, run_state)


# ---------------------------------------------------------------------------
# Workflow runner
# ---------------------------------------------------------------------------


async def run_workflow(
    workflow_id: str,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    initial_input: dict[str, Any],
    *,
    run_id: str = "",
    workflow_version: int = 1,
    workflow_variables: dict[str, Any] | None = None,
    agent_deps: AgentExecutorDeps | None = None,
    tool_executor: Any = None,
    workspace_dir: str = "",
) -> WorkflowRunState:
    """Execute a complete workflow from start to finish.

    Args:
        workflow_id: The workflow's ID.
        nodes: List of node configuration dicts.
        edges: List of edge dicts (source, target).
        initial_input: The workflow's initial input data.
        run_id: Unique run identifier.
        workflow_version: Version of the workflow being run.
        workflow_variables: Workflow-level variables.
        agent_deps: Dependencies for AI Agent nodes.
        tool_executor: MCP tool executor for loop/tool nodes.
        workspace_dir: Workspace directory for file operations.

    Returns:
        WorkflowRunState with complete execution results.

    Raises:
        WorkflowExecutionError: If the workflow cannot be started.
    """
    run_state = WorkflowRunState(
        run_id=run_id or f"run_{int(time.time())}",
        workflow_id=workflow_id,
        workflow_version=workflow_version,
        status="running",
        started_at=time.time(),
    )

    # --- Step 1-2: Build and validate DAG ---
    try:
        dag = build_dag(nodes, edges)
    except CycleDetectedError as e:
        run_state.status = "failed"
        run_state.errors.append({"error": str(e), "phase": "dag_validation"})
        run_state.ended_at = time.time()
        raise WorkflowExecutionError(str(e)) from e
    except ValueError as e:
        run_state.status = "failed"
        run_state.errors.append({"error": str(e), "phase": "dag_validation"})
        run_state.ended_at = time.time()
        raise WorkflowExecutionError(str(e)) from e

    # --- Step 3: Initialize context ---
    context = ExecutionContext(
        workflow_variables=workflow_variables or {},
        initial_input=initial_input,
    )
    run_state.context = context

    # Initialize all node statuses to pending
    for node_id in dag.execution_order:
        run_state.node_statuses[node_id] = NodeStatus.PENDING

    # --- Step 4-7: Execute nodes in topological order ---
    retry_counts: dict[str, int] = {}

    for node_id in dag.execution_order:
        # Skip if already marked (e.g., by skip_downstream)
        if run_state.node_statuses[node_id] in (
            NodeStatus.SKIPPED, NodeStatus.CANCELLED
        ):
            continue

        # Check if workflow was stopped
        if run_state.status in ("failed", "cancelled"):
            run_state.node_statuses[node_id] = NodeStatus.CANCELLED
            continue

        # Get node config
        dag_node = dag.nodes[node_id]
        node_config = dag_node.config
        node_type = node_config.get("type", "unknown")

        # Get error policy for this node
        execution_cfg = node_config.get("execution") or {}
        policy = ErrorPolicy(execution_cfg.get("on_error", "stop_workflow"))
        max_retries = execution_cfg.get("retry_count", 1)

        # Execute the node (with retry loop)
        while True:
            current_retries = retry_counts.get(node_id, 0)
            run_state.node_statuses[node_id] = NodeStatus.RUNNING

            try:
                if node_type == "agent":
                    result = await _execute_agent(
                        node_config, context, agent_deps, run_state
                    )
                elif node_type == "human_review":
                    result = await _execute_human_review(
                        node_config, context, run_state
                    )
                else:
                    result = await execute_node(
                        node_config, context,
                        tool_executor=tool_executor,
                        workspace_dir=workspace_dir,
                    )

                # Store result
                run_state.node_results[node_id] = result
                result_status = (
                    result.status if hasattr(result, "status") else NodeStatus.SUCCESS
                )
                run_state.node_statuses[node_id] = result_status

                # If the node returned a FAILED status (error handled internally),
                # apply the error policy
                if result_status == NodeStatus.FAILED:
                    error_msg = getattr(result, "error", "Node returned failed status") or "Unknown error"
                    action = apply_error_policy(
                        node_id, error_msg, policy, max_retries,
                        current_retries, dag, run_state,
                    )
                    if action == "retry":
                        retry_counts[node_id] = current_retries + 1
                        continue
                    # For stop/continue/skip_downstream, break out of retry loop
                    break

                break  # Success, exit retry loop

            except HumanReviewPending as e:
                run_state.status = "paused"
                run_state.paused_node_id = node_id
                run_state.pending_review = e.review_state
                run_state.node_statuses[node_id] = NodeStatus.WAITING_FOR_CONFIRMATION
                run_state.ended_at = time.time()
                return run_state

            except HumanConfirmationRequired as e:
                run_state.status = "paused"
                run_state.paused_node_id = node_id
                run_state.pending_confirmation = e.tool_call
                run_state.node_statuses[node_id] = NodeStatus.WAITING_FOR_CONFIRMATION
                run_state.ended_at = time.time()
                return run_state

            except (AgentExecutionError, Exception) as e:
                error_msg = str(e)
                run_state.node_statuses[node_id] = NodeStatus.FAILED

                action = apply_error_policy(
                    node_id, error_msg, policy, max_retries,
                    current_retries, dag, run_state,
                )

                if action == "retry":
                    retry_counts[node_id] = current_retries + 1
                    continue  # Retry the node
                elif action == "stop":
                    break  # Stop processing
                elif action in ("continue", "skip_downstream"):
                    break  # Move to next node
                else:
                    break

    # --- Finalize ---
    if run_state.status == "running":
        # Check if any nodes failed
        has_failures = any(
            s == NodeStatus.FAILED for s in run_state.node_statuses.values()
        )
        run_state.status = "failed" if has_failures else "success"

    run_state.ended_at = time.time()
    return run_state


async def _execute_agent(
    node_config: dict[str, Any],
    context: ExecutionContext,
    agent_deps: AgentExecutorDeps | None,
    run_state: WorkflowRunState,
) -> NodeRunResult:
    """Execute an agent node and update run stats."""
    if agent_deps is None:
        raise AgentExecutionError("No agent dependencies configured", phase="setup")

    config = parse_agent_config(node_config)
    result = await execute_agent_node(config, context, agent_deps)

    # Update token stats
    if result.model_response:
        usage = result.model_response.get("usage", {})
        run_state.total_input_tokens += usage.get("prompt_tokens", 0)
        run_state.total_output_tokens += usage.get("completion_tokens", 0)
    run_state.total_tool_calls += len(result.tool_calls)

    return result


async def _execute_human_review(
    node_config: dict[str, Any],
    context: ExecutionContext,
    run_state: WorkflowRunState,
) -> Any:
    """Execute a human review node (always raises HumanReviewPending on first call)."""
    # If we have a pending review for this node, resume it
    pending = None
    if (
        run_state.pending_review
        and run_state.pending_review.node_id == node_config["id"]
    ):
        pending = run_state.pending_review
        run_state.pending_review = None

    result = await execute_human_review_node(
        node_config, context,
        run_id=run_state.run_id,
        pending_review=pending,
    )
    return result


__all__ = [
    "WorkflowExecutionError",
    "WorkflowRunState",
    "apply_error_policy",
    "run_workflow",
]
