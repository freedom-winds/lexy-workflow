"""Human review node executor (req.md section 13.4).

When a workflow reaches a human_review node, execution pauses with status
``waiting_for_confirmation``. The user can then:
  - Approve and continue
  - Reject and stop the workflow
  - Edit the input and continue
  - Edit the output and continue

The orchestrator stores the pending review state and resumes execution
when the user responds via the API.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.executor.context import ExecutionContext, VariableResolutionError
from app.executor.node_status import NodeStatus


class ReviewAction(str, Enum):
    """Actions a user can take on a human review node."""

    APPROVE = "approve"
    REJECT = "reject"
    EDIT_INPUT = "edit_input"
    EDIT_OUTPUT = "edit_output"


@dataclass
class HumanReviewState:
    """State of a pending human review.

    Stored by the orchestrator when a human_review node is reached.
    The API exposes this so the frontend can display the review UI.
    """

    node_id: str
    run_id: str = ""
    prompt: str = ""  # Display prompt for the reviewer
    data_to_review: Any = None  # The upstream output being reviewed
    allow_edit: bool = True
    status: str = "pending"  # pending | approved | rejected | edited
    user_action: ReviewAction | None = None
    user_edits: Any = None  # Edited data if action is edit_input/edit_output
    reviewed_at: float = 0.0


@dataclass
class HumanReviewResult:
    """Result of executing a human review node."""

    node_id: str
    status: NodeStatus
    review_state: HumanReviewState
    output: Any = None
    error: str | None = None
    started_at: float = 0.0
    ended_at: float = 0.0


class HumanReviewPending(Exception):
    """Raised when a human review node needs user input.

    The orchestrator catches this and pauses the workflow run.
    """

    def __init__(self, review_state: HumanReviewState) -> None:
        self.review_state = review_state
        super().__init__(f"Human review pending for node: {review_state.node_id}")


async def execute_human_review_node(
    node_config: dict[str, Any],
    context: ExecutionContext,
    *,
    run_id: str = "",
    pending_review: HumanReviewState | None = None,
) -> HumanReviewResult:
    """Execute a human review node.

    On first call (no pending_review), this raises HumanReviewPending.
    On resume (with pending_review containing user's action), it processes
    the user's decision and returns the result.

    Args:
        node_config: Node configuration dict.
        context: Workflow execution context.
        run_id: Current run ID.
        pending_review: If resuming, the review state with user's action.

    Returns:
        HumanReviewResult on successful completion.

    Raises:
        HumanReviewPending: When waiting for user input (first call).
    """
    node_id = node_config["id"]
    result = HumanReviewResult(
        node_id=node_id,
        status=NodeStatus.RUNNING,
        review_state=HumanReviewState(node_id=node_id, run_id=run_id),
        started_at=time.time(),
    )

    # --- First call: gather data and pause for review ---
    if pending_review is None:
        review_prompt = node_config.get("prompt", "Please review the following data:")
        allow_edit = node_config.get("allow_edit", True)
        input_mapping = node_config.get("input_mapping") or {}

        # Resolve the data to present for review
        data_to_review: Any = None
        if input_mapping:
            try:
                data_to_review = context.resolve_input_mapping(input_mapping)
            except VariableResolutionError:
                # Try to get from the most recent upstream node
                data_to_review = _get_upstream_output(node_config, context)
        else:
            data_to_review = _get_upstream_output(node_config, context)

        # Render the prompt if it contains variables
        try:
            rendered_prompt = context.render_template(review_prompt)
        except VariableResolutionError:
            rendered_prompt = review_prompt

        review_state = HumanReviewState(
            node_id=node_id,
            run_id=run_id,
            prompt=rendered_prompt,
            data_to_review=data_to_review,
            allow_edit=allow_edit,
            status="pending",
        )

        result.review_state = review_state
        result.status = NodeStatus.WAITING_FOR_CONFIRMATION
        result.ended_at = time.time()

        raise HumanReviewPending(review_state)

    # --- Resume: process user's action ---
    action = pending_review.user_action

    if action == ReviewAction.APPROVE:
        # Pass through the original data
        output = pending_review.data_to_review
        result.output = output
        result.status = NodeStatus.SUCCESS
        result.review_state = pending_review
        result.review_state.status = "approved"
        result.review_state.reviewed_at = time.time()
        context.set_node_output(node_id, output)

    elif action == ReviewAction.REJECT:
        result.status = NodeStatus.CANCELLED
        result.error = "Rejected by user"
        result.review_state = pending_review
        result.review_state.status = "rejected"
        result.review_state.reviewed_at = time.time()

    elif action == ReviewAction.EDIT_INPUT:
        # User edited the input; re-process with edited data
        edited_data = pending_review.user_edits
        if edited_data is None:
            edited_data = pending_review.data_to_review
        output = edited_data
        result.output = output
        result.status = NodeStatus.SUCCESS
        result.review_state = pending_review
        result.review_state.status = "edited"
        result.review_state.reviewed_at = time.time()
        context.set_node_output(node_id, output)

    elif action == ReviewAction.EDIT_OUTPUT:
        # User directly provided the output
        edited_output = pending_review.user_edits
        if edited_output is None:
            edited_output = pending_review.data_to_review
        result.output = edited_output
        result.status = NodeStatus.SUCCESS
        result.review_state = pending_review
        result.review_state.status = "edited"
        result.review_state.reviewed_at = time.time()
        context.set_node_output(node_id, edited_output)

    else:
        result.status = NodeStatus.FAILED
        result.error = f"Unknown review action: {action}"

    result.ended_at = time.time()
    return result


def _get_upstream_output(node_config: dict[str, Any], context: ExecutionContext) -> Any:
    """Try to get the output from the most recent upstream node."""
    # Look for a source hint in the config
    source_node = node_config.get("source_node", "")
    if source_node:
        output = context.get_node_output(source_node)
        if output is not None:
            return output

    # Return all available outputs as a summary
    all_outputs = context.get_all_outputs()
    if all_outputs:
        # Return the last non-input output
        for key in reversed(list(all_outputs.keys())):
            if key != "input":
                return all_outputs[key]

    return None


__all__ = [
    "HumanReviewPending",
    "HumanReviewResult",
    "HumanReviewState",
    "ReviewAction",
    "execute_human_review_node",
]
