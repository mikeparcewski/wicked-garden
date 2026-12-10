"""A team Postgres estate store through garden's two estate entry points (wave-4 E4).

The shim (`scripts/_estate_client.py`, the CLI every skill runs) and the Codex launcher
(`scripts/estate_mcp.mjs`) are run as real processes against a fake `wicked-estate-mcp` that
records the argv and environment it was given. Rules under test:

* WICKED_STORE_URL naming a postgres:// store is the team switch (estate's own rule after the
  operator's "WICKED_STORE_URL only" ruling); WICKED_RUNTIME is crew's auth setting and never
  reaches the estate child.
* A Postgres pin is classified once (surrounding whitespace trimmed) and that same value is
  forwarded in the child ENVIRONMENT, never in argv (a password in argv is readable via ps).
* A Postgres pin must carry `?schema=<name>`; a bare one is refused before anything connects.
* Under team, an explicit local graph pin still wins, and says so on stderr and in `mode`.
* No error path prints the URL.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SHIM = REPO / "scripts" / "_estate_client.py"
MEM = REPO / "scripts" / "mem" / "estate_memory.py"
LAUNCHER = REPO / "scripts" / "estate_mcp.mjs"
NODE = shutil.which("node")

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="shebang fakes")
needs_node = pytest.mark.skipif(NODE is None, reason="node not on PATH")

SECRET = "s3cr3t-pw-e4"  # ggignore: made-up test password, no real store
URL = f"postgres://garden:{SECRET}@db.invalid:5432/team?schema=estate_graph"  # ggignore: test value
BARE = f"postgres://garden:{SECRET}@db.invalid:5432/team"  # ggignore: test value
MEM_URL = f"postgresql://garden:{SECRET}@db.invalid/team?schema=estate_memory"  # ggignore: test value

# A fake estate binary: answers the MCP handshake and any tools/call, records what it was started
# with. E4_FAKE_MODE makes it fail the ways a real store failure would, echoing the store spec back
# (as a careless driver error would) so the redaction is tested on text that really carries it.
_FAKE = """\
import json, os, sys
rec = os.environ.get("E4_RECORD")
if rec:
    with open(rec, "a") as f:
        f.write(json.dumps({"argv": sys.argv[1:],
                            "env": {k: v for k, v in os.environ.items() if k.startswith("WICKED_")}}) + "\\n")
mode = os.environ.get("E4_FAKE_MODE", "ok")
echo = os.environ.get(os.environ.get("E4_ECHO", "WICKED_STORE_URL")) or os.environ.get("WICKED_MEMORY_DB") or ""
if sys.argv[1:2] == ["stats"]:
    print("nodes=1 edges=0 files=1")
    sys.exit(0)
if mode == "stderr_exit":
    sys.stderr.write("error: cannot connect to " + echo + ": password authentication failed\\n")
    sys.exit(1)
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    if req.get("id") is None:
        continue
    if req.get("method") == "initialize":
        out = {"serverInfo": {"name": "wicked-estate"}, "protocolVersion": "2024-11-05", "capabilities": {}}
        resp = {"jsonrpc": "2.0", "id": req["id"], "result": out}
    elif mode == "rpc_error":
        resp = {"jsonrpc": "2.0", "id": req["id"], "error": {"code": -32000, "message": "store " + echo + " refused"}}
    elif mode == "tool_error":
        resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"isError": True, "content": [
            {"type": "text", "text": "store open failed for " + echo},
            {"type": "text", "text": "STALENESS: " + echo.replace("://", ":/")}]}}
    elif mode == "unresolved":
        resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"isError": False, "content": [
            {"type": "text", "text": json.dumps({"resolved": False, "matches": []})}]}}
    else:
        resp = {"jsonrpc": "2.0", "id": req["id"], "result": {"isError": False, "content": [
            {"type": "text", "text": json.dumps({"matches": [], "total": 0})}]}}
    sys.stdout.write(json.dumps(resp) + "\\n")
    sys.stdout.flush()
