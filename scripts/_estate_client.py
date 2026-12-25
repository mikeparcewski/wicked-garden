"""
Reach-shim: let garden's Python hooks (and other non-MCP callers) reach
wicked-estate's **stdio** MCP server.

Background
----------
wicked-estate ships a single stdio JSON-RPC 2.0 MCP binary
(`wicked-estate-mcp`): newline-delimited requests on stdin, one response per
request on stdout. There is no HTTP daemon and no port — so the brain-era
pattern (resolve a port → POST http://localhost:PORT/api, as the retired
brain-era `_brain_port.py` did) does not apply. This module owns
binary/DB resolution, a health probe, and a fail-open call surface, so a hook
never hard-crashes when estate is missing or slow.

Transport
---------
**Persistent stdio broker** (default): a single `wicked-estate-mcp` subprocess
is kept alive for the Python process lifetime. All dispatches are serialized
through a lock; the initialize handshake is done once at startup, so hot-path
calls pay only the JSON encode/decode + pipe round-trip cost (~1ms vs ~80ms for
spawn-per-call). On subprocess death the broker reconnects once; on a second
death it degrades gracefully. Set `WICKED_ESTATE_PERSISTENT=0` to fall back to
spawn-per-call (useful for debugging or when strict process isolation matters).

**Spawn-per-call** (fallback / escape hatch): each call spawns
`wicked-estate-mcp`, does the `initialize` handshake, issues one `tools/call`,
parses the result, and lets the process exit on stdin EOF. Available via
`set_dispatch(_dispatch)` or `WICKED_ESTATE_PERSISTENT=0` env var.

The spawn-vs-broker choice is an implementation detail behind a single seam:
`_dispatch()` / `_PersistentBroker.__call__()` (installed as `_active_dispatch`
and swappable via `set_dispatch()`). Every public function routes through it, so
**no caller changes** when the transport does.

Governed / read-only mode (wicked-garden #1130, DES-GROUNDING-001 §7)
------------------------------------------------------------------
A governed worker (a unit of a wicked-crew run, `WICKED_RUN_ID` set) grounds
through THIS shim, never through a Claude-Code-registered MCP server (an
organization-managed `allowedMcpServers` allowlist drops that silently) and
never through the raw write CLI. In that mode every spawn is
``wicked-estate-mcp --readonly [--db <store>]``:

* ``--readonly`` is spelled literally — the MCP detects read-only by the exact
  token and refuses every write tool except the safe ``proposal.submit``.
  Read-only is on when a governed-unit marker is present (`GOVERNED_MARKERS`:
  `WICKED_RUN_ID` — stamped on the worker's OWN environment by BOTH carriers
  since wicked-core 0.7.26 (R12, `stamp_run_markers`), the PRIMARY cue — or
  the fence env the wrapped carrier sets on the worker, `WICKED_GATE_SCOPE` /
  `WICKED_WRITE_ROOTS`), when the caller passed ``--governed`` / ``--readonly``
  on the backend argv (`parse_cli_flags` / `set_governed` / `set_readonly`), or
  when ``WICKED_GOVERNED`` / ``WICKED_ESTATE_READONLY`` is truthy (wicked-core
  sets ``WICKED_ESTATE_READONLY=1`` on every worker child since 0.7.26, D-7).
  The skill text's handed-context definition (a phase directive / the
  governed-worker skill) CONFIRMS what the markers say.
* The store must be PINNED: ``--db <path>`` on the backend argv, or
  ``WICKED_ESTATE_DB`` / ``WICKED_HOME`` / ``WICKED_MEMORY_DB`` in the worker
  environment, or a team store (``WICKED_STORE_URL`` naming ``postgres://``).
  A Postgres pin is trimmed once, must carry ``?schema=<name>`` (else it is
  refused before anything connects), and reaches the spawned MCP in its
  environment only, never on argv (`child_env`). Under a team store an
  explicit local graph pin still wins and is warned about (`store_warning`).
  In a governed run an unpinned store is REFUSED (no spawn,
  `governed_refusal()` names the fix) — an unpinned MCP would resolve the
  operator's defaults, which is exactly the leak the fence denies.
* Backends forward the flags instead of dropping them: `parse_cli_flags(argv)`
  strips ``--readonly`` / ``--db`` anywhere on argv and REJECTS any other
  ``--flag`` (a misspelling such as ``--read-only`` must never fall through —
  the MCP would run write-capable). The wicked-core gate hook allows a shim
  invocation only with ``--readonly`` AND a pinned store (core #471); this
  module produces exactly that argv shape for the spawned MCP.

Container seats: the broker relay (wicked-core#1018)
----------------------------------------------------
A seat on wicked-crew's container floor has no estate of its own: the host's
stores are never mounted into it (SQLite WAL across the VM file share is a
corruption risk), the seat image ships no ``wicked-estate-mcp``, and no store
pin reaches it. Its one way out is wicked-crew's broker, which every governed
unit can reach with ``WICKED_CREW_URL`` + ``WICKED_MCP_TOKEN`` (a token bound
to that unit). So in a governed unit that cannot reach estate locally (the
container marker ``WICKED_ESTATE_BROKER`` is set, no store is pinned, or no
``wicked-estate-mcp`` resolves) and that holds the broker channel, every call
is RELAYED: ``POST <WICKED_CREW_URL>/api/v1/mcp/call {token, subject:
"mcp:estate/<tool>", args}``. Crew answers it on the host, scoped to the run
the token belongs to: the read-only lookups plus ``proposal.submit``, exactly
what a ``--readonly`` MCP allows. No caller changes: the relay is one more
transport behind the same seam (`_transport`). With neither a pinned local
store nor the broker channel, a governed unit still fails closed with a reason
(`governed_refusal`).

Some tools only crew can answer, so a governed unit sends them to the broker
even with a local store pinned (`CREW_ANSWERED_TOOLS`): the knowledge reads,
filtered by what the unit may see, the memory reads, scoped to the run's
project, and ``rules.recall``, the steering rules in
force for the run's project (the set the run's rule judge reads). A local store
in a run is its code graph, which holds no steering rules, so ``rules.recall``
in a governed unit is never answered locally: without the broker channel it
comes back empty, with the reason.

Fail-open contract
------------------
Low-level calls are fail-open: on a missing binary, spawn failure, timeout,
non-zero exit, malformed JSON, or a tool `isError`, they return a safe empty
value (`False` / `None` / `[]`). `last_failure()` distinguishes unavailable,
refused and errored calls from completed empty answers. The graph consumers
`search` and `context` raise `EstateUnavailable` when a failure is recorded;
CLI `call` surfaces a tool `isError` as ``{"error": …, "diagnostics": [...]}``,
while unavailable/refused and `search`/`context` failures surface as
``{"ok": false, "reason": …}``.

Cross-platform
--------------
Pure stdlib. `subprocess` with an argv list (no shell). `shutil.which` resolves
`.exe`/`.cmd` on Windows. All paths via `pathlib`; all wire framing via `json`.
The broker uses `threading.Lock` + `queue.Queue` — both stdlib, cross-platform.
"""

import atexit
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

# ─────────────────────────────────────────────────────────────────────────────
# Resolution — binary + graph DB (mirrors the binary's own --db > env > default)
# ─────────────────────────────────────────────────────────────────────────────

_MCP_BIN_NAME = "wicked-estate-mcp"
_CLI_BIN_NAME = "wicked-estate"
_DEFAULT_DB_REL = ".wicked-estate/graph.db"


def _which_or_local(name: str) -> Optional[str]:
    """Resolve an executable: PATH first, then the common ~/.local/bin install.

    `shutil.which` already appends the right extensions on Windows; the
    ~/.local/bin fallback checks the bare name and a `.exe` sibling so a
    user-local cargo/npm install is found even when it is not on PATH.
    """
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".local" / "bin"
    for candidate in (local / name, local / f"{name}.exe"):
        if candidate.is_file():
            return str(candidate)
    return None


def resolve_mcp_bin() -> Optional[str]:
    """Path to the `wicked-estate-mcp` binary, or None if unresolvable.

    Order: WICKED_ESTATE_MCP_BIN env override > PATH > ~/.local/bin.
    """
    override = os.environ.get("WICKED_ESTATE_MCP_BIN")
    if override and Path(override).is_file():
        return override
    return _which_or_local(_MCP_BIN_NAME)


def resolve_estate_bin() -> Optional[str]:
    """Path to the `wicked-estate` CLI (used by stats()), or None.

    Order: WICKED_ESTATE_BIN env override > PATH > ~/.local/bin.
    """
    override = os.environ.get("WICKED_ESTATE_BIN")
    if override and Path(override).is_file():
        return override
    return _which_or_local(_CLI_BIN_NAME)


def _graph_selection() -> "tuple[Optional[str], Optional[str]]":
    """(graph spec, where it came from), each Postgres spec classified once and normalised.

    Order: an explicit `--db` (`set_db` / `parse_cli_flags`) > WICKED_ESTATE_DB > the team store
    (WICKED_STORE_URL naming postgres://) > <cwd>/.wicked-estate/graph.db (if present) > None.
    Under team the cwd default is never used: serving it would be silently local.
    """
    if _db_override:
        return classify_store(_db_override)[0], DB_FLAG
    env_db = os.environ.get("WICKED_ESTATE_DB")
    if env_db:
        return classify_store(env_db)[0], "WICKED_ESTATE_DB"
    team = team_store()
    if team:
        return team, STORE_URL_ENV
    try:
        candidate = Path.cwd() / _DEFAULT_DB_REL
        if candidate.is_file():
            return str(candidate), None
    except OSError:
        pass
    return None, None


def resolve_db() -> Optional[str]:
    """Resolve the graph store spec, mirroring the binary's own resolution (`_graph_selection`).

    When None, callers omit `--db` and let the binary apply its default, so we never fight the
    binary's resolution — we only *pin* it when we have a concrete answer. `:memory:` is honoured
    (passed through) for tests. A Postgres spec comes back trimmed; it is forwarded in the child
    environment only (`child_env`), never on argv.
    """
    return _graph_selection()[0]


# ─────────────────────────────────────────────────────────────────────────────
# Team store (Postgres) — the switch is WICKED_STORE_URL alone (wicked-estate D-6)
# ─────────────────────────────────────────────────────────────────────────────

