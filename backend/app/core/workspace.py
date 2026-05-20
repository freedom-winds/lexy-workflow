"""Workspace sandbox helpers.

All filesystem and shell tools must route their paths through
:func:`resolve_in_workspace`. The function rejects anything that escapes the
configured ``workspace_dir`` (using ``..`` segments, absolute paths outside
the sandbox, or symlinks).

Keep this module dependency-free so it can be imported by both the FastAPI
app and the future MCP tool layer without circular imports.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

from app.core.config import get_settings


class WorkspaceError(Exception):
    """Raised when a requested path escapes the workspace sandbox."""


def get_workspace_root() -> Path:
    """Return the absolute, resolved workspace_dir, ensuring it exists."""
    settings = get_settings()
    root = settings.workspace_path
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_in_workspace(user_path: str | os.PathLike[str], *, must_exist: bool = False) -> Path:
    """Resolve ``user_path`` and verify it stays inside ``workspace_dir``.

    ``user_path`` may be relative (interpreted against the workspace root) or
    absolute. The result is always an absolute, fully-resolved path inside
    the sandbox.

    Raises :class:`WorkspaceError` when the resolved path escapes the
    workspace, or when ``must_exist`` is True and the file is missing.
    """
    root = get_workspace_root()
    candidate = Path(user_path)
    if not candidate.is_absolute():
        candidate = root / candidate

    # Resolve symlinks and ``..`` segments. ``strict=False`` keeps this usable
    # for paths that have not been created yet (e.g., output files).
    resolved = candidate.resolve(strict=False)

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise WorkspaceError(
            f"Path '{user_path}' escapes workspace sandbox at '{root}'."
        ) from exc

    if must_exist and not resolved.exists():
        raise WorkspaceError(f"Path '{resolved}' does not exist in workspace.")

    return resolved


def ensure_subdirectory(*parts: str) -> Path:
    """Create (if missing) and return a subdirectory inside the workspace."""
    target = resolve_in_workspace(Path(*parts))
    target.mkdir(parents=True, exist_ok=True)
    return target


def list_workspace_entries(relative: str | os.PathLike[str] = ".") -> Iterable[Path]:
    """Yield direct children of ``relative`` inside the workspace."""
    base = resolve_in_workspace(relative, must_exist=True)
    if not base.is_dir():
        raise WorkspaceError(f"Path '{base}' is not a directory.")
    yield from base.iterdir()


__all__ = [
    "WorkspaceError",
    "get_workspace_root",
    "resolve_in_workspace",
    "ensure_subdirectory",
    "list_workspace_entries",
]
