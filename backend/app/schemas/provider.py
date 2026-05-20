"""Pydantic schemas for Provider and Model resources.

The encrypted ``api_key_encrypted`` column never leaves the backend; the API
returns ``api_key_hint`` (last four characters) instead. ``api_key`` is a
write-only field accepted on create/update.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

ProviderType = Literal["openai_compatible", "anthropic_compatible"]


class ProviderBase(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    name: Annotated[str, Field(min_length=1, max_length=128)]
    type: ProviderType
    base_url: Annotated[str, Field(min_length=1, max_length=512)]
    model_list_endpoint: Annotated[str, Field(default="", max_length=256)] = ""
    default_model: Annotated[str, Field(default="", max_length=128)] = ""
    enabled: bool = True
    timeout_seconds: Annotated[int, Field(default=120, ge=1, le=3600)] = 120
    max_retries: Annotated[int, Field(default=2, ge=0, le=10)] = 2
    extra_headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("base_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @field_validator("base_url")
    @classmethod
    def _validate_http_scheme(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        return value


class ProviderCreate(ProviderBase):
    api_key: Annotated[str, Field(default="", max_length=4096)] = ""


class ProviderUpdate(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    type: Optional[ProviderType] = None
    base_url: Optional[str] = Field(default=None, min_length=1, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=4096)
    model_list_endpoint: Optional[str] = Field(default=None, max_length=256)
    default_model: Optional[str] = Field(default=None, max_length=128)
    enabled: Optional[bool] = None
    timeout_seconds: Optional[int] = Field(default=None, ge=1, le=3600)
    max_retries: Optional[int] = Field(default=None, ge=0, le=10)
    extra_headers: Optional[dict[str, str]] = None

    @field_validator("base_url")
    @classmethod
    def _strip_trailing_slash(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        if not value.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        return value.rstrip("/")


class ModelCapabilities(BaseModel):
    text: bool = True
    vision: bool = False
    tool_calling: bool = False
    json_mode: bool = False
    reasoning: bool = False
    streaming: bool = True
    image_generation: bool = False
    audio_generation: bool = False
    video_generation: bool = False


class ModelDefaultParameters(BaseModel):
    model_config = ConfigDict(extra="allow")

    temperature: float = 0.7
    top_p: float = 1.0
    max_tokens: int = 4096
    reasoning_enabled: bool = False
    reasoning_effort: Literal["low", "medium", "high"] = "medium"
    thinking_budget_tokens: int = 0


class ModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider_id: str
    name: str
    display_name: str
    capabilities: dict[str, Any]
    default_parameters: dict[str, Any]
    provider_parameter_mapping: dict[str, Any]
    is_default: bool
    enabled: bool
    created_at: datetime
    updated_at: datetime


class ModelCreate(BaseModel):
    provider_id: str
    name: Annotated[str, Field(min_length=1, max_length=128)]
    display_name: Annotated[str, Field(default="", max_length=128)] = ""
    capabilities: dict[str, Any] = Field(default_factory=dict)
    default_parameters: dict[str, Any] = Field(default_factory=dict)
    provider_parameter_mapping: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False
    enabled: bool = True


class ModelUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=128)
    capabilities: Optional[dict[str, Any]] = None
    default_parameters: Optional[dict[str, Any]] = None
    provider_parameter_mapping: Optional[dict[str, Any]] = None
    is_default: Optional[bool] = None
    enabled: Optional[bool] = None


class ProviderRead(ProviderBase):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: str
    api_key_hint: str
    has_api_key: bool
    created_at: datetime
    updated_at: datetime
    models: list[ModelRead] = Field(default_factory=list)


class ProviderTestResult(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    ok: bool
    detail: str = ""
    latency_ms: int = 0
    model_count: int = 0


class FetchModelsResult(BaseModel):
    ok: bool
    detail: str = ""
    fetched: int = 0
    saved: int = 0
    skipped: int = 0
    models: list[ModelRead] = Field(default_factory=list)


__all__ = [
    "ProviderType",
    "ProviderBase",
    "ProviderCreate",
    "ProviderUpdate",
    "ProviderRead",
    "ProviderTestResult",
    "FetchModelsResult",
    "ModelCapabilities",
    "ModelDefaultParameters",
    "ModelCreate",
    "ModelUpdate",
    "ModelRead",
]
