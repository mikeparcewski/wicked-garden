"""tests/test_estate_client.py — the estate reach-shim contract.

Pins the seam that lets garden's Python hooks reach wicked-estate's **stdio**
MCP binary (there is no HTTP port — this is the estate analogue of
the retired `test_brain_port.py`). Three layers:

  * Hermetic unit tests (always run): binary/DB resolution, fail-open on an
    unreachable estate, envelope unwrapping, the transport seam, and the
    persistent broker — proving set_dispatch() is a true drop-in, the broker is
    thread-safe, and the degrade/reconnect policy is enforced.

  * A live round-trip smoke test (``slow``, skipped when estate binaries are
    absent): indexes a tiny fixture with ``wicked-estate index``, then drives a
    real ``wicked-estate-mcp`` through the shim and asserts a SearchEntity call
    returns the known symbol.

  * A transport benchmark (``slow``): measures spawn-per-call vs persistent
    broker p50/p95 over 20 sequential health() calls and asserts the broker is
    materially faster.
"""

import json
import subprocess
import sys
import textwrap
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import pytest

import _estate_client


@pytest.fixture(autouse=True)
def _restore_dispatch():
    """Save/restore the transport seam so a swap in one test cannot leak."""
    original = _estate_client._active_dispatch
    yield
    _estate_client.set_dispatch(original)


@pytest.fixture()
def pinned_graph(monkeypatch):
    """Transport tests use an explicit graph so graph refusal cannot mask their subject."""
    monkeypatch.setenv("WICKED_ESTATE_DB", ":memory:")


@pytest.fixture()
def project_scope_workspace(tmp_path, monkeypatch):
    """Give scope tests a deterministic cwd outside any checkout or configured scope."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.chdir(workspace)
    monkeypatch.delenv("WICKED_ESTATE_MEMORY_SCOPE", raising=False)
    monkeypatch.setattr(_estate_client, "checkout_root", lambda: None)
    return workspace


def test_project_scope_outside_checkout_uses_run_project(monkeypatch, project_scope_workspace):
    monkeypatch.setenv("WICKED_RUN_PROJECT", "p1")
    assert _estate_client.project_scope() == "project:p1"


@pytest.mark.parametrize("project", ["", "   "])
def test_project_scope_blank_run_project_uses_cwd(monkeypatch, project_scope_workspace, project):
    monkeypatch.setenv("WICKED_RUN_PROJECT", project)
    assert _estate_client.project_scope() == "project:workspace"


def test_project_scope_checkout_wins_over_run_project(monkeypatch, project_scope_workspace):
    checkout = project_scope_workspace / "tiny-math"
    monkeypatch.setattr(_estate_client, "checkout_root", lambda: checkout)
    monkeypatch.setenv("WICKED_RUN_PROJECT", "p1")
    assert _estate_client.project_scope() == "project:tiny-math"


def test_project_scope_explicit_scope_wins(monkeypatch, project_scope_workspace):
    monkeypatch.setattr(_estate_client, "checkout_root", lambda: project_scope_workspace / "tiny-math")
    monkeypatch.setenv("WICKED_RUN_PROJECT", "p1")
    monkeypatch.setenv("WICKED_ESTATE_MEMORY_SCOPE", "project:configured")
    assert _estate_client.project_scope() == "project:configured"


# ── minimal fake MCP server (used in broker integration tests) ────────────────
# Written to a tempfile and invoked via sys.executable so it runs on any OS
# that has Python — no shebang dependency, no chmod required on Windows.

_FAKE_MCP_SRC = textwrap.dedent("""\
    import sys, json
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        if req.get("id") is None:
            continue  # notification — no response
        rid = req["id"]
        method = req.get("method", "")
        if method == "initialize":
            resp = {
                "jsonrpc": "2.0", "id": rid,
                "result": {
                    "serverInfo": {"name": "wicked-estate"},
                    "protocolVersion": "2024-11-05",
                    "capabilities": {}
                }
            }
        else:
            resp = {
                "jsonrpc": "2.0", "id": rid,
                "result": {"content": [{"type": "text", "text": "{}"}], "isError": False}
            }
        sys.stdout.write(json.dumps(resp) + "\\n")
        sys.stdout.flush()
