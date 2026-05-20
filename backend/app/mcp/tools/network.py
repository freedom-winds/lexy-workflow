"""Network and shell MCP tools: http.get, http.post, shell.exec, code.run_python (req.md §12.10-12.13)."""

from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from app.mcp.base import McpTool, ToolCallResult, ToolSchema

LOG = logging.getLogger("lexy.mcp.tools.network")


class HttpGetTool(McpTool):
    tool_id = "http.get"
    name = "HTTP GET"
    description = "发送 HTTP GET 请求"
    category = "http"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "url": {"type": "string", "description": "请求 URL"},
                "headers": {"type": "object", "description": "请求头"},
            },
            required=["url"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "status_code": {"type": "integer"},
                "headers": {"type": "object"},
                "body": {"type": "string"},
            },
            required=["status_code", "body"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        url = params.get("url", "")
        headers = params.get("headers", {})

        if not url:
            return ToolCallResult(success=False, error="Missing required parameter: url")

        try:
            import httpx

            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=headers)

            body = resp.text
            if len(body) > 50000:
                body = body[:50000] + "... [truncated]"

            return ToolCallResult(
                success=True,
                output={
                    "status_code": resp.status_code,
                    "headers": dict(resp.headers),
                    "body": body,
                },
            )
        except ImportError:
            return ToolCallResult(success=False, error="httpx package not installed")
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


class HttpPostTool(McpTool):
    tool_id = "http.post"
    name = "HTTP POST"
    description = "发送 HTTP POST 请求"
    category = "http"
    is_high_risk = True
    requires_confirmation = True

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "url": {"type": "string", "description": "请求 URL"},
                "headers": {"type": "object", "description": "请求头"},
                "body": {"type": "string", "description": "请求体"},
                "json": {"type": "object", "description": "JSON 请求体"},
            },
            required=["url"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "status_code": {"type": "integer"},
                "headers": {"type": "object"},
                "body": {"type": "string"},
            },
            required=["status_code", "body"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        url = params.get("url", "")
        headers = params.get("headers", {})
        body = params.get("body")
        json_body = params.get("json")

        if not url:
            return ToolCallResult(success=False, error="Missing required parameter: url")

        try:
            import httpx

            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                if json_body is not None:
                    resp = await client.post(url, headers=headers, json=json_body)
                elif body is not None:
                    resp = await client.post(url, headers=headers, content=body)
                else:
                    resp = await client.post(url, headers=headers)

            resp_body = resp.text
            if len(resp_body) > 50000:
                resp_body = resp_body[:50000] + "... [truncated]"

            return ToolCallResult(
                success=True,
                output={
                    "status_code": resp.status_code,
                    "headers": dict(resp.headers),
                    "body": resp_body,
                },
            )
        except ImportError:
            return ToolCallResult(success=False, error="httpx package not installed")
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


class ShellExecTool(McpTool):
    tool_id = "shell.exec"
    name = "执行命令"
    description = "在 workspace_dir 中执行 shell 命令（有超时限制）"
    category = "shell"
    is_high_risk = True
    requires_confirmation = True

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "command": {"type": "string", "description": "要执行的命令"},
                "timeout": {"type": "integer", "description": "超时秒数", "default": 30},
                "cwd": {"type": "string", "description": "工作目录（相对 workspace_dir）"},
            },
            required=["command"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "exit_code": {"type": "integer"},
                "stdout": {"type": "string"},
                "stderr": {"type": "string"},
                "duration_ms": {"type": "number"},
            },
            required=["exit_code", "stdout"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        command = params.get("command", "")
        timeout = params.get("timeout", 30)
        cwd = params.get("cwd", "")
        workspace_dir = kwargs.get("workspace_dir", "")

        if not command:
            return ToolCallResult(success=False, error="Missing required parameter: command")

        LOG.info("shell.exec: command=%r, timeout=%d, cwd=%r, workspace=%s", command[:200], timeout, cwd, workspace_dir)

        # Determine working directory
        work_dir = workspace_dir or "."
        if cwd and workspace_dir:
            target = Path(workspace_dir) / cwd
            resolved = target.resolve()
            # Sandbox check
            try:
                resolved.relative_to(Path(workspace_dir).resolve())
                work_dir = str(resolved)
            except ValueError:
                return ToolCallResult(success=False, error=f"cwd '{cwd}' escapes workspace")

        start = time.perf_counter()
        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=work_dir,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            duration_ms = (time.perf_counter() - start) * 1000

            stdout_str = stdout.decode("utf-8", errors="replace")
            stderr_str = stderr.decode("utf-8", errors="replace")

            # Truncate large outputs
            if len(stdout_str) > 50000:
                stdout_str = stdout_str[:50000] + "... [truncated]"
            if len(stderr_str) > 10000:
                stderr_str = stderr_str[:10000] + "... [truncated]"

            return ToolCallResult(
                success=True,
                output={
                    "exit_code": proc.returncode or 0,
                    "stdout": stdout_str,
                    "stderr": stderr_str,
                    "duration_ms": duration_ms,
                },
            )
        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - start) * 1000
            LOG.warning("shell.exec timed out after %ds: %r", timeout, command[:100])
            return ToolCallResult(
                success=False,
                error=f"Command timed out after {timeout}s",
                duration_ms=duration_ms,
            )
        except Exception as e:
            LOG.error("shell.exec failed: %s", e)
            return ToolCallResult(success=False, error=str(e))


class CodeRunPythonTool(McpTool):
    tool_id = "code.run_python"
    name = "运行 Python"
    description = "在沙箱子进程中运行 Python 代码"
    category = "code"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "code": {"type": "string", "description": "Python 代码"},
                "timeout": {"type": "integer", "description": "超时秒数", "default": 30},
            },
            required=["code"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "exit_code": {"type": "integer"},
                "stdout": {"type": "string"},
                "stderr": {"type": "string"},
                "duration_ms": {"type": "number"},
            },
            required=["exit_code", "stdout"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        code = params.get("code", "")
        timeout = params.get("timeout", 30)
        workspace_dir = kwargs.get("workspace_dir", "")

        if not code:
            return ToolCallResult(success=False, error="Missing required parameter: code")

        import sys
        python_exe = sys.executable

        start = time.perf_counter()
        try:
            proc = await asyncio.create_subprocess_exec(
                python_exe, "-c", code,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=workspace_dir or None,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            duration_ms = (time.perf_counter() - start) * 1000

            return ToolCallResult(
                success=True,
                output={
                    "exit_code": proc.returncode or 0,
                    "stdout": stdout.decode("utf-8", errors="replace")[:50000],
                    "stderr": stderr.decode("utf-8", errors="replace")[:10000],
                    "duration_ms": duration_ms,
                },
            )
        except asyncio.TimeoutError:
            return ToolCallResult(success=False, error=f"Python execution timed out after {timeout}s")
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


NETWORK_TOOLS: list[McpTool] = [
    HttpGetTool(),
    HttpPostTool(),
    ShellExecTool(),
    CodeRunPythonTool(),
]

__all__ = ["NETWORK_TOOLS"]
