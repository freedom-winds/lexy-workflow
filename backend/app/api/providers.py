"""Provider CRUD endpoints under ``/api/providers``.

The ``test`` and ``fetch-models`` actions delegate to the Provider adapter
layer (see ``app.adapters``). Both endpoints return descriptive payloads so
the Provider settings page can show success/failure inline.
"""

from __future__ import annotations

import asyncio
import time
from typing import Iterable

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.adapters import AdapterError, get_adapter
from app.adapters.base import build_context
from app.db.session import get_db
from app.schemas.provider import (
    FetchModelsResult,
    ModelRead,
    ProviderCreate,
    ProviderRead,
    ProviderTestResult,
    ProviderUpdate,
)
from app.services import provider_service

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=list[ProviderRead])
def list_providers(db: Session = Depends(get_db)) -> list[ProviderRead]:
    return provider_service.list_providers(db)


@router.post("", response_model=ProviderRead, status_code=status.HTTP_201_CREATED)
def create_provider(payload: ProviderCreate, db: Session = Depends(get_db)) -> ProviderRead:
    return provider_service.create_provider(db, payload)


@router.get("/{provider_id}", response_model=ProviderRead)
def get_provider(provider_id: str, db: Session = Depends(get_db)) -> ProviderRead:
    provider = provider_service.get_provider(db, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider_service.serialize_provider(provider)


@router.put("/{provider_id}", response_model=ProviderRead)
def update_provider(
    provider_id: str,
    payload: ProviderUpdate,
    db: Session = Depends(get_db),
) -> ProviderRead:
    provider = provider_service.get_provider(db, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider_service.update_provider(db, provider, payload)


@router.delete(
    "/{provider_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_provider(provider_id: str, db: Session = Depends(get_db)) -> Response:
    provider = provider_service.get_provider(db, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found")
    provider_service.delete_provider(db, provider)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _run_async(coro):
    """Run an awaitable from a sync route handler.

    FastAPI lets us declare ``async def`` handlers, but the Provider routes
    stay sync to keep the SQLAlchemy session usage simple. We bridge through
    ``asyncio.run`` so we still benefit from httpx's async client without
    blocking on a global loop.
    """
    return asyncio.run(coro)


@router.post("/{provider_id}/test", response_model=ProviderTestResult)
def test_provider(provider_id: str, db: Session = Depends(get_db)) -> ProviderTestResult:
    provider = provider_service.get_provider(db, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found")
    if not provider.api_key_encrypted:
        return ProviderTestResult(ok=False, detail="No API key configured")

    api_key = provider_service.get_provider_api_key(provider)
    adapter = get_adapter(provider.type)
    ctx = build_context(provider, api_key)

    started = time.perf_counter()
    try:
        ok, detail, model_count = _run_async(adapter.ping(ctx))
    except AdapterError as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        return ProviderTestResult(
            ok=False,
            detail=str(exc),
            latency_ms=elapsed,
            model_count=0,
        )
    except Exception as exc:  # noqa: BLE001 - defensive: surface any failure
        elapsed = int((time.perf_counter() - started) * 1000)
        return ProviderTestResult(
            ok=False,
            detail=f"Unexpected error: {exc}",
            latency_ms=elapsed,
        )
    elapsed = int((time.perf_counter() - started) * 1000)
    return ProviderTestResult(
        ok=ok,
        detail=detail,
        latency_ms=elapsed,
        model_count=model_count,
    )


def _persist_listed_models(
    db: Session, provider_id: str, names: Iterable[str]
) -> tuple[int, int, list[ModelRead]]:
    """Insert any model whose ``name`` does not yet exist for this provider.

    Returns ``(saved, skipped, models)``.
    """
    saved = 0
    skipped = 0
    saved_models: list[ModelRead] = []
    for name in names:
        if not name:
            continue
        existing = provider_service.get_model_by_name(db, provider_id, name)
        if existing is not None:
            skipped += 1
            continue
        from app.schemas.provider import ModelCreate

        record = provider_service.create_model(
            db,
            ModelCreate(provider_id=provider_id, name=name, display_name=name),
        )
        saved += 1
        saved_models.append(record)
    return saved, skipped, saved_models


@router.post("/{provider_id}/fetch-models", response_model=FetchModelsResult)
def fetch_models(provider_id: str, db: Session = Depends(get_db)) -> FetchModelsResult:
    provider = provider_service.get_provider(db, provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Provider not found")
    if not provider.api_key_encrypted:
        return FetchModelsResult(ok=False, detail="No API key configured")

    adapter = get_adapter(provider.type)
    ctx = build_context(provider, provider_service.get_provider_api_key(provider))
    try:
        listed = _run_async(adapter.list_models(ctx))
    except AdapterError as exc:
        return FetchModelsResult(ok=False, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        return FetchModelsResult(ok=False, detail=f"Unexpected error: {exc}")

    saved, skipped, models = _persist_listed_models(
        db, provider.id, [m.name for m in listed]
    )
    return FetchModelsResult(
        ok=True,
        detail=f"Fetched {len(listed)} models. Saved {saved}, skipped {skipped} duplicates.",
        fetched=len(listed),
        saved=saved,
        skipped=skipped,
        models=models,
    )


__all__ = ["router"]
