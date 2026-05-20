"""High-risk tool confirmation pipeline (req.md section 12 + 6.4).

When a high-risk tool is invoked during workflow execution, the system:
1. Pauses the workflow (raises HumanConfirmationRequired)
2. Stores the pending tool call details
3. Waits for user approval/rejection via API
4. Resumes or aborts the tool call

For test calls from the UI, confirmation is skipped (handled at API level).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable

LOG = logging.getLogger("lexy.mcp.confirmation")


@dataclass
class PendingConfirmation:
    """A tool call awaiting human confirmation."""

    tool_id: str
    params: dict[str, Any]
    run_id: str = ""
    node_id: str = ""
    reason: str = ""  # Why this tool is high-risk
    confirmed: bool | None = None  # None = pending, True = approved, False = rejected


class ConfirmationManager:
    """Manages pending high-risk tool confirmations.

    In the MVP synchronous execution model, high-risk tools during workflow
    execution raise HumanConfirmationRequired (caught by workflow_runner)
    which pauses the run. The user then approves/rejects via the API,
    and the run is resumed.

    For the unified call interface (used by agent executor), this provides
    a callback factory that integrates with the pause mechanism.
    """

    def __init__(self) -> None:
        self._pending: dict[str, PendingConfirmation] = {}

    def create_callback(
        self, run_id: str, node_id: str
    ) -> Callable[[str, dict[str, Any]], Awaitable[bool]]:
        """Create a confirmation callback for use during workflow execution.

        When called, it raises HumanConfirmationRequired to pause the workflow.
        """
        from app.executor.agent_executor import HumanConfirmationRequired

        async def confirm_callback(tool_id: str, params: dict[str, Any]) -> bool:
            """Raises HumanConfirmationRequired to pause the workflow."""
            pending = PendingConfirmation(
                tool_id=tool_id,
                params=params,
                run_id=run_id,
                node_id=node_id,
                reason=f"Tool '{tool_id}' is marked as high-risk and requires confirmation",
            )
            key = f"{run_id}:{node_id}:{tool_id}"
            self._pending[key] = pending

            LOG.info(
                "High-risk tool '%s' requires confirmation (run=%s, node=%s)",
                tool_id, run_id, node_id,
            )

            # Raise to pause the workflow
            raise HumanConfirmationRequired(
                tool_call={
                    "tool_id": tool_id,
                    "params": params,
                    "run_id": run_id,
                    "node_id": node_id,
                    "confirmation_key": key,
                }
            )

        return confirm_callback

    def approve(self, key: str) -> PendingConfirmation | None:
        """Approve a pending confirmation."""
        pending = self._pending.pop(key, None)
        if pending:
            pending.confirmed = True
            LOG.info("Confirmation approved: %s", key)
        return pending

    def reject(self, key: str) -> PendingConfirmation | None:
        """Reject a pending confirmation."""
        pending = self._pending.pop(key, None)
        if pending:
            pending.confirmed = False
            LOG.info("Confirmation rejected: %s", key)
        return pending

    def get_pending(self, run_id: str | None = None) -> list[PendingConfirmation]:
        """List pending confirmations, optionally filtered by run_id."""
        if run_id:
            return [p for p in self._pending.values() if p.run_id == run_id]
        return list(self._pending.values())


# Singleton
_manager: ConfirmationManager | None = None


def get_confirmation_manager() -> ConfirmationManager:
    """Get or create the global confirmation manager."""
    global _manager
    if _manager is None:
        _manager = ConfirmationManager()
    return _manager


__all__ = [
    "ConfirmationManager",
    "PendingConfirmation",
    "get_confirmation_manager",
]
