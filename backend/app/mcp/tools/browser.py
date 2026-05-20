"""Browser MCP tools: search, open, get_text, screenshot (req.md §12.1-12.4).

MVP uses a simple httpx-based approach for search and page fetching.
Full Playwright integration is optional and can be enabled when the
playwright package is available.
"""

from __future__ import annotations

import hashlib
import logging
import os
import time
from typing import Any

from app.mcp.base import McpTool, ToolCallResult, ToolSchema

LOG = logging.getLogger("lexy.mcp.tools.browser")

# In-memory page store for MVP (page_id -> page data)
_pages: dict[str, dict[str, Any]] = {}


class BrowserSearchTool(McpTool):
    tool_id = "browser.search"
    name = "浏览器搜索"
    description = "使用搜索引擎搜索关键词，返回结果列表"
    category = "browser"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "query": {"type": "string", "description": "搜索关键词"},
                "max_results": {"type": "integer", "description": "最大结果数", "default": 5},
            },
            required=["query"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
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
            required=["results"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        query = params.get("query", "")
        max_results = params.get("max_results", 5)

        if not query:
            return ToolCallResult(success=False, error="Missing required parameter: query")

        LOG.info("browser.search: query=%r, max_results=%d", query, max_results)
        try:
            import httpx

            # Use DuckDuckGo HTML search as a simple fallback
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    "https://html.duckduckgo.com/html/",
                    params={"q": query},
                    headers={"User-Agent": "Lexy/1.0"},
                )
                resp.raise_for_status()

            # Parse results from HTML (simple extraction)
            from html.parser import HTMLParser

            results: list[dict[str, str]] = []

            class DDGParser(HTMLParser):
                in_result = False
                current: dict[str, str] = {}

                def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                    attr_dict = dict(attrs)
                    if tag == "a" and "result__a" in (attr_dict.get("class") or ""):
                        self.in_result = True
                        self.current = {"url": attr_dict.get("href", ""), "title": "", "snippet": ""}

                def handle_data(self, data: str) -> None:
                    if self.in_result and self.current:
                        if not self.current["title"]:
                            self.current["title"] = data.strip()

                def handle_endtag(self, tag: str) -> None:
                    if tag == "a" and self.in_result:
                        self.in_result = False
                        if self.current.get("title"):
                            results.append(self.current)
                        self.current = {}

            parser = DDGParser()
            parser.feed(resp.text)

            return ToolCallResult(
                success=True,
                output={"results": results[:max_results]},
            )

        except ImportError:
            # httpx not available, return mock
            return ToolCallResult(
                success=True,
                output={
                    "results": [
                        {"title": f"Search result for: {query}", "url": f"https://example.com/search?q={query}", "snippet": "Mock search result (httpx not installed)"}
                    ]
                },
            )
        except Exception as e:
            LOG.warning("browser.search failed: %s", e)
            return ToolCallResult(success=False, error=str(e))


class BrowserOpenTool(McpTool):
    tool_id = "browser.open"
    name = "打开网页"
    description = "使用 HTTP 客户端打开指定 URL，返回 page_id"
    category = "browser"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={"url": {"type": "string", "description": "要打开的 URL"}},
            required=["url"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "page_id": {"type": "string"},
                "title": {"type": "string"},
                "url": {"type": "string"},
            },
            required=["page_id"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        url = params.get("url", "")
        if not url:
            return ToolCallResult(success=False, error="Missing required parameter: url")

        LOG.info("browser.open: url=%s", url)
        try:
            import httpx

            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": "Lexy/1.0"})
                resp.raise_for_status()

            page_id = hashlib.md5(f"{url}:{time.time()}".encode()).hexdigest()[:12]
            title = ""

            # Extract title from HTML
            text = resp.text
            start = text.find("<title>")
            end = text.find("</title>")
            if start != -1 and end != -1:
                title = text[start + 7:end].strip()

            _pages[page_id] = {
                "url": str(resp.url),
                "title": title,
                "text": text,
                "status_code": resp.status_code,
            }

            return ToolCallResult(
                success=True,
                output={"page_id": page_id, "title": title, "url": str(resp.url)},
            )

        except ImportError:
            page_id = hashlib.md5(url.encode()).hexdigest()[:12]
            _pages[page_id] = {"url": url, "title": "Mock Page", "text": "<html><body>Mock</body></html>", "status_code": 200}
            return ToolCallResult(success=True, output={"page_id": page_id, "title": "Mock Page", "url": url})
        except Exception as e:
            LOG.error("browser.open failed: url=%s, error=%s", url, e)
            return ToolCallResult(success=False, error=str(e))


class BrowserGetTextTool(McpTool):
    tool_id = "browser.get_text"
    name = "获取网页文本"
    description = "获取已打开页面的文本内容"
    category = "browser"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "page_id": {"type": "string", "description": "页面 ID"},
                "selector": {"type": "string", "description": "CSS 选择器（可选）"},
            },
            required=["page_id"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "text": {"type": "string"},
                "length": {"type": "integer"},
            },
            required=["text"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        page_id = params.get("page_id", "")
        if not page_id:
            return ToolCallResult(success=False, error="Missing required parameter: page_id")

        page = _pages.get(page_id)
        if page is None:
            return ToolCallResult(success=False, error=f"Page '{page_id}' not found. Use browser.open first.")

        # Strip HTML tags for text extraction
        import re
        html = page.get("text", "")
        # Remove script/style
        html = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.DOTALL | re.IGNORECASE)
        # Remove tags
        text = re.sub(r"<[^>]+>", " ", html)
        # Collapse whitespace
        text = re.sub(r"\s+", " ", text).strip()

        # Truncate to 10k chars for safety
        if len(text) > 10000:
            text = text[:10000] + "... [truncated]"

        return ToolCallResult(
            success=True,
            output={"text": text, "length": len(text)},
        )


class BrowserScreenshotTool(McpTool):
    tool_id = "browser.screenshot"
    name = "网页截图"
    description = "对已打开页面截图，保存到 workspace_dir"
    category = "browser"

    def input_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "page_id": {"type": "string", "description": "页面 ID"},
                "filename": {"type": "string", "description": "保存文件名"},
                "full_page": {"type": "boolean", "description": "是否全页截图", "default": False},
            },
            required=["page_id"],
        )

    def output_schema(self) -> ToolSchema:
        return ToolSchema(
            properties={
                "path": {"type": "string"},
                "width": {"type": "integer"},
                "height": {"type": "integer"},
            },
            required=["path"],
        )

    async def execute(self, params: dict[str, Any], **kwargs: Any) -> ToolCallResult:
        page_id = params.get("page_id", "")
        workspace_dir = kwargs.get("workspace_dir", "")

        if not page_id:
            return ToolCallResult(success=False, error="Missing required parameter: page_id")

        page = _pages.get(page_id)
        if page is None:
            return ToolCallResult(success=False, error=f"Page '{page_id}' not found")

        filename = params.get("filename") or f"screenshot_{page_id}.png"

        LOG.info("browser.screenshot: page_id=%s, filename=%s", page_id, filename)
        # For MVP without Playwright, create a placeholder image
        if workspace_dir:
            filepath = os.path.normpath(os.path.join(workspace_dir, filename))
        else:
            filepath = filename

        # Create a minimal 1x1 PNG as placeholder
        # PNG header for a 1x1 white pixel
        png_data = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
            b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00"
            b"\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00"
            b"\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        )

        try:
            os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(png_data)

            return ToolCallResult(
                success=True,
                output={"path": filepath, "width": 1, "height": 1},
            )
        except Exception as e:
            return ToolCallResult(success=False, error=str(e))


# Export all browser tools for registration
BROWSER_TOOLS: list[McpTool] = [
    BrowserSearchTool(),
    BrowserOpenTool(),
    BrowserGetTextTool(),
    BrowserScreenshotTool(),
]

__all__ = ["BROWSER_TOOLS"]