"""


@pytest.fixture()
def rig(tmp_path):
    """A clean env (no WICKED_* from the developer's shell) with the fake binary pinned."""
    fake = tmp_path / "bin" / "wicked-estate-mcp"
    fake.parent.mkdir()
    fake.write_text(f"#!{sys.executable}\n" + _FAKE)
    fake.chmod(0o755)
    record = tmp_path / "record.ndjson"
    work = tmp_path / "work"
    work.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("WICKED_") and k != "CLAUDE_PLUGIN_ROOT"}
    env.update({
        "WICKED_ESTATE_MCP_BIN": str(fake), "WICKED_ESTATE_BIN": str(fake), "E4_RECORD": str(record),
        "WICKED_HOME": str(tmp_path / "home"), "WICKED_BUS_DISABLED": "1",
        # crew's auth runtime, as a crew seat inherits it: it must never reach estate.
        "WICKED_RUNTIME": "team",
    })

    class Rig:
        pass

    r = Rig()
    r.env, r.record, r.work, r.tmp = env, record, work, tmp_path

    def spawns():
        if not record.exists():
            return []
        return [json.loads(line) for line in record.read_text().splitlines() if line.strip()]

    r.spawns = spawns
    return r


def _shim(rig, argv, extra=None, script=SHIM):
    env = {**rig.env, **(extra or {})}
    res = subprocess.run([sys.executable, str(script), *argv], env=env, cwd=str(rig.work),
                         capture_output=True, text=True, timeout=60)
    out = res.stdout.strip().splitlines()
    return res.returncode, (json.loads(out[-1]) if out else None), res.stdout + res.stderr


def _launch(rig, argv, extra=None):
    env = {**rig.env, **(extra or {})}
    return subprocess.run([NODE, str(LAUNCHER), *argv], env=env, cwd=str(rig.work), input="",
                          capture_output=True, text=True, timeout=60)


def _assert_pg_child(spawn, url=URL):
    joined = "\0".join(spawn["argv"])
    assert "postgres" not in joined.lower() and SECRET not in joined, spawn["argv"]
    assert "--db" not in spawn["argv"], spawn["argv"]
    assert spawn["env"].get("WICKED_STORE_URL") == url
    # Legacy pin, identical value (crew#2124 parity): current estate refuses PG loudly with it
    # instead of silently serving a local default.
    assert spawn["env"].get("WICKED_ESTATE_DB") == url
    assert "WICKED_RUNTIME" not in spawn["env"]


def _assert_no_leak(text):
    # Neither the password nor any other part of the configured URL (user, host, database).
    for part in (SECRET, "garden:", "db.invalid", "/team"):
        assert part not in text, (part, text)


SEARCH = ["--readonly", "call", json.dumps({"tool": "SearchEntity", "arguments": {"query": "x"}})]


# ── PG pin forwarded in env, absent from argv ────────────────────────────────

@posix_only
@pytest.mark.parametrize("persistent", ["0", "1"])
@pytest.mark.parametrize("how", ["team-url", "estate-db", "db-flag"])
def test_pg_graph_pin_goes_to_the_child_env_never_argv(rig, persistent, how):
    extra = {"WICKED_ESTATE_PERSISTENT": persistent}
    argv = list(SEARCH)
    if how == "team-url":
        extra["WICKED_STORE_URL"] = URL
    elif how == "estate-db":
        extra["WICKED_ESTATE_DB"] = URL
    else:
        argv = ["--db", URL, *argv]
    code, out, text = _shim(rig, argv, extra)
    assert code == 0 and out.get("result") == {"matches": [], "total": 0}, text
    spawns = rig.spawns()
    assert spawns, text
    for spawn in spawns:
        _assert_pg_child(spawn)


@posix_only
def test_team_url_wins_over_the_cwd_default_graph(rig):
    """Under team, ./.wicked-estate/graph.db is NOT an explicit pin: serving it would be silently local."""
    (rig.work / ".wicked-estate").mkdir()
    (rig.work / ".wicked-estate" / "graph.db").write_bytes(b"")
    code, out, text = _shim(rig, SEARCH, {"WICKED_STORE_URL": URL, "WICKED_ESTATE_PERSISTENT": "0"})
    assert code == 0, text
    _assert_pg_child(rig.spawns()[0])


