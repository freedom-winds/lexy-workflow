"""Provider and Model ORM definitions.

A ``Provider`` row captures one upstream API endpoint (OpenAI Compatible or
Anthropic Compatible). Its API key is stored encrypted (see
``app.core.crypto``); plaintext keys never touch the database.

A ``Model`` row represents a concrete model offered by a provider. Capabilities
and default parameters are stored as JSON so the schema stays flexible while
the spec evolves.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Provider(Base, TimestampMixin):
    __tablename__ = "providers"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: _new_id("prov")
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)  # openai_compatible | anthropic_compatible
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    api_key_encrypted: Mapped[str] = mapped_column(Text, nullable=False, default="")
    api_key_hint: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    model_list_endpoint: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    default_model: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    extra_headers: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    models: Mapped[list["Model"]] = relationship(
        "Model",
        back_populates="provider",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class Model(Base, TimestampMixin):
    __tablename__ = "models"
    __table_args__ = (
        UniqueConstraint("provider_id", "name", name="uq_model_provider_name"),
    )

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: _new_id("model")
    )
    provider_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("providers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    capabilities: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    default_parameters: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    provider_parameter_mapping: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    provider: Mapped[Provider] = relationship("Provider", back_populates="models")


__all__ = ["Provider", "Model"]
