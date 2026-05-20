"""Node status machine (req.md section 13.2).

Defines the valid states a node can be in during workflow execution
and the allowed transitions between them.

States:
  pending                 - not yet started
  running                 - currently executing
  waiting_for_confirmation - paused for human review
  success                 - completed successfully
  failed                  - completed with error
  skipped                 - skipped due to upstream failure policy
  cancelled               - cancelled by user or system
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class NodeStatus(str, Enum):
    """All valid node execution states."""

    PENDING = "pending"
    RUNNING = "running"
    WAITING_FOR_CONFIRMATION = "waiting_for_confirmation"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class ErrorPolicy(str, Enum):
    """Error handling policies per req.md section 13.3."""

    STOP_WORKFLOW = "stop_workflow"
    CONTINUE = "continue"
    SKIP_DOWNSTREAM = "skip_downstream"
    RETRY = "retry"


# Valid state transitions
_TRANSITIONS: dict[NodeStatus, set[NodeStatus]] = {
    NodeStatus.PENDING: {NodeStatus.RUNNING, NodeStatus.SKIPPED, NodeStatus.CANCELLED},
    NodeStatus.RUNNING: {
        NodeStatus.SUCCESS,
        NodeStatus.FAILED,
        NodeStatus.WAITING_FOR_CONFIRMATION,
        NodeStatus.CANCELLED,
    },
    NodeStatus.WAITING_FOR_CONFIRMATION: {
        NodeStatus.RUNNING,  # resume after approval or edit
        NodeStatus.SUCCESS,  # direct approval
        NodeStatus.CANCELLED,
    },
    NodeStatus.SUCCESS: set(),  # terminal
    NodeStatus.FAILED: {NodeStatus.RUNNING},  # retry
    NodeStatus.SKIPPED: set(),  # terminal
    NodeStatus.CANCELLED: set(),  # terminal
}


class InvalidTransitionError(Exception):
    """Raised when attempting an invalid state transition."""

    def __init__(self, current: NodeStatus, target: NodeStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(
            f"Invalid transition: {current.value} -> {target.value}"
        )


def can_transition(current: NodeStatus, target: NodeStatus) -> bool:
    """Check if a transition from current to target is valid."""
    return target in _TRANSITIONS.get(current, set())


def validate_transition(current: NodeStatus, target: NodeStatus) -> None:
    """Validate a state transition, raising if invalid."""
    if not can_transition(current, target):
        raise InvalidTransitionError(current, target)


def is_terminal(status: NodeStatus) -> bool:
    """Check if a status is terminal (no further transitions possible)."""
    return len(_TRANSITIONS.get(status, set())) == 0


__all__ = [
    "NodeStatus",
    "ErrorPolicy",
    "InvalidTransitionError",
    "can_transition",
    "validate_transition",
    "is_terminal",
]
