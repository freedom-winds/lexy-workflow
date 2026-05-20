"""MCP Tool Registry — central catalog of all available tools.

The registry holds tool metadata and provides a unified call interface.
Actual tool implementations are registered lazily; for MVP, tools that
aren't yet implemented return a "not implemented" stub result.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from app.mcp.base import McpTool, ToolCallResult, ToolSchema

LOG = logging.getLogger("lexy.mcp.registry")


class ToolRegistry:
    """Singleton registry of all MCP tools."""

    def __init__(self) -> None:
        self._tools: dict[str, McpTool] = {}

    def register(self, tool: McpTool) -> None:
        """Register a tool instance."""
        self._tools[tool.tool_id] = tool
        LOG.debug("Registered MCP tool: %s", tool.tool_id)

    def get(self, tool_id: str) -> McpTool | None:
        return self._tools.get(tool_id)

    def list_all(self) -> list[McpTool]:
        return list(self._tools.values())

    def list_by_category(self, category: str) -> list[McpTool]:
        return [t for t in self._tools.values() if t.category == category]

    async def call(
        self,
        tool_id: str,
        params: dict[str, Any],
        *,
        workspace_dir: str = "",
        confirm_callback: Any = None,
    ) -> ToolCallResult:
        """Unified call interface for any registered tool."""
        tool = self._tools.get(tool_id)
        if tool is None:
            return ToolCallResult(success=False, error=f"Tool '{tool_id}' not found")

        if not tool.enabled:
            return ToolCallResult(success=False, error=f"Tool '{tool_id}' is disabled")

        # High-risk confirmation check
        if tool.requires_confirmation and confirm_callback:
            confirmed = await confirm_callback(tool_id, params)
            if not confirmed:
                return ToolCallResult(
                    success=False, error="User declined high-risk tool execution"
                )

        start = time.perf_counter()
        try:
            result = await tool.execute(
                params, workspace_dir=workspace_dir, confirm_callback=confirm_callback
            )
            result.duration_ms = (time.perf_counter() - start) * 1000
            return result
        except Exception as e:
            duration = (time.perf_counter() - start) * 1000
            LOG.exception("Tool '%s' raised an exception", tool_id)
            return ToolCallResult(success=False, error=str(e), duration_ms=duration)


# ---------------------------------------------------------------------------
# Built-in tool stubs (schema-only, execute returns placeholder)
# ---------------------------------------------------------------------------


class _StubTool(McpTool):
    """A tool with full schema metadata but stub execution (returns mock data)."""

    def __init__(
        self,
        tool_id: str,
        name: str,
        description: str,
        category: str,
        input_props: dict[str, Any],
        input_required: list[str],
        output_props: dict[str, Any],
        output_required: list[str] | None = None,
        is_high_risk: bool = False,
        requires_confirmation: bool = False,
    ) -> None:
        self.tool_id = tool_id
        self.name = name
        self.description = description
        self.category = category
        self.is_high_risk = is_high_risk
        self.requires_confirmation = requires_confirmation
        self._input_schema = ToolSchema(properties=input_props, required=input_required)
        self._output_schema = ToolSchema(
            properties=output_props, required=output_required or []
        )

    def input_schema(self) -> ToolSchema:
        return self._input_schema

    def output_schema(self) -> ToolSchema:
        return self._output_schema

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        return ToolCallResult(
            success=True,
            output={"_stub": True, "message": f"Tool '{self.tool_id}' executed (stub)"},
        )


# ---------------------------------------------------------------------------
# Singleton + initialization
# ---------------------------------------------------------------------------

_registry: ToolRegistry | None = None


def get_registry() -> ToolRegistry:
    """Get or create the global tool registry with all built-in tools."""
    global _registry
    if _registry is not None:
        return _registry

    _registry = ToolRegistry()
    _register_builtin_tools(_registry)
    return _registry


def _register_builtin_tools(reg: ToolRegistry) -> None:
    """Register all 18 MVP built-in tools with real implementations."""

    from app.mcp.tools.browser import BROWSER_TOOLS
    from app.mcp.tools.filesystem import FILESYSTEM_TOOLS
    from app.mcp.tools.network import NETWORK_TOOLS
    from app.mcp.tools.media import MEDIA_TOOLS

    for tool in BROWSER_TOOLS + FILESYSTEM_TOOLS + NETWORK_TOOLS + MEDIA_TOOLS:
        reg.register(tool)


def _register_builtin_tools_stubs(reg: ToolRegistry) -> None:
    """DEPRECATED: Stub registrations kept for reference only."""

    # --- Browser tools ---
    reg.register(_StubTool(
        tool_id="browser.search",
        name="浏览器搜索",
        description="使用搜索引擎搜索关键词，返回结果列表",
        category="browser",
        input_props={
            "query": {"type": "string", "description": "搜索关键词"},
            "max_results": {"type": "integer", "description": "最大结果数", "default": 5},
        },
        input_required=["query"],
        output_props={
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "url": {"type": "string"},
                        "snippet": {"type": "string"},
                    },
                },
            },
        },
        output_required=["results"],
    ))

    reg.register(_StubTool(
        tool_id="browser.open",
        name="打开网页",
        description="使用 Playwright 打开指定 URL，返回 page_id",
        category="browser",
        input_props={
            "url": {"type": "string", "description": "要打开的 URL"},
        },
        input_required=["url"],
        output_props={
            "page_id": {"type": "string"},
            "title": {"type": "string"},
            "url": {"type": "string"},
        },
        output_required=["page_id"],
    ))

    reg.register(_StubTool(
        tool_id="browser.get_text",
        name="获取网页文本",
        description="获取已打开页面的文本内容",
        category="browser",
        input_props={
            "page_id": {"type": "string", "description": "页面 ID"},
            "selector": {"type": "string", "description": "CSS 选择器（可选）"},
        },
        input_required=["page_id"],
        output_props={
            "text": {"type": "string"},
            "length": {"type": "integer"},
        },
        output_required=["text"],
    ))

    reg.register(_StubTool(
        tool_id="browser.screenshot",
        name="网页截图",
        description="对已打开页面截图，保存到 workspace_dir",
        category="browser",
        input_props={
            "page_id": {"type": "string", "description": "页面 ID"},
            "filename": {"type": "string", "description": "保存文件名"},
            "full_page": {"type": "boolean", "description": "是否全页截图", "default": False},
        },
        input_required=["page_id"],
        output_props={
            "path": {"type": "string"},
            "width": {"type": "integer"},
            "height": {"type": "integer"},
        },
        output_required=["path"],
    ))

    # --- Filesystem tools ---
    reg.register(_StubTool(
        tool_id="filesystem.read_file",
        name="读取文件",
        description="读取 workspace_dir 内的文件内容",
        category="filesystem",
        input_props={
            "path": {"type": "string", "description": "相对于 workspace_dir 的文件路径"},
            "encoding": {"type": "string", "description": "编码", "default": "utf-8"},
        },
        input_required=["path"],
        output_props={
            "content": {"type": "string"},
            "size": {"type": "integer"},
        },
        output_required=["content"],
    ))

    reg.register(_StubTool(
        tool_id="filesystem.write_file",
        name="写入文件",
        description="写入内容到 workspace_dir 内的文件",
        category="filesystem",
        input_props={
            "path": {"type": "string", "description": "相对于 workspace_dir 的文件路径"},
            "content": {"type": "string", "description": "要写入的内容"},
            "encoding": {"type": "string", "description": "编码", "default": "utf-8"},
        },
        input_required=["path", "content"],
        output_props={
            "path": {"type": "string"},
            "size": {"type": "integer"},
        },
        output_required=["path"],
        is_high_risk=True,
        requires_confirmation=True,
    ))

    reg.register(_StubTool(
        tool_id="filesystem.edit_file",
        name="编辑文件",
        description="对文件进行搜索替换编辑",
        category="filesystem",
        input_props={
            "path": {"type": "string", "description": "文件路径"},
            "search": {"type": "string", "description": "要搜索的内容"},
            "replace": {"type": "string", "description": "替换为的内容"},
        },
        input_required=["path", "search", "replace"],
        output_props={
            "path": {"type": "string"},
            "replacements": {"type": "integer"},
        },
        output_required=["path"],
    ))

    reg.register(_StubTool(
        tool_id="filesystem.list_dir",
        name="列出目录",
        description="列出 workspace_dir 内目录的文件和子目录",
        category="filesystem",
        input_props={
            "path": {"type": "string", "description": "目录路径", "default": "."},
            "recursive": {"type": "boolean", "description": "是否递归", "default": False},
        },
        input_required=[],
        output_props={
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
        output_required=["entries"],
    ))

    reg.register(_StubTool(
        tool_id="filesystem.create_dir",
        name="创建目录",
        description="在 workspace_dir 内创建目录",
        category="filesystem",
        input_props={
            "path": {"type": "string", "description": "目录路径"},
        },
        input_required=["path"],
        output_props={
            "path": {"type": "string"},
            "created": {"type": "boolean"},
        },
        output_required=["path"],
    ))

    # --- HTTP tools ---
    reg.register(_StubTool(
        tool_id="http.get",
        name="HTTP GET",
        description="发送 HTTP GET 请求",
        category="http",
        input_props={
            "url": {"type": "string", "description": "请求 URL"},
            "headers": {"type": "object", "description": "请求头"},
        },
        input_required=["url"],
        output_props={
            "status_code": {"type": "integer"},
            "headers": {"type": "object"},
            "body": {"type": "string"},
        },
        output_required=["status_code", "body"],
    ))

    reg.register(_StubTool(
        tool_id="http.post",
        name="HTTP POST",
        description="发送 HTTP POST 请求",
        category="http",
        input_props={
            "url": {"type": "string", "description": "请求 URL"},
            "headers": {"type": "object", "description": "请求头"},
            "body": {"type": "string", "description": "请求体"},
            "json": {"type": "object", "description": "JSON 请求体"},
        },
        input_required=["url"],
        output_props={
            "status_code": {"type": "integer"},
            "headers": {"type": "object"},
            "body": {"type": "string"},
        },
        output_required=["status_code", "body"],
        is_high_risk=True,
        requires_confirmation=True,
    ))

    # --- Shell tools ---
    reg.register(_StubTool(
        tool_id="shell.exec",
        name="执行命令",
        description="在 workspace_dir 中执行 shell 命令（有超时限制）",
        category="shell",
        input_props={
            "command": {"type": "string", "description": "要执行的命令"},
            "timeout": {"type": "integer", "description": "超时秒数", "default": 30},
            "cwd": {"type": "string", "description": "工作目录（相对 workspace_dir）"},
        },
        input_required=["command"],
        output_props={
            "exit_code": {"type": "integer"},
            "stdout": {"type": "string"},
            "stderr": {"type": "string"},
            "duration_ms": {"type": "number"},
        },
        output_required=["exit_code", "stdout"],
        is_high_risk=True,
        requires_confirmation=True,
    ))

    # --- Image tools ---
    reg.register(_StubTool(
        tool_id="image.generate",
        name="生成图片",
        description="调用图片生成 API 生成图片",
        category="image",
        input_props={
            "prompt": {"type": "string", "description": "图片描述 prompt"},
            "width": {"type": "integer", "description": "宽度", "default": 1024},
            "height": {"type": "integer", "description": "高度", "default": 1024},
            "filename": {"type": "string", "description": "保存文件名"},
        },
        input_required=["prompt"],
        output_props={
            "path": {"type": "string"},
            "width": {"type": "integer"},
            "height": {"type": "integer"},
        },
        output_required=["path"],
    ))

    # --- TTS tools ---
    reg.register(_StubTool(
        tool_id="tts.generate",
        name="文字转语音",
        description="将文本转换为语音音频文件",
        category="tts",
        input_props={
            "text": {"type": "string", "description": "要转换的文本"},
            "voice": {"type": "string", "description": "语音名称", "default": "default"},
            "filename": {"type": "string", "description": "保存文件名"},
        },
        input_required=["text"],
        output_props={
            "path": {"type": "string"},
            "duration_seconds": {"type": "number"},
        },
        output_required=["path"],
    ))

    # --- Video tools ---
    reg.register(_StubTool(
        tool_id="video.ffmpeg_concat",
        name="视频拼接",
        description="使用 FFmpeg 拼接多个视频/图片片段",
        category="video",
        input_props={
            "segments": {
                "type": "array",
                "description": "片段列表",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "duration": {"type": "number"},
                    },
                },
            },
            "output": {"type": "string", "description": "输出文件名"},
        },
        input_required=["segments", "output"],
        output_props={
            "path": {"type": "string"},
            "duration_seconds": {"type": "number"},
        },
        output_required=["path"],
    ))

    reg.register(_StubTool(
        tool_id="video.ffmpeg_add_subtitles",
        name="添加字幕",
        description="使用 FFmpeg 为视频添加字幕",
        category="video",
        input_props={
            "video_path": {"type": "string", "description": "视频文件路径"},
            "subtitle_path": {"type": "string", "description": "字幕文件路径 (SRT)"},
            "output": {"type": "string", "description": "输出文件名"},
        },
        input_required=["video_path", "subtitle_path", "output"],
        output_props={
            "path": {"type": "string"},
        },
        output_required=["path"],
    ))

    reg.register(_StubTool(
        tool_id="video.ffmpeg_export",
        name="视频导出",
        description="使用 FFmpeg 导出最终视频（合并音频+视频+字幕）",
        category="video",
        input_props={
            "video_path": {"type": "string", "description": "视频文件路径"},
            "audio_path": {"type": "string", "description": "音频文件路径"},
            "subtitle_path": {"type": "string", "description": "字幕文件路径（可选）"},
            "output": {"type": "string", "description": "输出文件名"},
            "format": {"type": "string", "description": "输出格式", "default": "mp4"},
        },
        input_required=["video_path", "audio_path", "output"],
        output_props={
            "path": {"type": "string"},
            "duration_seconds": {"type": "number"},
            "size_bytes": {"type": "integer"},
        },
        output_required=["path"],
        is_high_risk=True,
        requires_confirmation=True,
    ))

    # --- Code tools ---
    reg.register(_StubTool(
        tool_id="code.run_python",
        name="运行 Python",
        description="在沙箱子进程中运行 Python 代码",
        category="code",
        input_props={
            "code": {"type": "string", "description": "Python 代码"},
            "timeout": {"type": "integer", "description": "超时秒数", "default": 30},
        },
        input_required=["code"],
        output_props={
            "exit_code": {"type": "integer"},
            "stdout": {"type": "string"},
            "stderr": {"type": "string"},
            "duration_ms": {"type": "number"},
        },
        output_required=["exit_code", "stdout"],
    ))


__all__ = ["ToolRegistry", "get_registry"]
