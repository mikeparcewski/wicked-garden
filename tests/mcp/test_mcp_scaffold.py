"""The `wicked-garden-mcp-scaffold` skill: scaffold an MCP server, then prove it answers.

DES-MCP-TOOLS-001 S5b. Proving test: a scaffolded server answers ``initialize`` and
``tools/list`` over stdio, for every template the skill ships. Black-box over the real
scripts (``scripts/mcp/scaffold.py`` writes the server, ``scripts/mcp/probe.py`` speaks
MCP to it) and the real interpreters (``node`` for the Node template, this Python for the
Python one).

Also pinned: the probe derives each tool's class exactly as the crew broker does
(§4.2 — ``readOnlyHint: true`` → read; ``destructiveHint`` absent or true → destructive;
otherwise write; NO annotations → write), a server that never answers fails the probe,
and the scaffold refuses a bad name or an existing file instead of overwriting it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import textwrap
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent
SCAFFOLD = REPO / "scripts" / "mcp" / "scaffold.py"
PROBE = REPO / "scripts" / "mcp" / "probe.py"
SKILL = REPO / "skills" / "mcp-scaffold" / "SKILL.md"

TEMPLATES = {
    "node": ("server.mjs", ["node"]),
    "python": ("server.py", [sys.executable]),
}
TIMEOUT_S = 30


def _scaffold(tmp_path: Path, lang: str, name: str = "acme-notes") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCAFFOLD), "--name", name, "--lang", lang, "--out", str(tmp_path)],
        capture_output=True, text=True, timeout=TIMEOUT_S,
    )


def _probe(*command: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(PROBE), "--", *command],
        capture_output=True, text=True, timeout=TIMEOUT_S,
    )
    return proc.returncode, json.loads(proc.stdout)


def _server_command(tmp_path: Path, lang: str) -> list[str]:
    filename, interpreter = TEMPLATES[lang]
    return [*interpreter, str(tmp_path / filename)]


@pytest.mark.parametrize("lang", sorted(TEMPLATES))
def test_scaffolded_server_answers_initialize_and_tools_list(tmp_path, lang):
    made = _scaffold(tmp_path, lang)
    assert made.returncode == 0, made.stderr
    report = json.loads(made.stdout)
    assert Path(report["path"]) == tmp_path / TEMPLATES[lang][0]

    code, probed = _probe(*_server_command(tmp_path, lang))

    assert code == 0, probed
    assert probed["ok"] is True
    assert probed["serverInfo"]["name"] == "acme-notes"
    assert probed["protocolVersion"]
    classes = {tool["name"]: tool["class"] for tool in probed["tools"]}
    assert classes == {"echo": "read", "counter_increment": "write"}
    assert probed["warnings"] == []


@pytest.mark.parametrize("lang", sorted(TEMPLATES))
def test_scaffolded_server_serves_calls_and_rejects_unknowns(tmp_path, lang):
    assert _scaffold(tmp_path, lang).returncode == 0
    frames = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "1999-01-01", "capabilities": {},
                    "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "echo", "arguments": {"text": "hi"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "counter_increment", "arguments": {"by": 2}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "nope"}},
        {"jsonrpc": "2.0", "id": 5, "method": "no/such/method"},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
         "params": {"name": "echo", "arguments": "oops"}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": None},
        {"jsonrpc": "2.0", "id": 8, "method": "initialize", "params": []},
        {"jsonrpc": "2.0", "id": 9, "method": "tools/call",
         "params": {"name": "echo", "arguments": {"text": 7}}},
    ]
    stdin = "".join(json.dumps(f) + "\n" for f in frames)
    proc = subprocess.run(_server_command(tmp_path, lang), input=stdin,
                          capture_output=True, text=True, timeout=TIMEOUT_S)
    replies = {r["id"]: r for r in map(json.loads, proc.stdout.splitlines())}

    assert sorted(replies) == list(range(1, 10)), "a notification must get no reply"
    # An unsupported client version is answered with the server's own latest, not echoed.
    assert replies[1]["result"]["protocolVersion"] != "1999-01-01"
    assert replies[2]["result"]["content"] == [{"type": "text", "text": "hi"}]
    assert replies[3]["result"]["content"] == [{"type": "text", "text": "2"}]
    assert replies[4]["error"]["code"] == -32602
    assert replies[5]["error"]["code"] == -32601
    # Malformed params/arguments are the same -32602 in both templates, never -32603.
    assert [replies[i]["error"]["code"] for i in (6, 7, 8)] == [-32602] * 3
    # A well-formed call with a bad value is a tool error: the caller's turn continues.
    assert replies[9]["result"]["isError"] is True


def test_probe_derives_tool_class_like_the_broker(tmp_path):
    server = tmp_path / "fixture_server.py"
    server.write_text(textwrap.dedent('''
        import json, sys
        TOOLS = [
            {"name": "bare", "inputSchema": {"type": "object"}},
            {"name": "reader", "inputSchema": {"type": "object"},
             "annotations": {"readOnlyHint": True}},
            {"name": "maybe_destroys", "inputSchema": {"type": "object"},
             "annotations": {"readOnlyHint": False}},
            {"name": "writer", "inputSchema": {"type": "object"},
             "annotations": {"readOnlyHint": False, "destructiveHint": False}},
        ]
        for line in sys.stdin:
            msg = json.loads(line)
            if "id" not in msg:
                continue
            if msg["method"] == "initialize":
                result = {"protocolVersion": msg["params"]["protocolVersion"],
                          "capabilities": {"tools": {}},
                          "serverInfo": {"name": "fixture", "version": "0"}}
            else:
                result = {"tools": TOOLS}
            print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
    '''), encoding="utf-8")

    code, probed = _probe(sys.executable, str(server))

    assert code == 0, probed
    classes = {tool["name"]: tool["class"] for tool in probed["tools"]}
    assert classes == {"bare": "write", "reader": "read",
                       "maybe_destroys": "destructive", "writer": "write"}
    assert any("bare" in w and "write" in w for w in probed["warnings"])


def test_probe_fails_when_the_server_never_answers(tmp_path):
    code, probed = _probe(sys.executable, "-c", "import sys; sys.exit(0)")

    assert code == 1
    assert probed["ok"] is False
    assert probed["error"]


def test_scaffold_refuses_an_existing_file_and_a_bad_name(tmp_path):
    assert _scaffold(tmp_path, "node").returncode == 0
    target = tmp_path / "server.mjs"
    before = target.read_text(encoding="utf-8")

    again = _scaffold(tmp_path, "node")
    bad = _scaffold(tmp_path / "other", "python", name="Bad Name!")

    assert again.returncode != 0 and "exists" in again.stderr
    assert target.read_text(encoding="utf-8") == before
    assert bad.returncode != 0 and "name" in bad.stderr
    assert not (tmp_path / "other").exists()


def test_skill_names_both_scripts_through_the_launcher():
    body = SKILL.read_text(encoding="utf-8")

    assert "wicked-garden run scripts/mcp/scaffold.py" in body
    assert "wicked-garden run scripts/mcp/probe.py" in body


# ── The TypeScript template (fastmcp + OpenTelemetry + loglayer) ─────────────────────────────

TS_SCRIPTS = {"build", "typecheck", "lint", "test", "start"}
SPDX_LINE = "// SPDX-License-Identifier: MIT"


def _scaffold_ts(out: Path, name: str = "acme-notes", *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCAFFOLD), "--name", name, "--out", str(out), *extra],
        capture_output=True, text=True, timeout=TIMEOUT_S,
    )


def test_typescript_is_the_default_and_stamps_the_name(tmp_path):
    made = _scaffold_ts(tmp_path)
    assert made.returncode == 0, made.stderr
    report = json.loads(made.stdout)

    assert report["lang"] == "typescript"
    assert report["envNames"] == ["ACME_NOTES_TOKEN"]
    assert report["run"] == "npm install && npm run build && node dist/server.js"
    assert report["probe"].startswith("wicked-garden run scripts/mcp/probe.py --env ACME_NOTES_TOKEN -- node ")
    assert report["probe"].endswith(f'"{tmp_path / "dist" / "server.js"}"')
    package = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))
    assert package["name"] == "acme-notes"
    assert TS_SCRIPTS <= set(package["scripts"])
    assert package["engines"]["node"].startswith(">=22")
    assert package["type"] == "module"
    assert package["license"] == "MIT"
    assert set(package["files"]) == {"dist", "LICENSE", "tools.json", "mcp-server.config.json"}
    config = json.loads((tmp_path / "mcp-server.config.json").read_text(encoding="utf-8"))
    assert config["key"] == "acme-notes" and config["version"] == "0.1.0"
    assert config["auth"]["scheme"] == "bearer"
    assert json.loads((tmp_path / "tools.json").read_text(encoding="utf-8")) == {"tools": []}
    assert "__SERVER_NAME__" not in (tmp_path / "src" / "server.ts").read_text(encoding="utf-8")
    assert "acme-notes" in (tmp_path / "src" / "server.ts").read_text(encoding="utf-8")
    assert (tmp_path / ".gitignore").is_file() and (tmp_path / ".env.example").is_file()
    assert "ACME_NOTES_TOKEN=" in (tmp_path / ".env.example").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm is required to inspect the actual tarball")
def test_typescript_npm_pack_contains_the_stamped_mit_license(tmp_path):
    """Exercise npm's actual pack list offline, without installing dependencies or running scripts."""
    out = tmp_path / "server"
    made = _scaffold_ts(out)
    assert made.returncode == 0, made.stderr
    assert "LICENSE" in json.loads(made.stdout)["files"]
    license_text = (out / "LICENSE").read_text(encoding="utf-8")
    header = (out / "LICENSE-HEADER.txt").read_text(encoding="utf-8")
    author = re.search(r"SPDX-FileCopyrightText: (\d{4} the acme-notes authors)", header)
    assert author and f"Copyright (c) {author.group(1)}" in license_text
    assert "Permission is hereby granted, free of charge" in license_text
    assert 'THE SOFTWARE IS PROVIDED "AS IS"' in license_text
    npm = shutil.which("npm")
    packed = subprocess.run(
        [npm, "pack", "--offline", "--ignore-scripts", "--json"],
        cwd=out, capture_output=True, text=True, timeout=TIMEOUT_S,
        env={**os.environ, "npm_config_cache": str(tmp_path / "cache")},
    )
    assert packed.returncode == 0, packed.stderr
    with tarfile.open(out / json.loads(packed.stdout)[0]["filename"], "r:gz") as archive:
        assert archive.extractfile("package/LICENSE").read().decode("utf-8") == license_text
        assert "package/.env" not in archive.getnames()