STORE_URL_ENV = "WICKED_STORE_URL"
DOMAIN_STORE_ENV = ("WICKED_MEMORY_DB", "WICKED_KNOWLEDGE_DB", "WICKED_XEDGE_DB")
# WICKED_RUNTIME is wicked-crew's auth setting; estate no longer selects a store from it, and the
# estate child never sees it (a crew seat's WICKED_RUNTIME=team must not change estate's store).
RUNTIME_ENV = "WICKED_RUNTIME"
PG_REDACTED = "[configured Postgres store]"
_PG_SCHEME = re.compile(r"^postgres(?:ql)?://", re.IGNORECASE)
# Also matches a spec a Path() round-trip collapsed to one slash.
_PG_ANY = re.compile(r"\bpostgres(?:ql)?:/+[^\s\"<>\\]+", re.IGNORECASE)


def classify_store(spec: str) -> "tuple[str, bool]":
    """(spec, is_postgres): a Postgres pin is trimmed; a local filename keeps its exact bytes.

    The same rule as wicked-crew `classifyEstateStore`: the scheme test is case-insensitive so an
    uppercase scheme is still kept off argv, and then refused by `pg_spec_problem`.
    """
    trimmed = spec.strip()
    if _PG_SCHEME.match(trimmed):
        return trimmed, True
    return spec, False


def pg_spec_problem(spec: str, source: str) -> Optional[str]:
    """Why a (normalised) Postgres spec named by `source` cannot be used, or None. Never echoes it."""
    if not (spec.startswith("postgres://") or spec.startswith("postgresql://")):
        return f"{source} names a Postgres store with an uppercase scheme: use lowercase postgres:// or postgresql://"
    if "#" in spec:
        return f"{source} names a Postgres store with a # fragment: percent-encode it as %23"
    _, sep, query = spec.partition("?")
    schemas = urllib.parse.parse_qs(query, keep_blank_values=True).get("schema", []) if sep else []
    if not schemas or any(not value.strip() for value in schemas):
        return (f"{source} names a Postgres store without ?schema=<name>: a team store URL must carry "
                "a non-blank schema (one schema per store); refusing before connecting")
    return None


def team_store() -> Optional[str]:
    """The team store (WICKED_STORE_URL, trimmed) when it names Postgres, else None."""
    spec, postgres = classify_store(os.environ.get(STORE_URL_ENV, ""))
    return spec if postgres else None


def store_problem() -> Optional[str]:
    """The reason no estate store may be opened with this configuration, or None.

    Checks every Postgres pin this process would forward: the graph and the memory, knowledge and
    xedge pins. Named by variable, never by value.
    """
    graph, source = _graph_selection()
    if graph is not None:
        spec, postgres = classify_store(graph)
        if postgres:
            problem = pg_spec_problem(spec, source or STORE_URL_ENV)
            if problem:
                return problem
    for key in DOMAIN_STORE_ENV:
        spec, postgres = classify_store(os.environ.get(key, ""))
        if postgres:
            problem = pg_spec_problem(spec, key)
            if problem:
                return problem
    return None


def store_warning() -> Optional[str]:
    """Set when a team store is configured but an explicit LOCAL graph pin outranks it."""
    if team_store() is None:
        return None
    graph, source = _graph_selection()
    if source in (DB_FLAG, "WICKED_ESTATE_DB") and graph is not None and not classify_store(graph)[1]:
        return (f"warning: {STORE_URL_ENV} names a team Postgres store, but {source} names a local "
                "store; estate serves that local store, not the team store")
    return None


_announced: set = set()


def _announce(text: Optional[str]) -> None:
    """Say a store warning or problem on stderr, once per process."""
    if text and text not in _announced:
        _announced.add(text)
        sys.stderr.write(f"wicked-estate shim: {text}\n")


def _local_store_refusal() -> Optional[str]:
    """For a call estate serves LOCALLY (not crew's broker): the store problem, announced on stderr
    and recorded as a `refused` failure; else None, after announcing any team/local warning."""
    problem = store_problem()
    if problem:
        _announce(problem)
        _set_failure({"kind": "refused", "reason": problem})
        return problem
    _announce(store_warning())
    return None


def store_display(spec: Optional[str], source: Optional[str] = None) -> Optional[str]:
    """How a status surface names a store: a Postgres spec by its variable, never its value."""
    if spec is None or not classify_store(spec)[1]:
        return spec
    return f"Postgres ({source or STORE_URL_ENV})"


def redact(text: Any) -> Any:
    """Remove configured Postgres specs (raw and normalised) and any postgres:// URL from text.

    Strings inside dicts and lists are redacted too. The same rule as wicked-crew
    `redactPostgresUrls`; applied to failure and status text only, never to a tool's answer.
    """
    if isinstance(text, dict):
        return {k: redact(v) for k, v in text.items()}
    if isinstance(text, list):
        return [redact(v) for v in text]
    if not isinstance(text, str):
        return text
    configured = [os.environ.get(k) for k in (STORE_URL_ENV, "WICKED_ESTATE_DB") + DOMAIN_STORE_ENV]
    specs: set = set()
    for raw in configured + [_db_override]:
        if raw:
            spec, postgres = classify_store(raw)
            if postgres:
                # Also the forms a Path() round-trip leaves (posix `:/`, Windows `:\`).
                specs.update((raw, spec, spec.replace("://", ":/", 1),
                              spec.replace("://", ":\\", 1).replace("/", "\\")))
    # Longest first: one configured URL may be a prefix of another (a later replacement must
    # never be left a credential-bearing remainder).
    for spec in sorted(specs, key=len, reverse=True):
        text = text.replace(spec, PG_REDACTED)
    return _PG_ANY.sub(PG_REDACTED, text)


# ─────────────────────────────────────────────────────────────────────────────
# Governed / read-only mode — the argv contract the gate hook allows (#1130)
# ─────────────────────────────────────────────────────────────────────────────

# Governed-unit markers — any of these non-empty in the environment means "you are a
# unit of a wicked-crew run". `WICKED_RUN_ID` (with `WICKED_RUN_UNIT` / `WICKED_RUN_AGENT`)
# is stamped on the worker's OWN Command env by BOTH carriers since wicked-core 0.7.26
# (`execute_wrapped::stamp_run_markers`, DES-L4 PR-③ / R12) and inherited by this shim and
# the `wicked-estate-mcp` it spawns (which stamps `proposal.submit` provenance from it) —
# the PRIMARY marker (it closes garden #1134 HIGH-1: before 0.7.26 only the estate MCP
# server's launch env carried it). The fence env the WRAPPED carrier also sets on the
# worker Command stays a second marker (`WICKED_WRITE_ROOTS` / `WICKED_GATE_SCOPE`); the
# ACP carrier sets the run markers and `WICKED_ESTATE_DB` / `WICKED_ESTATE_READONLY` on
# its child too. `--governed` / WICKED_GOVERNED=1 let a seat (or a launcher) say so
# explicitly, and the skill text's handed-context definition confirms it.
GOVERNED_RUN_ENV = "WICKED_RUN_ID"
GOVERNED_MARKERS = (GOVERNED_RUN_ENV, "WICKED_GATE_SCOPE", "WICKED_WRITE_ROOTS")
GOVERNED_ENV = "WICKED_GOVERNED"              # explicit override (any truthy value)
GOVERNED_FLAG = "--governed"                  # explicit override on the backend argv
READONLY_ENV = "WICKED_ESTATE_READONLY"       # explicit read-only opt-in outside a run
# Any of these, non-empty in the worker environment, pins the store the spawned
# MCP resolves (the same set wicked-core's shim allow rule reads: core #471).
STORE_PIN_ENV = ("WICKED_ESTATE_DB", "WICKED_HOME", "WICKED_MEMORY_DB")
READONLY_FLAG = "--readonly"                  # exact token — the MCP matches it literally
DB_FLAG = "--db"
# The run's studio project id, stamped on the worker env by wicked-core's WRAPPED
# carrier since core-ts 0.7.29 (BC-79). When set, it is the authoritative scope for
# capture proposals (`facets.project`), overriding whatever the worker self-derived;
# absent/blank (older cores, or a non-run invocation) it changes nothing.
RUN_PROJECT_ENV = "WICKED_RUN_PROJECT"
# The broker relay (wicked-core#1018). wicked-core sets the marker on a container seat whose
# gateway reaches crew's broker; the URL and the unit-bound token are on every governed unit.
BROKER_ENV = "WICKED_ESTATE_BROKER"
CREW_URL_ENV = "WICKED_CREW_URL"
MCP_TOKEN_ENV = "WICKED_MCP_TOKEN"
BROKER_SUBJECT_PREFIX = "mcp:estate/"
# The broker's own per-call deadline is 30 s; the HTTP wait outlasts it so the broker, not the
# client, decides a slow call (a proposal that timed out client-side may still have landed).
BROKER_MIN_TIMEOUT_S = 35.0
# The tools crew relays (`wicked-crew` `src/mcp/estate-relay.ts`): what `list-tools` reports in
# relay mode. A tool off this list is refused by the broker with its reason.
BROKER_TOOLS = (
    "SearchEntity", "RetrieveEntity", "TraverseGraph", "ExportScope", "Path", "BlastRadius", "Lineage",
    "RankHotspots", "Communities", "RulesInventory", "rules.recall", "memory.recall",
    "memory.list", "knowledge.recall", "knowledge.source_catalog", "knowledge.neighbors", "proposal.submit",
)
# The knowledge reads estate filters by what the caller may see (DES-KNOWLEDGE-DATA-001 §4.3): a live
# source's structure and the shapes built on it come back only for a `visible` set, and only crew knows a
# unit's (the person's per-source switches for its project). So a governed unit that holds the broker
# channel always relays these, even with a local estate pinned: crew sets `visible` and re-checks the
# answer. Locally they answer dep-free knowledge only (estate's empty default set).
VISIBLE_TOOLS = ("knowledge.recall", "knowledge.source_catalog", "knowledge.neighbors")
# The memory reads. The memory store is the person's, for every project; a pinned code graph
# (`WICKED_ESTATE_DB`) does not narrow it. Only crew scopes an answer to the run's own project, so a
# governed unit that holds the broker channel always relays these too.
MEMORY_TOOLS = ("memory.recall", "memory.list")
# The steering rules in force for the run's project: crew answers `rules.recall` from the set its
# rule judge reads (`src/mcp/estate-relay.ts`). The run's local store is its code graph, which holds
# no steering rules, so a governed unit always asks crew, host seats included.
RULES_TOOL = "rules.recall"
# What a governed unit always sends to crew (`use_broker_for`).
CREW_ANSWERED_TOOLS = VISIBLE_TOOLS + MEMORY_TOOLS + (RULES_TOOL,)

