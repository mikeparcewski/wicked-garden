"""A stand-in for crew's broker relay (wicked-garden#1652 tests).

It serves `POST /api/v1/mcp/call {token, subject: "mcp:estate/<tool>", args}` the way crew's
`McpBroker.callEstate` does for an allowed graph tool: the answer is the estate server's MCP result
envelope, as `{"outcome": "ok", "result": <envelope>}`.

The envelope comes from the REAL `wicked-estate-mcp` (spawned `--readonly` on the test's store,
as crew's `defaultEstateInvoker` spawns it) when `WICKED_ESTATE_MCP_EXE` names a binary that serves
`ExportScope`; otherwise it is replayed from `fixtures/estate_scope_pages.json`, which holds exactly
what that binary answered for the same arguments (recorded with `WICKED_SCOPE_RECORD=<file>`). A
request with no recording fails the test loudly rather than answer something made up.

`rewrite` lets a test play the relay's own behaviours: clamp an argument, scrub a value, add a
diagnostic, or refuse.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional

FIXTURES = Path(__file__).resolve().parent / "fixtures"
PAGES = FIXTURES / "estate_scope_pages.json"


def key(tool: str, args: dict) -> str:
    return json.dumps({"tool": tool, "args": args}, sort_keys=True)


def real_exe() -> Optional[str]:
    exe = os.environ.get("WICKED_ESTATE_MCP_EXE", "")
    return exe if exe and Path(exe).is_file() else None


def call_real(exe: str, store: Path, tool: str, args: dict) -> dict:
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "scope-broker-test", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": args}},
    ]
    env = {k: v for k, v in os.environ.items() if not k.startswith("WICKED_")}
    env["WICKED_ESTATE_DB"] = str(store)
    env["WICKED_HOME"] = str(store.parent / "wicked-home")
    out = subprocess.run([exe, "--readonly"], input="".join(json.dumps(m) + "\n" for m in lines),
                         capture_output=True, text=True, timeout=60, env=env)
    for line in out.stdout.splitlines():
        msg = json.loads(line)
        if msg.get("id") == 2:
            return msg["result"]
    raise AssertionError(f"estate answered no tools/call: {out.stdout[-500:]} {out.stderr[-500:]}")


class ScopeBroker:
    """Start with `with ScopeBroker(store) as b:`; `b.env` is the seat's broker environment."""

    def __init__(self, store: Path, rewrite: Optional[Callable[[str, dict, dict], dict]] = None):
        self.store = store
        self.rewrite = rewrite
        self.calls: list = []
        self._server: Optional[ThreadingHTTPServer] = None

    def answer(self, tool: str, args: dict) -> dict:
        exe = real_exe()
        if exe:
            envelope = call_real(exe, self.store, tool, args)
            record = os.environ.get("WICKED_SCOPE_RECORD")
            if record:
                path = Path(record)
                saved = json.loads(path.read_text()) if path.exists() else {}
                # The freshness block names the test's temp repo; keep machine paths out of the fixture.
                text = json.dumps(envelope)
                for tmp in {os.path.realpath(tempfile.gettempdir()), tempfile.gettempdir()}:
                    text = text.replace(json.dumps(tmp)[1:-1], "<tmp>")
                saved[key(tool, args)] = json.loads(text)
                path.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
            return envelope
        saved = json.loads(PAGES.read_text())
        k = key(tool, args)
        if k not in saved:
            raise AssertionError(f"no recorded estate answer for {k}; record one (module doc)")
        return saved[k]

    def __enter__(self) -> "ScopeBroker":
        broker = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # quiet
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/v1/mcp/tools":
                    out = {"tools": []}
                else:
                    tool = body["subject"].split("/", 1)[1]
                    args = body.get("args") or {}
                    broker.calls.append((tool, args))
                    out = {"outcome": "ok", "result": None}
                    if broker.rewrite:
                        out = broker.rewrite(tool, args, out)
                    if out.get("outcome") == "ok" and out.get("result") is None:
                        out["result"] = broker.answer(tool, out.pop("args", args))
                        if broker.rewrite:
                            out = broker.rewrite(tool, args, out)
                data = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()

    @property
    def env(self) -> dict:
        port = self._server.server_address[1]
        return {
            "WICKED_ESTATE_BROKER": "1",
            "WICKED_RUN_ID": "run-1652",
            "WICKED_CREW_URL": f"http://127.0.0.1:{port}",
            "WICKED_MCP_TOKEN": "wmt_test",  # ggignore: a made-up test token, never a credential
        }