def test_typescript_files_carry_spdx_and_no_placeholder_or_secret(tmp_path):
    assert _scaffold_ts(tmp_path).returncode == 0
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    ts_files = [p for p in files if p.suffix == ".ts"]
    assert len(ts_files) >= 10
    env_names = [line.split("=", 1)[0].lstrip("# ").strip()
                 for line in (tmp_path / ".env.example").read_text(encoding="utf-8").splitlines()
                 if "=" in line]
    assert "ACME_NOTES_TOKEN" in env_names
    for path in files:
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(tmp_path)
        for marker in ("__SERVER_NAME__", "__SERVER_ENV__", "__YEAR__"):
            assert marker not in text, f"{rel} keeps {marker}"
        for leak in ("AKIA", "sk-"):
            assert leak not in text, f"{rel} carries {leak!r}"
        # `Bearer ${...}` builds the header from the secret; a literal token never appears.
        assert not re.search(r"Bearer [A-Za-z0-9._~+/=-]{12,}", text), f"{rel} carries a bearer value"
        for name in env_names:  # .env.example names a variable, never a value
            for line in text.splitlines():
                stripped = line.strip().lstrip("# ")
                if stripped.startswith(f"{name}="):
                    assert stripped == f"{name}=", f"{rel} sets a value for {name}"
    for path in ts_files:
        assert path.read_text(encoding="utf-8").splitlines()[0] == SPDX_LINE, path