_readonly_flag: bool = False                  # set by --readonly / set_readonly()
_governed_flag: bool = False                  # set by --governed / set_governed()
_db_override: Optional[str] = None            # set by --db <path> / set_db()


def set_governed(flag: bool = True) -> None:
    """Declare this process a governed unit (`--governed`): read-only + pinned store required."""
    global _governed_flag
    _governed_flag = bool(flag)


def set_readonly(flag: bool = True) -> None:
    """Force read-only spawns (`--readonly` on the MCP argv) for this process."""
    global _readonly_flag
    _readonly_flag = bool(flag)


def set_db(path: Optional[str]) -> None:
    """Pin the store the spawned MCP opens (`--db <path>`); None clears the pin."""
    global _db_override
    _db_override = path or None


def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() not in ("", "0", "false", "no")


def governed_marker() -> Optional[str]:
    """Which cue says "governed unit": the `--governed` flag, `WICKED_GOVERNED`, or the
    first `GOVERNED_MARKERS` variable set in the environment. None = no marker seen
    (which does NOT prove a human session — see the module docstring)."""
    if _governed_flag:
        return GOVERNED_FLAG
    if _env_truthy(GOVERNED_ENV):
        return GOVERNED_ENV
    for name in GOVERNED_MARKERS:
        if os.environ.get(name, "").strip():
            return name
    return None


def is_governed() -> bool:
    """True when any governed-unit marker is present (`governed_marker`)."""
    return governed_marker() is not None


def read_only() -> bool:
    """Spawn the MCP with `--readonly`? Governed run, explicit flag, or env opt-in."""
    return _readonly_flag or is_governed() or _env_truthy(READONLY_ENV)


def store_pinned() -> bool:
    """Is the store named — `--db` on argv, a pin variable in the environment, or a team store
    (WICKED_STORE_URL naming postgres://, which is never the operator's local default)?"""
    return (bool(_db_override) or any(os.environ.get(k, "").strip() for k in STORE_PIN_ENV)
            or team_store() is not None)


def broker_channel() -> Optional[tuple]:
    """``(url, token)`` for crew's broker when this unit holds the channel, else None."""
    url = os.environ.get(CREW_URL_ENV, "").strip().rstrip("/")
    token = os.environ.get(MCP_TOKEN_ENV, "").strip()
    if not url or not token or not (url.startswith("http://") or url.startswith("https://")):
        return None
    return url, token


def use_broker() -> bool:
    """Relay through crew's broker? A governed unit that holds the broker channel and cannot
    reach estate locally: the container marker is set, no store is pinned, or no
    `wicked-estate-mcp` resolves (module docstring, wicked-core#1018)."""
    if not is_governed() or broker_channel() is None:
        return False
    return _env_truthy(BROKER_ENV) or not store_pinned() or resolve_mcp_bin() is None


def use_broker_for(tool: Optional[str]) -> bool:
    """`use_broker`, plus: a read in `VISIBLE_TOOLS` or `MEMORY_TOOLS` relays whenever this governed unit
    holds the broker channel, so crew decides what it may see; and `rules.recall` in a governed unit always
    goes to crew (with no channel, `_broker_dispatch` answers nothing and says why), never the local
    code graph."""
    if tool == RULES_TOOL and is_governed():
        return True
    if tool in VISIBLE_TOOLS + MEMORY_TOOLS and is_governed() and broker_channel() is not None:
        return True
    return use_broker()


def transport_name(tool: Optional[str] = None) -> Optional[str]:
    """``broker`` (relayed), ``local`` (spawn a pinned `wicked-estate-mcp`), or None (refused), for
    `tool` (default: any tool outside `CREW_ANSWERED_TOOLS`)."""
    if use_broker_for(tool):
        return "broker"
    return None if governed_refusal() else "local"


def governed_refusal() -> Optional[str]:
    """The reason NOT to call estate: a governed run with no pinned store and no broker
    channel. None = clear to go.

    Belt-and-braces with the gate hook (which denies the same shape as `no-pin`):
    the shim never resolves the operator's default stores from inside a run. A unit
    that holds the broker channel relays instead (`use_broker`): crew picks the store.
    """
    marker = governed_marker()
    if marker is None or store_pinned() or use_broker():
        return None
    return (
        f"governed unit ({marker} is set) but no estate store is pinned and no broker "
        f"channel is present: pass {DB_FLAG} <path> or set {' / '.join(STORE_PIN_ENV)} "
        f"(or {STORE_URL_ENV} for a team store) in "
        f"the worker environment, or run where wicked-crew hands the unit {CREW_URL_ENV} "
        f"and {MCP_TOKEN_ENV} (its estate relay); refusing to spawn wicked-estate-mcp "
        "against an unpinned store (it would resolve the operator's defaults)"
    )


# The tools estate answers from the GRAPH store (the `--db` spec), as its MCP routes them
# (wicked-estate `crates/wicked-estate-mcp/src/lib.rs`, the graph arm of `tools/call`). Every
# other tool reads the memory / knowledge stores under WICKED_HOME.
GRAPH_TOOLS = (
    "SearchEntity", "RetrieveEntity", "TraverseGraph", "ExportScope", "Path", "BlastRadius", "FetchContent",
    "ContextBundle", "RulesInventory", "rules.recall", "RankHotspots", "Communities", "Lineage",
    "SemanticSearch",
)


def _is_scheme_spec(spec: str) -> bool:
    """`sqlite:` / `postgres://` (two or more scheme chars), so `C:\\x` is still a path (as estate judges it)."""
    head, sep, _ = spec.partition(":")
    return bool(sep) and len(head) > 1 and all((c.isascii() and c.isalnum()) or c in "+.-" for c in head)


def graph_refusal(tool: Optional[str], what: Optional[str] = None) -> Optional[str]:
    """The reason NOT to send a code-graph read, or None (wicked-garden#1478).

    With no graph pinned (`--db`, `WICKED_ESTATE_DB`, or `./.wicked-estate/graph.db`), or a pin
    naming a file that does not exist, estate answers from an EMPTY store (a read-only server serves
    a missing store empty in memory), so every symbol reads as absent and every blast radius as 0.
    That is refused with the fix instead. `WICKED_HOME` / `WICKED_MEMORY_DB` pin the memory and
    knowledge stores, never the graph. `:memory:` and `scheme:` specs are explicit and pass; a call
    relayed to crew's broker passes (crew answers from the run's graph).
    """
    if tool not in GRAPH_TOOLS or use_broker_for(tool):
        return None
    spec = resolve_db()
    # A team store (WICKED_STORE_URL naming postgres://) is the graph when no explicit pin outranks
    # it (`_graph_selection`), so it arrives here as a scheme spec. An explicit pin outranks it and
    # is checked like any other.
    if spec and (spec == ":memory:" or _is_scheme_spec(spec)):
        return None
    try:
        if spec and Path(spec).is_file():
            return None
        where = (f"the pinned graph {spec} does not exist" if spec else
                 f"no code graph is pinned (no {DB_FLAG}, no WICKED_ESTATE_DB, no {STORE_URL_ENV}, "
                 f"no ./{_DEFAULT_DB_REL})")
    except OSError as exc:  # an unreadable directory on the path: say so, never crash the caller
        where = f"the pinned graph {spec} could not be checked ({exc.__class__.__name__})"
    return (
        f"{where}, so estate would answer {what or tool} from an empty store (no matches is not an answer): "
        f"pin {DB_FLAG} <path> to the repository's code graph (wicked-crew lists it as code_graph_db "
        "in GET /api/v1/repos), or set WICKED_ESTATE_DB to it"
        + (f", or set {STORE_URL_ENV} to the team store (postgres://…?schema=<name>)" if spec is None else "")
    )


def mcp_argv(exe: str, db: Optional[str]) -> list:
    """The exact argv every transport spawns: `<exe> [--readonly] [--db <db>]`.

    A Postgres `db` never goes on argv (a password there is readable via ps): it travels in the
    child environment (`child_env`)."""
    argv = [exe]
    if read_only():
        argv.append(READONLY_FLAG)
    if db and not classify_store(db)[1]:
        argv += [DB_FLAG, db]
    return argv


def child_env(db: Optional[str]) -> dict:
    """The estate child's environment for graph `db` (already resolved by `resolve_db`).

    WICKED_RUNTIME (crew auth) and the raw WICKED_STORE_URL are dropped. A Postgres graph is
    forwarded as WICKED_STORE_URL and, until estate selects the store from WICKED_STORE_URL alone,
    the identical legacy WICKED_ESTATE_DB pin (current estate then refuses it loudly instead of
    serving a local default; wicked-crew#2124 does the same). Postgres memory, knowledge and xedge
    pins are forwarded trimmed; local paths keep their bytes.
    """
    env = {k: v for k, v in os.environ.items() if k not in (RUNTIME_ENV, STORE_URL_ENV)}
    if db is not None:
        spec, postgres = classify_store(db)
        env["WICKED_ESTATE_DB"] = spec
        if postgres:
            env[STORE_URL_ENV] = spec
    for key in DOMAIN_STORE_ENV:
        if env.get(key):
            env[key] = classify_store(env[key])[0]
    return env


def parse_cli_flags(argv: list) -> list:
    """Strip the shim's own flags from a backend argv, apply them, return the rest.

    `--readonly` → `set_readonly(True)`; `--governed` → `set_governed(True)`;
    `--db <path>` / `--db=<path>` → `set_db`.
    Flags are accepted ANYWHERE on argv (the gate hook's remedy coaches appending
    `--readonly` to a denied command). Any other `--flag` raises ValueError — a
    misspelling (`--read-only`, `--readonly=false`) must never pass through as a
    positional, because the spawned MCP would then run write-capable. `-`
    (read JSON from stdin) and JSON objects are positionals and pass through.
    """
    rest: list = []
    it = iter(argv)
    for tok in it:
        if tok == READONLY_FLAG:
            set_readonly(True)
        elif tok == GOVERNED_FLAG:
            set_governed(True)
        elif tok == DB_FLAG:
            value = next(it, None)
            if not value or value.startswith("-"):
                raise ValueError(f"{DB_FLAG} requires a store path")
            set_db(value)
        elif tok.startswith(DB_FLAG + "="):
            value = tok[len(DB_FLAG) + 1:]
            if not value:
                raise ValueError(f"{DB_FLAG}= requires a store path")
            set_db(value)
        elif tok.startswith("--") and len(tok) > 2:
            raise ValueError(
                f"unknown flag {tok!r}: the estate shim accepts {READONLY_FLAG}, "
                f"{GOVERNED_FLAG} and {DB_FLAG} <path> only (spell {READONLY_FLAG} exactly)"
            )
        else:
            rest.append(tok)
    return rest