""")


@pytest.fixture()
def fake_mcp_bin(tmp_path, monkeypatch):
    """Write _FAKE_MCP_SRC to a temp file, point WICKED_ESTATE_MCP_BIN at it.

    Uses sys.executable so it works cross-platform without a Unix shebang.
    resolve_mcp_bin() is monkeypatched to return the launcher command so the
    broker spawns [sys.executable, script_path] rather than [binary_path].

    Returns: the path to the script (the Popen argv is patched separately).
    """
    script = tmp_path / "fake_estate_mcp.py"
    script.write_text(_FAKE_MCP_SRC)
    exe = sys.executable
    script_str = str(script)

    def _patched_resolve():
        return exe

    # We also need Popen to use [exe, script] not just [exe].
    # Patch subprocess.Popen inside the broker's _start() so it gets the script.
    original_popen = subprocess.Popen

    def _patched_popen(argv, **kwargs):
        # Inject the script path after the Python executable.
        if argv and argv[0] == exe:
            argv = [exe, script_str] + list(argv[1:])
        return original_popen(argv, **kwargs)

    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", _patched_resolve)
    monkeypatch.setattr(_estate_client.subprocess, "Popen", _patched_popen)
    return script_str


# ─────────────────────────────────────────────────────────────────────────────
# Resolution
# ─────────────────────────────────────────────────────────────────────────────

def test_resolve_db_prefers_env(monkeypatch):
    monkeypatch.setenv("WICKED_ESTATE_DB", "/tmp/whatever/graph.db")
    assert _estate_client.resolve_db() == "/tmp/whatever/graph.db"


def test_resolve_db_none_when_absent(tmp_path, monkeypatch):
    monkeypatch.delenv("WICKED_ESTATE_DB", raising=False)
    monkeypatch.chdir(tmp_path)  # no .wicked-estate/graph.db here
    assert _estate_client.resolve_db() is None


def test_resolve_mcp_bin_env_override(tmp_path, monkeypatch):
    fake = tmp_path / "wicked-estate-mcp"
    fake.write_text("#!/bin/sh\n")
    monkeypatch.setenv("WICKED_ESTATE_MCP_BIN", str(fake))
    assert _estate_client.resolve_mcp_bin() == str(fake)


# ─────────────────────────────────────────────────────────────────────────────
# Fail-open — an unreachable estate must degrade, never raise
# ─────────────────────────────────────────────────────────────────────────────

def test_fail_open_when_transport_dead(monkeypatch, pinned_graph):
    """Graph consumers report unavailability; low-level and memory calls stay fail-open."""
    _estate_client.set_dispatch(lambda requests, *, db, timeout: {})
    assert _estate_client.health() is False
    with pytest.raises(_estate_client.EstateUnavailable, match="estate did not start"):
        _estate_client.search("anything")
    assert _estate_client.recall("anything") == []
    assert _estate_client.knowledge_recall("anything") is None
    assert _estate_client.call("SearchEntity", {"name": "x"}) is None
    assert _estate_client.list_tools() == []


def test_fail_open_when_bin_missing(tmp_path, monkeypatch, pinned_graph):
    """No binary anywhere → real _dispatch returns {}, health False, no raise."""
    monkeypatch.setenv("WICKED_ESTATE_MCP_BIN", "")
    monkeypatch.setenv("WICKED_ESTATE_BIN", "")
    monkeypatch.setattr(_estate_client, "_which_or_local", lambda name: None)
    assert _estate_client.health() is False
    with pytest.raises(_estate_client.EstateUnavailable, match="estate did not start"):
        _estate_client.search("x")
    assert _estate_client.last_failure()["kind"] == "unavailable"
    assert "estate did not start" in _estate_client.last_failure()["reason"]
    assert _estate_client.stats() is None


def test_fail_open_when_server_dies_mid_batch(monkeypatch):
    """Non-zero exit → {} even if valid JSON-RPC lines landed on stdout.

    Pins the fail-open contract's 'non-zero exit' clause: a server that dies
    mid-batch may have emitted a partial response set; treating it as success
    would hand callers a half-round-trip. (A clean stdin-EOF shutdown exits 0.)
    """
    init_resp = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "result": {"serverInfo": {"name": "wicked-estate"}}}
    )

    class _DyingProc:
        returncode = 1

        def communicate(self, input=None, timeout=None):
            return (init_resp + "\n", "")

    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: "fake-estate-mcp")
    monkeypatch.setattr(_estate_client.subprocess, "Popen", lambda *a, **k: _DyingProc())
    assert _estate_client._dispatch([json.loads(init_resp)], db=None, timeout=5) == {}
    assert _estate_client.health() is False


# ─────────────────────────────────────────────────────────────────────────────
# Envelope unwrapping
# ─────────────────────────────────────────────────────────────────────────────

def _envelope(payload, is_error=False):
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": is_error},
    }


def test_unwrap_parses_inner_json():
    env = _envelope({"matches": [{"name": "Foo"}], "total": 1})
    assert _estate_client._unwrap(env) == {"matches": [{"name": "Foo"}], "total": 1}


def test_unwrap_returns_none_on_iserror():
    assert _estate_client._unwrap(_envelope({"oops": True}, is_error=True)) is None


def test_unwrap_returns_none_on_garbage():
    assert _estate_client._unwrap(None) is None
    assert _estate_client._unwrap({"result": {}}) is None


def test_recall_scope_prefix_on_the_wire():
    """estate #98: recall(scope_prefix=…) sends the param — "" included, since
    "" means the root subtree (every memory); None omits it entirely (the only
    shape pre-#98 binaries understand)."""
    seen = []

    def fake_dispatch(requests, *, db, timeout):
        out = {1: {"jsonrpc": "2.0", "id": 1,
                   "result": {"serverInfo": {"name": "wicked-estate"}}}}
        for r in requests:
            if r.get("method") == "tools/call":
                seen.append(r["params"]["arguments"])
                env = _envelope({"items": []})
                env["id"] = r["id"]
                out[r["id"]] = env
        return out

    _estate_client.set_dispatch(fake_dispatch)
    assert _estate_client.recall("q") == []
    assert _estate_client.recall("q", scope_prefix="") == []
    assert _estate_client.recall("q", scope_prefix="brain:wicked-garden") == []
    assert len(seen) == 3
    assert "scope_prefix" not in seen[0]
    assert seen[1]["scope_prefix"] == ""
    assert seen[2]["scope_prefix"] == "brain:wicked-garden"
    assert all(a["query"] == "q" and a["scope"] == "" for a in seen)


# ─────────────────────────────────────────────────────────────────────────────
# BC-79 (reader half) — propose() scopes facets.project to WICKED_RUN_PROJECT
# ─────────────────────────────────────────────────────────────────────────────


def _capture_proposal_wire(monkeypatch, *, run_project=None):
    """Drive propose() through the transport seam; return the list of `arguments`
    dicts that reached `proposal.submit` on the wire. `run_project` sets (or, None,
    clears) WICKED_RUN_PROJECT in the environment."""
    seen: list = []

    def fake_dispatch(requests, *, db, timeout):
        out = {1: {"jsonrpc": "2.0", "id": 1,
                   "result": {"serverInfo": {"name": "wicked-estate"}}}}
        for r in requests:
            if r.get("method") == "tools/call":
                seen.append(r["params"]["arguments"])
                env = _envelope({"id": "prop-1"})
                env["id"] = r["id"]
                out[r["id"]] = env
        return out

    if run_project is None:
        monkeypatch.delenv(_estate_client.RUN_PROJECT_ENV, raising=False)
    else:
        monkeypatch.setenv(_estate_client.RUN_PROJECT_ENV, run_project)
    _estate_client.set_dispatch(fake_dispatch)
    return seen


def test_propose_scopes_facet_to_run_project_when_stamped(monkeypatch):
    """WICKED_RUN_PROJECT set → it is the authoritative `facets.project` on the wire,
    overriding the worker's self-derived value; sibling facets are untouched."""
    seen = _capture_proposal_wire(monkeypatch, run_project="proj_X")
    res = _estate_client.propose(
        "memory", {"text": "x"}, {"repo": "wicked-bus", "project": "something-wicked"}
    )
    assert res == {"ok": True, "id": "prop-1"}
    assert seen[0]["facets"] == {"repo": "wicked-bus", "project": "proj_X"}


def test_propose_attaches_project_when_worker_sent_no_facets(monkeypatch):
    """A stamped run attaches the project scope even when the worker proposed none."""
    seen = _capture_proposal_wire(monkeypatch, run_project="proj_X")
    _estate_client.propose("memory", {"text": "x"})
    assert seen[0]["facets"] == {"project": "proj_X"}


def test_propose_preserves_worker_facet_when_run_project_absent(monkeypatch):
    """No stamp (older core / non-run) → today's behavior exactly: the worker's own
    facets.project is forwarded verbatim, unchanged."""
    seen = _capture_proposal_wire(monkeypatch, run_project=None)
    _estate_client.propose(
        "memory", {"text": "x"}, {"repo": "wicked-bus", "project": "something-wicked"}
    )
    assert seen[0]["facets"] == {"repo": "wicked-bus", "project": "something-wicked"}


def test_propose_blank_run_project_is_ignored(monkeypatch):
    """A blank/whitespace stamp is treated as absent — no override, no regression."""
    seen = _capture_proposal_wire(monkeypatch, run_project="   ")
    _estate_client.propose("memory", {"text": "x"}, {"project": "something-wicked"})
    assert seen[0]["facets"] == {"project": "something-wicked"}


def test_propose_does_not_mutate_callers_facets(monkeypatch):
    """The override copies: the caller's dict is left exactly as passed."""
    _capture_proposal_wire(monkeypatch, run_project="proj_X")
    original = {"project": "something-wicked"}
    _estate_client.propose("memory", {"text": "x"}, original)
    assert original == {"project": "something-wicked"}


# ─────────────────────────────────────────────────────────────────────────────
# The transport seam — a broker can replace spawn-per-call transparently
# ─────────────────────────────────────────────────────────────────────────────

def test_broker_seam_swaps_transport_without_touching_callers(pinned_graph):
    """`set_dispatch` installs a fake transport; the public API routes through
    it unchanged — the exact property that lets a persistent broker replace
    spawn-per-call later. No subprocess is spawned here."""
    canned = {"matches": [{"name": "ReachShimProbe", "kind": "class"}], "total": 1}

    def fake_dispatch(requests, *, db, timeout):
        # Handshake always leads with id=1 initialize; a tool call adds id=2.
        methods = {r.get("id"): r.get("method") for r in requests if r.get("id") is not None}
        assert methods.get(1) == "initialize"
        out = {1: {"jsonrpc": "2.0", "id": 1, "result": {"serverInfo": {"name": "wicked-estate"}}}}
        if 2 in methods:
            assert methods[2] == "tools/call"
            out[2] = _envelope(canned)
        return out

    _estate_client.set_dispatch(fake_dispatch)
    assert _estate_client.health() is True                 # initialize-only batch
    assert _estate_client.search("ReachShimProbe") == canned["matches"]  # +tools/call


# ─────────────────────────────────────────────────────────────────────────────
# Persistent broker — drop-in contract, thread-safety, reconnect/degrade
# ─────────────────────────────────────────────────────────────────────────────

def test_persistent_broker_is_drop_in_via_set_dispatch(fake_mcp_bin, pinned_graph):
    """_PersistentBroker installed via set_dispatch() is a true drop-in.

    health() and search() work identically to the spawn-per-call path — no
    caller changes required. Pins the seam contract that the original shim PR
    described and the broker PR delivers.
    """
    broker = _estate_client._PersistentBroker()
    _estate_client.set_dispatch(broker)

    # health: should return True (initialize round-trips through fake MCP).
    assert _estate_client.health(timeout=10) is True

    # search: should return [] (fake MCP returns empty-object payload).
    result = _estate_client.search("anything", timeout=10)
    assert isinstance(result, list)

    # A second health() hits the cached init response — no re-spawn.
    assert _estate_client.health(timeout=10) is True


def test_persistent_broker_concurrency_safe():
    """10 concurrent health() calls on the same broker complete without deadlock.

    Uses a threading.Barrier to deterministically release all threads at the
    same moment, guaranteeing lock contention without relying on sleep timing.
    All 10 must return True and exactly 10 dispatch calls must be recorded.
    """
    init_resp = {
        "jsonrpc": "2.0", "id": 1,
        "result": {"serverInfo": {"name": "wicked-estate"}},
    }
    N = 10
    barrier = threading.Barrier(N)
    call_count = [0]
    count_lock = threading.Lock()

    def counting_dispatch(requests, *, db, timeout):
        barrier.wait()   # release all threads simultaneously for guaranteed contention
        with count_lock:
            call_count[0] += 1
        return {1: init_resp}

    _estate_client.set_dispatch(counting_dispatch)

    with ThreadPoolExecutor(max_workers=N) as pool:
        futures = [pool.submit(_estate_client.health) for _ in range(N)]
        results = [f.result() for f in as_completed(futures)]

    assert all(r is True for r in results), (
        f"some health() calls returned non-True: {results}"
    )
    assert call_count[0] == N, f"expected {N} dispatches, got {call_count[0]}"


def test_persistent_broker_concurrency_safe_with_real_broker(fake_mcp_bin):
    """10 concurrent health() calls through a real _PersistentBroker.

    Verifies the lock serializes correctly with a real subprocess — no
    interleaved reads, no corrupted responses, no deadlock.
    """
    broker = _estate_client._PersistentBroker()
    _estate_client.set_dispatch(broker)

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [pool.submit(_estate_client.health, 10.0) for _ in range(10)]
        results = [f.result() for f in as_completed(futures)]

    assert all(r is True for r in results), (
        f"concurrent broker health() calls returned non-True: {results}"
    )


def test_persistent_broker_reconnects_once_on_mid_exchange_death(tmp_path, monkeypatch):
    """Broker reconnects once when the process dies mid-exchange.

    The dying script handles the initialize handshake then exits immediately.
    When the broker then calls list_tools() (which sends a tools/list request
    via _exchange), the reader queue gets an EOF sentinel — _exchange returns
    None, triggering the reconnect path.  The second process (working fake)
    handles the tools/list and returns successfully.

    This test is deterministic: the reconnect is triggered through the
    _exchange → None path (not the _is_alive() between-call path), so there
    is no OS-level poll() race.
    """
    # Script that responds to initialize then exits — simulates a server that
    # crashes right after the handshake.
    dying_script = tmp_path / "dying_mcp.py"
    dying_script.write_text(textwrap.dedent("""\
        import sys, json
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            req = json.loads(line)
            if req.get("id") is None: continue  # skip notification
            resp = {"jsonrpc":"2.0","id":req["id"],
                    "result":{"serverInfo":{"name":"wicked-estate"},
                              "protocolVersion":"2024-11-05","capabilities":{}}}
            sys.stdout.write(json.dumps(resp) + "\\n")
            sys.stdout.flush()
            sys.exit(0)  # die after the first id-bearing message (initialize)
    """))

    working_script = tmp_path / "working_mcp.py"
    working_script.write_text(_FAKE_MCP_SRC)

    exe = sys.executable
    call_num = [0]
    original_popen = subprocess.Popen

    def popen_factory(argv, **kwargs):
        call_num[0] += 1
        script = str(dying_script) if call_num[0] == 1 else str(working_script)
        # argv[0] is the binary path from resolve_mcp_bin (patched to exe below);
        # pass the script as the next arg so Python runs it as a script file.
        return original_popen([exe, script] + list(argv[1:]), **kwargs)

    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: exe)
    monkeypatch.setattr(_estate_client.subprocess, "Popen", popen_factory)

    broker = _estate_client._PersistentBroker()
    _estate_client.set_dispatch(broker)

    # list_tools() goes through _exchange (sends tools/list after handshake).
    # The dying process exits after initialize, so _exchange sees EOF on the
    # first real request → reconnect_used is set → working process starts.
    tools = _estate_client.list_tools(timeout=10)

    # Observable: call completed without exception; result is a list.
    assert isinstance(tools, list), f"list_tools() returned {tools!r}, expected list"

    # Reconnect budget was consumed.
    assert broker._reconnect_used is True, "expected _reconnect_used after process death"

    # Broker is still functional — working process handles subsequent calls.
    assert _estate_client.health(timeout=10) is True


def test_persistent_broker_reconnects_on_between_call_death(tmp_path, monkeypatch):
    """Broker handles process death detected between calls (not mid-exchange).

    The dying process exits after the handshake.  We explicitly wait for it to
    die before making the next call so _is_alive() deterministically returns
    False.  The broker should restart (consuming the reconnect budget) and serve
    the second call normally.
    """
    dying_script = tmp_path / "dying_mcp.py"
    dying_script.write_text(textwrap.dedent("""\
        import sys, json
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            req = json.loads(line)
            if req.get("id") is None: continue
            resp = {"jsonrpc":"2.0","id":req["id"],
                    "result":{"serverInfo":{"name":"wicked-estate"},
                              "protocolVersion":"2024-11-05","capabilities":{}}}
            sys.stdout.write(json.dumps(resp) + "\\n")
            sys.stdout.flush()
            sys.exit(0)
    """))

    working_script = tmp_path / "working_mcp.py"
    working_script.write_text(_FAKE_MCP_SRC)

    exe = sys.executable
    call_num = [0]
    original_popen = subprocess.Popen

    def popen_factory(argv, **kwargs):
        call_num[0] += 1
        script = str(dying_script) if call_num[0] == 1 else str(working_script)
        return original_popen([exe, script] + list(argv[1:]), **kwargs)

    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: exe)
    monkeypatch.setattr(_estate_client.subprocess, "Popen", popen_factory)

    broker = _estate_client._PersistentBroker()
    _estate_client.set_dispatch(broker)

    # First call: starts the dying process, caches init response via health().
    assert _estate_client.health(timeout=10) is True

    # Wait explicitly for the dying process to exit so poll() is deterministic.
    assert broker._proc is not None
    try:
        broker._proc.wait(timeout=3.0)
    except subprocess.TimeoutExpired:
        pass  # should not happen — dying script exits immediately

    # Second call: _is_alive() returns False (proc exited), _init_resp is set
    # → counts as reconnect → working process starts → health succeeds.
    assert _estate_client.health(timeout=10) is True
    assert broker._reconnect_used is True, "expected _reconnect_used after between-call death"