def test_typescript_scaffolds_into_a_dir_holding_unrelated_files(tmp_path):
    (tmp_path / "README.other.md").write_text("keep me", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "unrelated.py").write_text("x = 1\n", encoding="utf-8")

    made = _scaffold_ts(tmp_path, "acme-notes", "--lang", "typescript")

    assert made.returncode == 0, made.stderr
    assert (tmp_path / "README.other.md").read_text(encoding="utf-8") == "keep me"
    assert (tmp_path / "src" / "unrelated.py").is_file()
    assert (tmp_path / "src" / "server.ts").is_file()


@pytest.mark.parametrize("existing", ["src/server.ts", "LICENSE"])
def test_typescript_refuses_a_collision_before_writing_anything(tmp_path, existing):
    target = tmp_path / existing
    target.parent.mkdir(exist_ok=True)
    target.write_text("mine\n", encoding="utf-8")

    made = _scaffold_ts(tmp_path)

    assert made.returncode == 2
    assert target.name in made.stderr and "exists" in made.stderr
    assert target.read_text(encoding="utf-8") == "mine\n"
    assert not (tmp_path / "package.json").exists(), "nothing is written when one file collides"


def test_typescript_default_has_rest_off_and_no_rest_report(tmp_path):
    made = _scaffold_ts(tmp_path)
    assert made.returncode == 0, made.stderr
    assert "rest" not in json.loads(made.stdout)
    config = json.loads((tmp_path / "mcp-server.config.json").read_text(encoding="utf-8"))
    assert config["transport"] == "stdio"
    assert config["rest"] == {"enabled": False, "basePath": "/api"}