# ─────────────────────────────────────────────────────────────────────────────
# Transport seam — spawn-per-call today; swappable for a broker later
# ─────────────────────────────────────────────────────────────────────────────

_failure_state = threading.local()


class EstateUnavailable(Exception):
    """A graph consumer could not obtain an answer from estate."""


def last_failure() -> Optional[dict]:
    """Failure from this thread's latest RPC, or None for a completed answer."""
    return getattr(_failure_state, "value", None)


def _set_failure(value: Optional[dict]) -> None:
    _failure_state.value = redact(value)


def _get_broker_refusal() -> Optional[str]:
    """The broker's last reason for not answering in this thread, if any."""
    return getattr(_failure_state, "broker_refusal", None)


def _set_broker_refusal(value: Optional[str]) -> None:
    _failure_state.broker_refusal = redact(value)


def _unavailable(stderr: str = "") -> None:
    # Redacted before the 300-char cut, so a cut can never leave a partial credential behind.
    detail = next((line.strip()[:300] for line in reversed(redact(stderr).splitlines()) if line.strip()),
                  "no handshake (binary missing, timed out, or exited)")
    _set_failure({"kind": "unavailable", "reason": f"estate did not start: {detail}"})


def _dispatch(requests: list, *, db: Optional[str], timeout: float) -> dict:
    """Spawn-per-call transport. Return {id: response} for id-bearing requests.

    THIS IS THE ONLY FUNCTION A PERSISTENT BROKER NEEDS TO REPLACE (via
    `set_dispatch`). It receives a fully-formed batch of JSON-RPC requests
    (the handshake is already included by `_rpc`), writes them to a fresh
    `wicked-estate-mcp`, closes stdin, and returns every response line keyed by
    its `id`. Notifications (no `id`) produce no output and are simply absent.

    Fail-open: any failure returns {} — the caller treats a missing id as a
    dead call and degrades. A governed run with no pinned store never spawns
    (`governed_refusal`).
    """
    if governed_refusal():
        return {}
    exe = resolve_mcp_bin()
    if not exe:
        _unavailable()
        return {}
    argv = mcp_argv(exe, db)
    payload = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in requests)
    try:
        proc = subprocess.Popen(
            argv,
            env=child_env(db),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, ValueError):
        _unavailable()
        return {}
    try:
        out, stderr = proc.communicate(input=payload, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            _, stderr = proc.communicate(timeout=2)
        except Exception:
            stderr = ""
        _unavailable(stderr or "")
        return {}
    except (OSError, ValueError):
        try:
            proc.kill()
        except Exception:
            pass
        _unavailable()
        return {}

    # Fail-open contract: a non-zero exit means the server died mid-batch —
    # any output it managed to emit is suspect, so degrade to {} rather than
    # hand back a partial round-trip as success. (A clean stdin-EOF shutdown
    # exits 0; wicked-estate-mcp's main loop returns Ok(()) on EOF.)
    if proc.returncode != 0:
        _unavailable(stderr or "")
        return {}

    responses: dict = {}
    for line in (out or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and "id" in obj and obj["id"] is not None:
            responses[obj["id"]] = obj
    if 1 not in responses:
        _unavailable(stderr or "")
    return responses


# Indirection so a broker can install itself without touching any caller.
_active_dispatch: Callable[..., dict] = _dispatch


def set_dispatch(fn: Callable[..., dict]) -> None:
    """Install an alternative transport (e.g. a persistent stdio broker).

    `fn` must accept `(requests, *, db, timeout)` and return {id: response},
    exactly like `_dispatch`. This is the single seam that lets the transport
    be swapped with no change to any public function or caller.
    """
    global _active_dispatch
    _active_dispatch = fn


# ─────────────────────────────────────────────────────────────────────────────
# Persistent stdio broker — one subprocess per Python process, lock-serialized
# ─────────────────────────────────────────────────────────────────────────────

class _PersistentBroker:
    """Keep one wicked-estate-mcp subprocess alive per Python process.

    The initialize handshake is done once at first use. Subsequent calls pay
    only the JSON encode/decode + pipe round-trip — no per-call spawn or
    handshake overhead. All dispatches are serialized through `_lock`, so the
    class is thread-safe without request-ID multiplexing.

    Reconnect policy
    ----------------
    On subprocess death detected during a call, the broker attempts one
    reconnect. If the reconnect itself fails or the new process dies on its
    first use, `_failed` is set and every subsequent call returns {} (permanent
    degrade). The reconnect budget is per Python-process-lifetime.

    Escape hatch
    ------------
    ``WICKED_ESTATE_PERSISTENT=0`` prevents auto-install at import time.
    ``set_dispatch(_dispatch)`` restores spawn-per-call at runtime.
    """

    def __init__(self) -> None:
        self._lock: threading.Lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None   # type: ignore[type-arg]
        self._stderr: Optional[Any] = None              # startup diagnostics, never a pipe that can fill
        self._init_resp: Optional[dict] = None           # cached after handshake
        self._db: Optional[str] = None                   # db the process was started with
        self._readonly: bool = False                      # mode the process was started in
        self._q: queue.Queue = queue.Queue()             # response lines from reader thread
        self._failed: bool = False                        # permanent-degrade flag
        self._reconnect_used: bool = False               # one reconnect per lifetime
        atexit.register(self._close)

    # ── subprocess lifecycle ──────────────────────────────────────────────────

    def _start(self, db: Optional[str]) -> bool:
        """Spawn and handshake. Returns True on success; cleans up on failure."""
        exe = resolve_mcp_bin()
        if not exe:
            _unavailable()
            return False
        readonly = read_only()
        argv = mcp_argv(exe, db)

        # Fresh queue per session: a previous reader thread may enqueue an EOF
        # sentinel *after* any drain loop runs, corrupting the new session.
        # Creating a new Queue guarantees cross-session isolation.
        self._q = queue.Queue()

        try:
            stderr = tempfile.TemporaryFile(mode="w+t", encoding="utf-8")
        except OSError as exc:
            _unavailable(f"cannot capture estate stderr: {exc}")
            return False
        try:
            proc = subprocess.Popen(
                argv,
                env=child_env(db),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr,
                text=True,
            )
        except (OSError, ValueError):
            stderr.close()
            _unavailable()
            return False

        # Start the reader thread *before* writing so no response line is lost.
        threading.Thread(
            target=self._reader_loop,
            args=(proc.stdout, self._q),
            daemon=True,
        ).start()

        # Send initialize + notifications/initialized.
        init_req = _initialize_request()
        notif = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        try:
            proc.stdin.write(json.dumps(init_req, separators=(",", ":")) + "\n")
            proc.stdin.write(json.dumps(notif, separators=(",", ":")) + "\n")
            proc.stdin.flush()
        except OSError:
            self._start_failed(proc, stderr)
            return False

        # Read and validate the initialize response (5 s timeout — not the
        # caller's timeout; this is the one-time startup handshake).
        line = self._dequeue(5.0)
        if line is None:
            self._start_failed(proc, stderr)
            return False
        try:
            resp = json.loads(line)
        except json.JSONDecodeError:
            self._start_failed(proc, stderr)
            return False
        if not (
            isinstance(resp, dict)
            and isinstance(resp.get("result"), dict)
            and resp["result"].get("serverInfo", {}).get("name") == "wicked-estate"
        ):
            self._start_failed(proc, stderr)
            return False

        self._proc = proc
        if self._stderr is not None:
            self._stderr.close()
        self._stderr = stderr
        self._init_resp = resp
        self._db = db
        self._readonly = readonly
        return True

    def _start_failed(self, proc: subprocess.Popen, stderr: Any) -> None:
        self._kill(proc)
        try:
            proc.wait(timeout=2)
        except (subprocess.TimeoutExpired, OSError):
            pass
        _unavailable()
        try:
            stderr.seek(0)
            _unavailable(stderr.read())
        except (OSError, ValueError):
            pass  # Capturing diagnostics must not hide the startup failure.
        finally:
            stderr.close()

    @staticmethod
    def _reader_loop(stdout: Any, q: "queue.Queue[tuple]") -> None:
        """Daemon thread: stream stdout lines into q, put ("eof", None) on close."""
        try:
            for line in stdout:
                stripped = line.rstrip("\n")
                if stripped:
                    q.put(("data", stripped))
        except Exception:
            pass
        q.put(("eof", None))

    def _dequeue(self, timeout: float) -> Optional[str]:
        """Pull the next response line from the reader queue.

        Returns the line string on success, None on timeout or EOF.
        An EOF sentinel is re-enqueued so later callers also see it.
        """
        try:
            kind, value = self._q.get(timeout=timeout)
        except queue.Empty:
            return None
        if kind == "eof":
            self._q.put(("eof", None))   # re-enqueue: future callers must see EOF too
            return None
        return value                     # kind == "data"

    def _is_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    @staticmethod
    def _kill(proc: subprocess.Popen) -> None:  # type: ignore[type-arg]
        try:
            proc.kill()
        except Exception:
            pass

    def _close(self) -> None:
        """atexit / planned teardown: close stdin so the server exits on EOF."""
        proc = self._proc
        self._proc = None
        self._init_resp = None
        if self._stderr is not None:
            self._stderr.close()
            self._stderr = None
        if proc is None:
            return
        try:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
        except Exception:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.wait(timeout=1)
            except Exception:
                pass
        except Exception:
            pass

    # ── exchange ─────────────────────────────────────────────────────────────

    def _exchange(self, real: list, *, timeout: float) -> Optional[dict]:
        """Write id-bearing non-initialize requests, collect one response each.

        Returns {req_id: response} on success, None if a write or read fails
        (caller interprets None as process death and triggers reconnect logic).
        """
        try:
            for req in real:
                self._proc.stdin.write(json.dumps(req, separators=(",", ":")) + "\n")
            self._proc.stdin.flush()
        except OSError:
            return None

        responses: dict = {}
        for req in real:
            # Read until we get the id-bearing response for this request.
            # Notifications (id absent or None) are silently skipped so that
            # any server-initiated notification cannot displace a real response.
            while True:
                line = self._dequeue(timeout)
                if line is None:
                    return None
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict) and obj.get("id") is not None:
                    responses[obj["id"]] = obj
                    break
                # Notification — skip and read the next line.
        return responses

    # ── dispatch (public callable) ────────────────────────────────────────────

    def __call__(self, requests: list, *, db: Optional[str], timeout: float) -> dict:
        """Drop-in replacement for ``_dispatch``. Identical signature; persistent
        transport. Thread-safe: all work happens under ``self._lock``."""
        with self._lock:
            return self._locked(requests, db=db, timeout=timeout)

    def _locked(self, requests: list, *, db: Optional[str], timeout: float) -> dict:
        """Called under self._lock. Returns {id: response}, {} on any failure."""
        if self._failed or governed_refusal():
            return {}

        # Ensure the process is running. Three cases:
        #  (a) First start: no process, no init_resp yet — start freely.
        #  (b) Unexpected death between calls: process gone, init_resp present —
        #      consumes the one reconnect budget; degrade if budget exhausted.
        #  (c) Planned restart: DB or read-only mode changed while the process is
        #      still alive — close + restart, NOT counted against the budget.
        mode_changed = self._db != db or self._readonly != read_only()
        if not self._is_alive() or mode_changed:
            previously_started = self._init_resp is not None
            if not self._is_alive() and previously_started:
                # Case (b): death between calls.
                if self._reconnect_used:
                    self._failed = True
                    return {}
                self._reconnect_used = True
            elif self._is_alive() and mode_changed:
                # Case (c): DB / mode changed — close old process before restarting.
                self._close()
            if not self._start(db):
                # Only mark permanently failed when this is a reconnect path
                # (previously_started). A first-start failure is transient
                # (binary not yet installed, temporary spawn error) and must
                # not permanently degrade the broker for the process lifetime.
                if previously_started:
                    self._failed = True
                return {}

        # Partition: skip initialize + notifications (already done at startup).
        real = [
            r for r in requests
            if r.get("id") is not None and r.get("method") != "initialize"
        ]

        # Health / initialize-only probe → return cached init response directly.
        if not real:
            return {1: self._init_resp}

        # Send requests and collect responses.
        result = self._exchange(real, timeout=timeout)
        if result is None:
            # Process died mid-exchange. One reconnect attempt allowed per lifetime.
            self._close()
            if self._reconnect_used:
                self._failed = True
                return {}
            self._reconnect_used = True
            if not self._start(db):
                self._failed = True
                return {}
            result = self._exchange(real, timeout=timeout)
            if result is None:
                self._failed = True
                self._close()
                return {}

        return {1: self._init_resp, **result}


def _maybe_install_broker() -> None:
    """Install the persistent broker at module import unless opted out.

    Escape hatch: ``WICKED_ESTATE_PERSISTENT=0`` keeps spawn-per-call.
    Callers can also call ``set_dispatch(_dispatch)`` at runtime to revert,
    or ``set_dispatch(_PersistentBroker())`` to get a fresh broker instance.
    """
    if os.environ.get("WICKED_ESTATE_PERSISTENT", "1") == "0":
        return
    set_dispatch(_PersistentBroker())


_maybe_install_broker()


# ─────────────────────────────────────────────────────────────────────────────
# Broker relay transport (wicked-core#1018) — same contract as `_dispatch`
# ─────────────────────────────────────────────────────────────────────────────

def _broker_post(url: str, body: dict, timeout: float) -> "tuple[Optional[int], Optional[dict], Optional[str]]":
    """POST JSON to the broker: ``(status, body, None)``, or ``(None, None, why)`` unreachable."""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            status, raw = res.status, res.read()
    except urllib.error.HTTPError as err:
        status, raw = err.code, err.read()
    except (urllib.error.URLError, OSError, ValueError) as err:
        return None, None, f"the broker at {url} did not answer: {getattr(err, 'reason', err)}"
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        return status, None, f"the broker answered {status} with a body that is not JSON"
    return (status, parsed, None) if isinstance(parsed, dict) else (status, None, "not a JSON object")


def _broker_init(rid: Any) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "result": {
        "protocolVersion": "2024-11-05", "capabilities": {},
        "serverInfo": {"name": "wicked-estate", "version": "relay"}}}