def test_persistent_broker_degrades_permanently_after_reconnect_exhausted():
    """After one reconnect, a second process death causes permanent degrade.

    Verifies the fail-open contract: once _failed is set, every subsequent
    call returns {} without raising, and health() returns False.
    """
    init_resp = {
        "jsonrpc": "2.0", "id": 1,
        "result": {"serverInfo": {"name": "wicked-estate"}},
    }

    broker = _estate_client._PersistentBroker()

    # Pre-populate broker state: already started and used its reconnect budget.
    broker._init_resp = init_resp
    broker._db = None
    broker._reconnect_used = True   # reconnect budget exhausted

    # Simulate a dead process (poll() returns non-None).
    class _DeadProc:
        stdin = None
        def poll(self): return 1

    broker._proc = _DeadProc()

    # Install the broker directly — don't go through the module-level dispatch.
    # Test the broker.__call__ interface directly.
    requests = [_estate_client._initialize_request()]
    result = broker(requests, db=None, timeout=5.0)
    assert result == {}, f"expected {{}} from dead broker, got {result}"
    assert broker._failed is True, "broker should have set _failed after exhausting reconnects"

    # Subsequent calls must also return {} without raising.
    assert broker(requests, db=None, timeout=5.0) == {}


# ─────────────────────────────────────────────────────────────────────────────
# Transport benchmark — spawn-per-call vs persistent broker (live, slow)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.slow
def test_broker_benchmark_vs_spawn_per_call():
    """Measure p50/p95 for spawn-per-call vs persistent broker over 20 calls.

    Requires wicked-estate-mcp to be installed. The broker must be materially
    faster (p50 broker < p50 spawn) since it eliminates the ~75ms spawn+handshake
    on every call. Aim: broker p50 ≤ 10ms (i.e., only the pipe round-trip cost).
    """
    if _estate_client.resolve_mcp_bin() is None:
        pytest.skip("wicked-estate-mcp not installed — benchmark skipped")

    N = 20
    WARMUP = 2   # discarded: first call primes the broker and OS caches

    def _percentile(data, p):
        """Linear-interpolation percentile (Python 3.10+ has statistics.quantiles)."""
        sorted_d = sorted(data)
        idx = (len(sorted_d) - 1) * p / 100
        lo, hi = int(idx), min(int(idx) + 1, len(sorted_d) - 1)
        return sorted_d[lo] + (idx - lo) * (sorted_d[hi] - sorted_d[lo])

    # ── spawn-per-call ────────────────────────────────────────────────────────
    _estate_client.set_dispatch(_estate_client._dispatch)
    spawn_ms: list = []
    for _ in range(WARMUP + N):
        t0 = time.perf_counter()
        _estate_client.health(timeout=15.0)
        spawn_ms.append((time.perf_counter() - t0) * 1000)
    spawn_ms = spawn_ms[WARMUP:]      # discard warmup

    spawn_p50 = _percentile(spawn_ms, 50)
    spawn_p95 = _percentile(spawn_ms, 95)

    # ── persistent broker ─────────────────────────────────────────────────────
    broker = _estate_client._PersistentBroker()
    _estate_client.set_dispatch(broker)
    broker_ms: list = []
    for _ in range(WARMUP + N):
        t0 = time.perf_counter()
        _estate_client.health(timeout=15.0)
        broker_ms.append((time.perf_counter() - t0) * 1000)
    broker_ms = broker_ms[WARMUP:]    # discard warmup (first call does handshake)

    broker_p50 = _percentile(broker_ms, 50)
    broker_p95 = _percentile(broker_ms, 95)

    speedup = spawn_p50 / broker_p50 if broker_p50 > 0 else float("inf")

    # Print to stdout so pytest -s shows the numbers (also captured in test log).
    print(
        f"\nTransport benchmark ({N} sequential health() calls, {WARMUP} warmup discarded):\n"
        f"  spawn-per-call  p50={spawn_p50:.1f}ms  p95={spawn_p95:.1f}ms\n"
        f"  persistent broker  p50={broker_p50:.1f}ms  p95={broker_p95:.1f}ms\n"
        f"  speedup: {speedup:.1f}x"
    )

    # Assertions: broker must be strictly faster at p50 and within a 10ms floor.
    assert broker_p50 < spawn_p50, (
        f"Broker p50 ({broker_p50:.1f}ms) is not faster than spawn p50 ({spawn_p50:.1f}ms)"
    )
    assert broker_p50 <= 10.0, (
        f"Broker p50 ({broker_p50:.1f}ms) exceeds 10ms — "
        "persistent transport overhead is unexpectedly high"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Live round-trip — the S2 proof (spawns a real wicked-estate-mcp)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.slow
def test_live_roundtrip_to_estate(tmp_path, monkeypatch):
    """Index a tiny fixture, then reach estate through the shim end-to-end."""
    # Resolve at run time (not collection time) so the skip decision sees the
    # same environment the test itself runs under.
    mcp_bin = _estate_client.resolve_mcp_bin()
    cli_bin = _estate_client.resolve_estate_bin()
    if mcp_bin is None or cli_bin is None:
        pytest.skip(
            "wicked-estate / wicked-estate-mcp not installed — live round-trip skipped"
        )
    src = tmp_path / "src"
    src.mkdir()
    (src / "lib.py").write_text(
        "def wicked_estate_ping():\n"
        "    return 'pong'\n\n\n"
        "class ReachShimProbe:\n"
        "    def check(self):\n"
        "        return wicked_estate_ping()\n"
    )
    db = tmp_path / "graph.db"
    built = subprocess.run(
        [cli_bin, "index", str(src), "--db", str(db)],
        capture_output=True, text=True, timeout=120,
    )
    assert built.returncode == 0, f"index failed: {built.stderr}"
    assert db.is_file()

    monkeypatch.setenv("WICKED_ESTATE_DB", str(db))

    # 1. health — spawn + initialize handshake round-trips.
    assert _estate_client.health(timeout=30) is True

    # 2. capability probe — the full read-tool floor is advertised.
    tools = _estate_client.list_tools(timeout=30)
    assert "SearchEntity" in tools

    # 3. the S2 proof: a SearchEntity call returns the known symbol.
    matches = _estate_client.search("ReachShimProbe", limit=5, timeout=30)
    names = {m.get("name") for m in matches}
    assert "ReachShimProbe" in names, f"expected ReachShimProbe in {names}"

    # 4. stats CLI analogue reflects the indexed graph.
    st = _estate_client.stats(timeout=30)
    assert st and st.get("nodes", 0) >= 1


# ─────────────────────────────────────────────────────────────────────────────
# Governed / read-only mode — the argv contract the gate hook allows (#1130)
# ─────────────────────────────────────────────────────────────────────────────
#
# wicked-core's shim allow rule (core #471) admits a shim / backend call only when
# `--readonly` is on the outer argv AND the store is pinned (`--db <path>` or
# WICKED_ESTATE_DB / WICKED_HOME / WICKED_MEMORY_DB in the worker env). These
# tests pin the INNER half: what the shim actually spawns. No real MCP is ever
# launched — Popen is stubbed and the argv asserted.

_GOVERNED_ENV = (
    _estate_client.GOVERNED_MARKERS
    + (_estate_client.GOVERNED_ENV, _estate_client.READONLY_ENV)
    + _estate_client.STORE_PIN_ENV
    + (_estate_client.RUN_PROJECT_ENV,)
)


@pytest.fixture(autouse=True)
def _clean_governed_mode(monkeypatch):
    """No test inherits a run / pin / broker from the developer's shell, and none leaks its flags.
    Broker tests set their own WICKED_CREW_URL / WICKED_MCP_TOKEN / WICKED_ESTATE_BROKER and stub requests."""
    for name in _GOVERNED_ENV + ("WICKED_CREW_URL", "WICKED_MCP_TOKEN", "WICKED_ESTATE_BROKER"):
        monkeypatch.delenv(name, raising=False)
    _estate_client._set_broker_refusal(None)
    _estate_client.set_readonly(False)
    _estate_client.set_governed(False)
    _estate_client.set_db(None)
    yield
    _estate_client.set_readonly(False)
    _estate_client.set_governed(False)
    _estate_client.set_db(None)


_INIT_LINE = json.dumps(
    {"jsonrpc": "2.0", "id": 1, "result": {"serverInfo": {"name": "wicked-estate"}}}
)


def _capture_spawn(monkeypatch):
    """Stub Popen with a process that answers the handshake; record every argv."""
    seen: list = []

    class _Proc:
        returncode = 0

        def communicate(self, input=None, timeout=None):
            return (_INIT_LINE + "\n", "")

    def fake_popen(argv, **kwargs):
        seen.append(list(argv))
        return _Proc()

    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: "wicked-estate-mcp")
    monkeypatch.setattr(_estate_client.subprocess, "Popen", fake_popen)
    _estate_client.set_dispatch(_estate_client._dispatch)
    return seen


def test_governed_run_spawns_readonly_with_the_pinned_db(monkeypatch):
    """WICKED_RUN_ID + WICKED_ESTATE_DB → `wicked-estate-mcp --readonly --db <db>`."""
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.setenv("WICKED_ESTATE_DB", "/srv/x.db")
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--readonly", "--db", "/srv/x.db"]]
    assert _estate_client.governed_refusal() is None


@pytest.mark.parametrize("marker", ["WICKED_GATE_SCOPE", "WICKED_WRITE_ROOTS"])
def test_governed_run_detected_from_the_fence_env_without_a_run_id(monkeypatch, marker):
    """wicked-core stamps WICKED_RUN_ID on the estate MCP's launch env, not on the worker
    (garden #1134 HIGH-1); the fence env it DOES set on the wrapped worker Command
    (execute_wrapped.rs:853 WICKED_WRITE_ROOTS, :863 WICKED_GATE_SCOPE) is the marker."""
    monkeypatch.setenv(marker, "unit-1")
    monkeypatch.setenv("WICKED_ESTATE_DB", "/srv/x.db")
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.is_governed() is True
    assert _estate_client.governed_marker() == marker
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--readonly", "--db", "/srv/x.db"]]


