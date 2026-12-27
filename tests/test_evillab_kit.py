from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError
from sqlalchemy import create_engine
from sqlmodel import Field, Session, SQLModel, select

from evillab_kit import (
    BaseUUIDModel,
    CountResponse,
    OffsetPagination,
    Pagination,
    RequestIdMiddleware,
    SoftDeleteMixin,
    TimeStampMixin,
    UTCDateTime,
    as_naive_utc,
    as_utc,
    get_request_id,
    optional,
    utcnow,
)
from evillab_kit.request_id import request_id_ctx_var


def test_utcnow_is_aware_utc() -> None:
    now = utcnow()
    assert now.tzinfo is UTC
    assert abs((now - datetime.now(UTC)).total_seconds()) < 1


def test_as_utc_interprets_naive_as_utc_and_converts_aware() -> None:
    naive = datetime(2026, 1, 2, 12, 0)
    assert as_utc(naive) == datetime(2026, 1, 2, 12, 0, tzinfo=UTC)
    plus_two = timezone(timedelta(hours=2))
    assert as_utc(datetime(2026, 1, 2, 14, 0, tzinfo=plus_two)) == datetime(2026, 1, 2, 12, 0, tzinfo=UTC)
    assert as_naive_utc(datetime(2026, 1, 2, 14, 0, tzinfo=plus_two)) == naive


class Dweller(TimeStampMixin, BaseUUIDModel, SoftDeleteMixin, table=True):
    name: str = Field(default="dweller")


def test_mixins_compose_on_one_table_model() -> None:
    model = Dweller(name="Nyx")
    assert isinstance(model.id, UUID)
    assert model.created_at.tzinfo is UTC
    assert model.updated_at.tzinfo is UTC
    assert model.is_deleted is False and model.deleted_at is None
    model.soft_delete()
    assert model.is_deleted is True and model.deleted_at.tzinfo is UTC
    model.restore()
    assert model.is_deleted is False and model.deleted_at is None


def test_utc_roundtrip_on_sqlite_returns_aware() -> None:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Dweller(name="roundtrip"))
        session.commit()
        row = session.exec(select(Dweller)).one()
        assert row.created_at.tzinfo is UTC
        assert row.created_at.utcoffset() == timedelta(0)


def test_utcdatetime_normalizes_naive_assignment_at_bind() -> None:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        row = Dweller(name="assigned")
        row.created_at = datetime(2026, 1, 2, 12, 0)  # naive assignment passes through
        session.add(row)
        session.commit()
        stored = session.exec(select(Dweller).where(Dweller.id == row.id)).one()
        assert stored.created_at == datetime(2026, 1, 2, 12, 0, tzinfo=UTC)


def test_utcdatetime_binds_aware_on_non_sqlite() -> None:
    column_type = UTCDateTime()

    class FakeDialect:
        name = "postgresql"

    aware = datetime(2026, 1, 2, 14, 0, tzinfo=timezone(timedelta(hours=2)))
    assert column_type.process_bind_param(aware, FakeDialect()) == datetime(2026, 1, 2, 12, 0, tzinfo=UTC)
    assert column_type.process_bind_param(None, FakeDialect()) is None
    assert column_type.process_result_value(datetime(2026, 1, 2, 12, 0), FakeDialect()).tzinfo is UTC
    assert column_type.process_result_value(None, FakeDialect()) is None


class Widget(BaseModel):
    name: str
    count: int
    note: str = "x"


@optional()
class WidgetUpdate(Widget):
    pass


@optional(without_fields=["count"])
class WidgetWithoutCount(Widget):
    pass


def test_optional_makes_every_field_noneable() -> None:
    update = WidgetUpdate()
    assert update.name is None and update.count is None and update.note is None
    assert WidgetUpdate(name="a").count is None
    assert not hasattr(WidgetWithoutCount(name="b"), "count")


def test_pagination_bounds() -> None:
    assert Pagination().skip == 0 and Pagination().limit == 100
    assert OffsetPagination(offset=5).skip == 5
    with pytest.raises(ValidationError):
        Pagination(limit=0)
    with pytest.raises(ValidationError):
        Pagination(limit=1001)
    with pytest.raises(ValidationError):
        Pagination(skip=-1)


def test_count_response() -> None:
    assert CountResponse(count=3).model_dump() == {"count": 3}


async def test_request_id_middleware_adopts_and_echoes_header() -> None:
    seen: dict[str, str | None] = {}

    async def inner(scope, receive, send):
        seen["scope_state"] = scope["state"]["request_id"]
        seen["ctx"] = get_request_id()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    app = RequestIdMiddleware(inner)
    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "headers": [(b"x-request-id", b"abc123")]}
    await app(scope, None, send)
    assert seen == {"scope_state": "abc123", "ctx": "abc123"}
    assert (b"x-request-id", b"abc123") in sent[0]["headers"]

    # No incoming header -> generated, stable between scope state and response header.
    sent.clear()
    token = request_id_ctx_var.set(None)
    try:
        await app({"type": "http", "headers": []}, None, send)
    finally:
        request_id_ctx_var.reset(token)
    generated = sent[0]["headers"][0][1].decode()
    assert UUID(generated)
    assert seen["scope_state"] == generated == seen["ctx"]


def test_case_insensitive_enum_lookup() -> None:
    from evillab_kit.enums import CaseInsensitiveEnum

    class Mode(CaseInsensitiveEnum):
        STANDARD = "standard"

    assert Mode("STANDARD") is Mode.STANDARD
    assert Mode("standard") is Mode.STANDARD
    with pytest.raises(ValueError):
        Mode("nope")


@pytest.mark.parametrize("raises", [False, True])
async def test_request_restores_outer_context(raises: bool) -> None:
    async def inner(scope, receive, send):
        assert get_request_id() == "inner"
        if raises:
            raise RuntimeError("app failed")

    token = request_id_ctx_var.set("outer")
    try:
        request = RequestIdMiddleware(inner)({"type": "http", "headers": [(b"x-request-id", b"inner")]}, None, None)
        if raises:
            with pytest.raises(RuntimeError, match="app failed"):
                await request
        else:
            await request
        assert get_request_id() == "outer"
    finally:
        request_id_ctx_var.reset(token)


async def test_request_header_replaces_downstream_duplicates() -> None:
    cookies = [(b"set-cookie", b"a=1"), (b"set-cookie", b"b=2")]
    headers = [(b"X-Request-ID", b"first"), *cookies, (b"x-request-id", b"second")]
    sent = []

    async def inner(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": headers})

    async def send(message):
        sent.extend(message["headers"])

    await RequestIdMiddleware(inner)({"type": "http", "headers": [(b"x-request-id", b"abc")]}, None, send)
    assert sent == [*cookies, (b"x-request-id", b"abc")]