def _broker_dispatch(requests: list, *, db: Optional[str], timeout: float) -> dict:
    """Relay transport: answer a JSON-RPC batch through crew's broker. Return {id: response}.

    * ``initialize`` is answered once the broker has answered anything in the batch; alone
      (a `health()` probe) it asks the broker for this unit's tool list, which spends no
      call budget, so a dead broker or a revoked token is unhealthy.
    * ``tools/list`` lists the relayed tools (`BROKER_TOOLS`).
    * ``tools/call`` is ``POST /api/v1/mcp/call`` with subject ``mcp:estate/<name>``. An
      ``ok`` answer hands back the envelope crew relayed; a JSON-RPC error estate raised
      (``result.rpcError``) becomes the same ``error`` a local server would send, code kept
      (``-32602`` = fix the arguments). Any refusal becomes an ``error`` with code None
      and its reason and remedy, also kept per thread by `_set_broker_refusal`.

    ``db`` is ignored: crew picks the store (the run's own). Fail-open: an unreachable
    broker leaves the ids out, as a dead local server does.
    """
    _set_broker_refusal(None)
    channel = broker_channel()
    if channel is None:
        _set_broker_refusal(
            f"no broker channel ({CREW_URL_ENV} + {MCP_TOKEN_ENV}): in a governed unit only crew answers "
            f"{RULES_TOOL} (the rules in force for this run), never the local store")
        return {}
    url, token = channel
    calls = [r for r in requests if r.get("id") is not None and r.get("method") == "tools/call"]
    responses: dict = {}
    if not calls:
        # `health()` / `list_tools()`: ask the broker for this unit's tool list — it checks the
        # token and spends no call budget. A dead broker or a revoked token answers nothing.
        status, body, why = _broker_post(f"{url}/api/v1/mcp/tools", {"token": token}, max(timeout, 5.0))
        if status != 200 or body is None:
            _set_broker_refusal(why or str((body or {}).get("error") or f"the broker answered {status}"))
            return {}
        for req in requests:
            rid = req.get("id")
            if rid is None:
                continue
            if req.get("method") == "initialize":
                responses[rid] = _broker_init(rid)
            elif req.get("method") == "tools/list":
                responses[rid] = {"jsonrpc": "2.0", "id": rid,
                                  "result": {"tools": [{"name": t} for t in BROKER_TOOLS]}}
        return responses
    reached = False
    for req in calls:
        rid = req["id"]
        params = req.get("params") or {}
        tool = str(params.get("name") or "")
        status, body, why = _broker_post(
            f"{url}/api/v1/mcp/call",
            {"token": token, "subject": BROKER_SUBJECT_PREFIX + tool, "args": params.get("arguments") or {}},
            max(timeout, BROKER_MIN_TIMEOUT_S))
        if status is None or body is None:
            _set_broker_refusal(why)
            continue
        reached = True
        result = body.get("result")
        if body.get("outcome") == "ok" and isinstance(result, dict):
            rpc = result.get("rpcError")
            if isinstance(rpc, dict):
                responses[rid] = {"jsonrpc": "2.0", "id": rid, "error": {
                    "code": rpc.get("code"), "message": rpc.get("message") or "estate error"}}
            else:
                responses[rid] = {"jsonrpc": "2.0", "id": rid, "result": result}
            continue
        outcome = body.get("outcome") or body.get("code") or f"http {status}"
        reason = body.get("reason") or body.get("error") or "refused"
        remedy = body.get("remedy")
        message = f"broker {outcome}: {reason}" + (f" ({remedy})" if remedy else "")
        _set_broker_refusal(message)
        responses[rid] = {"jsonrpc": "2.0", "id": rid, "error": {"code": None, "message": message}}
    if reached:
        for req in requests:
            if req.get("method") == "initialize" and req.get("id") is not None:
                responses[req["id"]] = _broker_init(req["id"])
    return responses


def _transport(tool: Optional[str] = None) -> Callable[..., dict]:
    """The transport this call uses: the broker relay when `use_broker_for(tool)`, else the local seam."""
    return _broker_dispatch if use_broker_for(tool) else _active_dispatch


# ─────────────────────────────────────────────────────────────────────────────
# JSON-RPC — handshake + one tool call, all fail-open
# ─────────────────────────────────────────────────────────────────────────────

def _initialize_request() -> dict:
    """The ONE initialize request every handshake uses (id=1).

    Single source of truth so `health()` probes with exactly the same shape a
    real tool call sends — if the server ever gets stricter about initialize
    fields, health and the call path cannot diverge.
    """
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "wicked-garden-estate-shim", "version": "0"},
        },
    }


def _rpc(method: str, params: dict, *, timeout: float) -> Optional[dict]:
    """Run one MCP method behind the initialize handshake. Return its response.

    Every spawn-per-call invocation must (re)handshake, so we always send:
      1. initialize                (id=1)
      2. notifications/initialized (notification — no id, no response)
      3. <method>                  (id=2)  ← the response we return
    Returns the id=2 response dict, or None if the call did not round-trip.
    """
    _set_failure(None)
    tool = params.get("name") if method == "tools/call" else None
    if not use_broker_for(tool if isinstance(tool, str) else None) and _local_store_refusal():
        return None
    refusal = graph_refusal(tool) if isinstance(tool, str) else None
    if refusal:
        _set_failure({"kind": "refused", "reason": refusal})
        return None
    requests = [
        _initialize_request(),
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": method, "params": params},
    ]
    dispatch = _transport(tool if isinstance(tool, str) else None)
    refusal = governed_refusal() if dispatch is not _broker_dispatch else None
    if refusal:
        _set_failure({"kind": "refused", "reason": refusal})
        return None
    responses = dispatch(requests, db=resolve_db(), timeout=timeout)
    if 1 not in responses:  # handshake never landed → estate unreachable
        if last_failure() is None:
            broker_refusal = _get_broker_refusal()
            if dispatch is _broker_dispatch and broker_refusal:
                _set_failure({"kind": "unavailable", "reason": broker_refusal})
            else:
                _unavailable()
        return None
    response = responses.get(2)
    if dispatch is not _broker_dispatch and (
        not isinstance(response, dict)
        or (not isinstance(response.get("result"), dict) and not isinstance(response.get("error"), dict))
    ):
        _set_failure({"kind": "unavailable", "reason": "estate answered the handshake but not the call"})
        return None
    if isinstance(response, dict) and (isinstance(response.get("error"), dict) or (
            isinstance(response.get("result"), dict) and response["result"].get("isError"))):
        # A failure envelope (callers such as `propose` and memory `ingest` hand it on as the reason)
        # loses any store URL; a successful answer is returned untouched.
        response = redact(response)
    return response


