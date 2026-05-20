"""Filesystem MCP tools (req.md §12.5-12.9).

All operations are sandboxed to workspace_dir. Path traversal attempts
(../ or absolute paths) are rejected.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from app.mcp.base import McpTool, ToolCallResult, ToolSchema

LOG = logging.getLogger("lexy.mcp.tools.filesystem")


def _resolve_safe_path(workspace_dir: str, relative_path: str) -> str | None:
    """Resolve a path safely within workspace_dir. Returns None if unsafe."""
    if not workspace_dir:
        return None

    workspace = Path(workspace_dir).resolve()
    target = (workspace / relative_path).resolve()

    # Ensure target is within workspace
    try:
        target.relative_to(workspace)
    except ValueError:
        return None

    return str(target)


class FilesystemReadFileTool(McpTool):
    tool_id = "filesystem.read_file"
    name = "读取文件"
    description = "读取 workspace_dir 内的文件内容"
    category = "filesystem"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string", "description": "相对于 workspace_dir 的文件路径"},
                "encoding": {"type": "string", "description": "编码", "default": "utf-8"},
            },
            required=["path"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "content": {"type": "string"},
                "size": {"type": "integer"},
            },
            required=["content"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        rel_path = params.get("path", "")
        encoding = params.get("encoding", "utf-8")
        workspace_dir = kwargs.get("workspace_dir", "")

        if not rel_path:
            return ToolCallResult(success=False, error="Missing required parameter: path")

        safe_path = _resolve_safe_path(workspace_dir, rel_path)
        if safe_path is None:
            return ToolCallResult(success=False, error=f"Path '{rel_path}' is outside workspace or workspace not configured")

        if not os.path.isfile(safe_path):
            return ToolCallResult(success=False, error=f"File not found: {rel_path}")

        try:
            with open(safe_path, "r", encoding=encoding) as f:
                content = f.read()
            return ToolCallResult(
                success=True,
                output={"content": content, "size": len(content)},
            )
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


class FilesystemWriteFileTool(McpTool):
    tool_id = "filesystem.write_file"
    name = "写入文件"
    description = "写入内容到 workspace_dir 内的文件"
    category = "filesystem"
    is_high_risk = True
    requires_confirmation = True

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string", "description": "相对于 workspace_dir 的文件路径"},
                "content": {"type": "string", "description": "要写入的内容"},
                "encoding": {"type": "string", "description": "编码", "default": "utf-8"},
            },
            required=["path", "content"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string"},
                "size": {"type": "integer"},
            },
            required=["path"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        rel_path = params.get("path", "")
        content = params.get("content", "")
        encoding = params.get("encoding", "utf-8")
        workspace_dir = kwargs.get("workspace_dir", "")

        if not rel_path:
            return ToolCallResult(success=False, error="Missing required parameter: path")

        safe_path = _resolve_safe_path(workspace_dir, rel_path)
        if safe_path is None:
            return ToolCallResult(success=False, error=f"Path '{rel_path}' is outside workspace or workspace not configured")

        try:
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
            with open(safe_path, "w", encoding=encoding) as f:
                f.write(content)
            size = os.path.getsize(safe_path)
            return ToolCallResult(
                success=True,
                output={"path": rel_path, "size": size},
            )
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


class FilesystemEditFileTool(McpTool):
    tool_id = "filesystem.edit_file"
    name = "编辑文件"
    description = "对文件进行搜索替换编辑"
    category = "filesystem"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string", "description": "文件路径"},
                "search": {"type": "string", "description": "要搜索的内容"},
                "replace": {"type": "string", "description": "替换为的内容"},
            },
            required=["path", "search", "replace"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string"},
                "replacements": {"type": "integer"},
            },
            required=["path"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        rel_path = params.get("path", "")
        search = params.get("search", "")
        replace = params.get("replace", "")
        workspace_dir = kwargs.get("workspace_dir", "")

        if not rel_path or not search:
            return ToolCallResult(success=False, error="Missing required parameters: path, search")

        safe_path = _resolve_safe_path(workspace_dir, rel_path)
        if safe_path is None:
            return ToolCallResult(success=False, error=f"Path '{rel_path}' is outside workspace")

        if not os.path.isfile(safe_path):
            return ToolCallResult(success=False, error=f"File not found: {rel_path}")

        try:
            with open(safe_path, "r", encoding="utf-8") as f:
                content = f.read()

            count = content.count(search)
            if count == 0:
                return ToolCallResult(
                    success=True,
                    output={"path": rel_path, "replacements": 0},
                )

            new_content = content.replace(search, replace)
            with open(safe_path, "w", encoding="utf-8") as f:
                f.write(new_content)

            return ToolCallResult(
                success=True,
                output={"path": rel_path, "replacements": count},
            )
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


class FilesystemListDirTool(McpTool):
    tool_id = "filesystem.list_dir"
    name = "列出目录"
    description = "列出 workspace_dir 内目录的文件和子目录"
    category = "filesystem"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string", "description": "目录路径", "default": "."},
                "recursive": {"type": "boolean", "description": "是否递归", "default": False},
            },
            required=[],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "entries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "type": {"type": "string"},
                            "size": {"type": "integer"},
                        },
                    },
                },
            },
            required=["entries"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        rel_path = params.get("path", ".")
        recursive = params.get("recursive", False)
        workspace_dir = kwargs.get("workspace_dir", "")

        safe_path = _resolve_safe_path(workspace_dir, rel_path)
        if safe_path is None:
            return ToolCallResult(success=False, error=f"Path '{rel_path}' is outside workspace")

        if not os.path.isdir(safe_path):
            return ToolCallResult(success=False, error=f"Directory not found: {rel_path}")

        entries: list[dict[str, Any]] = []
        try:
            if recursive:
                for root, dirs, files in os.walk(safe_path):
                    rel_root = os.path.relpath(root, safe_path)
                    for d in dirs:
                        name = os.path.join(rel_root, d) if rel_root != "." else d
                        entries.append({"name": name, "type": "directory", "size": 0})
                    for f in files:
                        name = os.path.join(rel_root, f) if rel_root != "." else f
                        fpath = os.path.join(root, f)
                        entries.append({"name": name, "type": "file", "size": os.path.getsize(fpath)})
            else:
                for entry in os.scandir(safe_path):
                    entries.append({
                        "name": entry.name,
                        "type": "directory" if entry.is_dir() else "file",
                        "size": entry.stat().st_size if entry.is_file() else 0,
                    })

            return ToolCallResult(success=True, output={"entries": entries})
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


class FilesystemCreateDirTool(McpTool):
    tool_id = "filesystem.create_dir"
    name = "创建目录"
    description = "在 workspace_dir 内创建目录"
    category = "filesystem"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={"path": {"type": "string", "description": "目录路径"}},
            required=["path"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string"},
                "created": {"type": "boolean"},
            },
            required=["path"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        rel_path = params.get("path", "")
        workspace_dir = kwargs.get("workspace_dir", "")

        if not rel_path:
            return ToolCallResult(success=False, error="Missing required parameter: path")

        safe_path = _resolve_safe_path(workspace_dir, rel_path)
        if safe_path is None:
            return ToolCallResult(success=False, error=f"Path '{rel_path}' is outside workspace")

        try:
            already_exists = os.path.isdir(safe_path)
            os.makedirs(safe_path, exist_ok=True)
            return ToolCallResult(
                success=True,
                output={"path": rel_path, "created": not already_exists},
            )
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


FILESYSTEM_TOOLS: list[McpTool] = [
    FilesystemReadFileTool(),
    FilesystemWriteFileTool(),
    FilesystemEditFileTool(),
    FilesystemListDirTool(),
    FilesystemCreateDirTool(),
]

__all__ = ["FILESYSTEM_TOOLS"]
