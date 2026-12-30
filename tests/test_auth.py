from datetime import timedelta
from uuid import uuid4

import pytest

pytest.importorskip("pwdlib")
pytest.importorskip("jwt")

import jwt
from pwdlib.hashers.bcrypt import BcryptHasher

from evillab_kit import utcnow
from evillab_kit.auth import (
    InvalidTokenError,
    create_access_token,
    create_password_reset_token,
    decode_access_token,
    get_password_hash,
    verify_password,
    verify_password_reset_token,
)

KEY = "test-only-key-for-compatibility-checks"
TTL = timedelta(minutes=5)
EMAIL = "example@example.com"


def test_password_upgrade() -> None:
    password = "test password"
    current = get_password_hash(password)
    assert current.startswith("$argon2")
    assert verify_password(password, current) == (True, None)
    legacy = BcryptHasher().hash(password)
    assert verify_password("wrong", legacy) == (False, None)
    valid, upgraded = verify_password(password, legacy)
    assert valid and upgraded and upgraded.startswith("$argon2")
    assert verify_password(password, upgraded) == (True, None)


def test_new_tokens_work_in_legacy_reader_and_are_purpose_bound() -> None:
    user = uuid4()
    access = create_access_token(user, TTL, signing_key=KEY)
    reset = create_password_reset_token(EMAIL, TTL, signing_key=KEY)
    assert jwt.decode(access, KEY, algorithms=["HS256"])["sub"] == str(user)
    assert jwt.decode(reset, KEY, algorithms=["HS256"])["sub"] == EMAIL
    assert decode_access_token(access, signing_key=KEY) == str(user)
    assert verify_password_reset_token(reset, signing_key=KEY) == EMAIL
    assert verify_password_reset_token(access, signing_key=KEY) is None
    with pytest.raises(InvalidTokenError):
        decode_access_token(reset, signing_key=KEY)


def test_pre_upgrade_tokens() -> None:
    now = utcnow()
    expires = now + TTL
    subject = str(uuid4())
    access = jwt.encode({"sub": subject, "exp": expires}, KEY, algorithm="HS256")
    reset = jwt.encode({"sub": EMAIL, "exp": expires.timestamp(), "nbf": now}, KEY, algorithm="HS256")
    assert decode_access_token(access, signing_key=KEY) == subject
    assert verify_password_reset_token(reset, signing_key=KEY) == EMAIL
    assert verify_password_reset_token(access, signing_key=KEY) is None
    with pytest.raises(InvalidTokenError):
        decode_access_token(reset, signing_key=KEY)


def test_invalid_tokens() -> None:
    for token in (
        "invalid",
        create_access_token("user", -TTL, signing_key=KEY),
        create_password_reset_token(EMAIL, -TTL, signing_key=KEY),
        create_access_token("user", TTL, signing_key=KEY + "other"),
        create_password_reset_token(EMAIL, TTL, signing_key=KEY + "other"),
        jwt.encode({"sub": "user"}, KEY, algorithm="HS256"),
        jwt.encode({"exp": utcnow() + TTL}, KEY, algorithm="HS256"),
    ):
        with pytest.raises(InvalidTokenError):
            decode_access_token(token, signing_key=KEY)
        assert verify_password_reset_token(token, signing_key=KEY) is None