def _unwrap_blocks(envelope: Optional[dict]) -> "tuple[Optional[Any], list[str]]":
    """Extract a tool's payload AND its diagnostics from an MCP tools/call envelope.

    Estate wraps results as {"result": {"content": [{"type":"text","text": …}, …],
    "isError": bool}}. `content[0]` is the tool's own JSON string, which is parsed
    and returned (a tool that emits plain, non-JSON text gets its text handed back
    verbatim as a str). `content[1]`, when present, is the diagnostics block the
    estate MCP server appends (`wicked-estate-mcp/src/lib.rs`, "Append diagnostics
    as a second text block"): one line each — `STALENESS: …` (W7.4 freshness),
    `CLAMPED: …` (estate#242, a bound the server lowered), `LEXICAL-FALLBACK: …`.
    They are returned as a list of lines so a caller can tell a stale or clamped
    answer from a fresh, complete one (wicked-garden#1211).

    Returns (None, []) on error / isError=true / a malformed envelope shape.
    """
    if not isinstance(envelope, dict):
        return None, []
    error = envelope.get("error")
    if isinstance(error, dict):
        _set_failure({"kind": "error", "text": error.get("message") or "", "diagnostics": []})
        return None, []
    result = envelope.get("result")
    if not isinstance(result, dict):
        return None, []
    content = result.get("content")
    content = content if isinstance(content, list) else []
    text = content[0].get("text") if content and isinstance(content[0], dict) else None
    diagnostics: list[str] = []
    for block in content[1:]:
        more = block.get("text") if isinstance(block, dict) else None
        if isinstance(more, str):
            diagnostics.extend(line for line in more.split("\n") if line.strip())
    if result.get("isError"):
        _set_failure({"kind": "error", "text": text or "", "diagnostics": diagnostics})
        return None, []
    if text is None:
        return None, []
    try:
        payload: Any = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        # Some tools may return plain text; hand it back verbatim.
        payload = text
    return payload, diagnostics


def _unwrap(envelope: Optional[dict]) -> Optional[Any]:
    """The payload alone (`content[0]` parsed) — see `_unwrap_blocks` for both blocks.

    Returns None on error / isError=true / a malformed envelope shape.
    """
    return _unwrap_blocks(envelope)[0]


# ─────────────────────────────────────────────────────────────────────────────
# Stable call surface — what the hooks will target (see brain: search/stats/
# health/context). All fail-open. S4 rewires the hooks onto these.
# ─────────────────────────────────────────────────────────────────────────────

def health(timeout: float = 5.0) -> bool:
    """True if estate is reachable: binary resolves + initialize round-trips.

    The estate health probe (analogue of the retired brain-era `_health_ok()`). Spawn-per-call means a
    successful `initialize` proves the whole path (resolve → spawn → handshake).
    """
    try:
        dispatch = _transport()
        if dispatch is not _broker_dispatch and _local_store_refusal():
            return False
        requests = [_initialize_request()]
        responses = dispatch(requests, db=resolve_db(), timeout=timeout)
        resp = responses.get(1)
        return bool(
            isinstance(resp, dict)
            and isinstance(resp.get("result"), dict)
            and resp["result"].get("serverInfo", {}).get("name") == "wicked-estate"
        )
    except Exception:
        return False


def call(tool: str, arguments: Optional[dict] = None, timeout: float = 8.0) -> Optional[Any]:
    """Generic seam: call any estate MCP tool, return its parsed payload or None.

    This is the low-level door the convenience wrappers below sit on, and the
    escape hatch for tools without a wrapper. Fail-open.
    """
    try:
        env = _rpc("tools/call", {"name": tool, "arguments": arguments or {}}, timeout=timeout)
        return _unwrap(env)
    except Exception:
        return None


def call_blocks(tool: str, arguments: Optional[dict] = None, timeout: float = 8.0) -> Optional[dict]:
    """Like `call`, but keep the diagnostics block (wicked-garden#1211).

    Returns {"result": <parsed payload>, "diagnostics": [<line>, …]} — the
    `STALENESS:` / `CLAMPED:` / `LEXICAL-FALLBACK:` lines estate rides in the
    second content block — or None when estate is unreachable or the tool
    errored (the same fail-open shape as `call`).
    """
    try:
        env = _rpc("tools/call", {"name": tool, "arguments": arguments or {}}, timeout=timeout)
    except Exception:
        return None
    payload, diagnostics = _unwrap_blocks(env)
    if payload is None and not diagnostics:
        return None
    return {"result": payload, "diagnostics": diagnostics}


#: Safety stop for `call_all_pages`: a server that kept issuing cursors would loop forever.
MAX_PAGES = 1000

#: The marker estate puts on a page's own diagnostic naming its cursor; once the shim has
#: followed that cursor the line no longer describes the merged answer.
_PAGE_LINE = "pass `cursor`"


def call_all_pages(tool: str, arguments: Optional[dict] = None,
                   timeout: float = 8.0) -> Optional[dict]:
    """Like `call_blocks`, but follow estate's continuation cursor to the end (estate#279).

    Estate pages a wide `Lineage` / `BlastRadius` answer: a page that does not complete it carries
    `next_cursor`, and passing that back as `cursor` returns the next rows of the SAME answer. This
    joins every page, so a seat gets the whole graph and not just page 1. The answer's row arrays
    (`dependencies`, `flows`, `dependents`) are concatenated in page order. Every other field comes
    from the last page, whose `next_cursor` is null and whose `truncated` then says only whether
    something non-pageable cut the walk (a depth horizon or the node cap).

    The result is complete only if the pages ran out and estate resolved the target. A page that
    fails or a run that hits `MAX_PAGES` is reported in `diagnostics` with `complete: false`, and
    an answer estate marks `resolved: false` (its target is a name or path the graph does not
    hold) gets `complete: false`; neither is ever presented as the whole answer. A reply with no
    `next_cursor` key (an older estate, or a tool that does not page) is returned as its single
    page with no `complete` field; `call` still labels its miss (`flag_unresolved`). Fail-open
    (None) when the first call fails, the same as `call_blocks`.
    """
    # A caller-supplied cursor is honoured, never dropped: paging resumes there (and a stale one
    # surfaces estate's error) instead of silently restarting at page 1.
    args = dict(arguments or {})
    first = call_blocks(tool, args, timeout=timeout)
    if first is None or not isinstance(first.get("result"), dict):
        return first
    if "next_cursor" not in first["result"]:
        return first  # not a paged reply: returned exactly as `call_blocks` would
    merged = dict(first["result"])
    diagnostics = [d for d in first["diagnostics"] if _PAGE_LINE not in d]
    pages, complete = 1, True
    cursor = merged.get("next_cursor")
    while isinstance(cursor, str) and cursor:
        if pages >= MAX_PAGES:
            complete = False
            diagnostics.append(f"PAGING: stopped after {MAX_PAGES} pages; the answer is "
                               f"INCOMPLETE (next_cursor {cursor!r} not followed)")
            break
        page = call_blocks(tool, {**args, "cursor": cursor}, timeout=timeout)
        if page is None or not isinstance(page.get("result"), dict):
            complete = False
            failure = last_failure() or {}
            for diagnostic in failure.get("diagnostics", []):
                if diagnostic not in diagnostics:
                    diagnostics.append(diagnostic)
            reason = failure.get("text") or failure.get("reason")
            diagnostics.append(f"PAGING: page {pages + 1} failed; the answer is INCOMPLETE "
                               f"(only {pages} page(s) joined)" + (f": {reason}" if reason else ""))
            break
        pages += 1
        result = page["result"]
        for key, value in result.items():
            if isinstance(value, list) and isinstance(merged.get(key), list):
                merged[key] = merged[key] + value
            else:
                merged[key] = value
        for d in page["diagnostics"]:
            if _PAGE_LINE not in d and d not in diagnostics:
                diagnostics.append(d)
        cursor = result.get("next_cursor")
    # Resumed from a caller's cursor, the join holds the rest of the answer, not all of it.
    resumed = bool(args.get("cursor"))
    # A target estate could not resolve (`resolved: false`: a name or path the graph does not
    # hold) answers zero rows that are a MISS, not the whole answer: never `complete: true`.
    # (`call` adds the UNRESOLVED: line on every path, `flag_unresolved`.)
    unresolved = merged.get("resolved") is False
    whole = complete and not merged.get("truncated", False) and not resumed and not unresolved
    if resumed:
        diagnostics.append("PAGING: resumed from the supplied cursor; these rows are the REST of "
                           "the answer, not the whole of it (omit `cursor` for every row)")
    if pages > 1:
        diagnostics.append(f"PAGING: joined {pages} page(s)"
                           + (" into the whole answer" if whole else
                              "; the answer is PARTIAL (see complete and the cut flags)"))
    if complete and pages > 1 and "page" in merged:
        merged.pop("page")
    merged["complete"] = whole
    merged["pages"] = pages
    return {"result": merged, "diagnostics": diagnostics}


#: The line `flag_unresolved` adds: zero rows for an unresolved target are a miss, not an answer.
_UNRESOLVED_LINE = ("UNRESOLVED: estate resolved no symbol for the target (resolved: false); the "
                    "empty answer is a miss, NOT proof of no dependents. Re-query with a SymbolId "
                    "from `suggestions` or SearchEntity")


def flag_unresolved(blocks: Optional[dict], tool: Optional[str] = None) -> Optional[dict]:
    """Label an answer estate marks `resolved: false` with the `UNRESOLVED:` diagnostic, on every
    `call` path (joined pages, one page, or a tool that does not page), so a miss never reads as
    an empty answer. Anything else is returned unchanged."""
    if not blocks or not isinstance(blocks.get("result"), dict):
        return blocks
    if blocks["result"].get("resolved") is False:
        diagnostics = list(blocks.get("diagnostics") or [])
        relayed = _transport(tool) is _broker_dispatch
        store = ("the run's own graph (answered by crew's broker)" if relayed else
                 store_display(*_graph_selection()) or "estate's default store")
        line = f"{_UNRESOLVED_LINE}. Store searched: {store}"
        if not relayed:
            line += ("; index the repository with `wicked-estate index <repo> --db <path>`, "
                     "or pin `--db <path>` to its graph")
        if line not in diagnostics:
            diagnostics.append(line)
        return {**blocks, "diagnostics": diagnostics}
    return blocks


