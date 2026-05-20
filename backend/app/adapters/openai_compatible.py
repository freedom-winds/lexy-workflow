"""Adapter for OpenAI Compatible Providers.

Targets the standard Chat Completions endpoint described in spec section 9.1::

    POST {base_url}/chat/completions
    Authorization: Bearer {api_key}
    Content-Type: application/json

The streaming flag is forwarded to the upstream service but the adapter still
collects a complete response synchronously - the orchestrator does not yet
need streamed deltas. Tool calls are surfaced in :class:`ChatResponse` so the
execution engine can route them through the MCP layer.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import httpx

from app.adapters.base import (
    AdapterContext,
    AdapterError,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    ChatTool,
    ChatToolCall,
    ListedModel,
)
from app.adapters.parameter_mapping import apply_parameter_mapping, collect_knobs
from app.models.provider import Model

LOG = logging.getLogger("lexy.adapter.openai")


def _build_headers(ctx: AdapterContext) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {ctx.api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    headers.update(ctx.extra_headers or {})
    return headers


def _serialize_messages(messages: list[ChatMessage]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        item: dict[str, Any] = {"role": m.role, "content": m.content or ""}
        if m.name:
            item["name"] = m.name
        if m.tool_call_id:
            item["tool_call_id"] = m.tool_call_id
        out.append(item)
    return out


def _serialize_tools(tools: list[ChatTool]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for t in tools:
        out.append(
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": t.parameters or {"type": "object", "properties": {}},
                },
            }
        )
    return out


def _parse_tool_calls(message: dict[str, Any]) -> list[ChatToolCall]:
    calls = message.get("tool_calls") or []
    parsed: list[ChatToolCall] = []
    for raw in calls:
        if not isinstance(raw, dict):
            continue
        fn = raw.get("function") or {}
        name = fn.get("name") or raw.get("name") or ""
        args_raw = fn.get("arguments") or raw.get("arguments") or "{}"
        try:
            args = (
                args_raw if isinstance(args_raw, dict) else json.loads(args_raw or "{}")
            )
        except json.JSONDecodeError:
            args = {"_raw": str(args_raw)}
        parsed.append(
            ChatToolCall(id=str(raw.get("id") or name), name=name, arguments=args)
        )
    return parsed


class OpenAICompatibleAdapter:
    """Adapter implementation for ``openai_compatible`` Providers."""

    type_name = "openai_compatible"

    def _build_payload(
        self,
        request: ChatRequest,
        model_record: Optional[Model],
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": _serialize_messages(request.messages),
            "temperature": request.temperature,
            "top_p": request.top_p,
            "max_tokens": request.max_tokens,
            "stream": bool(request.stream),
        }
        if request.system:
            payload["messages"].insert(
                0, {"role": "system", "content": request.system}
            )
        if request.tools:
            payload["tools"] = _serialize_tools(request.tools)
            if request.tool_choice:
                payload["tool_choice"] = request.tool_choice
        if request.extra:
            for key, value in request.extra.items():
                payload.setdefault(key, value)

        mapping = (
            dict(model_record.provider_parameter_mapping)
            if model_record and model_record.provider_parameter_mapping
            else {}
        )
        if not mapping and request.reasoning_enabled and request.reasoning_effort:
            # Sensible default for OpenAI o-series so users do not need to
            # configure a mapping for the common case.
            mapping = {
                "reasoning_effort": {
                    "field": "reasoning_effort",
                    "from": "reasoning_effort",
                    "format": "openai_reasoning_effort",
                    "when": "reasoning_enabled",
                }
            }
        apply_parameter_mapping(payload, mapping, collect_knobs(request))
        return payload

    async def chat(
        self,
        ctx: AdapterContext,
        request: ChatRequest,
        *,
        model_record: Optional[Model] = None,
    ) -> ChatResponse:
        url = f"{ctx.base_url}/chat/completions"
        payload = self._build_payload(request, model_record)
        headers = _build_headers(ctx)

        try:
            async with httpx.AsyncClient(timeout=ctx.timeout_seconds) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise AdapterError(f"Network error calling OpenAI-compatible: {exc}") from exc

        if resp.status_code >= 400:
            raise AdapterError(
                f"OpenAI-compatible chat returned HTTP {resp.status_code}",
                status_code=resp.status_code,
                provider_response=resp.text[:2000],
            )

        try:
            data = resp.json()
        except json.JSONDecodeError as exc:
            raise AdapterError(
                "OpenAI-compatible chat returned non-JSON response",
                status_code=resp.status_code,
                provider_response=resp.text[:2000],
            ) from exc

        choices = data.get("choices") or []
        if not choices:
            raise AdapterError(
                "OpenAI-compatible chat returned no choices",
                provider_response=json.dumps(data)[:2000],
            )
        first = choices[0] or {}
        message = first.get("message") or {}
        text = message.get("content") or ""
        finish_reason = str(first.get("finish_reason") or "stop")
        tool_calls = _parse_tool_calls(message)
        usage = data.get("usage") or {}

        return ChatResponse(
            text=text if isinstance(text, str) else json.dumps(text),
            finish_reason=finish_reason,
            tool_calls=tool_calls,
            usage=usage if isinstance(usage, dict) else {"raw": usage},
            raw=data,
        )

    async def list_models(self, ctx: AdapterContext) -> list[ListedModel]:
        endpoint = ctx.provider.model_list_endpoint or "/models"
        if endpoint.startswith("http://") or endpoint.startswith("https://"):
            url = endpoint
        else:
            if not endpoint.startswith("/"):
                endpoint = f"/{endpoint}"
            url = f"{ctx.base_url}{endpoint}"
        headers = _build_headers(ctx)
        try:
            async with httpx.AsyncClient(timeout=ctx.timeout_seconds) as client:
                resp = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise AdapterError(f"Network error listing models: {exc}") from exc

        if resp.status_code >= 400:
            raise AdapterError(
                f"Listing models returned HTTP {resp.status_code}",
                status_code=resp.status_code,
                provider_response=resp.text[:2000],
            )

        try:
            data = resp.json()
        except json.JSONDecodeError as exc:
            raise AdapterError(
                "Listing models returned non-JSON",
                status_code=resp.status_code,
                provider_response=resp.text[:2000],
            ) from exc

        # The standard shape is {"data": [{"id": "..."}]}. Some clones return a
        # bare list; tolerate both.
        rows: list[dict[str, Any]]
        if isinstance(data, list):
            rows = [r for r in data if isinstance(r, dict)]
        else:
            raw_rows = data.get("data") or data.get("models") or []
            rows = [r for r in raw_rows if isinstance(r, dict)]

        out: list[ListedModel] = []
        for row in rows:
            name = row.get("id") or row.get("name")
            if not name:
                continue
            out.append(
                ListedModel(
                    name=str(name),
                    display_name=str(row.get("display_name") or row.get("name") or name),
                    description=str(row.get("description") or row.get("owned_by") or ""),
                    raw=row,
                )
            )
        return out

    async def ping(self, ctx: AdapterContext) -> tuple[bool, str, int]:
        try:
            models = await self.list_models(ctx)
        except AdapterError as exc:
            detail = f"{exc}"
            if exc.status_code:
                detail = f"HTTP {exc.status_code}: {detail}"
            return False, detail, 0
        return True, f"Listed {len(models)} models from {ctx.base_url}", len(models)


__all__ = ["OpenAICompatibleAdapter"]
