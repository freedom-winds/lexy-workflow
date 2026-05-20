"""Application settings.

Loads configuration from environment variables and an optional ``config.yaml``
file at the repository root or ``backend/config.yaml``. Environment variables
prefixed with ``LEXY_`` override file values.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _load_yaml_config() -> dict[str, Any]:
    """Read config.yaml from repo root or backend/ if present."""
    candidates = [
        Path(__file__).resolve().parents[2] / "config.yaml",  # backend/config.yaml
        Path(__file__).resolve().parents[3] / "config.yaml",  # repo root config.yaml
    ]
    for path in candidates:
        if path.is_file():
            with path.open("r", encoding="utf-8") as fp:
                data = yaml.safe_load(fp) or {}
                if isinstance(data, dict):
                    return data
    return {}


_FILE_CONFIG = _load_yaml_config()


class Settings(BaseSettings):
    """Runtime configuration for the Lexy backend.

    All defaults are tuned for local single-user development. ``workspace_dir``
    is the sandbox root for all filesystem and shell operations; nothing
    should ever be written outside of it.
    """

    model_config = SettingsConfigDict(
        env_prefix="LEXY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default=_FILE_CONFIG.get("app_name", "Lexy Workflow Platform"))
    version: str = Field(default=_FILE_CONFIG.get("version", "0.1.0"))
    environment: str = Field(default=_FILE_CONFIG.get("environment", "local"))

    host: str = Field(default=_FILE_CONFIG.get("host", "127.0.0.1"))
    port: int = Field(default=_FILE_CONFIG.get("port", 8000))

    # CORS allowed origins (frontend dev server by default).
    cors_origins: list[str] = Field(
        default_factory=lambda: list(
            _FILE_CONFIG.get(
                "cors_origins",
                ["http://127.0.0.1:5173", "http://localhost:5173"],
            )
        )
    )

    # Storage layout.
    data_dir: str = Field(default=_FILE_CONFIG.get("data_dir", "./data"))
    workspace_dir: str = Field(default=_FILE_CONFIG.get("workspace_dir", "./workspace"))

    # Database.
    database_url: str = Field(
        default=_FILE_CONFIG.get(
            "database_url",
            "sqlite:///./data/lexy.db",
        )
    )

    # Encryption key used for API key storage. If empty, a key file is
    # generated under data_dir on first launch.
    encryption_key: str = Field(default=_FILE_CONFIG.get("encryption_key", ""))

    # Logging.
    log_level: str = Field(default=_FILE_CONFIG.get("log_level", "INFO"))

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir).resolve()

    @property
    def workspace_path(self) -> Path:
        return Path(self.workspace_dir).resolve()

    def ensure_directories(self) -> None:
        """Create data + workspace directories if missing."""
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.workspace_path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    # Make sure SQLite path under data_dir exists when using a relative URL.
    if settings.database_url.startswith("sqlite:///./"):
        rel = settings.database_url.replace("sqlite:///./", "", 1)
        target = (Path.cwd() / rel).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
    return settings


# Convenient module-level access for code that does not want to call get_settings().
settings = get_settings()


__all__ = ["Settings", "get_settings", "settings"]
