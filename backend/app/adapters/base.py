"""Adapter base classes and shared dataclasses.

The neutral chat schema is intentionally small. It only carries what the
orchestrator needs: a list of role-tagged messages, an optional system
prompt, the model name, sampling parameters, and an optional tool list.
Provider-specific concerns (e.g. ``anthropic-version`` header,
``thinking`` payload, ``reasoning_effort``) are encoded by each adapter.

Adapters never read the encrypted API key directly. They receive an
``ApiKeyProvider`` callable so the plaintext key only lives in memory for
as long as a single request takes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.models.provider import Model, Provider


class AdapterError(RuntimeError):
    """Raised when an adapter cannot complete a request."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        provider_response: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.provider_response = provider_response


class UnsupportedProviderError(AdapterError):
    """Raised when no adapter is registered for a Provider type."""


# ---- Neutral chat schema ----


class ChatMessage(BaseModel):
    """One turn in a chat conversation."""

    model_config = ConfigDict(extra="allow")

    role: str  # "system" | "user" | "assistant" | "tool"
    content: str = ""
    name: Optional[str] = None
    tool_call_id: Optional[str] = None


class ChatTool(BaseModel):
    """A tool that the model may call.

    ``parameters`` is a JSON Schema object describing the tool input.
    """

    model_config = ConfigDict(extra="allow")

    name: str
    description: str = ""
    parameters: dict[str, Any] = Field(default_factory=dict)


class ChatToolCall(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    """Neutral chat request the orchestrator passes to an adapter."""

    model_config = ConfigDict(protected_namespaces=())

    model: str
    messages: list[ChatMessage]
    system: Optional[str] = None
    temperature: float = 0.7
    top_p: float = 1.0
    max_tokens: int = 4096
    stream: bool = False
    tools: list[ChatTool] = Field(default_factory=list)
    tool_choice: Optional[str] = None  # "auto" | "none" | tool name

    # Reasoning / thinking knobs come from the model's default_parameters
    # (or per-node overrides). The adapter decides how to translate them
    # using the model's ``provider_parameter_mapping``.
    reasoning_enabled: bool = False
    reasoning_effort: str = "medium"  # low | medium | high
    thinking_budget_tokens: int = 0

    # Free-form passthrough for provider-specific knobs that aren't yet
    # captured above (e.g. ``response_format``).
    extra: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Neutral chat response coming back from an adapter."""

    model_config = ConfigDict(protected_namespaces=())

    text: str
    finish_reason: str = "stop"
    tool_calls: list[ChatToolCall] = Field(default_factory=list)
    usage: dict[str, Any] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(default_factory=dict)


class ListedModel(BaseModel):
    """A model entry returned by ``GET /models`` style endpoints."""

    name: str
    display_name: str = ""
    description: str = ""
    raw: dict[str, Any] = Field(default_factory=dict)


# ---- Adapter interface ----


ApiKeyProvider = Callable[[], str]


@dataclass
class AdapterContext:
    """Inputs every adapter needs to make a single network call."""

    provider: Provider
    api_key: str
    base_url: str
    timeout_seconds: int = 120
    extra_headers: dict[str, str] = field(default_factory=dict)


class ProviderAdapter(Protocol):
    """Common surface every adapter implementation exposes."""

    type_name: str

    async def chat(
        self,
        ctx: AdapterContext,
        request: ChatRequest,
        *,
        model_record: Optional[Model] = None,
    ) -> ChatResponse:
        """Send a chat completion request and return the neutral response."""
        ...

    async def list_models(self, ctx: AdapterContext) -> list[ListedModel]:
        """Fetch the upstream model list. May raise :class:`AdapterError`."""
        ...

    async def ping(self, ctx: AdapterContext) -> tuple[bool, str, int]:
        """Lightweight connectivity check.

        Returns ``(ok, detail, model_count)`` so the API can render a useful
        message in the Provider settings page.
        """
        ...


# ---- Registry ----


def get_adapter(provider_type: str) -> ProviderAdapter:
    """Return an adapter instance for ``provider_type``.

    Importing inside the function avoids a circular import: the concrete
    adapters live alongside this module and import dataclasses from here.
    """
    # Local import keeps this module import-cheap.
    from app.adapters.anthropic_compatible import AnthropicCompatibleAdapter
    from app.adapters.openai_compatible import OpenAICompatibleAdapter

    if provider_type == "openai_compatible":
        return OpenAICompatibleAdapter()
    if provider_type == "anthropic_compatible":
        return AnthropicCompatibleAdapter()
    raise UnsupportedProviderError(
        f"No adapter registered for provider type: {provider_type}"
    )


def build_context(provider: Provider, api_key: str) -> AdapterContext:
    """Convenience helper used by API routes."""
    return AdapterContext(
        provider=provider,
        api_key=api_key,
        base_url=provider.base_url.rstrip("/"),
        timeout_seconds=provider.timeout_seconds or 120,
        extra_headers=dict(provider.extra_headers or {}),
    )


__all__ = [
    "AdapterContext",
    "AdapterError",
    "ApiKeyProvider",
    "ChatMessage",
    "ChatRequest",
    "ChatResponse",
    "ChatTool",
    "ChatToolCall",
    "ListedModel",
    "ProviderAdapter",
    "UnsupportedProviderError",
    "build_context",
    "get_adapter",
]
