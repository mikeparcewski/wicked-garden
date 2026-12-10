#!/usr/bin/env python3
"""estate_db.py — adapt a wicked-estate SQLite store into the symbol-graph DB
wicked-patch expects (the `--db`).

ADR 0005 (retarget inventory entry A3): the code graph re-homed from wicked-brain's
codegraph artifact (`.codegraph/codegraph.db`, retired) to wicked-estate. Estate's
store IS SQLite, so this adapter reads it directly, read-only — no estate binary,
MCP server, or network needed at translation time. This replaces the brain-era
`codegraph_db.py`; the rest of the patch family (patch.py, PropagationEngine,
generators) consumes the translated `--db` and is unchanged.

Read contract (pinned by a schema probe at open — see `_REQUIRED_SCHEMA`):

  symbols(sid INTEGER PK, sym TEXT UNIQUE)     -- SymbolId intern table
  nodes(symbol -> sid, name, kind, file, data) -- `kind` is serde_json-encoded
                                               --   ('"function"' / '{"other":"x"}');
                                               -- `data` is the full Node JSON
                                               --   (location.span has 0-BASED lines)
  edges(source -> sid, target -> sid, kind, confidence)
  meta(k, v)                                   -- indexed_version / indexed_root

Schema source of truth: wicked-estate `crates/wicked-estate-store/src/schema.sql`
(the v0.12+ sid-interned shape). Crew governed runs materialize a store at
`.codegraph/estate.db`; `wicked-estate index <repo> --db <path>` builds one on demand.

Mapping (estate -> patch):

  nodes JOIN symbols -> symbols(id,name,type,file_path,line_start,line_end,metadata,layer)
    id         = patch-native "file::Name" (File nodes: the bare path). The patch
                 family's documented id scheme (`Entity.java::EntityName`) and the
                 PropagationEngine's name-based cross-language discovery both key on
                 "::", so estate's SCIP-style ids ("ts-python . . . src/app/Order#")
                 are translated rather than passed through. Collisions (same
                 file+name twice, e.g. overloads) are disambiguated deterministically
                 as "file::Name#2", "file::Name#3", ... in estate-sym order.
    name/type  = nodes.name / decoded nodes.kind ("function", "class", "import", ...)
    file_path  = nodes.file ('' -> NULL for synthetic nodes)
    line_start = data.location.span.start_line + 1   (patch contract is 1-BASED,
    line_end   = data.location.span.end_line + 1      inclusive — generators/base.py)
    metadata   = JSON {"estate_symbol", "language", "signature"?} (PropagationEngine
                 json.loads() this, so it is always a JSON object or NULL)
    layer      = NULL (no estate equivalent)

  edges -> refs(source_id, target_id, ref_type, confidence)   [ALL kinds, decoded]
    kind "calls"                  -> symbol_calls(symbol_id, target_id)
    kind "imports"                -> symbol_imports(symbol_id, target_id)
    kind "references"             -> symbol_refs(source_id, target_id, ref_type)
    kind "extends" / "implements" -> symbol_bases(symbol_id, base_id)
    Estate's edge-direction invariant (source = dependent, target = dependency)
    matches the patch tables' orientation, so no direction flip is needed.
    Endpoints with no node row (edge-only interned symbols) keep the raw estate sym.

  + metadata(key,value): indexed_at (translation time — safety.py freshness check),
    source='wicked-estate', estate_version, estate_root.

No graph on this seat (wicked-garden#1526): a container seat on wicked-crew's floor has no
mounted graph since wicked-core#1782 (`WICKED_ESTATE_BROKER` marks it); its graph reads are
relayed through `scripts/_estate_client.py`. The whole graph never crosses the relay (a
project graph can be hundreds of MB), so `main` exits 3 there and names the patch flow's own
path (wicked-garden#1652): `patch.py` plan/add-field/rename/remove with no `--db` build a db
for exactly their target, change and depth with `build_scoped_patch_db`, from estate's
`ExportScope` relayed through crew's broker. That export is complete for what the
PropagationEngine reads (every node named like the target, the import matches and their
files' nodes, the walk over the change's edge kinds, and EVERY edge of each node the engine
expands), checked against this seat's HEAD, and refused, never cut, when it is stale, being
re-indexed, too large or redacted; the refusal is printed and nothing is generated. The
export is written into an estate-shaped scratch store and translated by the same
`build_patch_db` as the host path, so ids, order and spans are the host's.

Stdlib-only. Deterministic. Rebuilds the patch DB from scratch each run.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # scripts/: the estate shim
import _estate_client  # noqa: E402  (its container-marker reading, so both agree)

# Discovery order for the estate store (after an explicit --estate-db):
# $WICKED_ESTATE_DB, then the crew governed-run location, then the
# wicked-estate MCP default used by scripts/_estate_client.py.
ESTATE_DB_ENV = "WICKED_ESTATE_DB"
ESTATE_DB_CANDIDATES = (".codegraph/estate.db", ".wicked-estate/graph.db")
# Set on a container seat, whose graph reads are relayed; read exactly as the shim reads it.
BROKER_ENV = _estate_client.BROKER_ENV
# Exit code for "no graph on this seat: edit by hand" (1 stays a real error: a bad store).
EXIT_NO_GRAPH = 3
RELAY_CALL = (
    "wicked-garden run scripts/_estate_client.py --readonly call"
    " '{\"tool\":\"BlastRadius\",\"arguments\":{\"symbol\":\"<name>\"}}'"
)

# The pinned read contract: table -> columns this adapter selects.
_REQUIRED_SCHEMA = {
    "symbols": {"sid", "sym"},
    "nodes": {"symbol", "name", "kind", "file", "data"},
    "edges": {"source", "target", "kind", "confidence"},
    "meta": {"k", "v"},
}

# decoded estate edge kind -> (patch reference table, columns)
_EDGE_TABLE = {
    "references": ("symbol_refs", ("source_id", "target_id", "ref_type")),
    "calls": ("symbol_calls", ("symbol_id", "target_id")),
    "imports": ("symbol_imports", ("symbol_id", "target_id")),
    "extends": ("symbol_bases", ("symbol_id", "base_id")),
    "implements": ("symbol_bases", ("symbol_id", "base_id")),
}


class EstateSchemaError(RuntimeError):
    """The opened SQLite file does not satisfy the wicked-estate store read contract."""


def _table_columns(conn: sqlite3.Connection, table: str) -> set:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _probe_schema(src: sqlite3.Connection, db_path: Path) -> None:
    """Verify the estate read contract; fail loud (never a silent mistranslation)."""
    problems = []
    for table, want in _REQUIRED_SCHEMA.items():
        have = _table_columns(src, table)
        if not have:
            problems.append(f"missing table '{table}'")
        elif not want <= have:
            problems.append(f"table '{table}' lacks columns {sorted(want - have)}")
    if not problems:
        return
    contract = ", ".join(
        f"{t}({', '.join(sorted(c))})" for t, c in _REQUIRED_SCHEMA.items()
    )
    hint = ""
    if {"file_path", "start_line"} <= _table_columns(src, "nodes"):
        hint = (
            " The file looks like a brain-era codegraph.db — that surface is retired"
            " (ADR 0005). Rebuild the store with:"
            " wicked-estate index <repo> --db .codegraph/estate.db"
        )
    raise EstateSchemaError(
        f"{db_path} is not a wicked-estate store: {'; '.join(problems)}."
        f" Expected the wicked-estate SQLite store schema (v0.12+ sid-interned graph;"
        f" crates/wicked-estate-store/src/schema.sql): {contract}.{hint}"
    )


def _decode_kind(raw: str) -> str:
    """Decode estate's serde_json-encoded kind column to a plain string.

    Unit variants serialize as '"calls"'; the open Other(String) variant as
    '{"other":"<kind>"}' — injected/non-code kinds surface under their real name.
    """
    try:
        val = json.loads(raw)
    except (TypeError, ValueError):
        return raw  # defensive: estate always JSON-encodes, but never crash on a kind
    if isinstance(val, str):
        return val
    if isinstance(val, dict) and len(val) == 1:
        inner = next(iter(val.values()))
        if isinstance(inner, str):
            return inner
    return raw


def _read_meta(src: sqlite3.Connection) -> Dict[str, str]:
    try:
        return {k: v for k, v in src.execute("SELECT k, v FROM meta")}
    except sqlite3.OperationalError:
        return {}


def resolve_estate_db(explicit: Optional[str] = None) -> Path:
    """Resolve the estate store path: --estate-db > $WICKED_ESTATE_DB > conventional paths.

    When no candidate exists on disk, returns the crew default (.codegraph/estate.db)
    so the caller's not-found error names the canonical location to build.
    """
    team = _estate_client.team_store()
    chosen = explicit or os.environ.get(ESTATE_DB_ENV)
    if chosen:
        if team and not _is_pg(chosen):
            sys.stderr.write("estate_db: warning: WICKED_STORE_URL names a team Postgres store, but the "
                             "patch graph is the local store you named; it is used, not the team store\n")
        return Path(chosen)
    if team:
        # Never a conventional local file under team: that would be silently local. The Postgres
        # graph is not readable here, and `no_graph_note` says so.
        return Path(team)
    for rel in ESTATE_DB_CANDIDATES:
        candidate = Path(rel)
        if candidate.exists():
            return candidate
    return Path(ESTATE_DB_CANDIDATES[0])


def _is_pg(spec) -> bool:
    """A Postgres store spec, also after a Path() round-trip (which collapses or flips its `//`).
    Its text is never echoed: it can carry a password."""
    return re.match(r"\s*postgres(?:ql)?:", str(spec), re.IGNORECASE) is not None


def no_graph_note(estate_db: Path) -> Optional[str]:
    """One line when this seat cannot translate the graph (broker marker set, or the store is
    not a readable file), else None. On a container seat it names the patch commands' own path
    through the broker; elsewhere it hands the relayed read and says edit by hand."""
    build = ""
    if _estate_client._env_truthy(BROKER_ENV):
        return (
            f"estate_db: this is a container seat ({BROKER_ENV} is set), so the code graph is not"
            " on it and the whole graph is never relayed; run patch.py plan/add-field/rename/remove"
            " WITHOUT --db: it reads its own scope through the broker (ExportScope), checked against"
            " this tree's HEAD, and refuses rather than patch from a stale or partial graph."
        )
    elif _is_pg(estate_db):
        # Checked first: a Postgres spec is never statted or echoed.
        why = "the code graph is a Postgres store, not a local SQLite file"
    else:
        try:
            readable = estate_db.is_file() and os.access(estate_db, os.R_OK)
        except OSError:
            readable = False
        if readable:
            return None
        else:
            why = f"the code graph {estate_db} is not a readable file here"
            build = f" (outside a run, `wicked-estate index <repo> --db {estate_db}` builds it)"
    return (
        f"estate_db: {why}, and the patch db needs the whole graph, which no estate read"
        f" through the shim returns; find the sites with `{RELAY_CALL}`, then edit them by"
        f" hand{build}."
    )


class ScopeRefused(RuntimeError):
    """The broker, estate or this seat refused the patch's scope; nothing may be generated."""


