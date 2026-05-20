"""Adapter for Anthropic Compatible Providers.

Targets the Messages API described in spec section 9.2::

    POST {base_url}/messages
    x-api-key: {api_key}
    anthropic-version: 2023-06-01
    Content-Type: application/json

The orchestrator sees a neutral chat schema; this adapter splits the system
message out into the top-level ``system`` field, converts tool defs to the
Anthropic shape, and translates Lexy's ``thinking_budget_tokens`` knob into
``{"thinking": {"type": "enabled", "budget_tokens": N}}`` when the model's
``provider_parameter_mapping`` opts in.

Per spec, when the upstream Provider does not understand the ``thinking``
field we let the upstream return its native error and the orchestrator logs
it on the NodeRun. The adapter does not silently strip the field.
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

LOG = logging.getLogger("lexy.adapter.anthropic")

DEFAULT_ANTHROPIC_VERSION = "2023-06-01"


def _build_headers(ctx: AdapterContext) -> dict[str, str]:
    headers = {
        "x-api-key": ctx.api_key,
        "anthropic-version": DEFAULT_ANTHROPIC_VERSION,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    headers.update(ctx.extra_headers or {})
    return headers


def _split_system_and_messages(
    request: ChatRequest,
) -> tuple[Optional[str], list[dict[str, Any]]]:
    """Pull system content out and shape messages for the Anthropic API.

    Anthropic accepts a top-level ``system`` string. Inline ``role=system``
    entries are merged into it. The remaining user/assistant turns are
    forwarded as a list of ``{"role", "content": [{"type": "text", "text"}]}``
    objects.
    """
    system_chunks: list[str] = []
    if request.system:
        system_chunks.append(request.system)

    rest: list[ChatMessage] = []
    for msg in request.messages:
        if msg.role == "system":
            if msg.content:
                system_chunks.append(msg.content)
            continue
        rest.append(msg)

    body: list[dict[str, Any]] = []
    for msg in rest:
        # Anthropic does not have a "tool" role at the top level; tool results
        # come back as ``user`` messages with a ``tool_result`` content block.
        role = "assistant" if msg.role == "assistant" else "user"
        body.append({"role": role, "content": [{"type": "text", "text": msg.content or ""}]})

    if not body:
        # Anthropic rejects empty messages; supply an empty user turn.
        body.append({"role": "user", "content": [{"type": "text", "text": ""}]})

    system = "\n\n".join(c for c in system_chunks if c) or None
    return system, body


def _serialize_tools(tools: list[ChatTool]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for t in tools:
        out.append(
            {
                "name": t.name,
                "description": t.description or "",
                "input_schema": t.parameters or {"type": "object", "properties": {}},
            }
        )
    return out


def _extract_text_and_tool_calls(
    data: dict[str, Any],
) -> tuple[str, list[ChatToolCall]]:
    """Reduce Anthropic ``content`` blocks to plain text plus tool calls."""
    blocks = data.get("content") or []
    text_chunks: list[str] = []
    tool_calls: list[ChatToolCall] = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "text":
            text_chunks.append(str(block.get("text") or ""))
        elif kind == "tool_use":
            tool_calls.append(
                ChatToolCall(
                    id=str(block.get("id") or block.get("name") or "tool"),
                    name=str(block.get("name") or ""),
                    arguments=block.get("input") or {},
                )
            )
        elif kind == "thinking":
            # Surface thinking traces in the raw payload but keep them out of
            # the visible text channel so downstream rendering stays clean.
            continue
    return "".join(text_chunks), tool_calls


class AnthropicCompatibleAdapter:
    """Adapter implementation for ``anthropic_compatible`` Providers."""

    type_name = "anthropic_compatible"

    def _build_payload(
        self,
        request: ChatRequest,
        model_record: Optional[Model],
    ) -> dict[str, Any]:
        system, messages = _split_system_and_messages(request)
        payload: dict[str, Any] = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": messages,
        }
        if request.top_p and request.top_p != 1.0:
            payload["top_p"] = request.top_p
        if system:
            payload["system"] = system
        if request.tools:
            payload["tools"] = _serialize_tools(request.tools)
        if request.extra:
            for key, value in request.extra.items():
                payload.setdefault(key, value)

        mapping = (
            dict(model_record.provider_parameter_mapping)
            if model_record and model_record.provider_parameter_mapping
            else {}
        )
        if not mapping and request.thinking_budget_tokens > 0:
            mapping = {
                "thinking": {
                    "field": "thinking",
                    "from": "thinking_budget_tokens",
                    "format": "anthropic_thinking",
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
        url = f"{ctx.base_url}/messages"
        payload = self._build_payload(request, model_record)
        headers = _build_headers(ctx)

        try:
            async with httpx.AsyncClient(timeout=ctx.timeout_seconds) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise AdapterError(f"Network error calling Anthropic-compatible: {exc}") from exc

        if resp.status_code >= 400:
            raise AdapterError(
                f"Anthropic-compatible chat returned HTTP {resp.status_code}",
                status_code=resp.status_code,
                provider_response=resp.text[:2000],
            )

        try:
            data = resp.json()
        except json.JSONDecodeError as exc:
            raise AdapterError(
                "Anthropic-compatible chat returned non-JSON response",
                status_code=resp.status_code,
                provider_response=resp.text[:2000],
            ) from exc

        text, tool_calls = _extract_text_and_tool_calls(data)
        finish_reason = str(data.get("stop_reason") or "stop")
        usage = data.get("usage") or {}

        return ChatResponse(
            text=text,
            finish_reason=finish_reason,
            tool_calls=tool_calls,
            usage=usage if isinstance(usage, dict) else {"raw": usage},
            raw=data,
        )

    async def list_models(self, ctx: AdapterContext) -> list[ListedModel]:
        endpoint = ctx.provider.model_list_endpoint
        if not endpoint:
            # Anthropic does not officially publish a /models endpoint. The
            # spec requires us to surface a useful error and let the user
            # add models manually instead of fabricating fallback data.
            raise AdapterError(
                "This Anthropic-compatible Provider has no model_list_endpoint. "
                "Add models manually or configure model_list_endpoint."
            )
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
                    display_name=str(row.get("display_name") or name),
                    description=str(row.get("description") or ""),
                    raw=row,
                )
            )
        return out

    async def ping(self, ctx: AdapterContext) -> tuple[bool, str, int]:
        if ctx.provider.model_list_endpoint:
            try:
                models = await self.list_models(ctx)
            except AdapterError as exc:
                detail = f"{exc}"
                if exc.status_code:
                    detail = f"HTTP {exc.status_code}: {detail}"
                return False, detail, 0
            return True, f"Listed {len(models)} models from {ctx.base_url}", len(models)

        # Anthropic without a model_list_endpoint: probe with a minimal
        # messages call. We cap max_tokens at 1 to keep cost negligible.
        url = f"{ctx.base_url}/messages"
        payload = {
            "model": ctx.provider.default_model or "claude-3-5-haiku-latest",
            "max_tokens": 1,
            "messages": [
                {"role": "user", "content": [{"type": "text", "text": "ping"}]}
            ],
        }
        headers = _build_headers(ctx)
        try:
            async with httpx.AsyncClient(timeout=min(ctx.timeout_seconds, 30)) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            return False, f"Network error: {exc}", 0
        if resp.status_code >= 400:
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}", 0
        return True, "Provider responded to /messages", 0


__all__ = ["AnthropicCompatibleAdapter"]
