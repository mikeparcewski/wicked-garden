"""The `--rest` acceptance case template and its manifest (wicked-core#2109, option E, test G2).

Inside a governed run the QE executor declares listener checks as acceptance cases:
`{EVIDENCE_DIR}/acceptance/acceptance.json` plus node:test `.mjs` files written from
`skills/qe-acceptance-test-writer/assets/rest-case.test.mjs`. The engine runs the server in the
tree container (`prepare`, then `serve`) and each case in a second container that holds no tree,
no `node_modules` and no shell into the server. A case is an HTTP client of `ACCEPT_URL` only.

Pinned here, against the rules the engine applies to the manifest and the case text:
- the template passes `node --check`, imports only `node:` builtins (no child process), reads
  `ACCEPT_URL`, runs its loopback stub upstream on 127.0.0.1:18081, has at least one `test()`,
  and carries none of the words the engine's lint refuses, no control character and no skip or
  todo form;
- an unfilled template fails when run, never passes;
- the manifest in the executor skill keeps the engine's field rules (reserved env keys, port
  range and 18081, argv bounds), and its `prepare` one-liner copies the built server beside
  `node_modules` with `baseUrl` (and an oauth2 `tokenUrl`) on the stub, from a config stamped
  by the real `scaffold.py --rest`;
- opt-in (`WICKED_GARDEN_E2E_NPM=1`, needs the npm registry): the filled template passes
  against the real built `--rest` server, and fails against one that lacks the tool.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent
TEMPLATE = REPO / "skills" / "qe-acceptance-test-writer" / "assets" / "rest-case.test.mjs"
EXECUTOR = REPO / "skills" / "qe-acceptance-test-executor" / "SKILL.md"
SCAFFOLD = REPO / "scripts" / "mcp" / "scaffold.py"

STUB_PORT = 18081
# The engine's text lint (DES §3.2): a case holding any of these is refused.
LINT_WORDS = ("inspector", "_debugProcess", "--inspect", "SIGUSR1")
ENV_KEY = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
CASE_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def _node() -> str:
    node = shutil.which("node")
    assert node, "node is required: the template is checked with node --check"
    return node


def _template() -> str:
    assert TEMPLATE.is_file(), f"missing template {TEMPLATE.relative_to(REPO)}"
    return TEMPLATE.read_text(encoding="utf-8")


def _manifest() -> dict:
    """The example acceptance.json in the executor skill (the one fence after its heading)."""
    text = EXECUTOR.read_text(encoding="utf-8")
    m = re.search(r"^#### The manifest\n.*?```json\n(.*?)```", text, re.S | re.M)
    assert m, "the executor skill needs a '#### The manifest' heading with a json fence"
    return json.loads(m.group(1))


def _one_liner(argv: list) -> str:
    assert argv[:2] == ["node", "-e"] and len(argv) == 3, argv
    return argv[2]


# --- the case template ---------------------------------------------------------------------------

def test_the_template_passes_node_check():
    _template()
    done = subprocess.run([_node(), "--check", str(TEMPLATE)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr


def test_the_template_imports_only_node_builtins_and_starts_no_process():
    text = _template()
    specs = re.findall(r"""^\s*import\s[^;]*?\sfrom\s+["']([^"']+)["']""", text, re.M)
    specs += re.findall(r"""^\s*import\s+["']([^"']+)["']""", text, re.M)
    assert specs, "the template imports node:test at least"
    assert all(s.startswith("node:") for s in specs), specs
    assert "node:test" in specs
    assert not {"node:child_process", "node:worker_threads", "node:cluster"} & set(specs), specs
    # No dynamic import or require: the cases container has no node_modules and no tree.
    assert not re.search(r"\bimport\s*\(|\brequire\s*\(", text)


def test_the_template_is_an_http_client_of_accept_url_with_its_stub_on_18081():
    text = _template()
    assert "process.env.ACCEPT_URL" in text
    assert re.search(rf"\.listen\(\s*{STUB_PORT}\s*,\s*\"127\.0\.0\.1\"", text), "stub on 127.0.0.1:18081"
    for route in ("/mcp", "/api/openapi.json", "/api/tools/"):
        assert route in text, route


def test_the_template_has_a_test_and_nothing_the_engine_refuses():
    text = _template()
    raw = TEMPLATE.read_bytes()
    assert len(re.findall(r"^test\(", text, re.M)) >= 1
    assert not re.search(r"(?i)\b(skip|todo)\b", text), "no skip or todo form, not even in a comment"
    for word in LINT_WORDS:
        assert word not in text, word
    assert not re.search(rb"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", raw), "a control character"
    # Case text is capped at 16 KiB in total per pass: the template leaves room for a second case.
    assert len(raw) <= 8 * 1024, len(raw)


def test_the_template_bearer_is_the_manifests_serve_bearer():
    m = re.search(r'^const BEARER = "([^"]+)";', _template(), re.M)
    assert m, "the template names its bearer in one constant"
    assert _manifest()["serve"]["env"]["MCP_SERVER_BEARER"] == m.group(1)


def test_an_unfilled_template_fails_and_never_passes(tmp_path):
    case = tmp_path / TEMPLATE.name
    shutil.copyfile(TEMPLATE, case)
    done = subprocess.run([_node(), "--test", "--test-reporter=tap", str(case)], capture_output=True, text=True,
                          timeout=120, cwd=tmp_path, env={**os.environ, "ACCEPT_URL": "http://127.0.0.1:9"})
    assert done.returncode != 0, done.stdout[-2000:]
    assert "fill the case" in done.stdout + done.stderr, (done.stdout[-2000:], done.stderr[-2000:])


# --- the manifest --------------------------------------------------------------------------------

def _argv_ok(argv: list) -> None:
    assert 1 <= len(argv) <= 32, argv
    for element in argv:
        assert isinstance(element, str) and "\0" not in element and len(element.encode()) <= 1024, element


def test_the_manifest_keeps_the_engines_field_rules():
    manifest = _manifest()
    assert set(manifest) == {"dir", "prepare", "serve", "cases"}
    assert not manifest["dir"].startswith("/") and ".." not in Path(manifest["dir"]).parts
    assert 1 <= len(manifest["prepare"]) <= 4
    for argv in manifest["prepare"]:
        _argv_ok(argv)
    serve = manifest["serve"]
    assert set(serve) == {"argv", "env", "port"}
    _argv_ok(serve["argv"])
    port = serve["port"]
    assert isinstance(port, int) and 1024 <= port <= 65535 and port != STUB_PORT, port
    env = serve["env"]
    assert len(env) <= 32
    for key, value in env.items():
        assert ENV_KEY.match(key), key
        assert not key.startswith(("WICKED_", "LD_")) and key not in {"PATH", "HOME", "TMPDIR"}, key
        assert isinstance(value, str) and "\0" not in value and len(value.encode()) <= 1024, key
    assert env["MCP_TRANSPORT"] == "httpStream"
    assert env["MCP_HOST"] == "127.0.0.1"
    assert env["MCP_PORT"] == str(port)
    # No secret name in serve.env: a scaffold key like `wicked-notes` gives a reserved WICKED_* name,
    # and a long key gives one past 64 chars. The serve one-liner sets it inside the server process.
    assert set(env) == {"MCP_TRANSPORT", "MCP_HOST", "MCP_PORT", "MCP_SERVER_BEARER"}
    _one_liner(serve["argv"])
    cases = manifest["cases"]
    assert 1 <= len(cases) <= 8
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        assert set(case) == {"id", "file", "timeout_s"}
        assert CASE_ID.match(case["id"]) and NAME.match(case["file"]) and case["file"].endswith(".mjs")
        assert isinstance(case["timeout_s"], int) and 1 <= case["timeout_s"] <= 600


def _scaffolded_rest_project(tmp_path: Path) -> Path:
    """A `--rest` project as the real scaffold stamps it, with a stand-in dist/ (no build needed)."""
    out = tmp_path / "acme"
    made = subprocess.run([sys.executable, str(SCAFFOLD), "--name", "acme-notes", "--rest", "--out", str(out)],
                          capture_output=True, text=True, timeout=60)
    assert made.returncode == 0, made.stderr
    (out / "dist" / "tools").mkdir(parents=True)
    (out / "dist" / "server.js").write_text("// built\n", encoding="utf-8")
    (out / "dist" / "tools" / "generated.js").write_text("// built\n", encoding="utf-8")
    return out


def _run_one_liner(project: Path) -> dict:
    done = subprocess.run([_node(), "-e", _one_liner(_manifest()["prepare"][-1])], cwd=project, capture_output=True, text=True,
                          timeout=60)
    assert done.returncode == 0, done.stderr
    srv = project / ".wicked-accept-srv"
    assert (srv / "dist" / "server.js").read_text(encoding="utf-8") == "// built\n"
    assert (srv / "dist" / "tools" / "generated.js").is_file()
    assert json.loads((srv / "tools.json").read_text(encoding="utf-8")) == \
        json.loads((project / "tools.json").read_text(encoding="utf-8"))
    return json.loads((srv / "mcp-server.config.json").read_text(encoding="utf-8"))


def test_the_prepare_one_liner_points_the_copied_server_at_the_stub(tmp_path):
    project = _scaffolded_rest_project(tmp_path)
    config_path = project / "mcp-server.config.json"
    committed = json.loads(config_path.read_text(encoding="utf-8"))
    committed["baseUrl"] = "https://api.example.com/v1"
    config_path.write_text(json.dumps(committed), encoding="utf-8")

    copied = _run_one_liner(project)

    assert copied["baseUrl"] == f"http://127.0.0.1:{STUB_PORT}/v1"
    assert copied["rest"]["enabled"] is True and copied["auth"]["tokenUrl"] is None
    assert {k: v for k, v in copied.items() if k != "baseUrl"} == {k: v for k, v in committed.items() if k != "baseUrl"}
    # The committed tree is untouched.
    assert json.loads(config_path.read_text(encoding="utf-8")) == committed
    # A second prepare (a redo on a fresh copy-in, or a rerun) starts clean.
    (project / ".wicked-accept-srv" / "stale.txt").write_text("x", encoding="utf-8")
    _run_one_liner(project)
    assert not (project / ".wicked-accept-srv" / "stale.txt").exists()


def test_the_prepare_one_liner_moves_an_oauth2_token_url_to_the_stub(tmp_path):
    project = _scaffolded_rest_project(tmp_path)
    config_path = project / "mcp-server.config.json"
    committed = json.loads(config_path.read_text(encoding="utf-8"))
    committed["baseUrl"] = "https://api.example.com"
    committed["auth"] = {**committed["auth"], "scheme": "oauth2-client-credentials",
                         "tokenUrl": "https://login.example.com/oauth/token?audience=notes", "clientId": "acme"}
    config_path.write_text(json.dumps(committed), encoding="utf-8")

    copied = _run_one_liner(project)

    assert copied["baseUrl"] == f"http://127.0.0.1:{STUB_PORT}"
    # path and query kept: the server sends the token request exactly as configured
    assert copied["auth"]["tokenUrl"] == f"http://127.0.0.1:{STUB_PORT}/oauth/token?audience=notes"
    assert copied["auth"]["clientId"] == "acme"


SCAFFOLD_CONFIG_TS = REPO / "skills" / "mcp-scaffold" / "assets" / "typescript" / "src" / "config.ts"


def test_the_one_liners_follow_the_scaffolds_config_rules():
    # The serve one-liner names the secret as config.ts does, and both one-liners rely on the
    # server root being the directory that holds dist/ (the copy's config and tools.json sit there).
    text = SCAFFOLD_CONFIG_TS.read_text(encoding="utf-8")
    assert 'return key.toUpperCase().replace(/-/g, "_");' in text
    assert "return `${envPrefix(key)}_TOKEN`;" in text
    assert 'export const SERVER_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");' in text
    assert 'const file = join(root, "mcp-server.config.json");' in text
    serve = _one_liner(_manifest()["serve"]["argv"])
    assert "c.key.toUpperCase().split('-').join('_')+'_TOKEN'" in serve


@pytest.mark.parametrize("key", ["acme-notes", "wicked-notes", "a" + "-b" * 29])
def test_the_serve_one_liner_sets_the_secret_in_process_and_loads_the_copy(tmp_path, key):
    # As in a scaffolded project: an ESM package whose built server is ESM.
    (tmp_path / "package.json").write_text(json.dumps({"type": "module"}), encoding="utf-8")
    srv = tmp_path / ".wicked-accept-srv"
    (srv / "dist").mkdir(parents=True)
    (srv / "mcp-server.config.json").write_text(json.dumps({"key": key}), encoding="utf-8")
    var = key.upper().replace("-", "_") + "_TOKEN"  # config.ts secretVar(), pinned above
    (srv / "dist" / "server.js").write_text(
        f"import {{ argv }} from 'node:process';\nconsole.log('loaded', process.env[{json.dumps(var)}], argv.length);\n",
        encoding="utf-8")
    serve = _manifest()["serve"]
    done = subprocess.run(serve["argv"], cwd=tmp_path, capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ.get("PATH", ""), **serve["env"]})
    assert done.returncode == 0, done.stderr
    assert done.stdout.split()[:2] == ["loaded", "wicked-accept-dummy"]


# --- the filled template against a stand-in server, offline (runs in CI) --------------------------

class _BadCall(Exception):
    pass


def _stand_in(mode: str, shape: str, body):
    """A stand-in for the scaffold's HTTP surfaces (/mcp, /api/openapi.json, /api/tools/<name>),
    strict where fastmcp and the REST surface are: the route, the bearer, the Accept header, the
    session, the JSON-RPC method, the tool name and its arguments. A tool call goes to the case's
    stub as the scaffold's generated tool would: GET /v1/notes/{id}, or for `shape` "post" POST
    /v1/notes with {"id"}, or for "oauth" GET after a client-credentials exchange at /oauth/token.
    `mode` "ok" or "sse" answers correctly; any other mode is one server defect."""
    import threading
    import urllib.request
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    bearer = "wicked-accept-bearer"  # ggignore: made-up local test bearer
    stub = "http://127.0.0.1:18081"
    token: dict = {}

    def upstream(args) -> dict:
        if not isinstance(args, dict) or args.get("id") != "n1":
            raise _BadCall("invalid arguments")
        if mode == "no_upstream":
            value = body
        else:
            headers = {"Authorization": "Bearer wicked-accept-dummy"}
            if shape == "oauth" and mode != "skips_token":
                if "t" not in token:
                    req = urllib.request.Request(f"{stub}/oauth/token", data=b"grant_type=client_credentials",
                                                 method="POST")
                    with urllib.request.urlopen(req, timeout=10) as r:
                        token["t"] = json.loads(r.read())["access_token"]
                headers = {"Authorization": f"Bearer {token['t']}"}
            if mode == "drops_credential":
                headers = {}
            if shape == "post":
                sent = {} if mode == "wrong_request_body" else {"id": args["id"]}
                req = urllib.request.Request(f"{stub}/v1/notes", data=json.dumps(sent).encode(), method="POST",
                                             headers={**headers, "content-type": "application/json"})
            else:
                req = urllib.request.Request(f"{stub}/v1/notes/{args['id']}", headers=headers)
            with urllib.request.urlopen(req, timeout=10) as r:
                value = json.loads(r.read())
        # As the scaffold's generated tool: a JSON string as is, any other value as its JSON
        # (rest.ts readBody, tools/generated.ts).
        text = value if isinstance(value, str) else json.dumps(value)
        return {"content": [{"type": "text", "text": text}]}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, status: int, payload=None, extra=None, raw: bytes | None = None, ctype="application/json"):
            data = raw if raw is not None else (b"" if payload is None else json.dumps(payload).encode())
            self.send_response(status)
            self.send_header("content-type", ctype)
            self.send_header("content-length", str(len(data)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _authed(self) -> bool:
            got = self.headers.get("authorization")
            ok = {"no_bearer_check": True, "presence_only_bearer": got is not None}.get(mode, got == f"Bearer {bearer}")
            if not ok:
                self._send(401, {"error": "unauthorized"})
            return ok

        def do_GET(self):
            if self.path != "/api/openapi.json":
                return self._send(404, {"error": "not found"})
            if self._authed():
                self._send(200, {"openapi": "3.1.0", "paths": {"/tools/get_note": {}}})

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("content-length") or 0))
            if self.path not in ("/mcp", "/api/tools/get_note"):
                return self._send(404, {"error": "not found"})
            if not self._authed():
                return
            if self.path == "/api/tools/get_note":
                try:
                    result = upstream(json.loads(raw or b"{}"))
                except _BadCall as err:
                    return self._send(400, {"error": str(err)})
                return self._send(200, result)
            accept = self.headers.get("accept", "")
            if "application/json" not in accept or "text/event-stream" not in accept:
                return self._send(406, {"error": "not acceptable"})
            msg = json.loads(raw)
            method = msg.get("method")
            if method != "initialize" and self.headers.get("mcp-session-id") != "s1":
                return self._send(400, {"error": "no valid session"})
            if "id" not in msg:
                return self._send(202 if method == "notifications/initialized" else 400)
            error = None
            if method == "initialize":
                result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                          "serverInfo": {"name": "acme-notes", "version": "0"}}
            elif method == "tools/list":
                result = {"tools": [{"name": "get_note", "inputSchema": {"type": "object"}}]}
            elif method == "tools/call" and msg.get("params", {}).get("name") == "get_note":
                try:
                    result = upstream(msg["params"].get("arguments"))
                    if mode == "mcp_mismatch_rest":
                        result = {"content": [{"type": "text", "text": json.dumps({"id": "n2"})}]}
                except _BadCall as err:
                    result, error = None, {"code": -32602, "message": str(err)}
            else:
                result, error = None, {"code": -32601, "message": "method not found"}
            reply = {"jsonrpc": "2.0", "id": msg["id"], **({"error": error} if error else {"result": result})}
            session = {"mcp-session-id": "s1"}
            if mode == "sse":  # an empty priming data frame first, as Streamable HTTP may send
                self._send(200, raw=f"id: 0\ndata:\n\nevent: message\ndata: {json.dumps(reply)}\n\n".encode(),
                           ctype="text/event-stream", extra=session)
            else:
                self._send(200, reply, extra=session)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


NOTE = {"id": "n1", "title": "from the stub"}
SHAPES = {
    "get": {},
    "post": {'method: "GET",': 'method: "POST",', 'path: "/v1/notes/n1"': 'path: "/v1/notes"',
             "requestBody: undefined,": 'requestBody: { id: "n1" },'},
    "oauth": {"const TOKEN_PATH = null;": 'const TOKEN_PATH = "/oauth/token";',
              'headers: { authorization: "Bearer wicked-accept-dummy" }': 'headers: { authorization: "Bearer stub-access" }'},
}
# A client defect: the same template with one change a real server would refuse.
MUTATIONS = {
    "wrong_route": ("`${BASE}/mcp`", "`${BASE}/mcp-x`"),
    "no_arguments": ("arguments: ARGS", "arguments: {}"),
    "no_session": ('...(session ? { "mcp-session-id": session } : {}),', ""),
    "json_only_accept": ('accept: "application/json, text/event-stream",', 'accept: "application/json",'),
}


@pytest.mark.parametrize("mode,shape,body,mutation,passes", [
    ("ok", "get", NOTE, None, True), ("sse", "get", NOTE, None, True), ("ok", "post", NOTE, None, True),
    ("ok", "oauth", NOTE, None, True), ("ok", "get", "ready", None, True), ("ok", "get", None, None, True),
    ("ok", "get", 42, None, True),
    ("no_bearer_check", "get", NOTE, None, False), ("presence_only_bearer", "get", NOTE, None, False),
    ("no_upstream", "get", NOTE, None, False), ("drops_credential", "get", NOTE, None, False),
    ("mcp_mismatch_rest", "get", NOTE, None, False), ("wrong_request_body", "post", NOTE, None, False),
    ("skips_token", "oauth", NOTE, None, False),
    ("ok", "get", NOTE, "wrong_route", False), ("ok", "get", NOTE, "no_arguments", False),
    ("ok", "get", NOTE, "no_session", False), ("ok", "get", NOTE, "json_only_accept", False),
])
def test_the_filled_template_passes_only_a_server_that_does_the_work(tmp_path, mode, shape, body, mutation, passes):
    text = _fill(_template())
    for old, new in SHAPES[shape].items():
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    if body != NOTE:
        text = text.replace('body: { id: "n1", title: "from the stub" }', f"body: {json.dumps(body)}")
    if mutation:
        old, new = MUTATIONS[mutation]
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    case = tmp_path / "rest-get-note.test.mjs"
    case.write_text(text, encoding="utf-8")
    server = _stand_in(mode, shape, body)
    try:
        done = subprocess.run([_node(), "--test", "--test-reporter=tap", str(case)], cwd=tmp_path,
                              capture_output=True, text=True, timeout=120,
                              env={"PATH": os.environ.get("PATH", ""), "HOME": str(tmp_path),
                                   "ACCEPT_URL": f"http://127.0.0.1:{server.server_address[1]}/"})
    finally:
        server.shutdown()
        server.server_close()
    summary = _tap_summary(done.stdout)
    if passes:
        assert done.returncode == 0, done.stdout[-3000:]
        assert summary["tests"] == summary["pass"] == len(re.findall(r"^test\(", text, re.M)) == 4, summary
        assert summary["skipped"] == summary["todo"] == summary["cancelled"] == 0, summary
    else:
        assert done.returncode != 0 and summary.get("fail", 0) >= 1, (summary, done.stdout[-3000:])


# --- opt-in: the filled template against the real built --rest server ----------------------------

GET_NOTE = {
    "name": "get_note", "description": "Read one note", "class": "read",
    "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    "rest": {"method": "GET", "pathTemplate": "/notes/{id}", "pathMap": {"id": "id"}, "queryMap": {},
             "headerMap": {}, "bodyMap": None, "bodyArg": None, "argAllowlist": ["id"], "timeoutMs": 5000},
}
FILLED = {
    'const TOOL = "__TOOL__";': 'const TOOL = "get_note";',
    "const ARGS = {};": 'const ARGS = { id: "n1" };',
    'path: "__UPSTREAM_PATH__"': 'path: "/v1/notes/n1"',
    "body: { __UPSTREAM_BODY__: true }": 'body: { id: "n1", title: "from the stub" }',
}


def _fill(text: str) -> str:
    for old, new in FILLED.items():
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def _wait_listening(port: int, child: subprocess.Popen) -> None:
    for _ in range(240):
        assert child.poll() is None, "the server exited before it listened"
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return
        except OSError:
            time.sleep(0.25)
    raise AssertionError(f"the server did not listen on 127.0.0.1:{port}")


def _serve_and_run_case(project: Path, case: Path) -> subprocess.CompletedProcess:
    """The engine's order, on the host: prepare (build was done), serve from `dir`, then the case
    from a directory outside the tree with exactly the engine's argv."""
    manifest = _manifest()
    for argv in manifest["prepare"][1:]:  # [0] is the build, already run
        done = subprocess.run(argv, cwd=project, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, (argv[:2], done.stderr[-2000:])
    serve = manifest["serve"]
    log = (project.parent / "serve.log").open("w", encoding="utf-8")
    child = subprocess.Popen(serve["argv"], cwd=project, stdout=log, stderr=subprocess.STDOUT,
                             env={"PATH": os.environ.get("PATH", ""), "HOME": str(project), **serve["env"]})
    try:
        try:
            _wait_listening(serve["port"], child)
        except AssertionError as err:
            log.flush()
            raise AssertionError(f"{err}; server output: {(project.parent / 'serve.log').read_text()[-2000:]}") from None
        return subprocess.run([_node(), "--disable-sigusr1", "--test", "--test-reporter=tap", str(case)],
                              cwd=case.parent, capture_output=True, text=True, timeout=300,
                              env={"PATH": os.environ.get("PATH", ""), "HOME": str(case.parent),
                                   "ACCEPT_URL": f"http://127.0.0.1:{serve['port']}"})
    finally:
        child.kill()
        child.wait(timeout=10)
        log.close()


def _tap_summary(stdout: str) -> dict:
    return {k: int(v) for k, v in re.findall(r"^# (tests|pass|fail|skipped|todo|cancelled) (\d+)$", stdout, re.M)}


@pytest.mark.skipif(os.environ.get("WICKED_GARDEN_E2E_NPM") != "1",
                    reason="needs the npm registry: set WICKED_GARDEN_E2E_NPM=1")
def test_the_filled_template_passes_against_the_real_rest_server_and_fails_without_the_tool(tmp_path):
    npm = shutil.which("npm")
    assert npm
    project = tmp_path / "acme"
    made = subprocess.run([sys.executable, str(SCAFFOLD), "--name", "acme-notes", "--rest", "--out", str(project)],
                          capture_output=True, text=True, timeout=60)
    assert made.returncode == 0, made.stderr
    config_path = project / "mcp-server.config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config_path.write_text(json.dumps({**config, "baseUrl": "https://api.example.com/v1"}), encoding="utf-8")
    (project / "tools.json").write_text(json.dumps({"tools": [GET_NOTE]}), encoding="utf-8")
    for step in (["install", "--no-audit", "--no-fund"], _manifest()["prepare"][0][1:]):
        done = subprocess.run([npm, *step], cwd=project, capture_output=True, text=True, timeout=600)
        assert done.returncode == 0, (step, done.stdout[-3000:], done.stderr[-3000:])
    cases = tmp_path / "cases"
    cases.mkdir()
    case = cases / "rest-get-note.test.mjs"
    case.write_text(_fill(_template()), encoding="utf-8")

    passed = _serve_and_run_case(project, case)
    summary = _tap_summary(passed.stdout)
    assert passed.returncode == 0, passed.stdout[-4000:]
    assert summary["tests"] >= 1 and summary["pass"] == summary["tests"], summary
    assert summary["skipped"] == summary["todo"] == summary["cancelled"] == 0, summary

    # The same case against a server that lacks the tool fails: the case tests the server.
    (project / "tools.json").write_text(json.dumps({"tools": []}), encoding="utf-8")
    failed = _serve_and_run_case(project, case)
    assert failed.returncode != 0, failed.stdout[-4000:]
    assert _tap_summary(failed.stdout)["fail"] >= 1
