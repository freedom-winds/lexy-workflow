"""Aggregate API router. New endpoint modules should register themselves here."""

from __future__ import annotations

from fastapi import APIRouter

from app.api import health, mcp_tools, models, providers, runs, skills, workflows

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(providers.router)
api_router.include_router(models.router)
api_router.include_router(workflows.router)
api_router.include_router(runs.router)
api_router.include_router(mcp_tools.router)
api_router.include_router(skills.router)


__all__ = ["api_router"]
