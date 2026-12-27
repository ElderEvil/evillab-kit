import os
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, literal, select

from evillab_kit import UTCDateTime


def test_postgres_roundtrip() -> None:
    url = os.getenv("KIT_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set KIT_TEST_DATABASE_URL to exercise PostgreSQL")
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SET LOCAL TIME ZONE 'America/New_York'")
            local = datetime(2026, 1, 2, 14, tzinfo=timezone(timedelta(hours=2)))
            for instant in (local, datetime(2026, 1, 2, 12)):
                result = conn.scalar(select(literal(instant, type_=UTCDateTime())))
                assert result == datetime(2026, 1, 2, 12, tzinfo=UTC)
                assert result.utcoffset() == timedelta(0)
    finally:
        engine.dispose()