@posix_only
def test_stats_cli_gets_the_pg_store_in_env_only(rig):
    code, out, text = _shim(rig, ["stats"], {"WICKED_STORE_URL": URL})
    assert code == 0 and out == {"nodes": 1, "edges": 0, "files": 1}, text
    (spawn,) = rig.spawns()
    assert spawn["argv"] == ["stats"]
    _assert_pg_child(spawn)


@posix_only
def test_governed_unit_counts_the_team_url_as_a_pinned_store(rig):
    del rig.env["WICKED_HOME"]  # the team URL must be the ONLY pin
    code, out, text = _shim(rig, SEARCH, {"WICKED_STORE_URL": URL, "WICKED_RUN_ID": "r1",
                                          "WICKED_ESTATE_PERSISTENT": "0"})
    assert code == 0 and "result" in out, text
    spawn = rig.spawns()[0]
    assert spawn["argv"] == ["--readonly"]
    _assert_pg_child(spawn)


@needs_node
@posix_only
@pytest.mark.parametrize("how", ["team-url", "estate-db", "db-flag", "db-eq-flag"])
def test_launcher_forwards_a_pg_pin_in_env_never_argv(rig, how):
    extra, argv = {}, []
    if how == "team-url":
        extra["WICKED_STORE_URL"] = URL
    elif how == "estate-db":
        extra["WICKED_ESTATE_DB"] = URL
    elif how == "db-flag":
        argv = ["--db", URL]
    else:
        argv = [f"--db={URL}"]
    res = _launch(rig, argv, extra)
    assert res.returncode == 0, res.stderr
    (spawn,) = rig.spawns()
    _assert_pg_child(spawn)
    _assert_no_leak(res.stderr)


@needs_node
@posix_only
def test_launcher_governed_unit_pinned_only_by_the_team_url(rig):
    del rig.env["WICKED_HOME"]
    res = _launch(rig, [], {"WICKED_STORE_URL": URL, "WICKED_RUN_ID": "r1"})
    assert res.returncode == 0, res.stderr
    (spawn,) = rig.spawns()
    assert spawn["argv"] == ["--readonly"]
    _assert_pg_child(spawn)
    res = _launch(rig, [], {"WICKED_RUN_ID": "r1"})  # control: nothing pinned is still refused
    assert res.returncode == 1 and "no estate store is pinned" in res.stderr