def call_raw(tool: str, arguments: Optional[dict] = None, timeout: float = 8.0) -> Optional[dict]:
    """Like `call`, but return the full MCP envelope (for callers that need
    `isError` / staleness diagnostics). Fail-open (None)."""
    try:
        return _rpc("tools/call", {"name": tool, "arguments": arguments or {}}, timeout=timeout)
    except Exception:
        return None


def list_tools(timeout: float = 5.0) -> list:
    """Names of the tools estate currently advertises (capability probe).

    Also a liveness signal: a non-empty list means the handshake + tools/list
    round-tripped. Fail-open ([])."""
    try:
        env = _rpc("tools/list", {}, timeout=timeout)
        tools = (env or {}).get("result", {}).get("tools", [])
        return [t.get("name") for t in tools if isinstance(t, dict) and t.get("name")]
    except Exception:
        return []


def search(name: str, limit: int = 20, timeout: float = 8.0) -> list:
    """Symbol search → estate `SearchEntity`. Returns the `matches` list.

    NOTE: estate's SearchEntity is graph-symbol search (name substring), which
    is narrower than brain's FTS-over-documents. S4 owns the exact semantic
    mapping for each hook; S2 only guarantees the seam is reachable.
    Raises EstateUnavailable when estate failed or refused the read.
    """
    payload = call("SearchEntity", {"name": name, "limit": limit}, timeout=timeout)
    failure = last_failure()
    if failure:
        raise EstateUnavailable(failure.get("reason") or failure.get("text"))
    if isinstance(payload, dict):
        matches = payload.get("matches")
        return matches if isinstance(matches, list) else []
    return []


def context(
    query: Optional[str] = None,
    symbol: Optional[str] = None,
    budget: int = 8000,
    timeout: float = 8.0,
) -> Optional[Any]:
    """Packed context bundle → estate `ContextBundle`.

    Provide exactly one seed: `query` (FTS text; top hit is used) or `symbol`
    (stable SymbolId). Returns the parsed bundle, or None for a completed empty
    answer. Raises EstateUnavailable when estate failed or refused the read.
    """
    args: dict = {"budget": budget}
    if symbol:
        args["symbol"] = symbol
    elif query:
        args["query"] = query
    else:
        return None
    payload = call("ContextBundle", args, timeout=timeout)
    failure = last_failure()
    if failure:
        raise EstateUnavailable(failure.get("reason") or failure.get("text"))
    return payload


def _worktree_main(git_file: Path) -> Optional[Path]:
    """Main checkout of a linked worktree whose ``.git`` file is ``git_file``.

    ``gitdir:`` may be relative to the ``.git`` file's directory
    (``git worktree add --relative-paths``); the worktree's ``commondir``
    names the shared git dir (relative to the gitdir). The main checkout is
    that git dir's parent. None when the file is not a worktree pointer.
    """
    try:
        line = git_file.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not line.startswith("gitdir:"):
        return None
    gitdir = (git_file.parent / line[len("gitdir:"):].strip()).resolve()
    try:
        common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
    except OSError:
        common = gitdir.parent.parent if gitdir.parent.name == "worktrees" else None
    if common is None or common.name != ".git":
        return None
    return common.parent


# Where the engine puts a run's worktree under its repository (wicked-core `repo.rs`
# `worktrees_root` / `legacy_worktrees_root`): ``<repo>/wicked-worktrees/<run id>``, or
# ``<repo>/.wicked/worktrees/<run id>`` for a run created before crew#276.
_RUN_WORKTREE_PARENTS = (("wicked-worktrees",), (".wicked", "worktrees"))


def _run_worktree_repo(d: Path) -> Optional[Path]:
    """The repository a run worktree at ``d`` belongs to, by the engine's layout; else None.

    garden#1519: the layout, not the ``.git`` entry, says whose checkout this is. A seat on the
    k8s floor works in a replica of the worktree whose ``.git`` is the replica's own directory
    (no ``gitdir:`` pointer), so the worktree dir, named by the run id, would pass for the repo.
    """
    for parts in _RUN_WORKTREE_PARENTS:
        up = d.parent
        for name in reversed(parts):
            if up.name != name:
                break
            up = up.parent
        else:
            if up != up.parent and up.name:
                return up
    return None


def checkout_root() -> Optional[Path]:
    """The git checkout the cwd is in, resolved through linked worktrees.

    Walks up to the nearest ``.git``. A linked worktree's ``.git`` is a file
    (``gitdir: <main>/.git/worktrees/<name>``): its project is the MAIN checkout,
    so a run worktree shares the repo's memories. A run worktree at the engine's
    ``<repo>/wicked-worktrees/<run id>`` resolves to ``<repo>`` whatever its ``.git``
    is (a floor replica's is a plain directory). None outside any checkout.
    """
    try:
        here = Path.cwd().resolve()
    except OSError:
        return None
    for d in (here, *here.parents):
        git = d / ".git"
        if git.is_dir():
            return _run_worktree_repo(d) or d
        if git.is_file():
            return _worktree_main(git) or _run_worktree_repo(d) or d
    return None


def project_scope() -> str:
    """The current project's memory scope: one identity for capture AND recall.

    ``WICKED_ESTATE_MEMORY_SCOPE`` (the configured project) wins; else
    ``project:<checkout name>`` from :func:`checkout_root` (stable across
    subdirectories and worktrees); else ``project:<WICKED_RUN_PROJECT>`` when
    non-blank, falling back to ``project:<cwd-basename>``. Two
    unrelated checkouts with the same name share a scope unless one is
    configured. Recall sees this scope plus its ancestors (root-scoped
    memories included); every project is the explicit ``scope_prefix: ""``.
    """
    pinned = os.environ.get("WICKED_ESTATE_MEMORY_SCOPE", "").strip()
    if pinned:
        return pinned
    root = checkout_root()
    try:
        name = (
            root.name if root else os.environ.get(RUN_PROJECT_ENV, "").strip() or Path.cwd().name
        ) or "unknown"
    except OSError:
        name = "unknown"
    return f"project:{name}"


def recall(
    query: str,
    scope: str = "",
    token_budget: int = 2000,
    timeout: float = 8.0,
    scope_prefix: Optional[str] = None,
) -> list:
    """Memory recall → estate `memory.recall`. Returns the `items` list.

    ``scope_prefix`` (estate #98): when not None it is sent on the wire and
    REPLACES the ancestor-visible ``scope`` filter with subtree matching —
    ``""`` means the root subtree, i.e. every memory including migrated
    leaf scopes like ``brain:wicked-garden/doc:<id>``. None omits the param
    (inheritance behavior, and the only shape pre-#98 binaries understand).
    An older binary that rejects the param surfaces as a tool error → [] —
    the same fail-open degrade as any other recall failure.

    Requires the memory domain store (WICKED_MEMORY_DB / $WICKED_HOME/memory.db)
    to be present; when it is not, the tool returns an error and this yields [].
    Fail-open.
    """
    arguments: dict = {"query": query, "scope": scope, "token_budget": token_budget}
    if scope_prefix is not None:
        arguments["scope_prefix"] = scope_prefix
    payload = call("memory.recall", arguments, timeout=timeout)
    if isinstance(payload, dict):
        items = payload.get("items")
        return items if isinstance(items, list) else []
    return []


def knowledge_recall(query: str, token_budget: int = 2000, timeout: float = 8.0) -> Optional[Any]:
    """Knowledge recall → estate `knowledge.recall` (hybrid FTS+vector). Fail-open."""
    return call("knowledge.recall", {"query": query, "token_budget": token_budget}, timeout=timeout)


def _scope_facets_to_run_project(facets: Optional[dict]) -> Optional[dict]:
    """Scope a proposal to the run's studio project (BC-79, reader half).

    When the governed run stamps `WICKED_RUN_PROJECT` (the run's project id, set on
    the worker env by wicked-core's WRAPPED carrier since core-ts 0.7.29), that id is
    authoritative: it becomes `facets.project`, overriding whatever the worker
    self-derived, so approved captures land at the run's project scope instead of the
    state-home default. Absent or blank (an older core that does not stamp it, or a
    non-run invocation) → `facets` is returned UNCHANGED, preserving today's behavior
    (the worker's own `facets.project`, or none). The caller's dict is never mutated.
    """
    run_project = os.environ.get(RUN_PROJECT_ENV, "").strip()
    if not run_project:
        return facets
    scoped = dict(facets) if facets else {}
    scoped["project"] = run_project
    return scoped


def propose(
    kind_type: str,
    payload: dict,
    facets: Optional[dict] = None,
    timeout: float = 8.0,
) -> dict:
    """Submit one inert proposal → estate `proposal.submit` (the safe write a
    `--readonly` MCP still permits; it lands `pending` until an operator approves).

    Returns ``{"ok": True, "id": <proposal-id>}`` or ``{"ok": False, "reason": …,
    "code": <json-rpc code | None>}`` so a caller can tell a shape error (-32602 —
    fix the args and resubmit) from an unreachable estate (code None — keep the
    objects in the deliverable file / report instead). `provenance` is NEVER sent:
    the server stamps it from its own `WICKED_RUN_*` environment.

    Every proposal names the project it belongs to (``facets.project``, which a
    run's `WICKED_RUN_PROJECT` supplies): an unscoped proposal is refused here
    with the shape-error code, so it never lands project-less in the queue.
    """
    if kind_type == "knowledge" and not (isinstance(payload, dict) and str(payload.get("source") or "").strip()):
        # DES-memory-vs-knowledge K3 (estate 0.29.2): knowledge is acquired, so it names its source.
        return {"ok": False, "code": -32602,
                "reason": 'a knowledge proposal needs payload.source (where it was read, e.g. "<repo>:<path>")'}
    facets = _scope_facets_to_run_project(facets)
    project = (facets or {}).get("project")
    if not isinstance(project, str) or not project.strip():
        return {"ok": False, "code": -32602,
                "reason": 'proposal needs facets.project (the project scope it belongs to, '
                          'e.g. {"project": "wicked", "repo": "wicked-estate"})'}
    arguments: dict = {"kind_type": kind_type, "payload": payload}
    if facets:
        arguments["facets"] = facets
    envelope = call_raw("proposal.submit", arguments, timeout=timeout)
    if envelope is None:
        return {"ok": False, "reason": "estate unreachable (proposal.submit did not round-trip)",
                "code": None}
    error = envelope.get("error")
    if isinstance(error, dict):
        return {"ok": False, "reason": error.get("message") or "proposal.submit failed",
                "code": error.get("code")}
    result = _unwrap(envelope)
    if isinstance(result, dict) and result.get("id"):
        return {"ok": True, "id": result["id"]}
    text = None
    content = (envelope.get("result") or {}).get("content") if isinstance(envelope.get("result"), dict) else None
    if isinstance(content, list) and content and isinstance(content[0], dict):
        text = content[0].get("text")
    return {"ok": False, "reason": text or "proposal.submit returned no id", "code": None}


