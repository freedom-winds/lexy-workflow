"""Symmetric encryption helpers used to protect Provider API keys.

We use Fernet (AES-128-CBC + HMAC) from ``cryptography``. The Fernet key is
sourced from ``Settings.encryption_key`` if provided; otherwise a key is
generated on first launch and persisted under ``data_dir/.fernet_key`` so the
same key survives across restarts.

API keys must never be written to disk in plaintext. Use :func:`encrypt_api_key`
when accepting a key from the API and :func:`decrypt_api_key` only inside
Provider adapters that need to call upstream services.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Final

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_KEY_FILE_NAME: Final[str] = ".fernet_key"
_API_KEY_MASK: Final[str] = "********"


class CryptoError(Exception):
    """Raised when a value cannot be decrypted."""


def _coerce_fernet_key(raw: str) -> bytes:
    """Accept either a 32-byte url-safe Fernet key or any non-empty string.

    If the user supplied a raw passphrase rather than a real Fernet key, we
    pad/truncate it to 32 bytes and url-safe-base64 encode it. This keeps
    setup friendly while still producing a valid Fernet key.
    """
    candidate = raw.strip().encode("utf-8")
    try:
        Fernet(candidate)
        return candidate
    except (ValueError, TypeError):
        padded = candidate.ljust(32, b"0")[:32]
        return base64.urlsafe_b64encode(padded)


def _load_or_create_key_file(path: Path) -> bytes:
    if path.is_file():
        return path.read_bytes().strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    path.write_bytes(key)
    try:
        path.chmod(0o600)
    except (OSError, NotImplementedError):
        # Windows ACLs handle this; chmod can fail silently on FAT volumes.
        pass
    return key


def get_fernet() -> Fernet:
    """Return a Fernet instance initialised from settings or persisted key file."""
    settings = get_settings()
    if settings.encryption_key:
        key = _coerce_fernet_key(settings.encryption_key)
    else:
        key = _load_or_create_key_file(settings.data_path / _KEY_FILE_NAME)
    return Fernet(key)


def encrypt_api_key(plaintext: str) -> str:
    """Encrypt ``plaintext`` and return a UTF-8 token suitable for DB storage."""
    if not plaintext:
        return ""
    return get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_api_key(token: str) -> str:
    """Decrypt a token previously produced by :func:`encrypt_api_key`."""
    if not token:
        return ""
    try:
        return get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise CryptoError("Stored API key cannot be decrypted with current key.") from exc


def mask_api_key(plaintext: str) -> str:
    """Return a UI-safe masked representation, e.g. ``sk-...abcd``."""
    if not plaintext:
        return ""
    if len(plaintext) <= 8:
        return _API_KEY_MASK
    return f"{plaintext[:4]}{_API_KEY_MASK}{plaintext[-4:]}"


__all__ = [
    "CryptoError",
    "encrypt_api_key",
    "decrypt_api_key",
    "mask_api_key",
    "get_fernet",
]