def test_rest_flag_turns_rest_on_and_keeps_the_stdio_transport(tmp_path):
    """garden#1339: `--rest` changes ONE committed field. The transport stays stdio, so the server
    still installs for MCP clients (they spawn it); REST is served under MCP_TRANSPORT=httpStream."""
    plain, rest = tmp_path / "plain", tmp_path / "rest"
    assert _scaffold_ts(plain).returncode == 0
    made = _scaffold_ts(rest, "acme-notes", "--rest")
    assert made.returncode == 0, made.stderr
    report = json.loads(made.stdout)

    want = json.loads((plain / "mcp-server.config.json").read_text(encoding="utf-8"))
    want["rest"]["enabled"] = True
    assert json.loads((rest / "mcp-server.config.json").read_text(encoding="utf-8")) == want
    assert report["files"] == json.loads(_scaffold_ts(tmp_path / "again").stdout)["files"]
    assert {"src/http-api.ts", "test/rest-api.test.ts"} <= set(report["files"])
    assert report["probe"] == json.loads(_scaffold_ts(tmp_path / "p2").stdout)["probe"].replace(
        str(tmp_path / "p2"), str(rest))
    block = report["rest"]
    server = rest / "dist" / "server.js"
    # no shell anywhere (coord round 2): argv + fixed env values + the NAMES the operator sets
    assert block["enabled"] is True and block["argv"] == ["node", str(server)]
    assert block["env"] == {"MCP_TRANSPORT": "httpStream"}
    assert block["envNames"] == ["ACME_NOTES_TOKEN", "MCP_SERVER_BEARER"]
    assert "run" not in block
    assert block["openapi"] == "http://127.0.0.1:8080/api/openapi.json"
    assert block["smoke"] == f'wicked-garden run scripts/mcp/rest_smoke.py --env ACME_NOTES_TOKEN -- node "{server}"'
    assert "curl" not in json.dumps(block) and "$" not in json.dumps(block)


@pytest.mark.parametrize("lang", sorted(TEMPLATES))
def test_rest_flag_refuses_the_one_file_templates_before_writing(tmp_path, lang):
    made = subprocess.run(
        [sys.executable, str(SCAFFOLD), "--name", "acme-notes", "--lang", lang, "--rest", "--out", str(tmp_path)],
        capture_output=True, text=True, timeout=TIMEOUT_S,
    )
    assert made.returncode == 2
    assert "--rest needs --lang typescript" in made.stderr
    assert list(tmp_path.iterdir()) == []