EXPORT_TOOL = "ExportScope"
# estate's page budget keeps every reply small; the broker's per-call deadline is 30 s.
EXPORT_TIMEOUT_S = 60.0
_REDACTED = "[REDACTED:"


def _git(*args: str) -> Optional[str]:
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace",
                           timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def scope_request(target_id: str, include_refs, depth: int, head: str) -> dict:
    """The ExportScope arguments for the engine's own reads of `target_id` (module docstring).

    `target_id` is the patch id: `file::Name` (an `#n` overload suffix names one of the file's
    `Name`s; every `Name` there is walked) or a repo-relative file path (the file node, named by
    its path). A name that itself holds `::` is refused: the id cannot say where the file ends.
    """
    if not target_id:
        raise ScopeRefused("no target was named")
    file, sep, name = target_id.partition("::")
    if not sep:
        name = target_id
    else:
        name = re.sub(r"#\d+$", "", name)
        if "::" in name or not file or not name:
            raise ScopeRefused(
                f"the target {target_id!r} cannot be split into a file and a name; name it as"
                " <file>::<Name>, or make this change by hand")
    kinds = set(include_refs)
    if "extends" in kinds:
        kinds.add("implements")  # this adapter files `implements` under symbol_bases ('extends')
    return {
        "name": name,
        "file": file,
        # The engine's name discovery (propagation_engine.py, step 8) keys on the text after the LAST
        # `::` and matches import names with SQLite LIKE '%.<name>'; estate applies the same LIKE.
        "import_like": "%." + target_id.rsplit("::", 1)[-1],
        "edge_kinds": sorted(kinds),
        # Direct references are read whatever the depth, so the walk always covers one hop.
        "depth": max(int(depth), 1),
        "head": head,
    }


