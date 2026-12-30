"""Settings helpers with no environment or application imports."""

import warnings
from typing import Annotated

from pydantic import BeforeValidator, PostgresDsn


def normalize_postgres_url(value: str | PostgresDsn) -> str:
    """Select psycopg for bare PostgreSQL URLs while retaining explicit drivers."""
    url = str(value)
    scheme, separator, rest = url.partition("://")
    if separator and scheme in {"postgres", "postgresql"}:
        return f"postgresql+psycopg://{rest}"
    return url


PsycopgDsn = Annotated[PostgresDsn, BeforeValidator(normalize_postgres_url)]


def check_default_secret(name: str, value: str | None, *, development: bool = False) -> None:
    """Reject the starter placeholder outside development and warn locally."""
    if value != "changethis":
        return
    message = f'The value of {name} is "changethis", for security, please change it, at least for deployments.'
    if not development:
        raise ValueError(message)
    warnings.warn(message, UserWarning, stacklevel=2)