def test_skill_and_template_readme_document_the_rest_option():
    skill = SKILL.read_text(encoding="utf-8")
    assert "[--rest]" in skill and "MCP-only stays the default" in skill
    # the workflow passes --rest when the intent asks for REST, and a worker is sent to it, not to a hand-built layer
    phases = skill.split("**The `mcp-server` workflow, phase by phase:**", 1)[1].split("## ", 1)[0]
    scope = phases.split("- **scope**", 1)[1].split("- **source-discovery**", 1)[0]
    build = phases.split("- **build**", 1)[1].split("- **install-plan / install**", 1)[0]
    install = phases.split("- **install-plan / install**", 1)[1]
    assert "REST" in scope and "--rest" in build and "restSmoke" in install
    # studio#1399: the wizard's "Also expose as a REST API" switch appends exactly this line to the
    # intent; scope names it verbatim as the REST ask, and build turns that ask into --rest
    studio_line = ("Also expose the tools as a REST API (mcp-scaffold --rest): HTTP routes and an OpenAPI "
                   "description built from the same tools.")
    assert f'appends exactly the line "{studio_line}"' in " ".join(scope.split())
    assert "with `--rest` when scope recorded a REST API" in " ".join(build.split())
    flat = " ".join(skill.split())
    assert "A REST API with an OpenAPI document is `--rest` (step 1), not a layer to hand-build" in flat
    assert "(an HTTP or REST surface" not in flat
    readme = (REPO / "skills" / "mcp-scaffold" / "assets" / "typescript" / "README.md").read_text(encoding="utf-8")
    assert "## REST API (optional)" in readme and "GET /api/openapi.json" in readme



def _phase_map(skill: str) -> dict[str, str]:
    """Each bullet of the skill's `mcp-server` phase map, by its bold id, whitespace flattened."""
    phases = skill.split("**The `mcp-server` workflow, phase by phase:**", 1)[1].split("## ", 1)[0]
    bullets = re.findall(r"^- \*\*([a-z /-]+)\*\*(.*?)(?=^- \*\*|\Z)", phases, re.M | re.S)
    return {name: " ".join(body.split()) for name, body in bullets}


def _governed(skill: str) -> str:
    return " ".join(skill.split("## In a governed run", 1)[1].split("**The `mcp-server` workflow", 1)[0].split())


def test_skill_phase_map_names_the_split_phases_in_the_engine_order():
    """The phase ids are wicked-core's `mcp-server` preset ids (scaffold then build, two creators);
    the skill must name them in that order so a seat reads one instruction per phase."""
    phases = _phase_map(SKILL.read_text(encoding="utf-8"))
    assert list(phases) == ["scope", "source-discovery", "design", "scaffold", "build", "install-plan / install"]


def test_skill_openapi_preview_keeps_the_scaffold_target_free():
    phases = _phase_map(SKILL.read_text(encoding="utf-8"))
    assert "preview directory outside the scaffold target" in phases["source-discovery"]
    assert "only when `tools.json` is the empty template" in phases["build"]


def test_skill_scaffold_phase_writes_files_only_and_leaves_checks_to_the_floor():
    scaffold = _phase_map(SKILL.read_text(encoding="utf-8"))["scaffold"]
    assert "(when the workflow has this phase) — step 1 only" in scaffold
    assert "with `--rest` when scope recorded a REST API" in scaffold
    assert "Do not install, build, test or probe here, and skip the report's run command" in scaffold
    assert "never copy the templates by hand over existing files" in scaffold
    # the base skill's creator checks (C1) are answered by the engine's floor in this phase
    assert "The engine's creator floor runs the repository's checks at the end of this phase" in scaffold
    assert "stands in for your own checks here (`wicked-garden-governed-worker`, C1)" in scaffold
    assert "never a waiver" in scaffold
    assert "Check the generated package name, scripts, configuration and tests by reading them in place" in scaffold
    assert "Claim no check you did not run." in scaffold


def test_skill_build_phase_never_rescaffolds_and_keeps_every_check_and_the_probe():
    build = _phase_map(SKILL.read_text(encoding="utf-8"))["build"]
    assert "Do not run step 1 again" in build and "do not copy templates by hand" in build
    assert "do not regenerate a `tools.json` that already holds tools" in build
    assert "editing the files in place" in build and "keep every approved edit" in build
    # today's single build phase still scaffolds first, then follows the same order
    assert "With no **scaffold** phase (a workflow with one build phase), first scaffold (step 1;" in build
    order = ["get the dependencies", "branch A", "`npm run typecheck`", "`npm run lint`",
             "`npm test` green", "`npm run build`", "probe it (step 4)", "the probe JSON"]
    at = [build.index(step) for step in order]
    assert at == sorted(at), order