def _has_redaction(value) -> bool:
    if isinstance(value, str):
        return _REDACTED in value
    if isinstance(value, dict):
        return any(_has_redaction(k) or _has_redaction(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_has_redaction(v) for v in value)
    return False


# Diagnostics that say the graph is not the tree's: being re-indexed, or a file whose read failed
# and whose OLD extractor output was kept (estate's freshness annotation).
_INCOMPLETE = ("INDEXING:", "UNREADABLE:")


def _page_window(page: dict, key: str) -> "tuple[object, object]":
    window = (page.get("page") or {}).get(key) or {}
    return window.get("from"), window.get("total")


def export_scope(request: dict) -> dict:
    """Every page of ExportScope through the shim, joined and checked. Raises ScopeRefused."""
    nodes: list = []
    edges: list = []
    totals = None
    cursors: set = set()
    args = dict(request)
    for _ in range(_estate_client.MAX_PAGES):
        blocks = _estate_client.call_blocks(EXPORT_TOOL, args, timeout=EXPORT_TIMEOUT_S)
        page = (blocks or {}).get("result")
        if not isinstance(page, dict):
            failure = _estate_client.last_failure() or {}
            why = failure.get("text") or failure.get("reason") or "no answer"
            raise ScopeRefused(f"the patch scope was not served: {why}")
        incomplete = [d for d in blocks.get("diagnostics") or []
                      if isinstance(d, str) and d.startswith(_INCOMPLETE)]
        if (page.get("freshness") or {}).get("indexing"):
            incomplete.append("INDEXING: the graph is being re-indexed")
        if incomplete:
            raise ScopeRefused(f"the graph is not complete for this tree: {incomplete[0]}")
        if _has_redaction(blocks):
            raise ScopeRefused(
                "the broker redacted part of the scope (a secret-shaped name or signature), so it"
                " cannot be shown complete; make this change by hand")
        for key in ("name", "file", "import_like", "edge_kinds", "depth", "head"):
            if page.get(key) != request[key]:
                raise ScopeRefused(
                    f"the scope served {key}={page.get(key)!r}, not the {request[key]!r} asked for"
                    " (the relay changed the request), so it is not this patch's scope")
        revision = page.get("revision") or {}
        if revision.get("commit") != request["head"] or revision.get("dirty") is not False:
            raise ScopeRefused(f"the scope is not for this tree's HEAD {request['head']}: {revision}")
        # Each page continues exactly where the last one ended, under the same totals.
        (node_from, node_total), (edge_from, edge_total) = (
            _page_window(page, "nodes"), _page_window(page, "edges"))
        totals = totals or (node_total, edge_total)
        rows_n, rows_e = page.get("nodes"), page.get("edges")
        if (node_from, edge_from) != (len(nodes), len(edges)) or (node_total, edge_total) != totals \
                or not isinstance(rows_n, list) or not isinstance(rows_e, list):
            raise ScopeRefused(
                f"the scope's pages do not join: a page starts at nodes {node_from} / edges"
                f" {edge_from} of {node_total} / {edge_total}, after {len(nodes)} / {len(edges)} of"
                f" {totals[0]} / {totals[1]}")
        nodes.extend(rows_n)
        edges.extend(rows_e)
        cursor = page.get("next_cursor")
        if not cursor:
            if (len(nodes), len(edges)) != totals:
                raise ScopeRefused(
                    f"the scope's pages joined to {len(nodes)} nodes and {len(edges)} edges, not"
                    f" the {totals[0]} and {totals[1]} it announced")
            return {"nodes": nodes, "edges": edges, "revision": revision}
        if cursor in cursors:
            raise ScopeRefused("the scope's pages repeat a cursor, so they would never finish")
        cursors.add(cursor)
        args = dict(request, cursor=cursor)
    raise ScopeRefused(f"the scope did not finish within {_estate_client.MAX_PAGES} pages")


def _is_kind(v) -> bool:
    return (isinstance(v, str) and bool(v)) or (isinstance(v, dict) and isinstance(v.get("other"), str))


def _check_rows(nodes: list, edges: list) -> None:
    """Every row in the shape estate writes, else ScopeRefused: a row missing what the translation
    reads (its file, span, kind, endpoints) would drop a site from the patch without a word. An empty
    file is estate's own spelling for a node with no source file, as on the host."""
    for n in nodes:
        loc = n.get("location") if isinstance(n, dict) else None
        if not (isinstance(n, dict) and isinstance(n.get("symbol"), str) and n["symbol"]
                and isinstance(n.get("name"), str) and _is_kind(n.get("kind"))
                and isinstance(loc, dict) and isinstance(loc.get("file"), str)
                and isinstance(loc.get("span"), dict)
                and all(type(loc["span"].get(k)) is int for k in ("start_line", "end_line"))):
            raise ScopeRefused(f"the scope holds a malformed node row: {str(n)[:200]}")
    for e in edges:
        conf = e.get("confidence") if isinstance(e, dict) else None
        if not (isinstance(e, dict) and isinstance(e.get("source"), str) and e["source"]
                and isinstance(e.get("target"), str) and e["target"] and _is_kind(e.get("kind"))
                and isinstance(conf, (int, float)) and not isinstance(conf, bool)):
            raise ScopeRefused(f"the scope holds a malformed edge row: {str(e)[:200]}")


def _clean_head() -> str:
    """HEAD of the repo rooted at the cwd, when its tree is clean; else ScopeRefused."""
    top = _git("rev-parse", "--show-toplevel")
    if top is None or Path(top).resolve() != Path.cwd().resolve():
        raise ScopeRefused(
            "run the patch from the repository root (the graph's paths are relative to it)")
    # Explicit flags: a repo's status.showUntrackedFiles=no or a submodule ignore setting would hide
    # a file the graph at HEAD does not hold.
    dirty = _git("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none")
    if dirty is None or dirty:
        raise ScopeRefused(
            "the working tree has uncommitted or untracked changes, and the graph is HEAD's: commit"
            " or stash them first (`git status --porcelain` is not empty)")
    # `git status` does not look at a tracked file flagged assume-unchanged (a lowercase tag) or
    # skip-worktree (S), so an edit to one would pass as clean.
    flags = _git("ls-files", "-v")
    if flags is None:
        raise ScopeRefused("could not list the index's tracked files (`git ls-files -v`)")
    hidden = [line[2:] for line in flags.splitlines() if line[:1].islower() or line[:1] == "S"]
    if hidden:
        raise ScopeRefused(
            f"the index hides {len(hidden)} tracked file(s) from `git status` (assume-unchanged or"
            f" skip-worktree), so the tree is not known to be HEAD's: {', '.join(hidden[:5])}; clear"
            " the flags (`git update-index --no-assume-unchanged --no-skip-worktree <file>`)")
    head = _git("rev-parse", "HEAD")
    if not head:
        raise ScopeRefused("this tree has no HEAD commit to check the graph against")
    return head


def build_scoped_patch_db(target_id: str, include_refs, depth: int, out_db: Path) -> Dict[str, int]:
    """Build the patch db for one target, change and depth on a seat whose graph is relayed.

    The seat must be at its repo root with a clean tree (so the graph at HEAD is the files on
    disk), and estate must serve the scope for HEAD. Raises ScopeRefused with the reason.
    """
    head = _clean_head()
    try:
        scope = export_scope(scope_request(target_id, include_refs, depth, head))
    except (AttributeError, TypeError, ValueError) as e:
        # An answer whose page, revision or cursor is not the shape estate writes.
        raise ScopeRefused(f"the scope's answer is malformed ({type(e).__name__}: {e})")
    _check_rows(scope["nodes"], scope["edges"])
    # The tree is read again for generation: it must still be the tree the scope was checked against.
    if _clean_head() != head:
        raise ScopeRefused(f"HEAD moved from {head} while the scope was read; run the patch again")
    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp) / "scope.db"
        conn = sqlite3.connect(str(store))
        try:
            conn.executescript(
                "CREATE TABLE symbols (sid INTEGER PRIMARY KEY, sym TEXT UNIQUE);"
                "CREATE TABLE nodes (symbol INTEGER PRIMARY KEY, name TEXT, kind TEXT, file TEXT,"
                " data TEXT);"
                "CREATE TABLE edges (source INTEGER, target INTEGER, kind TEXT, confidence REAL,"
                " PRIMARY KEY (source, target, kind));"
                "CREATE TABLE meta (k TEXT, v TEXT);"
            )
            sids: Dict[str, int] = {}

            def sid(sym: str) -> int:
                if sym not in sids:
                    sids[sym] = len(sids) + 1
                    conn.execute("INSERT INTO symbols (sid, sym) VALUES (?, ?)", (sids[sym], sym))
                return sids[sym]

            # serde's compact JSON, exactly as estate stores `kind` (the translation sorts on it).
            compact = {"separators": (",", ":")}
            for n in scope["nodes"]:
                conn.execute(
                    "INSERT INTO nodes (symbol, name, kind, file, data) VALUES (?, ?, ?, ?, ?)",
                    (sid(n["symbol"]), n["name"], json.dumps(n["kind"], **compact),
                     (n.get("location") or {}).get("file", ""), json.dumps(n, **compact)))
            for e in scope["edges"]:
                conn.execute(
                    "INSERT INTO edges (source, target, kind, confidence) VALUES (?, ?, ?, ?)",
                    (sid(e["source"]), sid(e["target"]), json.dumps(e["kind"], **compact),
                     e["confidence"]))
            conn.execute("INSERT INTO meta (k, v) VALUES ('indexed_version', ?)",
                         (f"relayed ExportScope at {head}",))
            conn.commit()
        except (KeyError, TypeError, AttributeError, ValueError, sqlite3.Error) as e:
            # A row without its fields, or one served twice: not the complete scope estate exports.
            raise ScopeRefused(f"the scope holds a malformed or repeated row ({type(e).__name__}: {e})")
        finally:
            conn.close()
        try:
            return build_patch_db(store, out_db)
        except (KeyError, TypeError, AttributeError, ValueError, sqlite3.Error,
                EstateSchemaError) as e:
            raise ScopeRefused(f"the scope's rows could not be translated ({type(e).__name__}: {e})")


