"""System-level ORM models.

The ``SystemSetting`` model stores small key/value pairs (for example the
auto-generated Fernet key when ``encryption_key`` was left blank in
``config.yaml``).
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class SystemSetting(Base, TimestampMixin):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")


__all__ = ["SystemSetting"]