def test_governed_env_override(monkeypatch, tmp_path):
    """WICKED_GOVERNED=1 (a launcher or seat saying so) is a marker; 0 is not."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WICKED_GOVERNED", "1")
    assert _estate_client.is_governed() is True
    assert _estate_client.governed_marker() == "WICKED_GOVERNED"
    reason = _estate_client.governed_refusal()
    assert reason and "WICKED_GOVERNED" in reason and "--db" in reason
    monkeypatch.setenv("WICKED_GOVERNED", "0")
    assert _estate_client.is_governed() is False


def test_governed_flag_on_argv(monkeypatch, tmp_path):
    """`--governed` on the backend argv declares the unit; unpinned → refusal names the flag;
    pinned → read-only spawn."""
    monkeypatch.chdir(tmp_path)
    assert _estate_client.parse_cli_flags(["--governed", "health"]) == ["health"]
    assert _estate_client.governed_marker() == "--governed"
    reason = _estate_client.governed_refusal()
    assert reason and "--governed" in reason
    _estate_client.parse_cli_flags(["--db", "/srv/g.db"])
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--readonly", "--db", "/srv/g.db"]]


def test_no_marker_means_no_governed_claim(monkeypatch, tmp_path):
    """Absence of every marker is NOT a governed unit — but also not proof of a human session
    (documented); the shim then behaves exactly as before the fix."""
    monkeypatch.chdir(tmp_path)
    assert _estate_client.governed_marker() is None
    assert _estate_client.is_governed() is False
    assert _estate_client.governed_refusal() is None


def test_governed_run_pinned_by_wicked_home_only(monkeypatch, tmp_path):
    """The ACP carrier pins via WICKED_HOME (no WICKED_ESTATE_DB): read-only, no --db —
    the MCP resolves the graph default and the memory/knowledge stores from WICKED_HOME."""
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.setenv("WICKED_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--readonly"]]


def test_governed_run_without_a_pinned_store_never_spawns(monkeypatch, tmp_path):
    """No --db, no pin variable, inside a run → refuse (no Popen), name the fix, stay fail-open."""
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.chdir(tmp_path)
    seen = _capture_spawn(monkeypatch)
    reason = _estate_client.governed_refusal()
    assert reason and "WICKED_RUN_ID" in reason and "--db" in reason
    for pin in _estate_client.STORE_PIN_ENV:
        assert pin in reason
    assert _estate_client.health() is False
    assert _estate_client.call("SearchEntity", {"name": "x"}) is None
    assert seen == [], "a governed, unpinned shim must not spawn the MCP at all"


def test_governed_run_db_flag_pins_the_store(monkeypatch, tmp_path):
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.chdir(tmp_path)
    rest = _estate_client.parse_cli_flags(["--db", "/srv/y.db", "health"])
    assert rest == ["health"]
    assert _estate_client.resolve_db() == "/srv/y.db"
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--readonly", "--db", "/srv/y.db"]]


def test_outside_a_run_the_spawn_is_unchanged(monkeypatch, tmp_path):
    """No run, no flag → the pre-#1130 argv (`--db` only when a db resolves)."""
    monkeypatch.setenv("WICKED_ESTATE_DB", "/srv/x.db")
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--db", "/srv/x.db"]]


def test_explicit_readonly_flag_outside_a_run(monkeypatch, tmp_path):
    """`--readonly` alone (human session) → read-only spawn; no pin is demanded outside a run."""
    monkeypatch.chdir(tmp_path)
    assert _estate_client.parse_cli_flags(["recall", "{}", "--readonly"]) == ["recall", "{}"]
    assert _estate_client.read_only() is True
    assert _estate_client.governed_refusal() is None
    seen = _capture_spawn(monkeypatch)
    assert _estate_client.health() is True
    assert seen == [["wicked-estate-mcp", "--readonly"]]


def test_readonly_env_opt_in(monkeypatch):
    monkeypatch.setenv("WICKED_ESTATE_READONLY", "1")
    assert _estate_client.read_only() is True
    monkeypatch.setenv("WICKED_ESTATE_READONLY", "0")
    assert _estate_client.read_only() is False


@pytest.mark.parametrize("argv", [
    ["--read-only", "health"],          # the spelling the MCP would NOT honour → write mode
    ["--readonly=false", "health"],
    ["health", "--verbose"],
    ["--db"],                           # missing value
    ["--db", "--readonly", "health"],   # value must be a path, not a flag
    ["--db=", "health"],
])
def test_parse_cli_flags_rejects_anything_but_the_two_flags(argv):
    with pytest.raises(ValueError):
        _estate_client.parse_cli_flags(argv)


def test_parse_cli_flags_accepts_db_equals_and_keeps_positionals():
    rest = _estate_client.parse_cli_flags(["store", "-", "--db=/srv/z.db", "--readonly"])
    assert rest == ["store", "-"]
    assert _estate_client.resolve_db() == "/srv/z.db"
    assert _estate_client.read_only() is True


def test_broker_restarts_when_the_mode_changes(fake_mcp_bin, monkeypatch):
    """A live broker started write-capable must not keep serving once read-only is on."""
    seen: list = []
    inner = _estate_client.subprocess.Popen  # the fixture's patched Popen

    def recording_popen(argv, **kwargs):
        seen.append(list(argv))
        return inner(argv, **kwargs)

    monkeypatch.setattr(_estate_client.subprocess, "Popen", recording_popen)
    broker = _estate_client._PersistentBroker()
    _estate_client.set_dispatch(broker)
    assert _estate_client.health(timeout=10) is True
    first = broker._proc
    assert "--readonly" not in seen[-1]
    _estate_client.set_readonly(True)
    assert _estate_client.health(timeout=10) is True
    assert broker._proc is not first, "mode change must restart the process"
    assert "--readonly" in seen[-1]
    assert broker._readonly is True
    assert broker._reconnect_used is False, "a planned mode restart is not a reconnect"


def test_broker_refuses_a_governed_unpinned_store(monkeypatch, tmp_path):
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: "wicked-estate-mcp")
    monkeypatch.setattr(_estate_client.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("must not spawn"))
    broker = _estate_client._PersistentBroker()
    assert broker([_estate_client._initialize_request()], db=None, timeout=5) == {}
    assert broker._failed is False, "a refusal is a precondition, not a transport death"


# ── proposal.submit through the shim ──────────────────────────────────────────

def _proposal_dispatch(seen, *, response):
    def fake_dispatch(requests, *, db, timeout):
        out = {1: json.loads(_INIT_LINE)}
        for r in requests:
            if r.get("method") == "tools/call":
                seen.append(r["params"])
                env = dict(response)
                env["id"] = r["id"]
                out[r["id"]] = env
        return out
    return fake_dispatch


def test_propose_routes_to_proposal_submit_and_never_sends_provenance():
    seen: list = []
    _estate_client.set_dispatch(_proposal_dispatch(seen, response=_envelope({"id": "prop-1"})))
    out = _estate_client.propose("memory", {"content": "c", "tier": "semantic"},
                                 {"repo": "wicked-garden", "project": "wicked"})
    assert out == {"ok": True, "id": "prop-1"}
    assert seen[0]["name"] == "proposal.submit"
    assert seen[0]["arguments"] == {
        "kind_type": "memory",
        "payload": {"content": "c", "tier": "semantic"},
        "facets": {"repo": "wicked-garden", "project": "wicked"},
    }


def test_propose_surfaces_the_json_rpc_code():
    seen: list = []
    err = {"jsonrpc": "2.0", "error": {"code": -32602, "message": "invalid kind_type"}}
    _estate_client.set_dispatch(_proposal_dispatch(seen, response=err))
    out = _estate_client.propose("Memory", {"content": "c"}, {"project": "wicked"})
    assert out["ok"] is False and out["code"] == -32602 and "kind_type" in out["reason"]


@pytest.mark.parametrize("facets", [None, {}, {"repo": "wicked-estate"}, {"project": "  "}])
def test_propose_refuses_a_proposal_without_a_project_scope(monkeypatch, facets):
    """w9-memfix: an unscoped proposal never reaches the queue (shape error, no wire call)."""
    monkeypatch.delenv(_estate_client.RUN_PROJECT_ENV, raising=False)
    seen: list = []
    _estate_client.set_dispatch(_proposal_dispatch(seen, response=_envelope({"id": "p"})))
    out = _estate_client.propose("memory", {"content": "c"}, facets)
    assert out["ok"] is False and out["code"] == -32602 and "facets.project" in out["reason"]
    assert seen == []


def test_propose_unreachable_is_a_degrade_with_no_code():
    _estate_client.set_dispatch(lambda requests, *, db, timeout: {})
    out = _estate_client.propose("memory", {"content": "c"}, {"project": "wicked"})
    assert out["ok"] is False and out["code"] is None and "unreachable" in out["reason"]


# ── the CLI surface skills call ───────────────────────────────────────────────

def _main(capsys, argv):
    code = _estate_client.main(argv)
    return code, json.loads(capsys.readouterr().out.strip())


def test_main_propose_action_drops_provenance(capsys):
    seen: list = []
    _estate_client.set_dispatch(_proposal_dispatch(seen, response=_envelope({"id": "prop-2"})))
    code, out = _main(capsys, ["--readonly", "propose", json.dumps({
        "kind_type": "policy:testing",
        "payload": {"rule": "r", "severity": "warn"},
        "facets": {"repo": "x", "project": "y"},
        "provenance": {"forged": True},
    })])
    assert code == 0 and out == {"ok": True, "id": "prop-2"}
    assert "provenance" not in seen[0]["arguments"]
    assert _estate_client.read_only() is True


def test_main_propose_names_the_wrong_field(capsys):
    """garden#1333: the error names exactly which field is missing or mistyped."""
    code, out = _main(capsys, ["propose", json.dumps({"kind_type": "memory", "payload": "str"})])
    assert code == 1 and "payload must be an object, got str" in out["error"]
    assert "kind_type" not in out["error"].split("(shape:")[0]
    code, out = _main(capsys, ["propose", json.dumps({"payload": {"content": "c"}})])
    assert code == 1 and "missing kind_type" in out["error"]
    assert "payload" not in out["error"].split("(shape:")[0]
    code, out = _main(capsys, ["propose", "not json"])
    assert code == 1 and "not valid JSON" in out["error"]


def test_main_propose_missing_project_is_named(monkeypatch, capsys):
    monkeypatch.delenv(_estate_client.RUN_PROJECT_ENV, raising=False)
    code, out = _main(capsys, ["propose", json.dumps(
        {"kind_type": "memory", "payload": {"content": "c"}})])
    assert code == 0 and out["ok"] is False and out["code"] == -32602
    assert "facets.project" in out["reason"]


