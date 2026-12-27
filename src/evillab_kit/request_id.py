"""Request-ID propagation: one contextvar plus a pure ASGI middleware."""

import uuid
from contextvars import ContextVar

from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_ctx_var: ContextVar[str | None] = ContextVar("request_id", default=None)


def get_request_id() -> str | None:
    """Return the current request's correlation id, if any."""
    return request_id_ctx_var.get()


def set_request_id(request_id: str) -> None:
    """Set the current request's correlation id in the context."""
    request_id_ctx_var.set(request_id)


class RequestIdMiddleware:
    """Pure ASGI middleware: adopt ``X-Request-ID`` or generate one, echo it on the response."""

    def __init__(self, app: ASGIApp) -> None:
        """Store the wrapped ASGI app."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Track correlation ids for HTTP scopes; pass other scopes through."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id: str | None = None
        for header_name, header_value in scope.get("headers", []):
            if header_name.lower() == b"x-request-id":
                request_id = header_value.decode("latin1")
                break
        if not request_id:
            request_id = str(uuid.uuid4())

        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"]
                headers.append((b"x-request-id", request_id.encode("latin1")))
                message["headers"] = headers
            await send(message)

        token = request_id_ctx_var.set(request_id)
        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            request_id_ctx_var.reset(token)
