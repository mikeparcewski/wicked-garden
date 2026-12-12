"""Setup onboarding of a multi-repo workspace (scripts/setup/workspace.py).

`wicked-garden setup` at a folder that is not a git repo but holds several repos used to index the
whole folder as ONE code graph (on a 26G workspace estate overflowed its stack after 26 minutes) and
then fell back to a quick scout, so nothing was registered, related or learned. Now:

- ``discover`` finds the git repos beneath the root (depth 2 by default; deps, build output and
  dot-dirs skipped; never inside a found repo; a worktree whose gitdir is gone is reported and
  skipped; a second checkout of the same remote is skipped), plus the non-repo folders to learn.
- ``onboard`` makes (or reuses) a wicked-crew project named after the root, registers each repo
  into it through ``POST /repos`` (crew launches each repo's own onboarding run and builds the
  cross-repo links when each finishes), attaches an already-registered checkout instead of
  registering it twice, and learns the non-repo folders' docs into the project's knowledge scope.
- A root that is itself a repo keeps today's onboarding: discover reports ``mode: repo`` and walks
  nothing.

The crew daemon here is a local fake on an ephemeral port; the estate client is a fake object.
No live daemon or store is touched.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "setup" / "workspace.py"
_SETUP = _REPO / "skills" / "core" / "refs" / "setup.md"

_spec = importlib.util.spec_from_file_location("garden_setup_workspace", _SCRIPT)
workspace = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(workspace)

# A made-up credential in a fixture remote: discovery must never repeat it. ggignore (not a secret)
FAKE_PASSWORD = "not-a-real-password-1234"
FAKE_TOKEN = "fixture-bearer-not-secret"  # ggignore: made-up test value


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", "-c", "init.defaultBranch=main", "-c", "core.fsmonitor=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def _repo(path: Path, remote: str | None = None) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _git("init", "-q", cwd=path)
    if remote:
        _git("remote", "add", "origin", remote, cwd=path)
    return path


def build_workspace(root: Path) -> None:
    """Three repos (legacy, modern, broken worktree), skipped places, and a notes folder."""
    # legacy layout: no language marker at all
    alpha = _repo(root / "alpha", f"https://someone:{FAKE_PASSWORD}@example.test/Org/Alpha.git")
    (alpha / "PAYROLL.cbl").write_text("       IDENTIFICATION DIVISION.\n", encoding="utf-8")
    (alpha / "README.md").write_text("# Alpha\n\nrepo doc, crew onboards it\n", encoding="utf-8")
    _repo(alpha / "vendor-clone", "https://example.test/org/vendored.git")  # nested: never listed
    beta = _repo(root / "beta", "git@example.test:org/beta.git")
    (beta / "package.json").write_text('{"name": "beta"}\n', encoding="utf-8")
    # a second checkout of beta (worktree-style .git file to a gitdir that exists): duplicate
    (root / "beta-copy").mkdir()
    (root / "beta-copy" / ".git").write_text(f"gitdir: {beta / '.git'}\n", encoding="utf-8")
    # a worktree whose gitdir is gone
    (root / "broken").mkdir()
    (root / "broken" / ".git").write_text("gitdir: /nonexistent/main/.git/worktrees/broken\n",
                                          encoding="utf-8")
    # repos inside deps / build output / dot-dirs: never found
    _repo(root / "node_modules" / "inner")
    _repo(root / "build" / "out-repo")
    _repo(root / ".hidden" / "repo")
    # deeper than the default depth
    _repo(root / "deep" / "a" / "b" / "repo")
    # a legacy grouping folder: a repo at depth 2
    _repo(root / "legacy" / "old-svc")
    # a non-git folder of notes
    notes = root / "notes"
    (notes / "sub").mkdir(parents=True)
    (notes / "plan.md").write_text("# Plan\n\nship it\n\n## Risks\n\nnone\n", encoding="utf-8")
    (notes / "sub" / "deep.md").write_text("# Deep\n\nnested note\n", encoding="utf-8")
    (notes / "big.md").write_text("# Big\n\n" + ("word " * 70_000), encoding="utf-8")
    (notes / "run.log").write_text("log line\n", encoding="utf-8")
    (notes / "events.jsonl").write_text('{"a": 1}\n', encoding="utf-8")
    (notes / "img.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00binary")
    (notes / "fake.txt").write_bytes(b"text\x00with a nul")
    _repo(notes / "sub" / "clone")
    (notes / "sub" / "clone" / "README.md").write_text("# inside a clone\n", encoding="utf-8")
    (root / "ROADMAP.md").write_text("# Roadmap\n\nnext\n", encoding="utf-8")


def core_slug(name: str) -> str:
    """wicked-core src/repo.rs `slug`: lowercase, non-alphanumerics to '-', the first four words."""
    base = "".join(c.lower() if c.isalnum() else "-" for c in name)
    words = [w for w in base.split("-") if w][:4]
    return "-".join(words) or "repo"


class FakeCrew:
    """A local stand-in for the crew daemon's project and repo routes.

    Request and response shapes are crew's own (wicked-crew packages/crew/src: projects/routes.ts
    CreateProjectSchema :90, AttachMemberSchema :115, graph refresh :630; api/routes.ts RegisterRepoSchema
    :834, GET /repos :3611, registerAndOnboard :3720-3770). Like core (src/repo.rs register_repo), a repo's
    id is the slug of its name, and registering a name whose id exists RE-POINTS that entry."""

    def __init__(self, projects=None, repos=None, partial=None, redirect_to=None, refresh=None,
                 truncate_repos=False):
        self.projects = list(projects or [])
        self.repos = list(repos or [])
        self.partial = dict(partial or {})  # name -> extra 201 fields replacing the happy ones
        self.redirect_to = redirect_to
        # crew-api-types ProjectGraphRefreshResult (a 200 can carry failed members or a failed link)
        self.refresh = refresh or {"status": {"state": "ready"}, "indexed": ["one", "two"], "skipped": [],
                                   "failed": [], "link": {"generation": 1, "links": 3}}
        self.truncate_repos = truncate_repos
        self.calls: list[tuple[str, str, dict | None, str | None]] = []
        crew = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # quiet
                pass

            def _send(self, code, body):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _body(self):
                n = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(n)) if n else None

            def do_GET(self):
                crew.calls.append(("GET", self.path, None, self.headers.get("Authorization")))
                if crew.redirect_to:
                    self.send_response(302)
                    self.send_header("Location", crew.redirect_to + "/api/v1/projects")  # fixed, not the request path
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return None
                if self.path == "/api/v1/projects":
                    return self._send(200, {"projects": crew.projects})  # projects/routes.ts:333
                if self.path == "/api/v1/repos":
                    if crew.truncate_repos:  # the connection closes before the declared length arrives
                        self.send_response(200)
                        self.send_header("Content-Length", "500")
                        self.end_headers()
                        self.wfile.write(b'{"repos": [')
                        self.close_connection = True
                        return None
                    return self._send(200, {"repos": crew.repos})  # crew routes.ts:3611
                return self._send(404, {"error": "no route"})

            def do_POST(self):
                body = self._body()
                crew.calls.append(("POST", self.path, body, self.headers.get("Authorization")))
                if self.path == "/api/v1/projects":
                    p = {"id": "p1", "name": body["name"], "scope": "project:p1", "status": "active"}
                    crew.projects.append(p)
                    return self._send(201, {"project": p})  # projects/routes.ts:320-330
                if self.path == "/api/v1/repos":
                    rid = core_slug(body["name"])
                    repo = {"id": rid, "name": body["name"], "root_path": body["rootPath"]}
                    crew.repos = [r for r in crew.repos if r["id"] != rid] + [repo]  # re-point, as core does
                    reply = {"repo": repo, "onboardRunId": f"run-{rid}", "projectAttached": True}
                    if body["name"] in crew.partial:
                        reply = {"repo": repo, **crew.partial[body["name"]]}
                    return self._send(201, reply)
                if re.fullmatch(r"/api/v1/projects/[^/]+/graph/refresh", self.path):
                    return self._send(200, crew.refresh)
                m = re.fullmatch(r"/api/v1/projects/([^/]+)/members", self.path)
                if m:
                    return self._send(201, {"member": {"id": "m1", "member_kind": body["kind"],
                                                       "member_ref": body["ref"]}, "created": True})  # projects/routes.ts:441-485
                return self._send(404, {"error": "no route"})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def posts(self, path):
        return [c[2] for c in self.calls if c[0] == "POST" and c[1] == path]


class FakeClient:
    """The estate client seam: list_tools + call, recorded."""

    def __init__(self, tools=("knowledge.ingest", "knowledge.forget")):
        self.tools = list(tools)
        self.ingests: list[dict] = []

    def list_tools(self, timeout=5.0):
        return self.tools

    def call(self, tool, arguments=None, timeout=8.0):
        assert tool == "knowledge.ingest", tool
        self.ingests.append(arguments)
        return {"doc_id": f"d{len(self.ingests)}"}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = (Path(tmp.name).resolve() / "wicked")
        self.root.mkdir()
        self.env = dict(os.environ)
        for key in ("WICKED_CREW_URL", "WICKED_CREW_TOKEN", "WICKED_KNOWLEDGE_DB", "WICKED_STORE_URL"):
            os.environ.pop(key, None)
        os.environ["WICKED_HOME"] = str(Path(tmp.name) / "scratch-home")
        self.addCleanup(self._restore)

    def _restore(self):
        os.environ.clear()
        os.environ.update(self.env)


class DiscoverTest(Base):
    def setUp(self):
        super().setUp()
        build_workspace(self.root)
        self.found = workspace.discover(self.root)

    def test_workspace_mode_and_project_name(self):
        self.assertEqual(self.found["mode"], "workspace")
        self.assertEqual(self.found["project"], "wicked")

    def test_finds_the_repos_at_depth_two_and_nothing_else(self):
        paths = sorted(r["rel"] for r in self.found["repos"])
        self.assertEqual(paths, ["alpha", "beta", "legacy/old-svc"])

    def test_legacy_layout_is_listed_without_languages(self):
        alpha = next(r for r in self.found["repos"] if r["rel"] == "alpha")
        self.assertEqual(alpha["languages"], [])
        beta = next(r for r in self.found["repos"] if r["rel"] == "beta")
        self.assertIn("Node/TypeScript", beta["languages"])

    def test_broken_worktree_is_reported_and_skipped(self):
        reasons = {s["rel"]: s["reason"] for s in self.found["skipped"]}
        self.assertIn("broken", reasons)
        self.assertIn("gitdir", reasons["broken"])
        self.assertNotIn("broken", [r["rel"] for r in self.found["repos"]])

    def test_duplicate_checkout_of_a_remote_is_skipped(self):
        reasons = {s["rel"]: s["reason"] for s in self.found["skipped"]}
        self.assertIn("beta-copy", reasons)
        self.assertIn("duplicate", reasons["beta-copy"])
        self.assertIn("beta", reasons["beta-copy"])

    def test_deps_build_output_dot_dirs_and_nested_clones_are_not_repos(self):
        rels = [r["rel"] for r in self.found["repos"]]
        for never in ("node_modules/inner", "build/out-repo", ".hidden/repo", "alpha/vendor-clone",
                      "deep/a/b/repo", "notes/sub/clone"):
            self.assertNotIn(never, rels)
        skipped = {s["rel"] for s in self.found["skipped"]}
        self.assertIn("node_modules", skipped)
        self.assertIn("build", skipped)

    def test_max_depth_raises_the_limit(self):
        deeper = workspace.discover(self.root, max_depth=4)
        self.assertIn("deep/a/b/repo", [r["rel"] for r in deeper["repos"]])

    def test_remote_is_credential_free(self):
        text = json.dumps(self.found)
        self.assertNotIn(FAKE_PASSWORD, text)
        alpha = next(r for r in self.found["repos"] if r["rel"] == "alpha")
        self.assertEqual(alpha["remote_key"], "example.test/Org/Alpha")  # path case kept off the big hosts
        beta = next(r for r in self.found["repos"] if r["rel"] == "beta")
        self.assertEqual(beta["remote_key"], "example.test/~git/org/beta")  # scp home path on a generic host

    def test_learn_targets_are_non_repo_folders_and_root_files(self):
        rels = sorted(t["rel"] for t in self.found["learn"])
        self.assertEqual(rels, [".", "notes"])
        root_files = next(t for t in self.found["learn"] if t["rel"] == ".")
        self.assertEqual(root_files["kind"], "root-files")

    def test_repo_names_fit_crew_and_are_unique(self):
        names = [r["name"] for r in self.found["repos"]]
        self.assertEqual(len(names), len(set(names)))
        for n in names:
            self.assertRegex(n, r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")


class RepoRootTest(Base):
    def test_a_repo_root_keeps_todays_path_and_walks_nothing(self):
        _repo(self.root)
        _repo(self.root / "packages" / "inner")
        found = workspace.discover(self.root)
        self.assertEqual(found["mode"], "repo")
        self.assertEqual(found["repos"], [])
        self.assertEqual(found["learn"], [])

    def test_a_folder_inside_a_repo_is_repo_mode(self):
        _repo(self.root)
        sub = self.root / "docs"
        sub.mkdir()
        self.assertEqual(workspace.discover(sub)["mode"], "repo")

    def test_a_plain_folder_with_no_repos_is_none_mode(self):
        (self.root / "README.md").write_text("# hi\n", encoding="utf-8")
        found = workspace.discover(self.root)
        self.assertEqual(found["mode"], "none")
        self.assertEqual(found["repos"], [])

    def test_cli_discover_prints_json(self):
        _repo(self.root)
        out = subprocess.run([sys.executable, str(_SCRIPT), "discover", "--root", str(self.root)],
                             capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(out.stdout)["mode"], "repo")


class OnboardTest(Base):
    def setUp(self):
        super().setUp()
        build_workspace(self.root)
        # beta is already registered at its checkout; another repo already holds the name "alpha"
        self.crew = FakeCrew(repos=[
            {"id": "beta", "name": "beta", "root_path": str(self.root / "beta")},
            {"id": "alpha", "name": "alpha", "root_path": "/elsewhere/alpha"},
        ])
        self.addCleanup(self.crew.close)
        self.client = FakeClient()

    def run_onboard(self, **kw):
        kw.setdefault("crew_url", self.crew.url)
        kw.setdefault("client", self.client)
        return workspace.onboard(self.root, **kw)

    def test_creates_the_project_named_after_the_root(self):
        summary = self.run_onboard()
        self.assertEqual(self.crew.posts("/api/v1/projects"), [{"name": "wicked",
                         "description": "Workspace onboarded by wicked-garden setup"}])
        self.assertEqual(summary["project"], {"id": "p1", "name": "wicked", "scope": "project:p1",
                                              "action": "created"})

    def test_reuses_an_existing_project_with_that_name(self):
        self.crew.projects.append({"id": "p9", "name": "wicked", "scope": "project:p9",
                                   "status": "active"})
        summary = self.run_onboard()
        self.assertEqual(self.crew.posts("/api/v1/projects"), [])
        self.assertEqual(summary["project"]["action"], "reused")
        self.assertEqual(summary["project"]["id"], "p9")

    def test_registers_new_repos_into_the_project(self):
        self.run_onboard()
        bodies = self.crew.posts("/api/v1/repos")
        by_root = {b["rootPath"]: b for b in bodies}
        self.assertEqual(set(by_root), {str(self.root / "alpha"), str(self.root / "legacy" / "old-svc")})
        for b in bodies:
            self.assertEqual(b["projectId"], "p1")
            self.assertEqual(b["channel"], "cli")

    def test_a_taken_name_gets_a_suffix_never_repoints(self):
        self.run_onboard()
        alpha = next(b for b in self.crew.posts("/api/v1/repos") if b["rootPath"] == str(self.root / "alpha"))
        self.assertEqual(alpha["name"], "alpha-2")

    def test_an_already_registered_checkout_is_attached_not_registered(self):
        summary = self.run_onboard()
        self.assertNotIn(str(self.root / "beta"), [b["rootPath"] for b in self.crew.posts("/api/v1/repos")])
        self.assertEqual(self.crew.posts("/api/v1/projects/p1/members"),
                         [{"kind": "crew.repo", "ref": "beta", "attachedBy": "cli"}])
        beta = next(r for r in summary["repos"] if r["rel"] == "beta")
        self.assertEqual(beta["action"], "attached")
        self.assertIsNone(beta["onboard_run_id"])
        alpha = next(r for r in summary["repos"] if r["rel"] == "alpha")
        self.assertEqual(alpha["action"], "registered")
        self.assertEqual(alpha["onboard_run_id"], "run-alpha-2")
        # nothing crew already held was re-pointed
        paths = {r["id"]: r["root_path"] for r in self.crew.repos}
        self.assertEqual(paths["alpha"], "/elsewhere/alpha")
        self.assertEqual(paths["beta"], str(self.root / "beta"))

    def test_learns_only_text_docs_of_non_repo_folders_into_the_project_scope(self):
        summary = self.run_onboard()
        sources = sorted(a["source"] for a in self.client.ingests)
        self.assertEqual(sources, ["wicked/ROADMAP.md", "wicked/notes/plan.md", "wicked/notes/sub/deep.md"])
        for a in self.client.ingests:
            self.assertEqual(a["scope"], "project:p1")
            self.assertTrue(a["replace_source"])
            self.assertTrue(a["chunks"])
        plan = next(a for a in self.client.ingests if a["source"].endswith("plan.md"))
        self.assertEqual(len(plan["chunks"]), 2)  # split at its two headings
        skipped = {s["rel"]: s["reason"] for s in summary["learn"]["skipped"]}
        self.assertIn("too large", skipped["notes/big.md"])
        for rel in ("notes/run.log", "notes/events.jsonl", "notes/img.png", "notes/fake.txt"):
            self.assertIn(rel, skipped)
        self.assertNotIn("notes/sub/clone/README.md", skipped)  # never walked
        self.assertEqual(summary["learn"]["files"], 3)

    def test_without_forget_ingest_does_not_ask_to_replace(self):
        self.client.tools = ["knowledge.ingest"]
        self.run_onboard()
        self.assertTrue(self.client.ingests)
        for a in self.client.ingests:
            self.assertNotIn("replace_source", a)

    def test_file_count_cap_reports_what_it_dropped(self):
        summary = self.run_onboard(max_files=1)
        self.assertEqual(len(self.client.ingests), 1)
        # shallow first: the root's own ROADMAP.md outranks notes/ under the cap
        self.assertEqual(self.client.ingests[0]["source"], "wicked/ROADMAP.md")
        self.assertEqual(summary["learn"]["dropped_by_cap"]["count"], 2)
        self.assertEqual(summary["learn"]["dropped_by_cap"]["paths"], ["notes/plan.md", "notes/sub/deep.md"])
        self.assertEqual(len(summary["learn"]["dropped_by_cap"]["paths"]), 2)

    def test_summary_names_the_knowledge_store(self):
        summary = self.run_onboard()
        self.assertEqual(summary["knowledge_store"]["target"],
                         str(Path(os.environ["WICKED_HOME"]) / "knowledge.db"))
        os.environ["WICKED_KNOWLEDGE_DB"] = "/tmp/elsewhere/knowledge.db"
        self.assertEqual(workspace.knowledge_store()["target"], "/tmp/elsewhere/knowledge.db")
        os.environ["WICKED_KNOWLEDGE_DB"] = "postgres://u:pw@h/db?schema=s"
        named = workspace.knowledge_store()
        self.assertNotIn("pw", json.dumps(named))
        self.assertIn("WICKED_KNOWLEDGE_DB", named["target"])
        os.environ["WICKED_KNOWLEDGE_DB"] = ""
        self.assertIn("temporary", workspace.knowledge_store()["target"])
        # a team graph URL does not move knowledge: estate reads WICKED_KNOWLEDGE_DB, else the home file
        del os.environ["WICKED_KNOWLEDGE_DB"]
        os.environ["WICKED_STORE_URL"] = "postgres://u:pw@h/db?schema=s"
        self.assertEqual(workspace.knowledge_store()["target"],
                         str(Path(os.environ["WICKED_HOME"]) / "knowledge.db"))

    def test_bearer_is_sent_and_never_printed(self):
        os.environ["WICKED_CREW_TOKEN"] = FAKE_TOKEN
        buf = io.StringIO()
        with redirect_stdout(buf):
            summary = self.run_onboard()
        self.assertTrue(all(c[3] == f"Bearer {FAKE_TOKEN}" for c in self.crew.calls))
        self.assertNotIn(FAKE_TOKEN, json.dumps(summary) + buf.getvalue())

    def test_only_limits_the_repos(self):
        summary = self.run_onboard(only=["legacy/old-svc"])
        self.assertEqual([b["rootPath"] for b in self.crew.posts("/api/v1/repos")],
                         [str(self.root / "legacy" / "old-svc")])
        self.assertEqual([r["rel"] for r in summary["repos"]], ["legacy/old-svc"])

    def test_summary_relationships_and_ok(self):
        summary = self.run_onboard()
        self.assertTrue(summary["ok"])
        self.assertIn("graph/boundaries", summary["relationships"])
        self.assertEqual(summary["discovered"], 3)


class IdentityTest(Base):
    """A new repo never takes an id crew already holds (core ids are 4-word slugs of the name)."""

    def onboard_with(self, dirs, registered, only=None):
        for d in dirs:
            _repo(self.root / d)
        crew = FakeCrew(repos=registered)
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(), only=only)
        return crew, summary

    def assert_untouched(self, crew, registered):
        held = {r["id"]: r["root_path"] for r in crew.repos}
        for r in registered:
            self.assertEqual(held[r["id"]], r["root_path"])

    def test_punctuation_that_slugs_alike_gets_a_new_id(self):
        registered = [{"id": "foo-bar", "name": "foo-bar", "root_path": "/elsewhere/foo-bar"}]
        crew, _ = self.onboard_with(["foo.bar"], registered)
        (body,) = crew.posts("/api/v1/repos")
        self.assertNotEqual(core_slug(body["name"]), "foo-bar")
        self.assert_untouched(crew, registered)

    def test_names_equal_in_their_first_four_words_get_a_new_id(self):
        registered = [{"id": "a-b-c-d", "name": "a-b-c-d-one", "root_path": "/elsewhere/one"}]
        crew, _ = self.onboard_with(["a-b-c-d-two"], registered)
        (body,) = crew.posts("/api/v1/repos")
        self.assertEqual(body["name"], "a-b-c-2")
        self.assert_untouched(crew, registered)

    def test_an_attached_checkouts_id_stays_reserved(self):
        # beta/ is registered under the id "alpha"; the new alpha/ must not take it
        registered = [{"id": "alpha", "name": "alpha", "root_path": str(self.root / "beta")}]
        crew, summary = self.onboard_with(["alpha", "beta"], registered)
        (body,) = crew.posts("/api/v1/repos")
        self.assertEqual(body["rootPath"], str(self.root / "alpha"))
        self.assertNotEqual(core_slug(body["name"]), "alpha")
        self.assert_untouched(crew, registered)
        self.assertEqual({r["rel"]: r["action"] for r in summary["repos"]}, {"alpha": "registered",
                                                                             "beta": "attached"})

    def test_only_resolves_exactly_and_refuses_unknown_or_ambiguous(self):
        for d in ("a b", "a-b"):
            _repo(self.root / d)
        crew = FakeCrew()
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(), only=["a-b"])
        self.assertEqual([b["rootPath"] for b in crew.posts("/api/v1/repos")], [str(self.root / "a-b")])
        crew.calls.clear()
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(), only=["nope"])
        self.assertFalse(summary["ok"])
        self.assertIn("nope", summary["reason"])
        self.assertEqual(crew.calls, [])


class PartialTest(Base):
    def setUp(self):
        super().setUp()
        _repo(self.root / "one")
        _repo(self.root / "two")

    def test_a_201_without_an_onboarding_run_or_membership_is_not_ok(self):
        crew = FakeCrew(partial={"one": {"onboardRunId": None, "onboardError": "no garden"},
                                 "two": {"onboardRunId": "run-two"}})  # projectAttached absent
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertFalse(summary["ok"])
        one = next(r for r in summary["repos"] if r["rel"] == "one")
        self.assertEqual(one["onboard_error"], "no garden")
        self.assertIn("/api/v1/repos/one/onboard", " ".join(one["to_finish"]))
        two = next(r for r in summary["repos"] if r["rel"] == "two")
        self.assertFalse(two["member"])
        self.assertIn("/api/v1/projects/p1/members", " ".join(two["to_finish"]))

    def test_attach_only_refreshes_the_project_graph(self):
        crew = FakeCrew(repos=[{"id": "one", "name": "one", "root_path": str(self.root / "one")},
                               {"id": "two", "name": "two", "root_path": str(self.root / "two")}])
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertEqual(crew.posts("/api/v1/projects/p1/graph/refresh"), [{}])
        self.assertEqual(summary["graph_refresh"], {"ok": True, "detail": "refreshed: 2 indexed, 0 unchanged, "
                                                                         "3 cross-repo links"})
        self.assertTrue(summary["ok"])

    def test_a_refresh_200_with_failures_is_not_ok(self):
        crew = FakeCrew(repos=[{"id": "one", "name": "one", "root_path": str(self.root / "one")}],
                        refresh={"status": {}, "indexed": [], "skipped": [],
                                 "failed": [{"repoId": "one", "label": "one", "error": "index timed out"}],
                                 "link": {"error": "link refused", "incomplete": ["one"]}})
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(), only=["one"])
        self.assertFalse(summary["graph_refresh"]["ok"])
        for part in ("index timed out", "link refused", "incomplete", "graph/refresh"):
            self.assertIn(part, summary["graph_refresh"]["detail"])
        self.assertFalse(summary["ok"])

    def test_a_launched_onboarding_leaves_the_refresh_to_crew(self):
        crew = FakeCrew()
        self.addCleanup(crew.close)
        workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertEqual(crew.posts("/api/v1/projects/p1/graph/refresh"), [])


class HardeningTest(Base):
    def test_remote_forms_never_keep_a_password(self):
        for url in (f"https::https://u:{FAKE_PASSWORD}@example.test/org/repo.git",
                    f"https://u:{FAKE_PASSWORD}@example.test/org/repo.git",
                    f"weird{FAKE_PASSWORD}@thing"):
            shown, key = workspace.clean_remote(url)
            self.assertNotIn(FAKE_PASSWORD, json.dumps([shown, key]), url)

    def test_remote_keys_keep_ports_and_case_where_it_matters(self):
        a = workspace.clean_remote("ssh://git@host.test:2222/team/repo.git")[1]
        b = workspace.clean_remote("ssh://git@host.test:2223/team/repo.git")[1]
        self.assertNotEqual(a, b)
        self.assertNotEqual(workspace.clean_remote("git@host.test:team/Repo.git")[1],
                            workspace.clean_remote("git@host.test:team/repo.git")[1])
        self.assertEqual(workspace.clean_remote("git@github.com:Org/Repo.git")[1],
                         workspace.clean_remote("https://github.com/org/repo")[1])

    def test_an_oversized_git_file_is_reported_not_read(self):
        big = self.root / "big"
        big.mkdir()
        (big / ".git").write_text("x" * (workspace.GIT_MARKER_MAX_BYTES + 1), encoding="utf-8")
        _repo(self.root / "real")
        reasons = {s["rel"]: s["reason"] for s in workspace.discover(self.root)["skipped"]}
        self.assertIn("oversized", reasons["big"])

    def test_a_nul_byte_past_the_first_block_is_still_binary(self):
        f = self.root / "late.md"
        f.write_bytes(b"# t\n" + b"a" * 9000 + b"\0")
        self.assertEqual(workspace.read_doc(f, self.root), (None, "binary content"))

    def test_a_redirect_is_refused_and_the_bearer_stays_home(self):
        elsewhere = FakeCrew()
        self.addCleanup(elsewhere.close)
        crew = FakeCrew(redirect_to=elsewhere.url)
        self.addCleanup(crew.close)
        _repo(self.root / "one")
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(), token=FAKE_TOKEN)
        self.assertFalse(summary["ok"])
        self.assertIn("302", summary["reason"])
        self.assertEqual(elsewhere.calls, [])

    def test_progress_lines_quote_control_characters(self):
        _repo(self.root / "evil\x1b]52;c;x\x07name")
        crew = FakeCrew()
        self.addCleanup(crew.close)
        err = io.StringIO()
        with redirect_stderr(err):
            workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertNotIn("\x1b", err.getvalue())
        self.assertIn("\\u001b", err.getvalue())

    def test_learning_reports_subtrees_past_the_depth_limit(self):
        _repo(self.root / "one")
        deep = self.root / "notes"
        for i in range(workspace.DOC_WALK_DEPTH + 1):
            deep = deep / f"d{i}"
        deep.mkdir(parents=True)
        (deep / "far.md").write_text("# far\n", encoding="utf-8")
        (self.root / "notes" / "near.md").write_text("# near\n", encoding="utf-8")
        crew = FakeCrew()
        self.addCleanup(crew.close)
        client = FakeClient()
        summary = workspace.onboard(self.root, crew_url=crew.url, client=client)
        self.assertEqual([a["source"] for a in client.ingests], ["wicked/notes/near.md"])
        self.assertIn("deeper than", " ".join(s["reason"] for s in summary["learn"]["skipped"]))
        self.assertEqual(summary["learn"]["targets"]["notes"], {"files": 1, "chunks": 1})

    def test_a_file_that_vanishes_before_ingest_is_a_failure_not_a_crash(self):
        _repo(self.root / "one")
        notes = self.root / "notes"
        notes.mkdir()
        (notes / "a.md").write_text("# a\n", encoding="utf-8")
        (notes / "b.md").write_text("# b\n", encoding="utf-8")

        class Vanishing(FakeClient):
            def call(inner, tool, arguments=None, timeout=8.0):
                (notes / "b.md").unlink(missing_ok=True)
                return super().call(tool, arguments, timeout)

        crew = FakeCrew()
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=Vanishing())
        self.assertEqual([f["rel"] for f in summary["learn"]["failed"]], ["notes/b.md"])
        self.assertFalse(summary["ok"])


class DeltaTest(Base):
    """Review round 2 folds."""

    def test_generic_ssh_homes_stay_distinct_and_providers_stay_equal(self):
        key = lambda u: workspace.clean_remote(u)[1]
        self.assertNotEqual(key("alice@host.test:repo.git"), key("bob@host.test:repo.git"))
        self.assertNotEqual(key("git@host.test:team/repo.git"), key("ssh://git@host.test/team/repo.git"))
        self.assertEqual(key("git@host.test:/srv/team/repo.git"), key("ssh://git@host.test/srv/team/repo.git"))
        self.assertEqual(key("git@gitlab.com:Team/Repo.git"), key("https://gitlab.com/team/repo"))

    def test_an_undecodable_remote_is_not_shown_and_does_not_stop_discovery(self):
        repo = _repo(self.root / "odd")
        subprocess.run([b"git", b"-C", str(repo).encode(), b"config", b"remote.origin.url", b"/srv/\xff/x"],
                       check=True, capture_output=True)
        _repo(self.root / "plain")
        found = workspace.discover(self.root)
        odd = next(r for r in found["repos"] if r["rel"] == "odd")
        self.assertEqual((odd["remote"], odd["remote_key"]), (None, None))

    def test_a_truncated_crew_answer_is_reported_not_raised(self):
        _repo(self.root / "one")
        crew = FakeCrew(truncate_repos=True)
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertFalse(summary["ok"])
        self.assertIn("unreachable", summary["reason"])

    def test_an_explicitly_empty_only_changes_nothing(self):
        _repo(self.root / "one")
        crew = FakeCrew()
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(), only=[])
        self.assertFalse(summary["ok"])
        self.assertEqual(crew.calls, [])

    def test_a_suffixed_name_stays_within_crews_limit(self):
        long = "a" * workspace.CREW_NAME_MAX
        name = workspace.crew_name(long, {workspace.crew_id(long)})
        self.assertLessEqual(len(name), workspace.CREW_NAME_MAX)
        self.assertNotEqual(workspace.crew_id(name), workspace.crew_id(long))

    def test_a_folder_whose_docs_are_all_too_deep_is_reported(self):
        _repo(self.root / "one")
        deep = self.root / "notes"
        for i in range(workspace.DOC_WALK_DEPTH + 1):
            deep = deep / f"d{i}"
        deep.mkdir(parents=True)
        (deep / "far.md").write_text("# far\n", encoding="utf-8")
        crew = FakeCrew()
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertIn("notes", summary["learn"]["targets"])
        self.assertIn("deeper than", " ".join(x["reason"] for x in summary["learn"]["skipped"]))

    def test_fences_close_only_on_the_same_marker_alone(self):
        mixed = "# One\n\n```\n```~~~\n# inside\n```\n\n## Two\n\nbody\n"
        self.assertEqual(len(workspace.chunk_doc(mixed, markdown=True)), 2)
        tabbed = "# One\n\n```\ncode\n```\t\n\n## Two\n\nbody\n"
        self.assertEqual(len(workspace.chunk_doc(tabbed, markdown=True)), 2)

    def test_without_home_variables_the_store_is_estates_relative_default(self):
        os.environ.pop("WICKED_HOME", None)
        os.environ.pop("HOME", None)
        self.assertEqual(workspace.knowledge_store()["target"], ".wicked/knowledge.db")

    def test_a_symlinked_ancestor_or_a_fifo_is_not_read(self):
        notes = self.root / "notes"
        notes.mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "x.md").write_text("# secret\n", encoding="utf-8")
        (notes / "sub").symlink_to(outside, target_is_directory=True)
        self.assertEqual(workspace.read_doc(notes / "sub" / "x.md", notes)[1],
                         "a symlinked folder on its path (not followed)")
        if hasattr(os, "mkfifo"):
            os.mkfifo(notes / "pipe.md")
            self.assertEqual(workspace.read_doc(notes / "pipe.md", notes), (None, "not a regular file"))

    def test_the_summary_says_whether_rerun_replaces_by_source(self):
        _repo(self.root / "one")
        (self.root / "notes").mkdir()
        (self.root / "notes" / "a.md").write_text("# a\n", encoding="utf-8")
        crew = FakeCrew()
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient(tools=["knowledge.ingest"]))
        self.assertFalse(summary["learn"]["replace_by_source"])


class CredentialNameTest(Base):
    """R-B fold: a credential-shaped name is never read or ingested, and only counted in the summary."""

    def learn_files(self, names, unreadable=()):
        _repo(self.root / "one")
        notes = self.root / "notes"
        notes.mkdir()
        (notes / "plan.md").write_text("# plan\n", encoding="utf-8")
        for name in names:
            (notes / name).write_text("# looks like a doc\n\nopaque-value-not-a-real-secret\n", encoding="utf-8")
        for name in unreadable:
            os.chmod(notes / name, 0)
            self.addCleanup(os.chmod, notes / name, 0o600)
        crew = FakeCrew()
        self.addCleanup(crew.close)
        client = FakeClient()
        summary = workspace.onboard(self.root, crew_url=crew.url, client=client)
        return summary, client

    def assert_denied(self, names, unreadable=()):
        summary, client = self.learn_files(names, unreadable)
        self.assertEqual([a["source"] for a in client.ingests], ["wicked/notes/plan.md"])
        learned = summary["learn"]
        self.assertEqual(learned["skipped_by_reason"].get("credential-shaped name"), len(names))
        listed = " ".join(x["rel"] for x in learned["skipped"])
        for name in names:
            self.assertNotIn(name, listed)  # counts only: the name is not listed
        self.assertEqual(learned["failed"], [])

    def test_names_with_credential_words_are_denied_before_any_read(self):
        names = ["credentials.md", "My-Secret.txt", "api_TOKEN.md", "password.txt", "passwd.md"]
        self.assert_denied(names, unreadable=["credentials.md"])

    def test_dotenv_files_are_denied(self):
        self.assert_denied([".env", ".env.local", ".ENV.production.md"])

    def test_package_manager_and_netrc_files_are_denied(self):
        self.assert_denied([".netrc", ".npmrc", ".pypirc"])

    def test_ssh_private_key_names_are_denied(self):
        self.assert_denied(["id_rsa", "id_rsa.txt", "id_ed25519.md", "ID_ECDSA"])

    def test_key_and_vault_files_are_denied(self):
        self.assert_denied(["server.pem", "tls.KEY", "cert.p12", "cert.pfx", "vault.kdbx"])

    def test_only_mains_documented_text_formats_are_learned(self):
        summary, client = self.learn_files(["guide.adoc", "notes.rst", "page.mdx", "readme.markdown", "x.txt"])
        self.assertEqual(sorted(a["source"] for a in client.ingests), ["wicked/notes/plan.md", "wicked/notes/x.txt"])

    def test_a_learn_folder_replaced_by_a_symlink_is_not_followed(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "x.md").write_text("# elsewhere\n", encoding="utf-8")
        link = self.root / "notes-link"
        link.symlink_to(outside, target_is_directory=True)
        self.assertIsNone(workspace.read_doc(link / "x.md", link)[0])
        inner = self.root / "real"
        inner.mkdir()
        (inner / "sub").symlink_to(outside, target_is_directory=True)
        self.assertIsNone(workspace.read_doc(inner / "sub" / "x.md", inner)[0])


class NoDaemonTest(Base):
    def test_no_crew_url_refuses_with_the_fix_and_learns_nothing(self):
        build_workspace(self.root)
        client = FakeClient()
        summary = workspace.onboard(self.root, crew_url=None, client=client)
        self.assertFalse(summary["ok"])
        self.assertIn("WICKED_CREW_URL", summary["reason"])
        self.assertEqual(client.ingests, [])
        self.assertEqual(summary["discovered"], 3)

    def test_an_unreachable_daemon_is_reported(self):
        build_workspace(self.root)
        client = FakeClient()
        summary = workspace.onboard(self.root, crew_url="http://127.0.0.1:9", client=client)
        self.assertFalse(summary["ok"])
        self.assertIn("unreachable", summary["reason"])
        self.assertEqual(client.ingests, [])

    def test_repo_root_onboard_does_nothing(self):
        _repo(self.root)
        crew = FakeCrew()
        self.addCleanup(crew.close)
        summary = workspace.onboard(self.root, crew_url=crew.url, client=FakeClient())
        self.assertEqual(summary["mode"], "repo")
        self.assertEqual(crew.calls, [])


class ChunkTest(unittest.TestCase):
    def test_long_text_is_cut_under_the_word_cap_and_loses_no_word(self):
        paras = ["alpha " * 300, "beta " * 1700, "gamma " * 50]
        text = "# Title\n\n" + "\n\n".join(p.strip() for p in paras)
        chunks = workspace.chunk_doc(text, markdown=True)
        self.assertTrue(all(len(c.split()) <= workspace.CHUNK_WORDS for c in chunks))
        self.assertEqual(sum(len(c.split()) for c in chunks), len(text.split()))
        self.assertEqual(" ".join(chunks).split(), text.split())  # reading order kept

    def test_headings_inside_code_fences_do_not_split(self):
        text = "# One\n\n```\n# not a heading\n```\n\n## Two\n\nbody\n"
        self.assertEqual(len(workspace.chunk_doc(text, markdown=True)), 2)


class NestedFenceTest(unittest.TestCase):
    def test_a_shorter_fence_inside_a_longer_one_does_not_close_it(self):
        text = "# One\n\n````\n```\n# example heading\n```\n````\n\n## Two\n\nbody\n"
        self.assertEqual(len(workspace.chunk_doc(text, markdown=True)), 2)


class SetupDocTest(unittest.TestCase):
    def test_setup_branches_to_workspace_onboarding_only_in_workspace_mode(self):
        doc = _SETUP.read_text(encoding="utf-8")
        self.assertTrue("wicked-garden run scripts/setup/workspace.py discover" in doc)
        self.assertTrue("wicked-garden run scripts/setup/workspace.py onboard" in doc)
        self.assertRegex(doc, r'`mode` is `"workspace"`')
        self.assertTrue("On any `ok: false`" in doc, "setup stops on every failed onboard")
        # today's single-repo pipeline stays as it was
        self.assertTrue("run `wicked-estate index {selected_directory}`" in doc)


if __name__ == "__main__":
    unittest.main()