def test_main_propose_reads_json_from_stdin(monkeypatch, capsys):
    """garden#1333: `propose -` reads the JSON from stdin, exactly like the argument form."""
    import io
    seen: list = []
    _estate_client.set_dispatch(_proposal_dispatch(seen, response=_envelope({"id": "prop-3"})))
    body = {"kind_type": "memory", "payload": {"content": "it's \"quoted\"", "tier": "semantic"},
            "facets": {"project": "wicked"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(body)))
    code, out = _main(capsys, ["--readonly", "propose", "-"])
    assert code == 0 and out == {"ok": True, "id": "prop-3"}
    assert seen[0]["arguments"]["payload"] == body["payload"]
    assert seen[0]["arguments"]["facets"] == {"project": "wicked"}


def test_main_call_reads_json_from_stdin(monkeypatch, capsys):
    import io
    seen: list = []
    _estate_client.set_dispatch(_proposal_dispatch(seen, response=_envelope({"total": 0, "rules": []})))
    monkeypatch.setenv("WICKED_ESTATE_DB", ":memory:")  # rules.recall reads the graph store (#1478)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(
        {"tool": "rules.recall", "arguments": {"rule_type": "policy"}, "all_pages": False})))
    code, out = _main(capsys, ["--readonly", "call", "-"])
    assert code == 0 and seen[0]["name"] == "rules.recall"


def test_main_rejects_non_object_json_args(capsys):
    code, out = _main(capsys, ["propose", "[1, 2]"])
    assert code == 1 and "must be a JSON object" in out["error"]


def test_main_governed_refusal_is_a_clear_degrade_not_a_crash(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_estate_client.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("must not spawn"))
    _estate_client.set_dispatch(_estate_client._dispatch)
    code, out = _main(capsys, ["health"])
    assert code == 0 and out["ok"] is False and out["governed"] is True
    assert "--db" in out["reason"] and "WICKED_ESTATE_DB" in out["reason"]


def test_main_rejects_a_misspelt_readonly_flag(capsys):
    """`--read-only` would spawn a WRITE-capable MCP if it fell through — usage error instead."""
    code, out = _main(capsys, ["--read-only", "health"])
    assert code == 1 and "--readonly" in out["error"] and "unknown flag" in out["error"]


def test_main_mode_probe_reports_without_spawning(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_estate_client.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("must not spawn"))
    code, out = _main(capsys, ["mode"])
    assert code == 0
    assert out["governed"] is True and out["readonly"] is True and out["store_pinned"] is False
    assert out["marker"] == "WICKED_RUN_ID"
    assert out["refusal"] and "--db" in out["refusal"]
    code, out = _main(capsys, ["--db", "/srv/x.db", "mode"])
    assert out["store_pinned"] is True and out["db"] == "/srv/x.db" and out["refusal"] is None


# ─────────────────────────────────────────────────────────────────────────────
# Both content blocks (wicked-garden#1211): estate's RetrievalTools put their
# diagnostics (STALENESS / CLAMPED / LEXICAL-FALLBACK lines) in a SECOND text
# block; the shim used to read content[0] only, so a seat could never tell a
# stale or clamped answer from a fresh, complete one.
# ─────────────────────────────────────────────────────────────────────────────

def _two_block_envelope(payload, diagnostics, is_error=False):
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {
            "content": [
                {"type": "text", "text": json.dumps(payload)},
                {"type": "text", "text": "\n".join(diagnostics)},
            ],
            "isError": is_error,
        },
    }


def test_unwrap_blocks_returns_payload_and_diagnostic_lines():
    env = _two_block_envelope(
        {"hotspots": [{"name": "Foo"}], "total": 1},
        ["STALENESS: commits_behind=3 — re-run `wicked-estate index` to refresh",
         "CLAMPED: limit=999 exceeds the ceiling; used limit=200"],
    )
    payload, diagnostics = _estate_client._unwrap_blocks(env)
    assert payload == {"hotspots": [{"name": "Foo"}], "total": 1}
    assert diagnostics == [
        "STALENESS: commits_behind=3 — re-run `wicked-estate index` to refresh",
        "CLAMPED: limit=999 exceeds the ceiling; used limit=200",
    ]


def test_unwrap_blocks_without_a_second_block_has_no_diagnostics():
    payload, diagnostics = _estate_client._unwrap_blocks(_envelope({"matches": [], "total": 0}))
    assert payload == {"matches": [], "total": 0}
    assert diagnostics == []


def test_unwrap_blocks_fails_open_like_unwrap():
    assert _estate_client._unwrap_blocks(None) == (None, [])
    assert _estate_client._unwrap_blocks({"result": {}}) == (None, [])
    assert _estate_client._unwrap_blocks(_two_block_envelope({"x": 1}, ["STALENESS: 1"], is_error=True)) == (None, [])


def test_unwrap_still_returns_the_first_block_only():
    # The one-value seam keeps its contract; callers that want the diagnostics ask for both blocks.
    env = _two_block_envelope({"a": 1}, ["STALENESS: commits_behind=2"])
    assert _estate_client._unwrap(env) == {"a": 1}


def test_call_blocks_carries_the_diagnostics_through_the_transport(pinned_graph):
    def fake_dispatch(requests, *, db, timeout):
        out = {}
        for r in requests:
            if r.get("method") == "initialize":
                out[r["id"]] = {"jsonrpc": "2.0", "id": r["id"],
                                "result": {"serverInfo": {"name": "wicked-estate"}}}
            elif r.get("method") == "tools/call":
                out[r["id"]] = _two_block_envelope(
                    {"hotspots": [], "total": 0, "truncated": True},
                    ["STALENESS: commits_behind=3 — re-run `wicked-estate index` to refresh",
                     "CLAMPED: max_nodes=5000 exceeds the ceiling; used max_nodes=1000"],
                )
        return out

    _estate_client.set_dispatch(fake_dispatch)
    res = _estate_client.call_blocks("RankHotspots", {"limit": 20})
    assert res == {
        "result": {"hotspots": [], "total": 0, "truncated": True},
        "diagnostics": [
            "STALENESS: commits_behind=3 — re-run `wicked-estate index` to refresh",
            "CLAMPED: max_nodes=5000 exceeds the ceiling; used max_nodes=1000",
        ],
    }


def test_call_blocks_fails_open_to_none():
    _estate_client.set_dispatch(lambda requests, *, db, timeout: {})
    assert _estate_client.call_blocks("RankHotspots", {}) is None


def test_cli_call_prints_the_diagnostics_beside_the_result(capsys, monkeypatch):
    """`_estate_client.py call …` — the command every skill names — carries the second block
    in-band as `diagnostics`, so the seat that reads stdout sees the STALENESS marker."""
    monkeypatch.delenv("WICKED_RUN_ID", raising=False)
    monkeypatch.setenv("WICKED_ESTATE_DB", ":memory:")  # a graph read needs a graph (#1478)
    monkeypatch.delenv("WICKED_RUN_UNIT", raising=False)

    def fake_dispatch(requests, *, db, timeout):
        out = {}
        for r in requests:
            if r.get("method") == "initialize":
                out[r["id"]] = {"jsonrpc": "2.0", "id": r["id"],
                                "result": {"serverInfo": {"name": "wicked-estate"}}}
            elif r.get("method") == "tools/call":
                out[r["id"]] = _two_block_envelope({"hotspots": [{"name": "Foo"}]},
                                                   ["STALENESS: commits_behind=3 — re-run `wicked-estate index` to refresh"])
        return out

    _estate_client.set_dispatch(fake_dispatch)
    rc = _estate_client.main(["call", json.dumps({"tool": "RankHotspots", "arguments": {"limit": 1}})])
    assert rc == 0
    out = json.loads(capsys.readouterr().out.strip())
    assert out["result"] == {"hotspots": [{"name": "Foo"}]}
    assert out["diagnostics"] == ["STALENESS: commits_behind=3 — re-run `wicked-estate index` to refresh"]


def test_cli_call_without_diagnostics_prints_an_empty_list(capsys, monkeypatch):
    monkeypatch.delenv("WICKED_RUN_ID", raising=False)
    monkeypatch.setenv("WICKED_ESTATE_DB", ":memory:")  # a graph read needs a graph (#1478)
    monkeypatch.delenv("WICKED_RUN_UNIT", raising=False)

    def fake_dispatch(requests, *, db, timeout):
        out = {}
        for r in requests:
            if r.get("method") == "initialize":
                out[r["id"]] = {"jsonrpc": "2.0", "id": r["id"],
                                "result": {"serverInfo": {"name": "wicked-estate"}}}
            elif r.get("method") == "tools/call":
                out[r["id"]] = _envelope({"matches": [], "total": 0})
        return out

    _estate_client.set_dispatch(fake_dispatch)
    rc = _estate_client.main(["call", json.dumps({"tool": "SearchEntity", "arguments": {"name": "x"}})])
    assert rc == 0
    out = json.loads(capsys.readouterr().out.strip())
    assert out == {"result": {"matches": [], "total": 0}, "diagnostics": []}


# ─────────────────────────────────────────────────────────────────────────────
# estate#279 — a paged Lineage / BlastRadius answer is followed to its end
# ─────────────────────────────────────────────────────────────────────────────


def _paged_dispatch(pages, seen, fail_at=None):
    """A fake estate that serves `pages` (a list of result dicts) by `cursor`: page k is
    served for cursor "c<k>"; `fail_at` makes that page an MCP error."""

    def fake_dispatch(requests, *, db, timeout):
        out = {1: {"jsonrpc": "2.0", "id": 1,
                   "result": {"serverInfo": {"name": "wicked-estate"}}}}
        for r in requests:
            if r.get("method") != "tools/call":
                continue
            args = r["params"]["arguments"]
            seen.append(args)
            k = int(args["cursor"][1:]) if args.get("cursor") else 0
            if k == fail_at:
                env = {"jsonrpc": "2.0", "result": {"isError": True, "content": []}}
            else:
                env = _envelope(pages[k])
                env["result"]["content"].append(
                    {"type": "text", "text": f"STALENESS: 0 commits since last index\n"
                                             f"Lineage: page {k}; pass `cursor`: \"c{k + 1}\""})
            env["id"] = r["id"]
            out[r["id"]] = env
        return out

    return fake_dispatch


def _lineage_pages(n_pages):
    return [
        {"relation": "flows_to", "total": n_pages,
         "dependencies": [{"symbol": f"d{k}"}], "flows": [{"consumer": f"d{k}"}],
         "truncated": k < n_pages - 1,
         "next_cursor": f"c{k + 1}" if k < n_pages - 1 else None,
         "page": {"dependencies": {"from": k, "count": 1, "total": n_pages}}}
        for k in range(n_pages)
    ]


def _call(capsys, payload):
    # A graph read needs a graph behind it (wicked-garden#1478): these tests pin an explicit in-memory one.
    import os
    before = os.environ.get("WICKED_ESTATE_DB")
    os.environ["WICKED_ESTATE_DB"] = ":memory:"
    try:
        assert _estate_client.main(["call", json.dumps(payload)]) == 0
    finally:
        if before is None:
            os.environ.pop("WICKED_ESTATE_DB", None)
        else:
            os.environ["WICKED_ESTATE_DB"] = before
    return json.loads(capsys.readouterr().out)