def test_skill_no_fetch_rule_is_only_for_an_offline_or_isolated_seat():
    """F2: a governed run without provisioned dependencies (studio Build a server on a host with
    network) keeps step 1's install; only an explicit offline or isolated seat never fetches."""
    skill = SKILL.read_text(encoding="utf-8")
    flat = " ".join(skill.split())
    governed = _governed(skill)
    # the standalone developer path is unchanged
    assert "absent: it refuses naming the first collision and writes nothing. Then `npm install && npm run build`." in flat
    deps = governed.split("- **Dependencies.**", 1)[1].split("- ", 1)[0]
    assert "In an **offline or isolated seat**" in deps
    # the preset's build step says "Use mounted dependencies when provided" in every run; that
    # conditional alone must not turn a host run with network access into an offline seat
    assert '"use mounted dependencies when provided" alone does not say that' in deps
    assert "never fetch anything: no `npm install`, `npm ci`, `npx` download, `pip install` or other download" in deps
    assert "stop and report the blocker by name" in deps
    assert "nothing is installed without the operator's consent" in deps
    assert "the server is installed only by the `install` phase after its consent gate (step 5)" in deps
    assert "Without an explicit offline or isolated seat, and with nothing provisioned" in deps
    assert "step 1 stands: install in the worktree (`wicked-garden-governed-worker`, C4)" in deps
    # never an unconditional ban, and never a skipped check
    assert flat.count("never fetch") == 1
    assert "you never run `npm install`" not in flat
    assert ("Offline builds still require all checks. Run `npm run typecheck`, "
            "`npm run lint`, `npm test`, `npm run build` and the probe.") in governed


def test_skill_probe_rule_names_the_build_phase_and_keeps_the_studio_rest_line():
    skill = SKILL.read_text(encoding="utf-8")
    governed = _governed(skill)
    assert "Probe it (step 4) in the phase that builds (**build**; a **scaffold** phase has nothing built to probe)" in governed
    assert "A missing probe is not done." in governed
    # studio's REST switch line is pinned byte for byte, its whole source line included
    studio_line = ('  (then build passes `--rest`; studio\'s REST switch appends exactly the line "Also expose the '
                   'tools as a REST API (mcp-scaffold --rest): HTTP routes and an OpenAPI description built from '
                   'the same tools.") and the **target directory**: the root of a near-empty repo, or a')
    assert skill.splitlines().count(studio_line) == 1
    assert skill.count("Also expose the tools as a REST API (mcp-scaffold --rest)") == 1


