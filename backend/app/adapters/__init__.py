"""Provider adapters: translate Lexy's neutral chat schema into the wire
format of each Provider type.

The platform talks to two Provider families:

* ``openai_compatible``: any service speaking the OpenAI Chat Completions
  API on ``POST {base_url}/chat/completions`` and exposing
  ``GET {base_url}/models``.
* ``anthropic_compatible``: services speaking the Anthropic Messages API
  on ``POST {base_url}/messages`` with ``anthropic-version`` header.

The orchestrator and the ``/api/providers/{id}/test`` /
``/api/providers/{id}/fetch-models`` endpoints depend on these adapters.

Use :func:`get_adapter` to obtain an instance for a given provider type.
"""

from __future__ import annotations

from app.adapters.anthropic_compatible import AnthropicCompatibleAdapter
from app.adapters.base import (
    AdapterError,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    ChatTool,
    ChatToolCall,
    ListedModel,
    ProviderAdapter,
    UnsupportedProviderError,
    get_adapter,
)
from app.adapters.openai_compatible import OpenAICompatibleAdapter

__all__ = [
    "AdapterError",
    "AnthropicCompatibleAdapter",
    "ChatMessage",
    "ChatRequest",
    "ChatResponse",
    "ChatTool",
    "ChatToolCall",
    "ListedModel",
    "OpenAICompatibleAdapter",
    "ProviderAdapter",
    "UnsupportedProviderError",
    "get_adapter",
]
