"""Reusable FastAPI/SQLModel primitives shared across ElderEvil's projects."""

from evillab_kit.enums import CaseInsensitiveEnum
from evillab_kit.errors import AccessDenied, Conflict, DomainError, InvalidInput, NotFound, domain_error_response
from evillab_kit.models import BaseUUIDModel, SoftDeleteMixin, TimeStampMixin
from evillab_kit.pagination import OffsetPagination, PageLimit, Pagination
from evillab_kit.partial import optional
from evillab_kit.request_id import RequestIdMiddleware, get_request_id, set_request_id
from evillab_kit.responses import NULL_BODY_RESPONSES, CountResponse, MessageResponse, Page
from evillab_kit.time import as_naive_utc, as_utc, utcnow
from evillab_kit.types import UTCDateTime

__all__ = [
    "NULL_BODY_RESPONSES",
    "AccessDenied",
    "BaseUUIDModel",
    "CaseInsensitiveEnum",
    "Conflict",
    "CountResponse",
    "DomainError",
    "InvalidInput",
    "MessageResponse",
    "NotFound",
    "OffsetPagination",
    "Page",
    "PageLimit",
    "Pagination",
    "RequestIdMiddleware",
    "SoftDeleteMixin",
    "TimeStampMixin",
    "UTCDateTime",
    "as_naive_utc",
    "as_utc",
    "domain_error_response",
    "get_request_id",
    "optional",
    "set_request_id",
    "utcnow",
]