@needs_node
@posix_only
def test_codex_manifest_forwards_the_team_store_url(rig):
    """Codex drops any variable mcp.json does not name; the team switch must survive that filter."""
    server = json.loads((REPO / ".codex-plugin" / "mcp.json").read_text())["mcpServers"]["wicked-estate"]
    assert "WICKED_STORE_URL" in server["env_vars"]
    assert "WICKED_RUNTIME" not in server["env_vars"]  # crew's auth setting, not a store selector
    child = {k: v for k, v in {**rig.env, "WICKED_STORE_URL": URL}.items()
             if k in server["env_vars"] or k in ("PATH", "HOME", "E4_RECORD")}
    res = subprocess.run([NODE, str(LAUNCHER)], env=child, cwd=str(rig.work), input="",
                         capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    _assert_pg_child(rig.spawns()[0])


# ── whitespace-padded PG pins: classified once, forwarded normalised ────────

PADS = [f"  {URL}", f"{URL}  ", f"\t {URL}\n", f"\n{URL} \t"]
PAD_IDS = ["lead", "trail", "tab-nl", "nl-tab"]


@posix_only
@pytest.mark.parametrize("padded", PADS, ids=PAD_IDS)
@pytest.mark.parametrize("var", ["WICKED_STORE_URL", "WICKED_ESTATE_DB"])
def test_padded_pg_graph_pin_is_trimmed_and_forwarded(rig, padded, var):
    (rig.work / ".wicked-estate").mkdir()
    (rig.work / ".wicked-estate" / "graph.db").write_bytes(b"")  # must not win under team
    code, out, text = _shim(rig, SEARCH, {var: padded, "WICKED_ESTATE_PERSISTENT": "0"})
    assert code == 0 and "result" in out, text
    _assert_pg_child(rig.spawns()[0])
    code, mode, text = _shim(rig, ["mode"], {var: padded})
    assert mode["graph_refusal"] is None and mode["store_problem"] is None, mode
    _assert_no_leak(text)


@posix_only
@pytest.mark.parametrize("padded", PADS, ids=PAD_IDS)
def test_padded_pg_memory_pin_is_trimmed_and_forwarded(rig, padded):
    code, out, text = _shim(rig, ["recall", json.dumps({"query": "x"})],
                            {"WICKED_MEMORY_DB": padded, "WICKED_ESTATE_PERSISTENT": "0"})
    assert code == 0, text
    (spawn,) = rig.spawns()
    assert spawn["env"]["WICKED_MEMORY_DB"] == URL
    assert "postgres" not in "\0".join(spawn["argv"]).lower()


@needs_node
@posix_only
@pytest.mark.parametrize("padded", PADS, ids=PAD_IDS)
@pytest.mark.parametrize("how", ["WICKED_STORE_URL", "WICKED_ESTATE_DB", "--db", "WICKED_MEMORY_DB"])
def test_launcher_trims_a_padded_pg_pin(rig, padded, how):
    extra, argv = {}, []
    if how == "--db":
        argv = ["--db", padded]
    else:
        extra[how] = padded
    res = _launch(rig, argv, extra)
    assert res.returncode == 0, res.stderr
    (spawn,) = rig.spawns()
    if how == "WICKED_MEMORY_DB":
        assert spawn["env"]["WICKED_MEMORY_DB"] == URL
        assert "postgres" not in "\0".join(spawn["argv"]).lower()
    else:
        _assert_pg_child(spawn)


@posix_only
def test_local_filename_whitespace_is_preserved(rig):
    """Only Postgres pins are trimmed; a local filename's bytes are significant (crew parity)."""
    graph = rig.work / " graph.db"
    graph.write_bytes(b"")
    code, out, text = _shim(rig, SEARCH, {"WICKED_ESTATE_DB": " graph.db", "WICKED_ESTATE_PERSISTENT": "0"})
    assert code == 0, text
    (spawn,) = rig.spawns()
    assert spawn["argv"][-2:] == ["--db", " graph.db"]


# ── bare (schema-less) and malformed PG URLs are refused before connecting ──

BAD = [
    ("bare", BARE, "?schema="),
    ("blank-schema", BARE + "?schema=", "?schema="),
    ("keyless-schema", BARE + "?schema", "?schema="),
    ("space-schema", BARE + "?sslmode=disable&schema=%20", "?schema="),
    ("uppercase", URL.replace("postgres://", "POSTGRES://"), "lowercase"),
    ("fragment", URL + "#x", "fragment"),
]


@posix_only
@pytest.mark.parametrize("name,spec,why", BAD, ids=[b[0] for b in BAD])
@pytest.mark.parametrize("var", ["WICKED_STORE_URL", "WICKED_ESTATE_DB", "--db", "WICKED_MEMORY_DB",
                                 "WICKED_KNOWLEDGE_DB", "WICKED_XEDGE_DB"])
def test_shim_refuses_a_bad_pg_pin_before_spawning(rig, name, spec, why, var):
    extra, argv = {"WICKED_ESTATE_PERSISTENT": "0"}, list(SEARCH)
    if var == "--db":
        argv = ["--db", spec, *argv]
    else:
        extra[var] = spec
    if var.startswith("WICKED_") and var not in ("WICKED_STORE_URL", "WICKED_ESTATE_DB"):
        graph = rig.work / "g.db"
        graph.write_bytes(b"")
        extra["WICKED_ESTATE_DB"] = str(graph)
    code, out, text = _shim(rig, argv, extra)
    assert code == 1 and out["ok"] is False and why in out["reason"], text
    assert (var if var != "--db" else "--db") in out["reason"]
    assert rig.spawns() == []  # nothing connected
    _assert_no_leak(text)
    code, mode, text = _shim(rig, (["--db", spec] if var == "--db" else []) + ["mode"], extra)
    assert code == 0 and why in mode["store_problem"], mode
    _assert_no_leak(text)


@needs_node
@posix_only
@pytest.mark.parametrize("name,spec,why", BAD, ids=[b[0] for b in BAD])
@pytest.mark.parametrize("var", ["WICKED_STORE_URL", "WICKED_ESTATE_DB", "--db", "WICKED_MEMORY_DB"])
def test_launcher_refuses_a_bad_pg_pin_before_spawning(rig, name, spec, why, var):
    extra, argv = {}, []
    if var == "--db":
        argv = ["--db", spec]
    else:
        extra[var] = spec
    res = _launch(rig, argv, extra)
    assert res.returncode == 1, res.stderr
    assert why in json.loads(res.stderr.strip().splitlines()[-1])["reason"]
    assert rig.spawns() == []
    _assert_no_leak(res.stdout + res.stderr)


@posix_only
def test_python_api_refuses_a_bare_pg_pin_with_a_named_failure(rig):
    code = ("import json,sys; sys.path.insert(0, sys.argv[1]); import _estate_client as c\n"
            "r = c.call('memory.recall', {'query': 'x'})\n"
            "print(json.dumps({'r': r, 'f': c.last_failure(), 'h': c.health(), 's': c.stats()}))")
    res = subprocess.run([sys.executable, "-c", code, str(REPO / "scripts")], cwd=str(rig.work),
                         env={**rig.env, "WICKED_STORE_URL": BARE}, capture_output=True, text=True, timeout=60)
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["r"] is None and out["f"]["kind"] == "refused" and "?schema=" in out["f"]["reason"]
    assert out["h"] is False and out["s"] is None
    assert rig.spawns() == []
    _assert_no_leak(res.stdout + res.stderr)


# ── an explicit local pin under team still wins, and warns ──────────────────

@posix_only
@pytest.mark.parametrize("how", ["estate-db", "db-flag"])
def test_local_pin_under_team_wins_and_warns(rig, how):
    graph = rig.work / "local.db"
    graph.write_bytes(b"")
    extra, argv = {"WICKED_STORE_URL": URL, "WICKED_ESTATE_PERSISTENT": "0"}, list(SEARCH)
    if how == "estate-db":
        extra["WICKED_ESTATE_DB"] = str(graph)
    else:
        argv = ["--db", str(graph), *argv]
    code, out, text = _shim(rig, argv, extra)
    assert code == 0 and "result" in out, text
    assert "warning: WICKED_STORE_URL names a team Postgres store" in text and "local store" in text
    (spawn,) = rig.spawns()
    assert spawn["argv"][-2:] == ["--db", str(graph)]
    assert "WICKED_STORE_URL" not in spawn["env"] and "WICKED_RUNTIME" not in spawn["env"]
    code, mode, text = _shim(rig, (["--db", str(graph)] if how == "db-flag" else []) + ["mode"], extra)
    assert mode["store_warning"] and "local" in mode["store_warning"], mode
    _assert_no_leak(text)
    # The memory health surface says it too.
    code, health, text = _shim(rig, ["health"], {**extra, "WICKED_ESTATE_DB": str(graph)}, script=MEM)
    assert health.get("store_warning") and "local" in health["store_warning"], health
    _assert_no_leak(text)


@posix_only
def test_no_warning_without_team_or_with_the_team_graph(rig):
    graph = rig.work / "local.db"
    graph.write_bytes(b"")
    for extra in ({"WICKED_ESTATE_DB": str(graph)}, {"WICKED_STORE_URL": URL}):
        code, mode, text = _shim(rig, ["mode"], extra)
        assert mode["store_warning"] is None and "warning:" not in text, (extra, mode)


@needs_node
@posix_only
@pytest.mark.parametrize("how", ["estate-db", "db-flag"])
def test_launcher_local_pin_under_team_wins_and_warns(rig, how):
    graph = rig.work / "local.db"
    extra, argv = {"WICKED_STORE_URL": URL}, []
    if how == "estate-db":
        extra["WICKED_ESTATE_DB"] = str(graph)
    else:
        argv = ["--db", str(graph)]
    res = _launch(rig, argv, extra)
    assert res.returncode == 0, res.stderr
    assert "warning: WICKED_STORE_URL names a team Postgres store" in res.stderr and "local store" in res.stderr
    (spawn,) = rig.spawns()
    assert "WICKED_STORE_URL" not in spawn["env"] and "WICKED_RUNTIME" not in spawn["env"]
    assert spawn["env"]["WICKED_ESTATE_DB"] == str(graph)
    if how == "db-flag":
        assert spawn["argv"][-2:] == ["--db", str(graph)]
    _assert_no_leak(res.stderr)


# ── redaction over every error path ─────────────────────────────────────────

@posix_only
@pytest.mark.parametrize("mode", ["stderr_exit", "rpc_error", "tool_error"])
@pytest.mark.parametrize("persistent", ["0", "1"])
@pytest.mark.parametrize("argv", [
    SEARCH,
    ["--readonly", "search", json.dumps({"name": "x"})],
    ["--readonly", "context", json.dumps({"query": "x"})],
    ["recall", json.dumps({"query": "x"})],
    ["health"],
])
def test_no_error_path_prints_the_store_url(rig, mode, persistent, argv):
    extra = {"WICKED_STORE_URL": f"  {URL} ", "WICKED_MEMORY_DB": MEM_URL, "E4_FAKE_MODE": mode,
             "WICKED_ESTATE_PERSISTENT": persistent}
    code, out, text = _shim(rig, argv, extra)
    assert out is not None, text
    _assert_no_leak(text)


@posix_only
@pytest.mark.parametrize("mode", ["stderr_exit", "rpc_error", "tool_error"])
@pytest.mark.parametrize("action", ["health", "recall", "review"])
def test_memory_cli_error_paths_never_print_the_store_url(rig, mode, action):
    args = [action] + ([json.dumps({"query": "x"})] if action == "recall" else [])
    code, out, text = _shim(rig, args, {"WICKED_STORE_URL": URL, "WICKED_MEMORY_DB": URL,
                                        "E4_FAKE_MODE": mode, "WICKED_ESTATE_PERSISTENT": "0"}, script=MEM)
    _assert_no_leak(text)


@posix_only
def test_spawn_failure_and_mode_never_print_the_store_url(rig, tmp_path):
    broken = tmp_path / "not-exec"
    broken.write_text("x")
    for extra in ({"WICKED_ESTATE_MCP_BIN": str(broken)}, {}):
        code, out, text = _shim(rig, SEARCH, {"WICKED_STORE_URL": URL, "WICKED_ESTATE_PERSISTENT": "0", **extra})
        _assert_no_leak(text)
    code, mode, text = _shim(rig, ["mode"], {"WICKED_STORE_URL": URL})
    assert "Postgres" in mode["db"] and "WICKED_STORE_URL" in mode["db"], mode
    _assert_no_leak(text)
    code, mode, text = _shim(rig, ["--db", URL, "mode"], {})
    assert "Postgres" in mode["graph"], mode
    _assert_no_leak(text)


@needs_node
@posix_only
def test_launcher_spawn_failure_never_prints_the_store_url(rig, tmp_path):
    broken = tmp_path / "not-exec"
    broken.write_text("x")
    res = _launch(rig, ["--db", URL], {"WICKED_ESTATE_MCP_BIN": str(broken)})
    assert res.returncode == 1
    _assert_no_leak(res.stdout + res.stderr)


def test_patch_graph_note_never_prints_a_pg_store():
    """`patch.py` reads a local SQLite graph; a Postgres WICKED_ESTATE_DB is named, not echoed."""
    sys.path.insert(0, str(REPO / "scripts" / "engineering" / "patch"))
    sys.path.insert(0, str(REPO / "scripts"))
    import estate_db  # noqa: E402

    for spec in (URL, f" {URL} "):
        note = estate_db.no_graph_note(estate_db.resolve_estate_db(spec))
        assert note and "Postgres" in note, note
        _assert_no_leak(note)


# ── R-A fold: the paths the cross-model review found ────────────────────────

@posix_only
def test_unresolved_diagnostic_names_the_team_store_without_its_url(rig):
    code, out, text = _shim(rig, SEARCH, {"WICKED_STORE_URL": URL, "E4_FAKE_MODE": "unresolved",
                                          "WICKED_ESTATE_PERSISTENT": "0"})
    assert any(d.startswith("UNRESOLVED:") and "Postgres (WICKED_STORE_URL)" in d for d in out["diagnostics"]), out
    _assert_no_leak(text)


@posix_only
@pytest.mark.parametrize("mode", ["rpc_error", "tool_error"])
@pytest.mark.parametrize("argv,script", [
    (["propose", json.dumps({"kind_type": "memory", "payload": {"content": "x"}, "facets": {"project": "p"}})], SHIM),
    (["propose", json.dumps({"content": "Always pin the team store schema, because a bare URL is refused before connect.", "scope": "p"})], MEM),
    (["ingest", json.dumps({"title": "t", "chunks": ["a"], "scope": "p"})], MEM),
], ids=["shim-propose", "mem-propose", "mem-ingest"])
def test_failure_envelopes_handed_on_as_reasons_are_redacted(rig, mode, argv, script):
    code, out, text = _shim(rig, argv, {"WICKED_STORE_URL": URL, "WICKED_MEMORY_DB": MEM_URL,
                                        "E4_FAKE_MODE": mode, "WICKED_ESTATE_PERSISTENT": "0"}, script=script)
    assert out is not None and rig.spawns(), text
    _assert_no_leak(text)


OVERLAP_TEAM = "postgres://db.invalid/team?schema=g"  # ggignore: test value, no credential
OVERLAP_MEM = f"{OVERLAP_TEAM}_memory&password={SECRET}"  # ggignore: test value


@posix_only
def test_overlapping_configured_urls_redact_longest_first(rig):
    """A configured URL that prefixes another must not leave the longer one's password behind."""
    code, out, text = _shim(rig, SEARCH, {"WICKED_STORE_URL": OVERLAP_TEAM, "WICKED_MEMORY_DB": OVERLAP_MEM,
                                          "E4_ECHO": "WICKED_MEMORY_DB", "E4_FAKE_MODE": "tool_error",
                                          "WICKED_ESTATE_PERSISTENT": "0"})
    assert SECRET not in text and "_memory" not in text, text


@needs_node
def test_launcher_redaction_is_longest_first_and_covers_db_args():
    js = (f"import({json.dumps(LAUNCHER.as_uri())}).then(m=>process.stdout.write(JSON.stringify(["
          f"m.redactPostgres({json.dumps('x ' + OVERLAP_MEM + ' y')}, "
          f"{json.dumps({'WICKED_STORE_URL': OVERLAP_TEAM, 'WICKED_MEMORY_DB': OVERLAP_MEM})}),"
          f"m.redactPostgres({json.dumps('bad ' + URL.replace('s3cr3t', 's3 cr3t'))}, {{}}, "
          f"[{json.dumps(URL.replace('s3cr3t', 's3 cr3t'))}])])))")
    out = json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert out == ["x [configured Postgres store] y", "bad [configured Postgres store]"], out


@needs_node
@posix_only
def test_launcher_not_found_line_redacts_tried(rig, tmp_path):
    """The not-found diagnostic lists what it tried, the override included: redacted whole."""
    res = _launch(rig, ["--db", URL], {"WICKED_ESTATE_MCP_BIN": URL, "PATH": str(Path(NODE).parent),
                                       "HOME": str(tmp_path / "nohome")})
    assert res.returncode == 1 and "not found" in res.stderr, res.stderr
    _assert_no_leak(res.stdout + res.stderr)


@needs_node
def test_launcher_matches_store_variables_case_insensitively():
    """Windows env names are case-insensitive: a lower-case spelling is still classified and dropped."""
    env = {"wicked_memory_db": f"  {URL} ", "wicked_runtime": "team", "Wicked_Store_Url": URL}
    js = (f"import({json.dumps(LAUNCHER.as_uri())}).then(m=>process.stdout.write("
          f"JSON.stringify(m.estateArgv([], {json.dumps(env)}))))")
    plan = json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert plan["env"]["wicked_memory_db"] == URL
    assert not any(k.upper() in ("WICKED_RUNTIME",) for k in plan["env"])
    assert plan["env"]["WICKED_STORE_URL"] == URL and plan["env"]["WICKED_ESTATE_DB"] == URL
    assert "postgres" not in "\0".join(plan["argv"])
    bad = {"wicked_knowledge_db": BARE}
    js = js.replace(json.dumps(env), json.dumps(bad))
    plan = json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=60, check=True).stdout)
    assert "WICKED_KNOWLEDGE_DB" in plan["refusal"] and "?schema=" in plan["refusal"]


