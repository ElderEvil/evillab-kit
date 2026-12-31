import hashlib
import re

import pytest

from evillab_kit.tokens import digest_token, issue_token


@pytest.mark.parametrize("prefix", ["ec_", "ecp_", "feed_"])
def test_existing_token_contract(prefix: str) -> None:
    token, digest = issue_token(prefix)
    assert re.fullmatch(prefix + r"[A-Za-z0-9_-]{43}", token)
    assert token != issue_token(prefix)[0]
    assert digest == digest_token(token) == hashlib.sha256(token.encode()).hexdigest()
    existing = prefix + "Ab_-" * 10 + "xYz"
    assert digest_token(existing) == hashlib.sha256(existing.encode()).hexdigest()
    assert digest_token(existing + "\n") != digest_token(existing)
