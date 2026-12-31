"""Opaque token helpers for API keys and other bearer credentials."""

from hashlib import sha256
from secrets import token_urlsafe


def digest_token(token: str) -> str:
    """Hash the full presented token, including its prefix, without normalization."""
    return sha256(token.encode("utf-8")).hexdigest()


def issue_token(prefix: str) -> tuple[str, str]:
    """Return a token to show once and its SHA-256 hex digest for storage."""
    token = prefix + token_urlsafe(32)
    return token, digest_token(token)