@posix_only
def test_python_health_and_stats_warn_on_a_local_pin_under_team(rig):
    graph = rig.work / "local.db"
    graph.write_bytes(b"")
    code = ("import json,sys; sys.path.insert(0, sys.argv[1]); import _estate_client as c\n"
            "print(json.dumps({'h': c.health(), 's': c.stats()}))")
    res = subprocess.run([sys.executable, "-c", code, str(REPO / "scripts")], cwd=str(rig.work),
                         env={**rig.env, "WICKED_STORE_URL": URL, "WICKED_ESTATE_DB": str(graph)},
                         capture_output=True, text=True, timeout=60)
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["h"] is True and out["s"] == {"nodes": 1, "edges": 0, "files": 1}, res.stderr
    assert res.stderr.count("warning: WICKED_STORE_URL names a team Postgres store") == 1, res.stderr
    _assert_no_leak(res.stderr)


@posix_only
def test_a_bad_local_pin_does_not_block_a_broker_answered_tool(rig):
    """CLI/API parity: rules.recall in a governed unit goes to crew's broker, which opens no local store,
    so an unused bad local pin does not refuse it; a locally served action is refused (exit 1)."""
    graph = rig.work / "g.db"
    graph.write_bytes(b"")
    extra = {"WICKED_RUN_ID": "r1", "WICKED_CREW_URL": "http://127.0.0.1:9", "WICKED_MCP_TOKEN": "t",
             "WICKED_ESTATE_DB": str(graph), "WICKED_MEMORY_DB": BARE, "WICKED_ESTATE_PERSISTENT": "0"}
    code, out, text = _shim(rig, ["call", json.dumps({"tool": "rules.recall", "arguments": {}})], extra)
    assert code != 1 or "?schema=" not in json.dumps(out), text
    assert rig.spawns() == []
    _assert_no_leak(text)
    for argv in (SEARCH, ["health"], ["stats"]):
        code, out, text = _shim(rig, argv, extra)
        assert code == 1 and "?schema=" in out["reason"], (argv, text)
    assert rig.spawns() == []


