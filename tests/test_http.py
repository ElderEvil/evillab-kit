import asyncio
import json
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from starlette.concurrency import run_in_threadpool

pytest.importorskip("httpx")

import httpx

from evillab_kit.http import FetchTimeout, FetchUnavailable, ResponseTooLarge, bounded_fetch, bounded_fetch_async


@pytest.fixture(scope="module")
def server():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            payload = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, self.headers["Authorization"], payload))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def do_GET(self):
            requests.append(self.path)
            try:
                if self.path == "/redirect":
                    self.send_response(302)
                    self.send_header("Location", "/redirected")
                    self.end_headers()
                    return
                if self.path == "/trickle-headers":
                    self.wfile.write(b"HTTP/1.1 200 OK\r\nX-Test: ")
                    for _ in range(20):
                        self.wfile.write(b"x")
                        time.sleep(0.06)
                    self.wfile.write(b"\r\n\r\n")
                else:
                    self.send_response(403 if self.path == "/denied" else 200)
                    self.send_header("X-Test", "visible")
                    if self.path == "/encoded":
                        self.send_header("Content-Encoding", "gzip")
                    if self.path == "/declared":
                        self.send_header("Content-Length", "999999")
                    self.end_headers()
                if self.path in {"/trickle-body", "/denied", "/declared"}:
                    for _ in range(20):
                        self.wfile.write(b"x")
                        time.sleep(0.06)
                else:
                    self.wfile.write(b"hello")
            except OSError:
                pass  # Expected when the reader stops at the deadline.

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as httpd:
        thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            yield f"http://127.0.0.1:{httpd.server_port}", requests
        finally:
            httpd.shutdown()
            thread.join()


@pytest.mark.parametrize("path", ["/trickle-body", "/trickle-headers"])
def test_trickle_exceeds_total_deadline(server, path):
    url, _ = server
    start = time.monotonic()
    with pytest.raises(FetchTimeout):
        bounded_fetch("GET", url + path, max_bytes=128, timeout=0.35)
    assert time.monotonic() - start < 0.95


async def test_exact_limit_from_fastapi_worker(server, monkeypatch):
    url, _ = server
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")
    assert await run_in_threadpool(bounded_fetch, "GET", url, max_bytes=5, timeout=2) == b"hello"


@pytest.mark.parametrize("path", ["/declared", "/"])
def test_oversize_declared_or_streamed(server, path):
    url, _ = server
    with pytest.raises(ResponseTooLarge):
        bounded_fetch("GET", url + path, max_bytes=4, timeout=0.5)


def test_redirect_and_encoding_refused(server):
    url, requests = server
    for path in ("/redirect", "/encoded"):
        with pytest.raises(FetchUnavailable):
            bounded_fetch("GET", url + path, max_bytes=64, timeout=2)
    assert "/redirected" not in requests


def test_check_headers_before_slow_error_body(server):
    url, _ = server

    class Denied(Exception):
        pass

    def check(status, headers):
        assert status == 403 and headers["x-test"] == "visible"
        raise Denied

    with pytest.raises(Denied):
        bounded_fetch("GET", url + "/denied", max_bytes=0, timeout=0.5, check_headers=check)


def test_post_options(server):
    url, requests = server
    for options in ({"json": {"query": "select 1"}}, {"content": b"select 1"}):
        result = bounded_fetch(
            "POST",
            httpx.URL(url),
            headers={"Authorization": "Bearer example"},
            params={"db": "app"},
            verify=ssl.create_default_context(),
            max_bytes=2,
            timeout=2,
            **options,
        )
        assert result == b"ok"
        path, auth, body = requests[-1]
        assert path == "/?db=app" and auth == "Bearer example"
        if "json" in options:
            assert json.loads(body) == options["json"]
        else:
            assert body == options["content"]


def test_slow_dns_does_not_delay_return(monkeypatch):
    started = threading.Event()
    release = threading.Event()

    def resolve(*args, **kwargs):
        started.set()
        release.wait(2)
        raise socket.gaierror("private-host")

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    start = time.monotonic()
    try:
        with pytest.raises(FetchTimeout):
            bounded_fetch("GET", "https://private-host.invalid", max_bytes=10, timeout=0.35)
        assert started.is_set()
        assert time.monotonic() - start < 0.95
    finally:
        release.set()


def test_transport_errors_are_sanitized(monkeypatch):
    def fail(*args, **kwargs):
        raise socket.gaierror("private-host secret payload")

    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(FetchUnavailable) as error:
        bounded_fetch(
            "POST",
            "https://private-host.invalid",
            content=b"payload",
            headers={"Authorization": "secret"},
            max_bytes=100,
            timeout=2,
        )
    assert str(error.value) == "HTTP source unavailable."
    assert error.value.__suppress_context__


def test_tls_handshake_stall():
    # A TCP listener accepts the connection but never answers the TLS handshake.
    with socket.create_server(("127.0.0.1", 0)) as listener, pytest.raises(FetchTimeout):
        bounded_fetch("GET", f"https://127.0.0.1:{listener.getsockname()[1]}", max_bytes=16, timeout=0.35)


@pytest.mark.parametrize(
    "options",
    [
        {"timeout": float("nan")},
        {"timeout": float("inf")},
        {"timeout": 0},
        {"max_bytes": -1},
        {"json": {}, "content": b"hello"},
    ],
)
def test_invalid_limits_or_ambiguous_body(options):
    with pytest.raises(ValueError):
        bounded_fetch("POST", "http://127.0.0.1", **({"max_bytes": 1, "timeout": 1} | options))


async def test_async_fetch_keeps_the_event_loop_responsive(server):
    url, _ = server
    ticks = 0

    async def tick():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1

    ticker = asyncio.create_task(tick())
    try:
        assert await bounded_fetch_async("GET", url, max_bytes=5, timeout=2) == b"hello"
        start = time.monotonic()
        with pytest.raises(FetchTimeout):
            await bounded_fetch_async("GET", url + "/trickle-body", max_bytes=128, timeout=0.35)
        assert time.monotonic() - start < 0.95
    finally:
        ticker.cancel()
    assert ticks > 10


async def test_async_errors_match_sync(server):
    url, _ = server
    for path, error in (("/", ResponseTooLarge), ("/redirect", FetchUnavailable)):
        with pytest.raises(error):
            await bounded_fetch_async("GET", url + path, max_bytes=4, timeout=2)
    with pytest.raises(ValueError):
        await bounded_fetch_async("GET", url, max_bytes=-1, timeout=1)


async def test_async_slow_dns_does_not_delay_return(monkeypatch):
    release = threading.Event()

    def resolve(*args, **kwargs):
        release.wait(2)
        raise socket.gaierror("private-host")

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    start = time.monotonic()
    try:
        with pytest.raises(FetchTimeout):
            await bounded_fetch_async("GET", "https://private-host.invalid", max_bytes=10, timeout=0.35)
        assert time.monotonic() - start < 0.95
    finally:
        release.set()


async def test_caller_cancellation_is_not_a_timeout(server):
    url, _ = server
    task = asyncio.create_task(bounded_fetch_async("GET", url + "/trickle-body", max_bytes=128, timeout=5))
    await asyncio.sleep(0.1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
