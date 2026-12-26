"""Reusable SQLModel base mixins: timestamps, UUID primary key, soft delete."""

from datetime import datetime
from uuid import UUID, uuid7

from sqlmodel import Field, SQLModel

from evillab_kit.time import utcnow
from evillab_kit.types import UTCDateTime


class TimeStampMixin(SQLModel):
    """Timestamps as timezone-aware UTC.

    PostgreSQL maps to timestamptz; SQLite stores naive UTC text and UTCDateTime re-attaches
    UTC on read.
    """

    created_at: datetime | None = Field(sa_type=UTCDateTime, default_factory=utcnow)
    updated_at: datetime | None = Field(
        sa_type=UTCDateTime,
        default_factory=utcnow,
        sa_column_kwargs={"onupdate": utcnow},
    )


class BaseUUIDModel(SQLModel):
    """UUIDv7 primary key, indexed and non-nullable."""

    id: UUID = Field(
        default_factory=uuid7,
        primary_key=True,
        index=True,
        nullable=False,
    )


class SoftDeleteMixin(SQLModel):
    """Soft-delete flags with helpers; ``deleted_at`` is aware UTC like all timestamps."""

    is_deleted: bool = Field(default=False, index=True)
    deleted_at: datetime | None = Field(sa_type=UTCDateTime, default=None)

    def soft_delete(self) -> None:
        """Mark the object as deleted."""
        self.is_deleted = True
        self.deleted_at = utcnow()

    def restore(self) -> None:
        """Restore the object if it was soft-deleted."""
        self.is_deleted = False
        self.deleted_at = None