def _patch_estate_db(monkeypatch, env):
    for key in ("WICKED_STORE_URL", "WICKED_ESTATE_DB"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    sys.path.insert(0, str(REPO / "scripts" / "engineering" / "patch"))
    sys.path.insert(0, str(REPO / "scripts"))
    import estate_db  # noqa: E402
    return estate_db


def test_patch_tool_never_uses_a_conventional_local_graph_under_team(monkeypatch, tmp_path, capsys):
    estate_db = _patch_estate_db(monkeypatch, {"WICKED_STORE_URL": URL})
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / ".codegraph" / "estate.db").write_bytes(b"")
    note = estate_db.no_graph_note(estate_db.resolve_estate_db(None))
    assert note and "Postgres" in note, note
    _assert_no_leak(note)
    local = tmp_path / ".codegraph" / "estate.db"
    assert estate_db.resolve_estate_db(str(local)) == local
    assert "warning: WICKED_STORE_URL names a team Postgres store" in capsys.readouterr().err


@pytest.mark.parametrize("password", ["p w", 'p"w', "p<w>", "p\\w"])
def test_patch_tool_never_echoes_a_pg_spec(monkeypatch, tmp_path, password):
    """Whatever the password holds, and whichever way Path() mangles the `//` (posix or Windows)."""
    from pathlib import PureWindowsPath
    estate_db = _patch_estate_db(monkeypatch, {})
    spec = f"postgres://garden:{password}{SECRET}@db.invalid/team?schema=g"  # ggignore: test value
    for shaped in (estate_db.resolve_estate_db(spec), PureWindowsPath(spec)):
        note = estate_db.no_graph_note(shaped)
        assert note and "Postgres" in note, note
        _assert_no_leak(note)
    with pytest.raises(FileNotFoundError) as err:
        estate_db.build_patch_db(estate_db.resolve_estate_db(spec), tmp_path / "out.db")
    _assert_no_leak(str(err.value))
