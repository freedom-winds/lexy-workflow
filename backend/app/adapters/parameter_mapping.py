"""Translate Lexy's neutral reasoning/thinking knobs into provider-specific
request fields.

The motivation is spec section 9.1: the orchestrator records
``reasoning_enabled``, ``reasoning_effort`` and ``thinking_budget_tokens``
on the request, and each model row owns a ``provider_parameter_mapping``
that says which physical wire field carries each knob for that model.

Example mappings:

OpenAI o-series style::

    {
      "reasoning": {
        "field": "reasoning_effort",     # appears at the top level of body
        "from": "reasoning_effort"       # which neutral knob it consumes
      }
    }

Anthropic-style thinking budget::

    {
      "thinking": {
        "field": "thinking",
        "from": "thinking_budget_tokens",
        "format": "anthropic_thinking"   # wrap into {"type": "enabled", "budget_tokens": N}
      }
    }

A model can declare multiple mappings, e.g. one for ``reasoning_effort`` and
one for ``thinking_budget_tokens``. Empty mapping = nothing is translated.

We never crash on a malformed mapping; instead we skip the entry and let the
caller log a warning. This keeps a partially configured Provider usable.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def _format_value(format_name: str, value: Any) -> Any:
    """Apply optional output formatting before injecting a value."""
    if format_name == "anthropic_thinking":
        budget = int(value or 0)
        if budget <= 0:
            return None
        return {"type": "enabled", "budget_tokens": budget}
    if format_name == "openai_reasoning_effort":
        text = str(value or "").strip().lower()
        if text not in {"low", "medium", "high"}:
            return None
        return text
    if format_name == "int":
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    if format_name == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes", "on"}
        return bool(value)
    if format_name == "string":
        return None if value is None else str(value)
    if format_name == "passthrough" or not format_name:
        return value
    return value


def _set_at_path(target: dict[str, Any], dotted: str, value: Any) -> None:
    """Set ``value`` at ``dotted`` path inside ``target``.

    Existing dict branches are merged shallowly. Lists / non-dicts are
    overwritten because mixing a scalar with a sub-path would silently lose
    the original value.
    """
    parts = [p for p in dotted.split(".") if p]
    if not parts:
        return
    cursor = target
    for key in parts[:-1]:
        existing = cursor.get(key)
        if not isinstance(existing, dict):
            existing = {}
            cursor[key] = existing
        cursor = existing
    cursor[parts[-1]] = value


def apply_parameter_mapping(
    payload: dict[str, Any],
    mapping: Mapping[str, Any] | None,
    knobs: Mapping[str, Any],
    *,
    only: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Inject reasoning/thinking knobs into ``payload`` according to ``mapping``.

    ``mapping`` follows::

        {
          "<entry_name>": {
            "field": "dotted.path.into.body",
            "from": "reasoning_effort",
            "format": "openai_reasoning_effort",
            "when": "reasoning_enabled"   # optional gate; defaults to always
          }
        }

    ``knobs`` is the dict of neutral inputs available to the mapping (typically
    ``{"reasoning_enabled": ..., "reasoning_effort": ..., "thinking_budget_tokens": ...}``).

    Returns ``payload`` for chaining.
    """
    if not mapping:
        return payload

    allow = set(only) if only is not None else None
    for entry_name, raw in mapping.items():
        if not isinstance(raw, dict):
            continue
        if allow is not None and entry_name not in allow:
            continue

        gate = raw.get("when")
        if gate:
            gate_value = knobs.get(gate)
            if not gate_value:
                continue

        source = raw.get("from") or entry_name
        if source not in knobs:
            continue
        value = knobs.get(source)
        if value is None or value == "":
            continue

        formatted = _format_value(str(raw.get("format", "")), value)
        if formatted is None:
            continue

        target_field = raw.get("field") or entry_name
        if not isinstance(target_field, str) or not target_field:
            continue
        _set_at_path(payload, target_field, formatted)

    return payload


def collect_knobs(request: Any) -> dict[str, Any]:
    """Return a dict of the standard neutral knobs from a ChatRequest.

    Centralised so adapters and tests stay in sync.
    """
    return {
        "reasoning_enabled": getattr(request, "reasoning_enabled", False),
        "reasoning_effort": getattr(request, "reasoning_effort", "medium"),
        "thinking_budget_tokens": getattr(request, "thinking_budget_tokens", 0),
        "temperature": getattr(request, "temperature", None),
        "top_p": getattr(request, "top_p", None),
        "max_tokens": getattr(request, "max_tokens", None),
    }


__all__ = ["apply_parameter_mapping", "collect_knobs"]
