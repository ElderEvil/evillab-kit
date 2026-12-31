"""HTTP requests with one deadline and a byte limit. Requires evillab-kit[http]."""

import asyncio
import math
import socket
import ssl
import time
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import aclosing
from typing import Literal

import httpx

# asyncio.run joins its loop's default executor even after cancellation. Keep
# OS lookups in one shared pool so a stuck resolver cannot hold the caller.
_dns = ThreadPoolExecutor(max_workers=8, thread_name_prefix="evillab-dns")


class _FetchLoop(asyncio.EventLoop):
    async def getaddrinfo(self, host, port, *, family=0, type=0, proto=0, flags=0):
        return await self.run_in_executor(_dns, socket.getaddrinfo, host, port, family, type, proto, flags)


class FetchError(Exception):
    """Base class for bounded HTTP failures."""


class FetchTimeout(FetchError):
    """The request exceeded its total time budget."""


class ResponseTooLarge(FetchError):
    """The body exceeded the configured byte limit."""


class FetchUnavailable(FetchError):
    """The source could not provide an acceptable response."""


async def bounded_fetch_async(
    method: Literal["GET", "POST"],
    url: str | httpx.URL,
    *,
    max_bytes: int,
    timeout: float,
    headers: Mapping[str, str] | None = None,
    params: Mapping[str, str | int | float | bool | None] | None = None,
    json: object = None,
    content: bytes | str | None = None,
    verify: bool | ssl.SSLContext = True,
    check_headers: Callable[[int, httpx.Headers], None] | None = None,
) -> bytes:
    """Read an identity-encoded 2xx response without blocking the event loop.

    The timeout is one budget in seconds. A caller may raise a domain exception
    from check_headers(status, headers) before status and body checks.
    """
    if (
        method not in ("GET", "POST")
        or not isinstance(max_bytes, int)
        or max_bytes < 0
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ValueError("Expected GET or POST, a nonnegative byte limit and a positive finite timeout.")
    if content is not None and json is not None:
        raise ValueError("Choose either content or json.")
    deadline = time.monotonic() + timeout

    def check_time() -> None:
        if time.monotonic() >= deadline:
            raise TimeoutError

    async def read() -> bytes:
        # Use the transport directly: no redirect handling, cookie jar or client URL logging.
        async with (
            asyncio.timeout(deadline - time.monotonic()),
            httpx.AsyncHTTPTransport(verify=verify, trust_env=False) as transport,
        ):
            check_time()
            response = await transport.handle_async_request(request)
            async with aclosing(response):
                check_time()
                if check_headers:
                    check_headers(response.status_code, response.headers)
                if (
                    not response.is_success
                    or response.headers.get("content-encoding", "identity").lower() != "identity"
                ):
                    raise FetchUnavailable("HTTP source unavailable.")
                length = response.headers.get("content-length")
                if length and int(length) > max_bytes:
                    raise ResponseTooLarge("HTTP response exceeds byte limit.")
                body = bytearray()
                async for chunk in response.aiter_raw():
                    check_time()
                    if len(body) + len(chunk) > max_bytes:
                        raise ResponseTooLarge("HTTP response exceeds byte limit.")
                    body.extend(chunk)
                return bytes(body)

    try:
        request = httpx.Request(method, url, headers=headers, params=params, json=json, content=content)
        request.headers["Accept-Encoding"] = "identity"
    except httpx.InvalidURL, ValueError:
        raise FetchUnavailable("HTTP source unavailable.") from None
    try:
        body = await read()
        check_time()
        return body
    except TimeoutError, httpx.TimeoutException:
        raise FetchTimeout("HTTP deadline exceeded.") from None
    except OSError, httpx.HTTPError, httpx.InvalidURL:
        raise FetchUnavailable("HTTP source unavailable.") from None


def bounded_fetch(
    method: Literal["GET", "POST"],
    url: str | httpx.URL,
    *,
    max_bytes: int,
    timeout: float,
    headers: Mapping[str, str] | None = None,
    params: Mapping[str, str | int | float | bool | None] | None = None,
    json: object = None,
    content: bytes | str | None = None,
    verify: bool | ssl.SSLContext = True,
    check_headers: Callable[[int, httpx.Headers], None] | None = None,
) -> bytes:
    """Run bounded_fetch_async from synchronous code, such as a def endpoint.

    Raises RuntimeError inside a running event loop. Await bounded_fetch_async there.
    """
    return asyncio.run(
        bounded_fetch_async(
            method,
            url,
            max_bytes=max_bytes,
            timeout=timeout,
            headers=headers,
            params=params,
            json=json,
            content=content,
            verify=verify,
            check_headers=check_headers,
        ),
        loop_factory=_FetchLoop,
    )
