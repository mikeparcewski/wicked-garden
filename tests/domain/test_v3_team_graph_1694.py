"""J6 on a team repository (#1694): a team (Postgres) code graph is refused by name, never opened as SQLite.

In team mode a repository's ``code_graph_db`` is a credential-free store URL, not a file. Crew hands it to
``scripts/domain/scope.py --db`` unchanged (crew ``src/api/domain-scope.ts``) and shows the person the last stderr
line. These scripts read a local estate store only, so they refuse such a spec up front with "team graph not
supported here", instead of failing inside sqlite3 or reading an empty store.

``TEAM_SPEC`` has the shape core writes: ``TeamStore::graph_spec`` (wicked-core
crates/wicked-apps-core/src/lib.rs:608-619 at 731a30d7) is the shown base URL (no password) plus
``schema=estate_graph__<repo>_<hash>``; its own test pins
``postgres://wicked@db:5432/estate?sslmode=require&schema=estate_graph__github_com_o_a_…`` (lib.rs:1181-1185).
"""
import json
import os
import subprocess
import sys

import pytest

from domain import graph, store

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOMAIN = os.path.join(ROOT, "scripts", "domain")
FIX = os.path.join(os.path.dirname(__file__), "fixtures", "v3")
TEAM_SPEC = "postgres://wicked@db:5432/estate?sslmode=require&schema=estate_graph__github_com_o_a_1a2b3c4d"
NAMED = "team graph not supported here"


def _script(tmp_path, name, *args):
    """Run a domain script the way crew does: its own process, a scratch cwd, stderr read back."""
    before = set(os.listdir(tmp_path))
    out = subprocess.run([sys.executable, os.path.join(DOMAIN, name), *args], capture_output=True, text=True,
                         timeout=60, cwd=tmp_path)
    created = set(os.listdir(tmp_path)) - before
    return out, created


def _scope_in(tmp_path):
    p = tmp_path / "scope-in.json"
    p.write_text(json.dumps({"intent": "Extract the launch posture rules.", "phrases": ["launch posture"]}))
    return str(p)


def _assert_named_refusal(out, created, prefix=""):
    assert out.returncode == 3, (out.returncode, out.stderr)
    lines = [ln for ln in out.stderr.splitlines() if ln.strip()]
    assert lines and lines[-1].startswith(prefix + NAMED), out.stderr
    assert "Traceback" not in out.stderr and "sqlite3" not in out.stderr, out.stderr
    # The spec is never echoed back: a person's store URL can carry a host and user they did not choose to show.
    assert "db:5432" not in out.stderr and "estate_graph__" not in out.stderr, out.stderr
    # Nothing was opened or written as a path named after the spec.
    assert created == set(), created


def test_the_scope_refuses_a_team_graph_by_name(tmp_path):
    scope_in = _scope_in(tmp_path)
    out, created = _script(tmp_path, "scope.py", "--root", os.path.join(FIX, "mini-ts"), "--db", TEAM_SPEC,
                           "--scope", scope_in, "--out", str(tmp_path / "scope.json"))
    _assert_named_refusal(out, created)
    assert out.stdout == ""


def test_the_batch_plan_refuses_a_team_graph_by_name(tmp_path):
    scope_in = _scope_in(tmp_path)
    out, created = _script(tmp_path, "batches.py", "--root", os.path.join(FIX, "mini-ts"), "--db", TEAM_SPEC,
                           "--scope", scope_in, "--out", str(tmp_path / "plan"))
    _assert_named_refusal(out, created)


def test_the_domain_run_refuses_a_team_graph_by_name(tmp_path):
    scope_in = _scope_in(tmp_path)
    out, created = _script(tmp_path, "run.py", "--repo-root", os.path.join(FIX, "mini-ts"), "--db", TEAM_SPEC,
                           "--scope", scope_in, "--out", str(tmp_path / "run"))
    _assert_named_refusal(out, created, prefix="domain-run: refused: ")


@pytest.mark.parametrize("spec", [
    TEAM_SPEC,
    "postgresql://wicked@db:5432/estate?schema=estate_graph__github_com_o_a_1a2b3c4d",
    "POSTGRES://wicked@db:5432/estate?schema=estate_graph__github_com_o_a_1a2b3c4d",
    " \tpostgres://wicked@db:5432/estate?schema=estate_graph__github_com_o_a_1a2b3c4d",  # whitespace before the scheme
    "p://wicked@db:5432/estate?schema=estate_graph__github_com_o_a_1a2b3c4d",  # a one-letter scheme
])
def test_every_reader_refuses_a_team_graph_instead_of_reading_nothing(spec):
    with pytest.raises(graph.TeamGraphUnsupported, match=NAMED):
        graph.Repo(os.path.join(FIX, "mini-ts"), spec)
    # store.load used to see no file at the spec and return an empty store: a run would carry nothing forward.
    with pytest.raises(graph.TeamGraphUnsupported, match=NAMED):
        store.load(spec)
    with pytest.raises(graph.TeamGraphUnsupported, match=NAMED):
        store.load_symbols(spec, {})


@pytest.mark.parametrize("path", ["estate.db", os.path.join("graphs", "github.com", "estate.db"),
                                  "C:\\work\\graphs\\estate.db", "file-named-like:a-url.db"])
def test_a_local_store_path_is_still_a_path(path):
    assert graph.local_store(path) == path
