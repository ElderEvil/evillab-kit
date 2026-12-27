# evillab-kit

Shared Python primitives for SQLModel and ASGI applications. Supports Python 3.14 and 3.15.

```sh
uv add evillab-kit
```

## Example

```python
from evillab_kit import BaseUUIDModel, SoftDeleteMixin, TimeStampMixin, optional
from pydantic import BaseModel


class Widget(BaseUUIDModel, TimeStampMixin, SoftDeleteMixin, table=True):
    name: str


class WidgetInput(BaseModel):
    name: str


@optional()
class WidgetPatch(WidgetInput):
    pass


widget = Widget(name="sample")
widget.soft_delete()
assert widget.deleted_at is not None
assert WidgetPatch().model_dump(exclude_unset=True) == {}
```

## Contracts

- `utcnow()` returns an aware UTC datetime. `as_utc()` interprets naive values as UTC and converts aware values. `as_naive_utc()` drops the timezone after conversion.
- `UTCDateTime` normalizes values when binding to SQL. SQLite stores naive UTC. PostgreSQL uses a timezone-aware column. Both return UTC on read. Normalize assigned values before comparing them in memory.
- `BaseUUIDModel` generates UUIDv7 keys. `TimeStampMixin` supplies creation and update timestamps. `SoftDeleteMixin` provides flags and methods. Queries must filter deleted rows explicitly.
- `Pagination` uses skip and limit. `OffsetPagination` accepts offset instead of skip. The default page size is 100, with a maximum of 1,000.
- `optional(without_fields=[...])` omits the listed fields. With exclusions, the generated model derives from BaseModel and does not inherit the original model's custom validators.
- `MessageResponse`, `CountResponse`, `NULL_BODY_RESPONSES` and `CaseInsensitiveEnum` support common API schemas.

## ASGI request correlation

```python
from evillab_kit import RequestIdMiddleware, get_request_id

# With an existing FastAPI or Starlette application:
app.add_middleware(RequestIdMiddleware)
# Inside a handler or logging filter:
request_id = get_request_id()
```

The middleware adopts the first incoming X-Request-ID or generates a UUID. It sets request.state.request_id, emits one response header and restores the previous context on exit. Treat client-supplied IDs as untrusted. Expose the header in your CORS configuration if browser clients need to read it.

## Development

```sh
uv run --locked --group lint ruff check
uv run --locked --group lint ruff format --check
uv run --locked --group test pytest
uv build
```

Set KIT_TEST_DATABASE_URL to a PostgreSQL URL using the postgresql+psycopg driver to include the database round-trip test. CI runs it on both supported Python versions.

To release, push a v-prefixed tag matching the project version. The publish workflow runs CI before publishing the wheel and source distribution with uv and PyPI Trusted Publishing.

MIT licensed. See [LICENSE](LICENSE).
