"""The unit's capability stays on this machine (garden#1711): both install scripts, over real sockets."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import _unit_http  # noqa: E402

TOKEN = "wmt_0123456789abcdef"


class Server:
    """Records the capability header of every request and answers with `reply(handler)`."""

    def __init__(self, reply):
        self.tokens: list = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                self.rfile.read(int(self.headers.get("content-length") or 0))
                outer.tokens.append(self.headers.get("x-wicked-unit-token"))
                status, headers, body = reply(self)
                self.send_response(status)
                for name, value in {**headers, "content-length": str(len(body))}.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_DELETE = _serve

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.origin = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def serve():
    servers = []

    def start(reply):
        servers.append(Server(reply))
        return servers[-1]
    yield start
    for s in servers:
        s.server.shutdown()
        s.server.server_close()


def _ok(_handler):
    return 200, {}, b'{"servers": []}'


@pytest.fixture(params=["mcp", "editor"])
def install(request, monkeypatch):
    """One of the two install scripts, loaded as in a consented step: with the unit's capability."""
    monkeypatch.setenv("WICKED_MCP_TOKEN", TOKEN)
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    name = f"install_under_test_{request.param}"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / request.param / "install.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


def test_a_configured_proxy_never_sees_the_capability(install, serve, monkeypatch):
    daemon, proxy = serve(_ok), serve(_ok)
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy"):
        monkeypatch.setenv(name, proxy.origin)
    assert install.http_json("GET", f"{daemon.origin}/x") == (200, {"servers": []})
    assert daemon.tokens == [TOKEN] and proxy.tokens == []


@pytest.mark.parametrize("method, code", [("GET", 302), ("POST", 303), ("GET", 307), ("DELETE", 308)])
def test_a_redirect_is_refused_and_not_followed(install, serve, method, code):
    elsewhere = serve(_ok)
    daemon = serve(lambda _h: (code, {"location": f"{elsewhere.origin}/x"}, b""))
    status, body = install.http_json(method, f"{daemon.origin}/x", {} if method == "POST" else None)
    assert status >= 400 and "redirect" in install._message(body)  # a caller reads under 400 as done
    assert daemon.tokens == [TOKEN] and elsewhere.tokens == []


def test_an_answer_that_echoes_the_header_does_not_show_it(install, serve):
    daemon = serve(lambda h: (400, {}, json.dumps({"error": str(h.headers)}).encode()))
    status, body = install.http_json("GET", f"{daemon.origin}/x")
    assert status == 400 and "x-wicked-unit-token" in str(body).lower() and TOKEN not in str(body)


@pytest.mark.parametrize("origin", ["http://10.0.0.5:7000", "https://crew.example.com", "http://localhost.example.com",
                                    "http://127.0.0.1@crew.example.com", "http://0.0.0.0:7000", "crew:7000"])
def test_a_capability_is_refused_for_any_other_machine(install, origin, monkeypatch):
    with pytest.raises(install.Failure, match="not a loopback address"):
        install.crew_origin(origin)
    monkeypatch.setenv("WICKED_CREW_URL", origin)
    with pytest.raises(install.Failure, match="not a loopback address"):
        install.crew_origin(None)
    monkeypatch.setattr(install, "_UNIT_TOKEN", "")  # an install by hand carries nothing to lose
    assert install.crew_origin(origin) == origin


@pytest.mark.parametrize("origin", ["http://127.0.0.1:7000", "http://localhost:7000", "http://[::1]:7000",
                                    "http://127.8.8.8", "HTTP://LOCALHOST:1"])
def test_loopback_origins(install, origin):
    assert _unit_http.is_loopback(origin)
    assert install.crew_origin(origin + "/") == origin