def _free_port() -> int:
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _rest_journey(npm: str, built: Path, out: Path) -> None:
    """The `--rest` journey (garden#1339): scaffold with --rest, build and run the project's own
    suite, then the report's run line on a free port and its two smoke calls (document, tool).
    It reuses `built`'s node_modules: the two projects differ only in mcp-server.config.json."""
    import time
    import urllib.error
    import urllib.request

    made = _scaffold_ts(out, "acme-notes", "--rest")
    assert made.returncode == 0, made.stderr
    report = json.loads(made.stdout)["rest"]
    try:
        os.symlink(built / "node_modules", out / "node_modules", target_is_directory=True)
    except OSError:
        shutil.copytree(built / "node_modules", out / "node_modules", symlinks=True)
    for step in (["run", "build"], ["test"]):
        done = subprocess.run([npm, *step], cwd=out, capture_output=True, text=True, timeout=600,
                              env={**os.environ, "ACME_NOTES_TOKEN": "dummy"})
        assert done.returncode == 0, (step, done.stdout[-4000:], done.stderr[-4000:])
    # The report's own argv and env (no shell).
    run_env, argv = report["env"], report["argv"]
    assert run_env == {"MCP_TRANSPORT": "httpStream"} and argv == ["node", str(out / "dist" / "server.js")]
    port, bearer = _free_port(), "e2e-rest-bearer"  # ggignore: a made-up local test bearer
    env = {**os.environ, **run_env, "ACME_NOTES_TOKEN": "dummy", "MCP_PORT": str(port), "MCP_SERVER_BEARER": bearer}
    child = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    openapi = report["openapi"].replace(":8080/", f":{port}/")
    auth = {"Authorization": f"Bearer {bearer}"}
    try:
        doc = None
        for _ in range(120):
            try:
                with urllib.request.urlopen(urllib.request.Request(openapi, headers=auth), timeout=5) as r:
                    doc = json.loads(r.read())
                break
            except (urllib.error.URLError, ConnectionError):
                time.sleep(0.25)
        assert doc is not None and doc["openapi"] == "3.1.0" and "/tools/echo" in doc["paths"]
        # The example tool over REST with the bearer.
        call = urllib.request.Request(openapi.replace("/openapi.json", "/tools/echo"), data=b'{"text":"hi"}',
                                      headers={**auth, "content-type": "application/json"}, method="POST")
        with urllib.request.urlopen(call, timeout=10) as r:
            assert json.loads(r.read()) == {"content": [{"type": "text", "text": "hi"}]}
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(urllib.request.Request(openapi), timeout=5)
        assert refused.value.code == 401
    finally:
        child.kill()
        child.wait(timeout=10)
    # The report's smoke, as install.py runs it: the launcher's `run scripts/mcp/rest_smoke.py ...` here is
    # the script itself (its own server, free port and throwaway bearer).
    assert report["smoke"].startswith("wicked-garden run scripts/mcp/rest_smoke.py --env ACME_NOTES_TOKEN -- node ")
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "mcp" / "rest_smoke.py"), "--env", "ACME_NOTES_TOKEN",
                           "--", "node", str(out / "dist" / "server.js")], capture_output=True, text=True, timeout=120,
                          env={**os.environ, "ACME_NOTES_TOKEN": "dummy"})
    smoke = json.loads(done.stdout)
    assert done.returncode == 0 and smoke["call"] == {"tool": "echo", "status": 400, "error": "invalid arguments"}, smoke


def test_probe_passes_only_the_named_variable_and_reports_it_by_name(tmp_path, monkeypatch):
    server = tmp_path / "needs_token.py"
    server.write_text(textwrap.dedent('''
        import json, os, sys
        if not os.environ.get("ACME_NOTES_TOKEN"):
            sys.stderr.write("ACME_NOTES_TOKEN is not set\\n")
            sys.exit(1)
        assert "OTHER_SECRET" not in os.environ
        for line in sys.stdin:
            msg = json.loads(line)
            if "id" not in msg:
                continue
            if msg["method"] == "initialize":
                result = {"protocolVersion": msg["params"]["protocolVersion"],
                          "capabilities": {"tools": {}}, "serverInfo": {"name": "t", "version": "0"}}
            else:
                result = {"tools": []}
            print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
    '''), encoding="utf-8")
    monkeypatch.setenv("OTHER_SECRET", "nope")
    monkeypatch.delenv("ACME_NOTES_TOKEN", raising=False)

    missing = subprocess.run([sys.executable, str(PROBE), "--env", "ACME_NOTES_TOKEN", "--",
                              sys.executable, str(server)], capture_output=True, text=True,
                             timeout=TIMEOUT_S)
    monkeypatch.setenv("ACME_NOTES_TOKEN", "dummy-value")
    present = subprocess.run([sys.executable, str(PROBE), "--env", "ACME_NOTES_TOKEN", "--",
                              sys.executable, str(server)], capture_output=True, text=True,
                             timeout=TIMEOUT_S)

    assert missing.returncode == 1
    assert json.loads(missing.stdout)["stderrNames"] == ["ACME_NOTES_TOKEN"]
    assert present.returncode == 0, present.stdout
    assert "dummy-value" not in present.stdout + missing.stdout


@pytest.mark.skipif(os.environ.get("WICKED_GARDEN_E2E_NPM") != "1",
                    reason="needs the npm registry: set WICKED_GARDEN_E2E_NPM=1")