def test_call_follows_every_page_into_the_whole_answer(capsys):
    seen = []
    _estate_client.set_dispatch(_paged_dispatch(_lineage_pages(3), seen))
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "s", "relation": "flows_to"}})
    res = out["result"]
    assert [d["symbol"] for d in res["dependencies"]] == ["d0", "d1", "d2"]
    assert [f["consumer"] for f in res["flows"]] == ["d0", "d1", "d2"]
    assert res["next_cursor"] is None and res["truncated"] is False
    assert res["complete"] is True and res["pages"] == 3
    assert "page" not in res, "page-1 offsets must not describe the joined answer"
    assert [a.get("cursor") for a in seen] == [None, "c1", "c2"]
    assert all(a["symbol"] == "s" and a["relation"] == "flows_to" for a in seen)
    # The per-page cursor lines no longer describe the answer; freshness is kept once.
    assert not any("pass `cursor`" in d for d in out["diagnostics"])
    assert out["diagnostics"].count("STALENESS: 0 commits since last index") == 1
    assert any("joined 3 page(s) into the whole answer" in d for d in out["diagnostics"])


def test_a_failed_page_is_reported_incomplete_never_whole(capsys):
    _estate_client.set_dispatch(_paged_dispatch(_lineage_pages(3), [], fail_at=2))
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "s"}})
    assert out["result"]["complete"] is False
    assert [d["symbol"] for d in out["result"]["dependencies"]] == ["d0", "d1"]
    assert any("INCOMPLETE" in d for d in out["diagnostics"])


@pytest.mark.parametrize("failure_kind", ["error", "unavailable"])
def test_a_failed_later_page_keeps_estates_diagnostics(capsys, failure_kind):
    dispatch = _paged_dispatch(_lineage_pages(3), [])

    def failing_page(requests, *, db, timeout):
        responses = dispatch(requests, db=db, timeout=timeout)
        if any(r.get("params", {}).get("arguments", {}).get("cursor") == "c1" for r in requests):
            if failure_kind == "error":
                responses[2] = {"id": 2, "result": {"isError": True, "content": [
                    {"type": "text", "text": "continuation cursor rejected"},
                    {"type": "text", "text": "PAGE-2-DIAG: cursor expired"},
                ]}}
            else:
                _estate_client._unavailable("continuation process exited")
                responses = {}
        return responses

    _estate_client.set_dispatch(failing_page)
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "s"}})
    assert out["result"]["complete"] is False
    assert [d["symbol"] for d in out["result"]["dependencies"]] == ["d0"]
    if failure_kind == "error":
        assert "PAGE-2-DIAG: cursor expired" in out["diagnostics"]
        error = "continuation cursor rejected"
    else:
        error = "estate did not start: continuation process exited"
    assert any(d.startswith("PAGING:") and error in d for d in out["diagnostics"])


def test_one_page_on_request_and_unpaged_replies_unchanged(capsys):
    seen = []
    _estate_client.set_dispatch(_paged_dispatch(_lineage_pages(3), seen))
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "s"}, "all_pages": False})
    assert out["result"]["next_cursor"] == "c1" and len(seen) == 1
    assert "complete" not in out["result"]
    # A reply with no `next_cursor` key (a tool that does not page) passes through untouched.
    _estate_client.set_dispatch(_paged_dispatch([{"matches": [1]}], []))
    assert _call(capsys, {"tool": "SearchEntity", "arguments": {}})["result"] == {"matches": [1]}


def test_a_supplied_cursor_resumes_there_and_a_cut_walk_is_partial(capsys):
    seen = []
    pages = _lineage_pages(3)
    pages[2]["truncated"] = True  # the last page: no cursor left, but a depth cap cut the walk
    _estate_client.set_dispatch(_paged_dispatch(pages, seen))
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "s", "cursor": "c1"}})
    assert [a.get("cursor") for a in seen] == ["c1", "c2"], "never restarts at page 1"
    assert [d["symbol"] for d in out["result"]["dependencies"]] == ["d1", "d2"]
    assert out["result"]["complete"] is False
    assert not any("whole answer" in d for d in out["diagnostics"])
    assert any("PARTIAL" in d for d in out["diagnostics"])


def test_resuming_through_an_uncapped_last_page_is_not_whole(capsys):
    _estate_client.set_dispatch(_paged_dispatch(_lineage_pages(3), []))
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "s", "cursor": "c1"}})
    assert out["result"]["complete"] is False
    assert any("REST of the answer" in d for d in out["diagnostics"])
    assert not any("whole answer" in d for d in out["diagnostics"])


def test_an_unresolved_target_is_never_complete(capsys):
    """e2e MAJOR-2: estate answers a name it cannot resolve with `resolved: false` and zero
    rows; the shim must not certify that empty answer as `complete: true`."""
    miss = [{"resolved": False, "query": "tax", "dependents": [], "total": 0,
             "truncated": False, "next_cursor": None,
             "suggestions": [{"symbol": "py . src/pricing.py/tax().", "name": "tax"}]}]
    _estate_client.set_dispatch(_paged_dispatch(miss, []))
    out = _call(capsys, {"tool": "BlastRadius", "arguments": {"symbol": "tax"}})
    assert out["result"]["complete"] is False
    assert out["result"]["resolved"] is False
    assert any(d.startswith("UNRESOLVED:") for d in out["diagnostics"])
    # A resolved, uncut single page stays whole.
    hit = [{**miss[0], "resolved": True, "dependents": [{"symbol": "a"}], "total": 1}]
    _estate_client.set_dispatch(_paged_dispatch(hit, []))
    out = _call(capsys, {"tool": "BlastRadius", "arguments": {"symbol": "tax"}})
    assert out["result"]["complete"] is True
    assert not any(d.startswith("UNRESOLVED:") for d in out["diagnostics"])


def test_an_unresolved_target_is_labelled_on_every_call_path(capsys):
    """A miss without a `next_cursor` key (a tool that does not page, e.g. TraverseGraph) and a
    miss fetched with `all_pages: false` both carry the UNRESOLVED: line."""
    no_cursor = [{"resolved": False, "query": "tax", "nodes": [], "edges": [], "suggestions": []}]
    _estate_client.set_dispatch(_paged_dispatch(no_cursor, []))
    out = _call(capsys, {"tool": "TraverseGraph", "arguments": {"symbol": "tax"}})
    assert out["result"]["resolved"] is False
    assert "complete" not in out["result"]
    assert sum(d.startswith("UNRESOLVED:") for d in out["diagnostics"]) == 1
    paged_miss = [{"resolved": False, "query": "tax", "dependents": [], "total": 0,
                   "truncated": False, "next_cursor": None}]
    _estate_client.set_dispatch(_paged_dispatch(paged_miss, []))
    out = _call(capsys, {"tool": "BlastRadius", "arguments": {"symbol": "tax"},
                         "all_pages": False})
    assert any(d.startswith("UNRESOLVED:") for d in out["diagnostics"])
    # Path's miss (estate marks the operand in `unresolved` AND says `resolved: false`) and a
    # Lineage miss are labelled the same way.
    path_miss = [{"hops": [], "found": False, "depth_bounded": False, "node_bounded": False,
                  "unresolved": "from", "resolved": False, "query": "tax", "suggestions": []}]
    _estate_client.set_dispatch(_paged_dispatch(path_miss, []))
    out = _call(capsys, {"tool": "Path", "arguments": {"from": "tax", "to": "total"}})
    assert any(d.startswith("UNRESOLVED:") for d in out["diagnostics"])
    lineage_miss = [{"resolved": False, "query": "tax", "dependencies": [], "total": 0,
                     "truncated": False, "next_cursor": None}]
    _estate_client.set_dispatch(_paged_dispatch(lineage_miss, []))
    out = _call(capsys, {"tool": "Lineage", "arguments": {"symbol": "tax"}})
    assert out["result"]["complete"] is False
    assert any(d.startswith("UNRESOLVED:") for d in out["diagnostics"])
    # A resolved answer is not labelled.
    _estate_client.set_dispatch(_paged_dispatch([{"resolved": True, "nodes": [1]}], []))
    out = _call(capsys, {"tool": "TraverseGraph", "arguments": {"symbol": "tax"}})
    assert not any(d.startswith("UNRESOLVED:") for d in out["diagnostics"])


