"""Workflow templates — pre-built workflow configurations."""

from app.templates.video_creation import VIDEO_CREATION_TEMPLATE

TEMPLATES = {
    "ai_video_creation": VIDEO_CREATION_TEMPLATE,
}

__all__ = ["TEMPLATES", "VIDEO_CREATION_TEMPLATE"]
