"""Model CRUD endpoints under ``/api/models``.

Models are scoped to a Provider via ``provider_id``. List supports filtering
by ``provider_id`` so the workflow editor can show only models that belong to
the currently selected Provider.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.provider import ModelCreate, ModelRead, ModelUpdate
from app.services import provider_service

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelRead])
def list_models(
    provider_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ModelRead]:
    return provider_service.list_models(db, provider_id=provider_id)


@router.post("", response_model=ModelRead, status_code=status.HTTP_201_CREATED)
def create_model(payload: ModelCreate, db: Session = Depends(get_db)) -> ModelRead:
    if provider_service.get_provider(db, payload.provider_id) is None:
        raise HTTPException(status_code=404, detail="Provider not found")
    if provider_service.get_model_by_name(db, payload.provider_id, payload.name):
        raise HTTPException(
            status_code=409,
            detail=f"Model '{payload.name}' already exists for this provider",
        )
    return provider_service.create_model(db, payload)


@router.get("/{model_id}", response_model=ModelRead)
def get_model(model_id: str, db: Session = Depends(get_db)) -> ModelRead:
    model = provider_service.get_model(db, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return provider_service.serialize_model(model)


@router.put("/{model_id}", response_model=ModelRead)
def update_model(
    model_id: str, payload: ModelUpdate, db: Session = Depends(get_db)
) -> ModelRead:
    model = provider_service.get_model(db, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    return provider_service.update_model(db, model, payload)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_model(model_id: str, db: Session = Depends(get_db)) -> Response:
    model = provider_service.get_model(db, model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found")
    provider_service.delete_model(db, model)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