# ─────────────────────────────────────────────────────────────────────────────
# wicked-garden#1478: a code-graph read with no graph behind it is refused, never answered empty.
# Unpinned, estate's read-only MCP serves its cwd-relative default as an EMPTY in-memory store, so
# `{"matches": []}` / "0 dependents" read as "no such symbol / nothing depends on it".
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def unpinned(monkeypatch, tmp_path):
    for name in ("WICKED_ESTATE_DB", "WICKED_HOME", "WICKED_MEMORY_DB", "WICKED_RUN_ID", "WICKED_GATE_SCOPE",
                 "WICKED_WRITE_ROOTS", "WICKED_GOVERNED", "WICKED_CREW_URL", "WICKED_MCP_TOKEN",
                 "WICKED_ESTATE_BROKER", "WICKED_STORE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("WICKED_RUNTIME", "local")  # a developer's team shell must not change these tests
    monkeypatch.chdir(tmp_path)  # no ./.wicked-estate/graph.db
    _estate_client.set_db(None)
    sent: list = []

    def dispatch(requests, *, db, timeout):
        sent.append([r.get("params", {}).get("name") for r in requests if r.get("method") == "tools/call"])
        out = {r["id"]: {"jsonrpc": "2.0", "id": r["id"], "result": {"serverInfo": {"name": "wicked-estate"}}}
               for r in requests if r.get("id") is not None}
        for r in requests:
            if r.get("method") == "tools/call":
                out[r["id"]] = _envelope({"matches": [], "items": [], "total": 0})
        return out

    _estate_client.set_dispatch(dispatch)
    monkeypatch.setattr(_estate_client.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn"))
    yield sent
    _estate_client.set_db(None)


def _refused(out):
    return out.get("ok") is False and "--db" in out["reason"] and "code_graph_db" in out["reason"] \
        and "matches" not in out and "result" not in out


# The graph arm of estate's `tools/call` routing (wicked-estate crates/wicked-estate-mcp/src/lib.rs),
# written out here so dropping a tool from the shim's tuple fails a test instead of shrinking it.
ESTATE_GRAPH_ROUTED = ("SearchEntity", "RetrieveEntity", "TraverseGraph", "ExportScope", "Path", "BlastRadius", "FetchContent",
                       "ContextBundle", "RulesInventory", "rules.recall", "RankHotspots", "Communities", "Lineage",
                       "SemanticSearch")


def test_the_graph_tool_roster_matches_estate_routing():
    assert sorted(_estate_client.GRAPH_TOOLS) == sorted(ESTATE_GRAPH_ROUTED)
    # Every relayed tool is classified: a graph read, or a home-store read crew answers.
    home = {"memory.recall", "memory.list", "knowledge.recall", "knowledge.source_catalog", "knowledge.neighbors", "proposal.submit"}
    assert set(_estate_client.BROKER_TOOLS) <= set(ESTATE_GRAPH_ROUTED) | home


@pytest.mark.parametrize("tool", ESTATE_GRAPH_ROUTED)
def test_an_unpinned_graph_call_is_refused_never_empty(unpinned, capsys, tool):
    code, out = _main(capsys, ["--readonly", "call", json.dumps({"tool": tool, "arguments": {"symbol": "x"}})])
    assert code == 0 and _refused(out) and out["graph"] is None
    assert tool in out["reason"] and unpinned == []


@pytest.mark.parametrize("argv", [["search", '{"name": "resolve_db"}'], ["context", '{"query": "x"}'], ["stats"]])
def test_unpinned_search_context_and_stats_are_refused(unpinned, capsys, argv):
    code, out = _main(capsys, ["--readonly", *argv])
    assert code == 0 and _refused(out) and unpinned == []


def test_a_pin_to_a_missing_graph_is_refused_naming_it(unpinned, capsys, monkeypatch, tmp_path):
    """The confused user: a typo'd pin. A read-only estate would serve the missing file empty."""
    missing = str(tmp_path / "nope" / "graph.db")
    code, out = _main(capsys, ["--readonly", "--db", missing, "call",
                               json.dumps({"tool": "BlastRadius", "arguments": {"symbol": "x"}})])
    assert _refused(out) and missing in out["reason"] and out["graph"] == missing
    _estate_client.set_db(None)
    monkeypatch.setenv("WICKED_ESTATE_DB", missing)
    code, out = _main(capsys, ["--readonly", "search", '{"name": "x"}'])
    assert _refused(out) and missing in out["reason"] and unpinned == []


def test_wicked_home_pins_memory_not_the_graph(unpinned, capsys, monkeypatch, tmp_path):
    """WICKED_HOME (the ACP carrier's pin) names the memory/knowledge stores: graph reads are still
    refused, home-store reads still go out."""
    monkeypatch.setenv("WICKED_HOME", str(tmp_path))
    code, out = _main(capsys, ["--readonly", "call", json.dumps({"tool": "BlastRadius", "arguments": {"symbol": "x"}})])
    assert _refused(out) and unpinned == []
    for tool in ("memory.recall", "knowledge.recall", "knowledge.recall_about_code", "memory.coverage"):
        code, out = _main(capsys, ["--readonly", "call", json.dumps({"tool": tool, "arguments": {}})])
        assert "ok" not in out and out["result"] is not None
    code, out = _main(capsys, ["--readonly", "recall", '{"query": "q"}'])
    assert out == {"items": []}
    assert [t for batch in unpinned for t in batch] == ["memory.recall", "knowledge.recall",
                                                       "knowledge.recall_about_code", "memory.coverage", "memory.recall"]


def test_a_real_graph_or_an_explicit_spec_is_served(unpinned, capsys, monkeypatch, tmp_path):
    (tmp_path / ".wicked-estate").mkdir()
    (tmp_path / ".wicked-estate" / "graph.db").write_bytes(b"")
    code, out = _main(capsys, ["--readonly", "search", '{"name": "x"}'])
    assert out == {"matches": []} and unpinned == [["SearchEntity"]]  # a real (if empty) graph answers
    elsewhere = tmp_path / "other"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    db = tmp_path / "repo.db"
    db.write_bytes(b"")
    for pin in (str(db), ":memory:", "sqlite:" + str(db)):
        monkeypatch.setenv("WICKED_ESTATE_DB", pin)
        code, out = _main(capsys, ["--readonly", "call", json.dumps({"tool": "Lineage", "arguments": {"symbol": "s"}})])
        assert "ok" not in out, pin
    assert len(unpinned) == 4


def test_a_relayed_graph_call_is_not_refused(unpinned, monkeypatch):
    """A container seat: crew's broker answers from the run's graph, so no local pin is needed."""
    monkeypatch.setenv("WICKED_RUN_ID", "run-1")
    monkeypatch.setenv("WICKED_ESTATE_BROKER", "1")
    monkeypatch.setenv("WICKED_CREW_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("WICKED_MCP_TOKEN", "t")
    assert _estate_client.use_broker_for("BlastRadius") is True
    assert _estate_client.graph_refusal("BlastRadius") is None


def test_mode_reports_the_graph_pin(unpinned, capsys, tmp_path):
    code, out = _main(capsys, ["mode"])
    assert out["graph"] is None and "code_graph_db" in out["graph_refusal"]
    db = tmp_path / "g.db"
    db.write_bytes(b"")
    code, out = _main(capsys, ["--db", str(db), "mode"])
    assert out["graph"] == str(db) and out["graph_refusal"] is None


def test_a_non_ascii_scheme_is_a_path_as_estate_judges_it(unpinned, capsys):
    """estate's `is_scheme_spec` is ASCII-only: `éé:x.db` is a (missing) path it would serve empty."""
    code, out = _main(capsys, ["--readonly", "--db", "éé:missing.db", "search", '{"name": "x"}'])
    assert _refused(out) and unpinned == []
    _estate_client.set_db(None)


def test_an_unreadable_pin_is_refused_not_a_crash(unpinned, capsys, monkeypatch):
    def denied(self):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(_estate_client.Path, "is_file", denied)
    monkeypatch.setenv("WICKED_ESTATE_DB", "/locked/graph.db")
    code, out = _main(capsys, ["--readonly", "search", '{"name": "x"}'])
    assert code == 0 and _refused(out) and "could not be checked" in out["reason"]
    code, out = _main(capsys, ["mode"])
    assert code == 0 and "could not be checked" in out["graph_refusal"]


def test_the_team_store_is_the_graph(unpinned, capsys, monkeypatch):
    """A postgres:// WICKED_STORE_URL names the shared store itself: not an absent graph. It is the
    switch on its own; WICKED_RUNTIME (crew auth) selects nothing (tests/test_estate_team_store.py)."""
    monkeypatch.setenv("WICKED_STORE_URL", "postgres://db.invalid/estate?schema=estate_graph")
    assert _estate_client.graph_refusal("BlastRadius") is None
    monkeypatch.setattr(_estate_client, "stats", lambda timeout=8.0: {"nodes": 3})
    code, out = _main(capsys, ["--readonly", "stats"])
    assert out == {"nodes": 3}
    # A plain pin the shim forwards as --db overrides the profile, so a missing one is still refused.
    monkeypatch.setenv("WICKED_ESTATE_DB", "/nonexistent/graph.db")
    code, out = _main(capsys, ["--readonly", "search", '{"name": "x"}'])
    assert _refused(out) and unpinned == []


@pytest.mark.parametrize("url", [None, "", "   "])
def test_the_team_profile_without_a_store_url_is_refused_like_local(unpinned, capsys, monkeypatch, tmp_path, url):
    """#1482: WICKED_RUNTIME=team with no (or a blank) WICKED_STORE_URL has no graph either (it is crew's
    auth setting, not a store), so a graph read is refused like local mode, naming both fixes; memory
    reads still go through."""
    monkeypatch.setenv("WICKED_RUNTIME", "team")
    if url is None:
        monkeypatch.delenv("WICKED_STORE_URL", raising=False)
    else:
        monkeypatch.setenv("WICKED_STORE_URL", url)
    reason = _estate_client.graph_refusal("BlastRadius")
    assert reason and "WICKED_STORE_URL" in reason and "--db" in reason
    for argv in (["--readonly", "search", '{"name": "x"}'], ["--readonly", "context", '{"name": "x"}'],
                 ["--readonly", "stats"],
                 ["--readonly", "call", json.dumps({"tool": "BlastRadius", "arguments": {"symbol": "x"}})]):
        code, out = _main(capsys, argv)
        assert code == 0 and _refused(out) and "WICKED_STORE_URL" in out["reason"], argv
    assert unpinned == []
    assert _estate_client.graph_refusal("recall") is None
    code, out = _main(capsys, ["mode"])
    assert "WICKED_STORE_URL" in out["graph_refusal"]
    # A real graph pin is served under team mode too.
    graph = tmp_path / "graph.db"
    graph.write_bytes(b"")
    monkeypatch.setenv("WICKED_ESTATE_DB", str(graph))
    assert _estate_client.graph_refusal("BlastRadius") is None


# cx-shim DES: garden#1480, #1479, #1473, #1476 — failures are distinguishable from empty answers.

@pytest.fixture()
def dead_estate(monkeypatch, pinned_graph):
    """A real Python child exits before initialize; no shell or installed estate required."""
    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: sys.executable)

    def install(stderr, persistent=False):
        monkeypatch.setattr(_estate_client, "mcp_argv", lambda exe, db: [
            exe, "-c", "import sys; sys.stderr.write(" + repr(stderr) + "); sys.exit(1)"])
        broker = _estate_client._PersistentBroker() if persistent else None
        _estate_client.set_dispatch(broker if broker is not None else _estate_client._dispatch)
        return broker

    return install


@pytest.mark.parametrize("persistent", [False, True])
@pytest.mark.parametrize("stderr,detail", [
    ("startup detail\nlast startup error\n\n", "last startup error"),
    ("x" * 350 + "\n", "x" * 300),
    ("\n \n", "no handshake (binary missing, timed out, or exited)"),
])
def test_cli_reports_startup_stderr_instead_of_a_null_answer(dead_estate, capsys, persistent, stderr, detail):
    broker = dead_estate(stderr, persistent)
    try:
        code, out = _main(capsys, ["call", '{"tool":"SearchEntity","arguments":{"name":"x"}}'])
        assert code == 1
        assert out == {"ok": False, "reason": "estate did not start: " + detail}
        assert _estate_client.last_failure() == {"kind": "unavailable", "reason": out["reason"]}
    finally:
        if broker is not None:
            broker._close()


@pytest.mark.parametrize("action,args", [("search", {"name": "x"}), ("context", {"query": "x"})])
def test_cli_graph_consumers_do_not_report_empty_after_startup_failure(dead_estate, capsys, action, args):
    dead_estate("cannot open estate database\n")
    code, out = _main(capsys, [action, json.dumps(args)])
    assert code == 1
    assert out == {"ok": False, "reason": "estate did not start: cannot open estate database"}


def _answer_dispatch(envelope):
    def dispatch(requests, *, db, timeout):
        return {1: json.loads(_INIT_LINE), 2: envelope}
    return dispatch


@pytest.fixture(params=[
    {},
    {2: None},
    {2: []},
    {2: {"jsonrpc": "2.0", "id": 2}},
    {2: {"id": 2, "result": None}},
    {2: {"id": 2, "result": [], "error": None}},
])
def incomplete_call(request, pinned_graph):
    _estate_client.set_dispatch(lambda requests, *, db, timeout: {
        1: json.loads(_INIT_LINE), **request.param})


@pytest.mark.parametrize("method", ["search", "context"])
def test_graph_consumers_raise_when_only_the_handshake_landed(incomplete_call, method):
    reason = "estate answered the handshake but not the call"
    with pytest.raises(_estate_client.EstateUnavailable, match=reason):
        getattr(_estate_client, method)("x")
    assert _estate_client.last_failure() == {"kind": "unavailable", "reason": reason}


@pytest.mark.parametrize("all_pages", [False, True])
def test_cli_call_fails_when_only_the_handshake_landed(incomplete_call, capsys, all_pages):
    code, out = _main(capsys, ["call", json.dumps({"tool": "SearchEntity", "all_pages": all_pages})])
    assert code == 1
    assert out == {"ok": False, "reason": "estate answered the handshake but not the call"}


def test_cli_call_accepts_a_completed_json_null(pinned_graph, capsys):
    _estate_client.set_dispatch(_answer_dispatch(_envelope(None)))
    code, out = _main(capsys, ["call", '{"tool":"SearchEntity"}'])
    assert code == 0
    assert out == {"result": None, "diagnostics": []}
    assert _estate_client.last_failure() is None


def _error_answer():
    return {"jsonrpc": "2.0", "id": 2, "result": {"isError": True, "content": [
        {"type": "text", "text": "unknown entity parameter"},
        {"type": "text", "text": "STALENESS: 2 commits\n\nCLAMPED: limit=200"},
        {"type": "text", "text": "LEXICAL-FALLBACK: embeddings unavailable"},
    ]}}


def _rpc_error_answer():
    return {"jsonrpc": "2.0", "id": 2,
            "error": {"code": -32602, "message": "invalid entity parameter"}}


@pytest.mark.parametrize("method", ["call", "call_blocks", "call_all_pages"])
def test_top_level_rpc_errors_record_the_message(pinned_graph, method):
    _estate_client.set_dispatch(_answer_dispatch(_rpc_error_answer()))
    assert getattr(_estate_client, method)("SearchEntity", {}) is None
    assert _estate_client.last_failure() == {"kind": "error", "text": "invalid entity parameter",
                                           "diagnostics": []}


def test_cli_call_reports_top_level_rpc_errors(pinned_graph, capsys):
    _estate_client.set_dispatch(_answer_dispatch(_rpc_error_answer()))
    code, out = _main(capsys, ["call", '{"tool":"SearchEntity"}'])
    assert code == 1
    assert out == {"error": "invalid entity parameter", "diagnostics": []}


@pytest.mark.parametrize("action,args", [("search", {"name": "x"}), ("context", {"query": "x"})])
def test_cli_graph_errors_include_diagnostics(pinned_graph, capsys, action, args):
    _estate_client.set_dispatch(_answer_dispatch(_error_answer()))
    code, out = _main(capsys, [action, json.dumps(args)])
    assert code == 1
    assert out == {"ok": False, "reason": "unknown entity parameter", "diagnostics": [
        "STALENESS: 2 commits", "CLAMPED: limit=200", "LEXICAL-FALLBACK: embeddings unavailable"]}


def test_fail_open_documentation_describes_cli_failure_shapes():
    contract = _estate_client.__doc__.split("Fail-open contract", 1)[1].split("Cross-platform", 1)[0]
    contract = " ".join(contract.split())
    assert 'CLI `call` surfaces a tool `isError` as ``{"error": …, "diagnostics": [...]}``' in contract
    assert 'unavailable/refused and `search`/`context` failures' in contract
    assert '``{"ok": false, "reason": …}``' in contract


@pytest.mark.parametrize("all_pages", [False, True])
def test_cli_tool_errors_preserve_text_and_every_diagnostic(pinned_graph, capsys, all_pages):
    _estate_client.set_dispatch(_answer_dispatch(_error_answer()))
    code, out = _main(capsys, ["call", json.dumps({"tool": "SearchEntity", "arguments": {},
                                                "all_pages": all_pages})])
    assert code == 1
    assert out == {"error": "unknown entity parameter", "diagnostics": [
        "STALENESS: 2 commits", "CLAMPED: limit=200", "LEXICAL-FALLBACK: embeddings unavailable"]}


@pytest.mark.parametrize("answer", [_error_answer(), _rpc_error_answer()])
def test_call_raw_returns_the_error_envelope_itself(pinned_graph, answer):
    _estate_client.set_dispatch(_answer_dispatch(answer))
    assert _estate_client.call_raw("SearchEntity", {}) == answer


@pytest.mark.parametrize("method", ["call", "call_blocks", "call_all_pages"])
def test_low_level_errors_stay_fail_open_and_keep_failure_details(pinned_graph, method):
    _estate_client.set_dispatch(_answer_dispatch(_error_answer()))
    assert getattr(_estate_client, method)("SearchEntity", {}) is None
    assert _estate_client.last_failure() == {"kind": "error", "text": "unknown entity parameter",
                                           "diagnostics": ["STALENESS: 2 commits", "CLAMPED: limit=200",
                                                           "LEXICAL-FALLBACK: embeddings unavailable"]}


@pytest.mark.parametrize("method", ["search", "context"])
def test_graph_consumers_raise_on_tool_errors(pinned_graph, method):
    _estate_client.set_dispatch(_answer_dispatch(_error_answer()))
    with pytest.raises(_estate_client.EstateUnavailable, match="unknown entity parameter"):
        getattr(_estate_client, method)("x")


@pytest.mark.parametrize("method", ["call", "call_blocks", "call_raw", "call_all_pages"])
def test_unpinned_python_graph_calls_are_refused_before_dispatch(unpinned, method):
    assert getattr(_estate_client, method)("SearchEntity", {"name": "x"}) is None
    failure = _estate_client.last_failure()
    assert failure["kind"] == "refused" and "--db" in failure["reason"]
    assert unpinned == []


@pytest.mark.parametrize("method", ["search", "context"])
def test_unpinned_python_graph_consumers_raise_instead_of_answering_empty(unpinned, method):
    with pytest.raises(_estate_client.EstateUnavailable, match="--db"):
        getattr(_estate_client, method)("x")
    assert unpinned == []


def test_unpinned_memory_and_knowledge_calls_stay_fail_open(unpinned):
    _estate_client.set_dispatch(lambda requests, *, db, timeout: {})
    assert _estate_client.graph_refusal("memory.recall") is None
    assert _estate_client.call("memory.recall", {"query": "x"}) is None
    assert _estate_client.last_failure()["kind"] == "unavailable"
    assert _estate_client.call("knowledge.recall", {"query": "x"}) is None
    assert _estate_client.last_failure()["kind"] == "unavailable"


@pytest.mark.parametrize("payload", [{"matches": []}, None])
def test_completed_empty_answers_reset_the_previous_failure(pinned_graph, payload):
    _estate_client.set_dispatch(lambda requests, *, db, timeout: {})
    assert _estate_client.call("SearchEntity", {}) is None
    assert _estate_client.last_failure()["kind"] == "unavailable"
    _estate_client.set_dispatch(_answer_dispatch(_envelope(payload)))
    assert _estate_client.call("SearchEntity", {}) == payload
    assert _estate_client.last_failure() is None


@pytest.mark.parametrize("keys", [{"args": {}}, {"args": {}, "limt": 1}])
def test_cli_rejects_unknown_call_keys_and_names_arguments(unpinned, capsys, keys):
    code, out = _main(capsys, ["call", json.dumps({"tool": "SearchEntity", **keys})])
    assert code == 1
    assert "arguments" in out["error"]
    assert all(key in out["error"] for key in keys)
    assert unpinned == []


@pytest.mark.parametrize("store", [None, ":memory:"])
def test_unresolved_diagnostic_names_the_store_and_index_remedy(monkeypatch, store):
    monkeypatch.setattr(_estate_client, "_graph_selection", lambda: (store, None))
    blocks = _estate_client.flag_unresolved({"result": {"resolved": False}, "diagnostics": []})
    line, = blocks["diagnostics"]
    assert line.startswith("UNRESOLVED:")
    assert (store or "estate's default store") in line
    assert "wicked-estate index" in line and "--db" in line


# cx-shim2 DES: garden#1492, #1493 — relay failures and per-thread diagnostics.

def test_last_failure_is_local_to_the_calling_thread(pinned_graph):
    failed = threading.Barrier(2, timeout=5)
    succeeded = threading.Barrier(2, timeout=5)

    def dispatch(requests, *, db, timeout):
        if requests[-1]["params"]["arguments"]["name"] == "fail":
            return {}
        return {1: json.loads(_INIT_LINE), 2: _envelope({"matches": []})}

    _estate_client.set_dispatch(dispatch)

    def failing_reader():
        result = _estate_client.call("SearchEntity", {"name": "fail"})
        failed.wait()
        succeeded.wait()
        return result, _estate_client.last_failure()

    def successful_reader():
        failed.wait()
        result = _estate_client.call("SearchEntity", {"name": "ok"})
        succeeded.wait()
        return result, _estate_client.last_failure()

    with ThreadPoolExecutor(max_workers=2) as pool:
        failure = pool.submit(failing_reader)
        success = pool.submit(successful_reader)
        failed_result, failed_detail = failure.result(timeout=10)
        successful_result, successful_detail = success.result(timeout=10)

    assert failed_result is None
    assert failed_detail == {
        "kind": "unavailable",
        "reason": "estate did not start: no handshake (binary missing, timed out, or exited)",
    }
    assert successful_result == {"matches": []}
    assert successful_detail is None


def test_spawn_transport_uses_utf8_with_replacement(monkeypatch):
    captured = {}

    class Proc:
        returncode = 0

        def communicate(self, input=None, timeout=None):
            return _INIT_LINE + "\n", ""

    def popen(argv, **kwargs):
        captured.update(kwargs)
        return Proc()

    monkeypatch.setattr(_estate_client, "resolve_mcp_bin", lambda: "fake-estate-mcp")
    monkeypatch.setattr(_estate_client.subprocess, "Popen", popen)
    assert 1 in _estate_client._dispatch([_estate_client._initialize_request()], db=None, timeout=1)
    assert captured.get("encoding") == "utf-8"
    assert captured.get("errors") == "replace"
    assert "text" not in captured


@pytest.mark.parametrize("transport", ["persistent", "spawn"])
def test_governed_python_call_keeps_the_no_pin_refusal(monkeypatch, tmp_path, transport):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("WICKED_RUN_ID", "run-no-pin")
    if transport == "spawn":
        _estate_client.set_dispatch(_estate_client._dispatch)
    else:
        assert isinstance(_estate_client._active_dispatch, _estate_client._PersistentBroker)
    reason = _estate_client.governed_refusal()
    assert reason and "no estate store is pinned" in reason
    # A memory read uses the transport: the graph guard must not mask this refusal.
    assert _estate_client.call("memory.recall", {"query": "x"}) is None
    assert _estate_client.last_failure() == {"kind": "refused", "reason": reason}

