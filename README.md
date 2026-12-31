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
uv run --locked --group test --all-extras pytest
uv build
```

Set KIT_TEST_DATABASE_URL to a PostgreSQL URL using the postgresql+psycopg driver to include the database round-trip test. CI runs it on both supported Python versions.

To release, push a v-prefixed tag matching the project version. The publish workflow runs CI before publishing the wheel and source distribution with uv and PyPI Trusted Publishing.

MIT licensed. See [LICENSE](LICENSE).

## Paginated responses and application errors

Use `Page[ItemPublic](data=items, count=total)` with `Pagination`. Count all matching rows before applying the offset and limit. Subclass the specialized page to give it a stable OpenAPI name.

Register `app.add_exception_handler(DomainError, domain_error_response)` in FastAPI or Starlette. Use public messages only. The handler returns a JSON `detail` field for `NotFound` (404), `AccessDenied` (403), `Conflict` (409), `InvalidInput` (422) and other `DomainError` subclasses (400).

## Contributing

Start commit and PR titles with one emoji and a short imperative summary, such as `✨ Add paginated responses`. Leave out the final period and PR number.

## Authentication and configuration

Install the optional dependencies with `uv add 'evillab-kit[auth]>=0.3,<0.4'`. The base package does not import or install pwdlib or PyJWT.

```python
from datetime import timedelta
from secrets import token_urlsafe
from uuid import uuid4

from evillab_kit.auth import create_access_token, decode_access_token

# Example only. Load a stable, application-specific key from deployment settings.
key = token_urlsafe(32)
user_id = uuid4()
token = create_access_token(user_id, timedelta(minutes=15), signing_key=key)
assert decode_access_token(token, signing_key=key) == str(user_id)
```

- `get_password_hash(password)` creates Argon2 hashes. `verify_password(plain_password, hashed_password)` returns a success flag and an optional replacement hash for legacy bcrypt or outdated parameters. The caller owns persistence and commits.
- `decode_access_token` raises `evillab_kit.auth.InvalidTokenError` on invalid tokens. The application parses the subject and checks account state.
- `create_password_reset_token(email, expires_delta, signing_key=...)` and `verify_password_reset_token(token, signing_key=...)` handle email subjects. Invalid reset tokens return `None`.
- Both token types use HS256, require `sub` and `exp`, and include `token_use`. For compatibility with the original FastAPI Vue starter, tokens without that claim are treated as reset tokens when they have `nbf` and access tokens otherwise. This compatibility rule is specific to that issuer. Use separate signing keys for independent applications.

The base module `evillab_kit.config` provides `PsycopgDsn` for Pydantic settings, `normalize_postgres_url(value)` for standalone use and `check_default_secret(name, value, development=False)`. The validator warns in development and rejects the starter's literal `changethis` elsewhere. Applications still define their own required fields, secret strength rules and environment selection.

## Bounded HTTP requests in 0.3.0

Install with `uv add 'evillab-kit[http]>=0.3,<0.4'`. Only `evillab_kit.http` needs HTTPX. Await `bounded_fetch_async` in `async def` endpoints. Call `bounded_fetch` from synchronous code, including `def` endpoints. Both take the same arguments and raise the same errors.

```python
from evillab_kit.http import FetchError, bounded_fetch_async


@app.get("/rates")
async def read_rates() -> Response:
    try:
        body = await bounded_fetch_async(
            "GET",
            "https://api.example.com/rates",
            headers={"Accept": "application/json"},
            timeout=5,
            max_bytes=1_000_000,
        )
    except FetchError:
        raise HTTPException(503, "Rates are unavailable") from None
    return Response(body, media_type="application/json")
```

Use `check_headers` to turn specific responses into your own errors before the body is read.

```python
class SourceDenied(Exception):
    pass


def check_access(status, headers):
    if status in (401, 403):
        raise SourceDenied("The source denied access.")


body = bounded_fetch("GET", url, timeout=5, max_bytes=1_000_000, check_headers=check_access)
```

- Pass a URL string or `httpx.URL`, optional `headers` and `params`, and either `json` or raw `content` for a POST. TLS verification defaults to enabled. Pass an `ssl.SSLContext` for a private CA.
- The helper calls `check_headers(status, headers)` before consuming the body, including on error responses. Raise a domain exception to reject a response early. Do not derive it from `OSError`, because `PermissionError` and similar types become `FetchUnavailable`. Keep this callback quick and avoid including sensitive information in its errors.
- The result is bytes from a 2xx response. The helper requests identity encoding and rejects compressed responses. It never follows redirects or uses environment proxies. Applications remain responsible for authorizing the destination.
- Catch `ResponseTooLarge` for a declared or streamed body over `max_bytes`, `FetchTimeout` for an expired deadline, or `FetchUnavailable` for transport failures and rejected HTTP responses. All derive from `FetchError`. The helper's errors omit URLs, headers and payloads.

The positive `timeout` in seconds covers DNS, connect, TLS, request transmission, headers and body together. Each byte consumes the same budget. Synchronous code such as JSON serialization and caller callbacks cannot be interrupted mid-call. `bounded_fetch` runs OS DNS lookups in a shared pool of eight threads. `bounded_fetch_async` uses the default executor of your event loop. The caller can time out while an abandoned lookup finishes. Stuck lookups can occupy those threads, delay new lookups within their own deadlines and delay interpreter shutdown.

## Opaque tokens in 0.3.0

The base package includes `evillab_kit.tokens`. Pass the full prefix including its separator. Show the token once and store only its digest.

```python
from evillab_kit.tokens import digest_token, issue_token

token, digest = issue_token("myapp_")
assert digest_token(token) == digest
```

Issuance appends `secrets.token_urlsafe(32)`. The digest is lowercase SHA-256 hex over the complete UTF-8 token. No trimming or normalization occurs. The caller owns lookup, expiry and revocation.