def test_typescript_template_installs_builds_tests_and_probes(tmp_path):
    out = tmp_path / "acme"
    assert _scaffold_ts(out).returncode == 0
    npm = shutil.which("npm")
    for step in (["install", "--no-audit", "--no-fund"], ["run", "build"], ["run", "lint"],
                 ["test"]):
        done = subprocess.run([npm, *step], cwd=out, capture_output=True, text=True, timeout=600,
                              env={**os.environ, "ACME_NOTES_TOKEN": "dummy"})
        assert done.returncode == 0, (step, done.stdout[-4000:], done.stderr[-4000:])
    proc = subprocess.run([sys.executable, str(PROBE), "--timeout", "30", "--env", "ACME_NOTES_TOKEN", "--", "node",
                           str(out / "dist" / "server.js")], capture_output=True, text=True,
                          timeout=TIMEOUT_S, env={**os.environ, "ACME_NOTES_TOKEN": "dummy"})
    probed = json.loads(proc.stdout)
    assert probed["ok"] is True, probed
    assert {t["name"]: t["class"] for t in probed["tools"]} == {"echo": "read"}
    _rest_journey(npm, out, tmp_path / "acme-rest")  # garden#1339: scaffold --rest, build, test, run, smoke

    # Branch A (garden#1249): with a generated tools.json the BUILT server must still start and
    # list exactly the generated tools — a raw JSON Schema handed to fastmcp kills it at startup.
    (out / "tools.json").write_text(json.dumps({"tools": [GENERATED_TOOL]}), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(PROBE), "--timeout", "30", "--env", "ACME_NOTES_TOKEN", "--", "node",
                           str(out / "dist" / "server.js")], capture_output=True, text=True,
                          timeout=TIMEOUT_S * 2, env={**os.environ, "ACME_NOTES_TOKEN": "dummy"})
    probed = json.loads(proc.stdout)
    assert probed["ok"] is True, probed
    assert {t["name"]: t["class"] for t in probed["tools"]} == {"get_note": "read"}


GENERATED_TOOL = {
    "name": "get_note", "description": "Read one note", "class": "read",
    "inputSchema": {"type": "object", "properties": {"id": {"type": "string", "format": "uuid"}},
                    "required": ["id"]},
    "rest": {"method": "GET", "pathTemplate": "/notes/{id}", "pathMap": {"id": "id"}, "queryMap": {},
             "headerMap": {}, "bodyMap": None, "bodyArg": None, "argAllowlist": ["id"],
             "timeoutMs": 5000},
}


def test_typescript_generated_tools_reach_fastmcp_as_a_standard_schema(tmp_path):
    """garden#1249, pinned without npm: generated tools go through jsonSchemaAdapter (ajv is a
    direct dependency, not a hoisting accident), the example tool only stands in while
    tools.json is empty, upstream error bodies are scrubbed, and the base-URL override keeps
    the committed origin. The npm E2E above and the template's own conformance suite boot it."""
    assert _scaffold_ts(tmp_path).returncode == 0
    generated = (tmp_path / "src" / "tools" / "generated.ts").read_text(encoding="utf-8")
    assert "parameters: jsonSchemaAdapter(" in generated
    assert "t.inputSchema as unknown as ToolParameters" not in generated
    assert "upstreamError(result.status" in generated
    deps = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))["dependencies"]
    assert {"ajv", "ajv-formats"} <= set(deps)
    server = (tmp_path / "src" / "server.ts").read_text(encoding="utf-8")
    assert "if (generated === 0) registerExampleTools(server, config);" in server
    assert "committed baseUrl origin" in (tmp_path / "src" / "config.ts").read_text(encoding="utf-8")
    conformance = (tmp_path / "test" / "conformance.test.ts").read_text(encoding="utf-8")
    assert "generated tools (branch A)" in conformance



def test_tool_contract_is_available_from_the_skill():
    link = "refs/tool-contract.md"
    assert f"]({link})" in SKILL.read_text(encoding="utf-8")
    contract = (SKILL.parent / link).read_text(encoding="utf-8")
    for rule in ("defineTool", "readOnlyHint", "destructiveHint", "<SERVER>_TOKEN", "isError"):
        assert rule in contract
