"""Single clock source and UTC conversion helpers.

``utcnow`` returns timezone-aware UTC for the timestamptz contract; ``UTCDateTime``
normalizes SQLite storage.
"""

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """Return ``value`` as timezone-aware UTC.

    Naive values (legacy JSON, assigned ORM attributes) are interpreted as UTC;
    aware values are converted, not relabelled.
    """
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def as_naive_utc(value: datetime) -> datetime:
    """Return ``value`` as a naive UTC datetime for legacy JSON and identity boundaries."""
    return as_utc(value).replace(tzinfo=None)