def stats(timeout: float = 8.0) -> Optional[dict]:
    """Index summary → the `wicked-estate stats` CLI, parsed to a dict.

    The brain analogue of the `stats` action (used by hooks to detect an empty
    index). Estate does not expose stats as an MCP *tool* (the MCP surface is
    read-only graph retrieval), so this shells the estate CLI's `stats`
    subcommand — the same estate, a different, read-only entrypoint. Returns
    e.g. {"nodes": N, "edges": N, "files": N} or None. Fail-open.
    """
    exe = resolve_estate_bin()
    if not exe:
        return None
    if _local_store_refusal():  # the estate CLI always runs locally
        return None
    db = resolve_db()
    argv = [exe, "stats"] + ([DB_FLAG, db] if db and not classify_store(db)[1] else [])
    try:
        proc = subprocess.run(
            argv,
            env=child_env(db),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return None
    if proc.returncode != 0:
        return None
    out = proc.stdout or ""
    result: dict = {}
    # First line looks like: "nodes=4 edges=4 files=1 db=0.2MB"
    for token in out.split():
        if "=" in token:
            key, _, val = token.partition("=")
            if key in ("nodes", "edges", "files"):
                try:
                    result[key] = int(val)
                except ValueError:
                    pass
    return result or None


# ─────────────────────────────────────────────────────────────────────────────
# CLI — the `wicked-estate-call` entry for non-Python / shell / markdown callers
#   python3 scripts/_estate_client.py [--readonly] [--governed] [--db <path>] <action> [json-args]
# Prints JSON to stdout; completed empty answers exit 0, usage and local estate
# failures exit 1. Existing pre-dispatch refusals keep their fail-open exit 0.
# ─────────────────────────────────────────────────────────────────────────────

_USAGE = (
    "usage: _estate_client.py [--readonly] [--governed] [--db <path>] "
    "<health|mode|search|context|recall|knowledge-recall|stats|list-tools|call|propose> "
    "[json-args]"
)


def _propose_arg_problems(args: dict) -> list:
    """Every field `propose` is missing or has the wrong type, named exactly.

    garden#1333: one generic "requires {kind_type…}" error hid which field was
    wrong (and was also what `-` produced before stdin was read).
    """
    if set(args) == {"_"}:
        return ["json-args is not valid JSON (pass one JSON object, or `-` and pipe it on stdin)"]
    problems = []
    kind_type = args.get("kind_type")
    if not isinstance(kind_type, str) or not kind_type.strip():
        problems.append("missing kind_type" if kind_type is None
                        else "kind_type must be a non-empty string")
    payload = args.get("payload")
    if payload is None:
        problems.append("missing payload")
    elif not isinstance(payload, dict):
        problems.append(f"payload must be an object, got {type(payload).__name__}")
    facets = args.get("facets")
    if facets is not None and not isinstance(facets, dict):
        problems.append(f"facets must be an object, got {type(facets).__name__}")
    # A missing facets.project is named by propose() itself ({"ok": false,
    # "code": -32602, "reason": "proposal needs facets.project …"}).
    return problems


def _emit(obj: Any) -> None:
    # A relayed call that came back empty says why (the broker's reason and remedy), additively:
    # the fail-open empty value is unchanged.
    broker_refusal = _get_broker_refusal()
    if isinstance(obj, dict) and broker_refusal and "broker_refusal" not in obj:
        obj = {**obj, "broker_refusal": broker_refusal}
    sys.stdout.write(json.dumps(obj))
    sys.stdout.write("\n")


def main(argv: list) -> int:
    try:
        argv = parse_cli_flags(argv)
    except ValueError as exc:
        _emit({"error": f"{exc}; {_USAGE}"})
        return 1
    if not argv:
        _emit({"error": _USAGE})
        return 1
    action = argv[0]
    if action == "mode":
        # A pure local probe — reports the mode without spawning, refusal included.
        graph = store_display(*_graph_selection())
        problem = store_problem()
        _emit(redact({"governed": is_governed(), "marker": governed_marker(),
                      "readonly": read_only(), "store_pinned": store_pinned(),
                      "db": graph, "transport": transport_name(),
                      "broker": broker_channel() is not None, "refusal": governed_refusal(),
                      "graph": graph, "graph_refusal": None if problem else graph_refusal("SearchEntity"),
                      "team_store": team_store() is not None,
                      "store_warning": store_warning(), "store_problem": problem}))
        return 0
    refusal = governed_refusal()
    if refusal:
        # Fail-open shape (exit 0): a degrade the worker reports, not a crash.
        _emit({"ok": False, "reason": refusal, "governed": True})
        return 0
    raw = argv[1] if len(argv) > 1 else "{}"
    if raw == "-":
        # `-` reads the json-args from stdin (garden#1333: long or quote-heavy
        # JSON never fights shell quoting). It used to be parsed as the literal
        # string "-", so `propose -` failed with a misleading shape error.
        raw = sys.stdin.read()
    try:
        args = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        # Convenience: a bare positional is treated as the primary string arg.
        args = {"_": raw}
    if not isinstance(args, dict):
        _emit({"error": f"json-args must be a JSON object, got {type(args).__name__}; {_USAGE}"})
        return 1
    if action == "call":
        unknown = sorted(set(args) - {"tool", "name", "arguments", "all_pages"})
        if unknown:
            _emit({"error": "unknown key " + ", ".join(repr(key) for key in unknown)
                            + '; the call takes "arguments"'})
            return 1
    # A Postgres pin that cannot be used fails loud (exit 1) before anything connects, for every
    # action estate would serve locally; one crew's broker answers never opens a local store.
    action_tool = {"search": "SearchEntity", "context": "ContextBundle", "recall": "memory.recall",
                   "knowledge-recall": "knowledge.recall", "propose": "proposal.submit"}.get(action)
    if action == "call":
        action_tool = args.get("tool") or args.get("name")
    problem = store_problem()
    if problem and (action == "stats" or not use_broker_for(action_tool if isinstance(action_tool, str) else None)):
        _emit({"ok": False, "reason": problem})
        return 1
    # A code-graph read with no graph behind it is refused, never answered empty (wicked-garden#1478).
    graph_tool = {"search": "SearchEntity", "context": "ContextBundle", "stats": "SearchEntity"}.get(action)
    if action == "call":
        graph_tool = args.get("tool") or args.get("name")
    no_graph = (graph_refusal(graph_tool, action if action != "call" else None)
                if isinstance(graph_tool, str) else None)
    if no_graph:
        _emit(redact({"ok": False, "reason": no_graph, "graph": store_display(*_graph_selection())}))
        return 0

    if action == "health":
        _emit({"reachable": health()})
    elif action == "list-tools":
        _emit({"tools": list_tools()})
    elif action == "stats":
        _emit(stats() or {})
    elif action == "search":
        name = args.get("name") or args.get("query") or args.get("_", "")
        try:
            _emit({"matches": search(name, int(args.get("limit", 20)))})
        except EstateUnavailable as exc:
            failure = last_failure() or {}
            out = {"ok": False, "reason": str(exc)}
            if failure.get("kind") == "error" and failure.get("diagnostics"):
                out["diagnostics"] = failure["diagnostics"]
            _emit(out)
            return 1
    elif action == "context":
        try:
            _emit(context(query=args.get("query") or args.get("_"),
                          symbol=args.get("symbol"),
                          budget=int(args.get("budget", 8000))) or {})
        except EstateUnavailable as exc:
            failure = last_failure() or {}
            out = {"ok": False, "reason": str(exc)}
            if failure.get("kind") == "error" and failure.get("diagnostics"):
                out["diagnostics"] = failure["diagnostics"]
            _emit(out)
            return 1
    elif action == "recall":
        q = args.get("query") or args.get("_", "")
        _emit({"items": recall(q, args.get("scope", ""), int(args.get("token_budget", 2000)),
                               scope_prefix=args.get("scope_prefix"))})
    elif action == "knowledge-recall":
        q = args.get("query") or args.get("_", "")
        _emit(knowledge_recall(q, int(args.get("token_budget", 2000))) or {})
    elif action == "call":
        tool = args.get("tool") or args.get("name")
        if not tool:
            _emit({"error": "call requires {\"tool\": \"<ToolName>\", \"arguments\": {...}}"})
            return 1
        # Both blocks, in-band (wicked-garden#1211): the seat reading stdout sees the
        # `STALENESS:` / `CLAMPED:` lines beside the payload, as the MCP caller does.
        # estate#279: a paged answer is followed to its end, so the seat gets the whole graph;
        # `"all_pages": false` returns one page (its `next_cursor` names the rest).
        if args.get("all_pages", True) is False:
            blocks = call_blocks(tool, args.get("arguments", {}))
        else:
            blocks = call_all_pages(tool, args.get("arguments", {}))
        failure = last_failure()
        if blocks is None and failure and not (_transport(tool) is _broker_dispatch and _get_broker_refusal()):
            if failure["kind"] in ("unavailable", "refused"):
                _emit({"ok": False, "reason": failure["reason"]})
            else:
                _emit({"error": failure["text"], "diagnostics": failure["diagnostics"]})
            return 1
        blocks = flag_unresolved(blocks, tool)
        _emit({"result": blocks["result"] if blocks else None,
               "diagnostics": blocks["diagnostics"] if blocks else []})
    elif action == "propose":
        problems = _propose_arg_problems(args)
        if problems:
            _emit({"error": "propose: " + "; ".join(problems) + ' (shape: {"kind_type": '
                            '"memory"|"knowledge"|"policy:<type>", "payload": {...}, '
                            '"facets": {"project": "<name>", ...}} — never "provenance"; '
                            "for a plain memory use `wicked-garden run scripts/mem/"
                            "estate_memory.py --readonly propose '<text>'`)"})
            return 1
        kind_type = args["kind_type"]
        payload = args["payload"]
        # `provenance` is deliberately not forwarded (server-stamped from WICKED_RUN_*).
        _emit(propose(kind_type, payload, args.get("facets")))
    else:
        _emit({"error": f"unknown action: {action}; {_USAGE}"})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
