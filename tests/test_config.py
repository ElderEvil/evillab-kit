import warnings

import pytest
from pydantic import PostgresDsn, TypeAdapter, ValidationError

from evillab_kit.config import PsycopgDsn, check_default_secret, normalize_postgres_url


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg", "postgresql+asyncpg"])
def test_postgres_url(scheme: str) -> None:
    rest = "db%40user:p%3Ass@db1:5432,db2:5433/app?sslmode=require"
    driver = scheme if "+" in scheme else "postgresql+psycopg"
    expected = f"{driver}://{rest}"
    raw = f"{scheme}://{rest}"
    assert normalize_postgres_url(raw) == expected
    assert str(TypeAdapter(PsycopgDsn).validate_python(PostgresDsn(raw))) == expected


def test_non_postgres_urls() -> None:
    assert normalize_postgres_url("sqlite:///db") == "sqlite:///db"
    with pytest.raises(ValidationError):
        TypeAdapter(PsycopgDsn).validate_python("sqlite:///db")


def test_placeholder_policy() -> None:
    with pytest.raises(ValueError, match="SECRET_KEY"):
        check_default_secret("SECRET_KEY", "changethis")
    with pytest.warns(UserWarning, match="DATABASE_URL password"):
        check_default_secret("DATABASE_URL password", "changethis", development=True)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        check_default_secret("missing", None)
        check_default_secret("other", "configured")