def build_patch_db(estate_db: Path, out_db: Path) -> Dict[str, int]:
    """Translate a wicked-estate SQLite store into a patch-compatible symbol-graph DB.
    Returns counts. Rebuilds out_db from scratch (idempotent)."""
    estate_db = Path(estate_db)
    if _is_pg(estate_db):
        raise FileNotFoundError("the estate store is a Postgres store; the patch db is built from a local "
                                "SQLite graph (`wicked-estate index <repo> --db <path>`)")
    if not estate_db.exists():
        raise FileNotFoundError(
            f"estate store not found: {estate_db}; build one with"
            f" `wicked-estate index <repo> --db {estate_db}`"
        )
    # POSIX separators keep the sqlite URI valid on Windows paths too.
    src = sqlite3.connect(f"file:{estate_db.as_posix()}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    try:
        _probe_schema(src, estate_db)
        meta = _read_meta(src)
        if Path(out_db).exists():
            Path(out_db).unlink()
        dst = sqlite3.connect(str(out_db))
    except Exception:
        src.close()
        raise
    try:
        dst.executescript(
            """
            CREATE TABLE symbols (
              id TEXT PRIMARY KEY, name TEXT, type TEXT, file_path TEXT,
              line_start INTEGER, line_end INTEGER, metadata TEXT, layer TEXT
            );
            CREATE TABLE refs (source_id TEXT, target_id TEXT, ref_type TEXT, confidence REAL);
            CREATE TABLE symbol_refs (source_id TEXT, target_id TEXT, ref_type TEXT);
            CREATE TABLE symbol_calls (symbol_id TEXT, target_id TEXT);
            CREATE TABLE symbol_imports (symbol_id TEXT, target_id TEXT);
            CREATE TABLE symbol_bases (symbol_id TEXT, base_id TEXT);
            CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT);
            CREATE INDEX idx_symbols_name ON symbols(name);
            CREATE INDEX idx_symbols_file ON symbols(file_path);
            CREATE INDEX idx_refs_target ON refs(target_id);
            """
        )
        counts = {
            "symbols": 0,
            "refs": 0,
            "symbol_refs": 0,
            "symbol_calls": 0,
            "symbol_imports": 0,
            "symbol_bases": 0,
        }
        # ── nodes → symbols ─────────────────────────────────────────────────
        # Ordered by estate sym so collision disambiguators are deterministic.
        id_map: Dict[str, str] = {}  # estate sym -> patch id
        taken: Dict[str, int] = {}  # patch id base -> occurrences
        for r in src.execute(
            "SELECT s.sym AS sym, n.name AS name, n.kind AS kind,"
            "       n.file AS file, n.data AS data"
            " FROM nodes n JOIN symbols s ON s.sid = n.symbol"
            " ORDER BY s.sym"
        ):
            node_type = _decode_kind(r["kind"])
            file_path = r["file"] or None
            if node_type == "file":
                base = r["name"]
            elif file_path:
                base = f"{file_path}::{r['name']}"
            else:
                base = r["name"]  # synthetic node with no source file
            n = taken.get(base, 0) + 1
            taken[base] = n
            patch_id = base if n == 1 else f"{base}#{n}"
            id_map[r["sym"]] = patch_id

            try:
                data = json.loads(r["data"])
                span = data["location"]["span"]
                # estate spans are 0-based tree-sitter rows; the patch contract
                # (generators/base.py) is 1-based inclusive.
                line_start = int(span["start_line"]) + 1
                line_end = int(span["end_line"]) + 1
            except (ValueError, KeyError, TypeError) as exc:
                raise EstateSchemaError(
                    f"corrupt node data for {r['sym']!r} in {estate_db}: {exc}"
                ) from exc
            sym_meta = {"estate_symbol": r["sym"], "language": data.get("language")}
            if data.get("signature"):
                sym_meta["signature"] = data["signature"]
            dst.execute(
                "INSERT INTO symbols"
                " (id,name,type,file_path,line_start,line_end,metadata,layer)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (
                    patch_id,
                    r["name"],
                    node_type,
                    file_path,
                    line_start,
                    line_end,
                    json.dumps(sym_meta),
                    None,
                ),
            )
            counts["symbols"] += 1
        # ── edges → refs (+ per-kind tables) ────────────────────────────────
        for e in src.execute(
            "SELECT ss.sym AS source_sym, ts.sym AS target_sym,"
            "       e.kind AS kind, e.confidence AS confidence"
            " FROM edges e"
            " JOIN symbols ss ON ss.sid = e.source"
            " JOIN symbols ts ON ts.sid = e.target"
            " ORDER BY ss.sym, ts.sym, e.kind"
        ):
            s = id_map.get(e["source_sym"], e["source_sym"])
            t = id_map.get(e["target_sym"], e["target_sym"])
            kind = _decode_kind(e["kind"])
            dst.execute(
                "INSERT INTO refs (source_id,target_id,ref_type,confidence)"
                " VALUES (?,?,?,?)",
                (s, t, kind, e["confidence"]),
            )
            counts["refs"] += 1
            spec = _EDGE_TABLE.get(kind)
            if spec:
                table, cols = spec
                placeholders = ",".join("?" * len(cols))
                values = (s, t, kind) if len(cols) == 3 else (s, t)
                dst.execute(
                    f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})",
                    values,
                )
                counts[table] += 1
        # ── provenance ──────────────────────────────────────────────────────
        rows = [
            ("indexed_at", datetime.now(timezone.utc).isoformat()),
            ("source", "wicked-estate"),
            ("estate_version", meta.get("indexed_version", "unknown")),
        ]
        if meta.get("indexed_root"):
            rows.append(("estate_root", meta["indexed_root"]))
        dst.executemany("INSERT INTO metadata (key,value) VALUES (?,?)", rows)
        dst.commit()
        return counts
    finally:
        src.close()
        dst.close()


def main() -> int:
    import argparse

    p = argparse.ArgumentParser(
        description="Build a wicked-patch --db from a wicked-estate SQLite store."
    )
    p.add_argument(
        "--estate-db",
        default=None,
        help=(
            "Path to the estate store (default: $WICKED_ESTATE_DB, then"
            f" {' then '.join(ESTATE_DB_CANDIDATES)})"
        ),
    )
    p.add_argument("--out", default=".wicked/patch-symbols.db")
    a = p.parse_args()
    estate = resolve_estate_db(a.estate_db)
    note = no_graph_note(estate)
    if note:
        print(note, file=sys.stderr)
        return EXIT_NO_GRAPH
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        counts = build_patch_db(estate, out)
    except (FileNotFoundError, EstateSchemaError) as e:
        print(str(e), file=sys.stderr)
        return 1
    print(json.dumps({"out": str(out), **counts}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
