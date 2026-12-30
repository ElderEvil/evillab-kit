"""Password and signed token helpers. Install evillab-kit[auth] to use this module."""

from datetime import timedelta
from typing import Literal
from uuid import UUID

import jwt
from jwt.exceptions import InvalidTokenError as InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher

from .time import utcnow

_PASSWORDS = PasswordHash((Argon2Hasher(), BcryptHasher()))
_ALGORITHM = "HS256"


def get_password_hash(password: str) -> str:
    """Create an Argon2 password hash."""
    return _PASSWORDS.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> tuple[bool, str | None]:
    """Return verification success and any replacement hash the caller should persist."""
    return _PASSWORDS.verify_and_update(plain_password, hashed_password)


def create_access_token(subject: str | UUID, expires_delta: timedelta, *, signing_key: str) -> str:
    """Sign an access token for a string or UUID subject."""
    claims = {"sub": str(subject), "exp": utcnow() + expires_delta, "token_use": "access"}
    return jwt.encode(claims, signing_key, algorithm=_ALGORITHM)


def create_password_reset_token(email: str, expires_delta: timedelta, *, signing_key: str) -> str:
    """Sign a password reset token with the starter's email subject and not-before claim."""
    now = utcnow()
    claims = {"sub": email, "exp": now + expires_delta, "nbf": now, "token_use": "reset"}
    return jwt.encode(claims, signing_key, algorithm=_ALGORITHM)


def _subject(token: str, signing_key: str, purpose: Literal["access", "reset"]) -> str:
    claims = jwt.decode(token, signing_key, algorithms=[_ALGORITHM], options={"require": ["sub", "exp"]})
    # Before token_use, the starter set nbf only for password reset emails.
    legacy = "reset" if "nbf" in claims else "access"
    if claims.get("token_use", legacy) != purpose or not claims["sub"]:
        raise InvalidTokenError("Invalid token purpose or subject")
    return claims["sub"]


def decode_access_token(token: str, *, signing_key: str) -> str:
    """Return the verified subject or raise InvalidTokenError. The app checks user identity."""
    return _subject(token, signing_key, "access")


def verify_password_reset_token(token: str, *, signing_key: str) -> str | None:
    """Return the email subject, or None for an invalid or expired reset token."""
    try:
        return _subject(token, signing_key, "reset")
    except InvalidTokenError:
        return None
