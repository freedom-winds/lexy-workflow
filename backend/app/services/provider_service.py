"""Provider/Model persistence helpers.

Keeps API key encryption + masking concerns out of the API route handlers and
makes it easy for the upcoming adapter layer (OpenAI/Anthropic) to fetch a
ready-to-use plaintext key without leaking it through serialised responses.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.crypto import decrypt_api_key, encrypt_api_key, mask_api_key
from app.models.provider import Model, Provider
from app.schemas.provider import (
    ModelCreate,
    ModelRead,
    ModelUpdate,
    ProviderCreate,
    ProviderRead,
    ProviderUpdate,
)


def _serialize_provider(provider: Provider) -> ProviderRead:
    return ProviderRead(
        id=provider.id,
        name=provider.name,
        type=provider.type,
        base_url=provider.base_url,
        api_key_hint=provider.api_key_hint,
        has_api_key=bool(provider.api_key_encrypted),
        model_list_endpoint=provider.model_list_endpoint,
        default_model=provider.default_model,
        enabled=provider.enabled,
        timeout_seconds=provider.timeout_seconds,
        max_retries=provider.max_retries,
        extra_headers=provider.extra_headers or {},
        created_at=provider.created_at,
        updated_at=provider.updated_at,
        models=[_serialize_model(m) for m in provider.models or []],
    )


def _serialize_model(model: Model) -> ModelRead:
    return ModelRead.model_validate(model)


def list_providers(db: Session) -> list[ProviderRead]:
    stmt = (
        select(Provider)
        .options(selectinload(Provider.models))
        .order_by(Provider.created_at)
    )
    return [_serialize_provider(p) for p in db.scalars(stmt).all()]


def get_provider(db: Session, provider_id: str) -> Optional[Provider]:
    stmt = (
        select(Provider)
        .options(selectinload(Provider.models))
        .where(Provider.id == provider_id)
    )
    return db.scalars(stmt).first()


def create_provider(db: Session, payload: ProviderCreate) -> ProviderRead:
    provider = Provider(
        name=payload.name,
        type=payload.type,
        base_url=payload.base_url,
        model_list_endpoint=payload.model_list_endpoint,
        default_model=payload.default_model,
        enabled=payload.enabled,
        timeout_seconds=payload.timeout_seconds,
        max_retries=payload.max_retries,
        extra_headers=dict(payload.extra_headers or {}),
    )
    if payload.api_key:
        provider.api_key_encrypted = encrypt_api_key(payload.api_key)
        provider.api_key_hint = mask_api_key(payload.api_key)
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return _serialize_provider(provider)


def update_provider(
    db: Session, provider: Provider, payload: ProviderUpdate
) -> ProviderRead:
    data = payload.model_dump(exclude_unset=True)
    api_key = data.pop("api_key", None)
    extra_headers = data.pop("extra_headers", None)

    for field, value in data.items():
        setattr(provider, field, value)
    if extra_headers is not None:
        provider.extra_headers = dict(extra_headers)

    if api_key is not None:
        if api_key == "":
            provider.api_key_encrypted = ""
            provider.api_key_hint = ""
        else:
            provider.api_key_encrypted = encrypt_api_key(api_key)
            provider.api_key_hint = mask_api_key(api_key)

    db.commit()
    db.refresh(provider)
    return _serialize_provider(provider)


def delete_provider(db: Session, provider: Provider) -> None:
    db.delete(provider)
    db.commit()


def get_provider_api_key(provider: Provider) -> str:
    """Return the plaintext API key. Use only inside provider adapters."""
    if not provider.api_key_encrypted:
        return ""
    return decrypt_api_key(provider.api_key_encrypted)


# ---- Model CRUD ----


def list_models(db: Session, provider_id: Optional[str] = None) -> list[ModelRead]:
    stmt = select(Model).order_by(Model.created_at)
    if provider_id is not None:
        stmt = stmt.where(Model.provider_id == provider_id)
    return [_serialize_model(m) for m in db.scalars(stmt).all()]


def get_model(db: Session, model_id: str) -> Optional[Model]:
    return db.get(Model, model_id)


def get_model_by_name(db: Session, provider_id: str, name: str) -> Optional[Model]:
    stmt = select(Model).where(Model.provider_id == provider_id, Model.name == name)
    return db.scalars(stmt).first()


def create_model(db: Session, payload: ModelCreate) -> ModelRead:
    model = Model(
        provider_id=payload.provider_id,
        name=payload.name,
        display_name=payload.display_name or payload.name,
        capabilities=dict(payload.capabilities),
        default_parameters=dict(payload.default_parameters),
        provider_parameter_mapping=dict(payload.provider_parameter_mapping),
        is_default=payload.is_default,
        enabled=payload.enabled,
    )
    db.add(model)
    if payload.is_default:
        _clear_other_defaults(db, payload.provider_id, exclude_id=None)
    db.commit()
    db.refresh(model)
    return _serialize_model(model)


def update_model(db: Session, model: Model, payload: ModelUpdate) -> ModelRead:
    data = payload.model_dump(exclude_unset=True)
    is_default = data.pop("is_default", None)
    for field, value in data.items():
        setattr(model, field, value)
    if is_default is True:
        _clear_other_defaults(db, model.provider_id, exclude_id=model.id)
        model.is_default = True
    elif is_default is False:
        model.is_default = False
    db.commit()
    db.refresh(model)
    return _serialize_model(model)


def delete_model(db: Session, model: Model) -> None:
    db.delete(model)
    db.commit()


def _clear_other_defaults(db: Session, provider_id: str, exclude_id: Optional[str]) -> None:
    stmt = select(Model).where(Model.provider_id == provider_id, Model.is_default.is_(True))
    for other in db.scalars(stmt).all():
        if exclude_id and other.id == exclude_id:
            continue
        other.is_default = False


def serialize_provider(provider: Provider) -> ProviderRead:
    """Public alias used by API routes."""
    return _serialize_provider(provider)


def serialize_model(model: Model) -> ModelRead:
    return _serialize_model(model)


__all__ = [
    "list_providers",
    "get_provider",
    "create_provider",
    "update_provider",
    "delete_provider",
    "get_provider_api_key",
    "list_models",
    "get_model",
    "get_model_by_name",
    "create_model",
    "update_model",
    "delete_model",
    "serialize_provider",
    "serialize_model",
]
