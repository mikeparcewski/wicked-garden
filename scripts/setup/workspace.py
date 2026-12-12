#!/usr/bin/env python3
"""workspace.py — onboard a folder that holds several git repos (setup step 5.0, workspace branch).

    wicked-garden run scripts/setup/workspace.py discover [--root DIR] [--max-depth 2]
    wicked-garden run scripts/setup/workspace.py onboard  [--root DIR] [--max-depth 2] [--only a,b]
                                                          [--max-files 1000] [--crew-url URL]

``discover`` (read-only) answers ``mode``: ``repo`` when the root is inside a git work tree (setup keeps
its single-repo onboarding and nothing is walked), ``workspace`` when git repos sit beneath it, ``none``
otherwise. It lists the repos (depth-limited; dependency and build output dirs and dot-dirs skipped; never
inside a found repo; a worktree whose gitdir is gone and a second checkout of the same remote are reported
and skipped) and the folders whose docs ``onboard`` learns.

``onboard`` uses wicked-crew's projects feature, never a store of its own: it reuses or creates the project
named after the root (``POST /api/v1/projects``), registers each repo into it with ``POST /api/v1/repos``
(crew launches the repo's own onboarding run, which builds its code graph, and links the project's repos
when each run completes), attaches a checkout crew already registered instead of registering it twice, and
learns the non-repo folders' text docs into the project's knowledge scope through estate
``knowledge.ingest``. Without a reachable crew daemon it stops after discovery and says how to fix it.

The daemon origin is ``--crew-url``, else ``$WICKED_CREW_URL`` (no port is assumed); its bearer is
``$WICKED_CREW_TOKEN``, sent as a header and never printed. Prints one JSON object. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent))

from detect_state import detect_project_env  # noqa: E402

DEFAULT_MAX_DEPTH = 2
DEFAULT_MAX_FILES = 1000
DOC_MAX_BYTES = 256 * 1024
DOC_WALK_DEPTH = 8
CHUNK_WORDS = 800
SKIPPED_LISTED = 200
DROPPED_LISTED = 20
PROGRESS_EVERY = 50
GIT_TIMEOUT_S = 10
HTTP_TIMEOUT_S = 30
INGEST_TIMEOUT_S = 60.0
API = "/api/v1"
SKIP_DIRS = frozenset({"node_modules", "target", "venv", "dist", "build", "out", "__pycache__", "vendor",
                       "bower_components", "site-packages"})
DOC_EXTS = frozenset({".md", ".markdown", ".mdx", ".txt", ".rst", ".adoc"})
STREAM_EXTS = frozenset({".log", ".jsonl"})
CREW_NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")  # crew SAFE_REPO_NAME
CREW_NAME_MAX = 128
HEADING = re.compile(r"^#{1,2}\s")
FENCE = ("```", "~~~")
PROJECT_DESCRIPTION = "Workspace onboarded by wicked-garden setup"
NO_DAEMON = ("no wicked-crew daemon: a workspace is onboarded as a wicked-crew project (one per root, each repo "
             "registered and onboarded into it). Start wicked-crew, set WICKED_CREW_URL to its origin (and "
             "WICKED_CREW_TOKEN when it requires auth), then run setup again.")
ISOLATED_HOME_NOTE = ("a wicked-crew daemon on an isolated state home reads <state home>/mcp/knowledge.db: set "
                      "WICKED_KNOWLEDGE_DB to that file before onboarding if your daemon runs that way")


# ── discovery ───────────────────────────────────────────────────────────────────────────────────────

def inside_work_tree(root: Path) -> bool:
    """True when ``root`` or an ancestor holds ``.git``: today's single-repo onboarding applies."""
    return any((d / ".git").exists() for d in (root, *root.parents))


def git_marker(d: Path) -> "tuple[str, str] | None":
    """``("repo", "")``, ``("broken", why)`` for a ``.git`` file whose gitdir is gone, or None."""
    marker = d / ".git"
    if marker.is_dir():
        return "repo", ""
    if not marker.is_file():
        return None
    try:
        text = marker.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return "broken", f"unreadable .git file ({exc.__class__.__name__})"
    match = re.search(r"^\s*gitdir:\s*(.+?)\s*$", text, re.M)
    if not match:
        return "broken", "a .git file with no gitdir line"
    gitdir = Path(match.group(1))
    if not gitdir.is_absolute():
        gitdir = d / gitdir
    if not gitdir.is_dir():
        return "broken", "broken worktree pointer: its gitdir is missing"
    return "repo", ""


def skip_reason(p: Path) -> "str | None":
    if p.is_symlink():
        return "symlink (not followed)"
    if p.name.startswith("."):
        return "dot-dir"
    if p.name in SKIP_DIRS:
        return "dependency or build output dir"
    return None


def clean_remote(url: str) -> "tuple[str | None, str | None]":
    """(credential-free remote, canonical key host/owner/name lowercased) for a git remote URL."""
    url = url.strip()
    if not url:
        return None, None
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://([^/?#]*)([^?#]*)", url)
    if m:
        scheme, authority, path = m.group(1).lower(), m.group(2), m.group(3)
        login, _, host = authority.rpartition("@")
        login = login.split(":", 1)[0]
        keep_login = login and scheme not in ("http", "https")
        shown = f"{scheme}://{login + '@' if keep_login else ''}{host}{path}"
        bare_host = host if host.startswith("[") else host.split(":", 1)[0]
        return shown, _remote_key(bare_host, path)
    m = re.match(r"^(?:([^@/:]+)@)?([^:/]+):(?!/)([^?#]+)", url)
    if m:
        login, host, path = m.group(1), m.group(2), m.group(3)
        return f"{login + '@' if login else ''}{host}:{path}", _remote_key(host, path)
    return url, None  # a local path remote: no credentials, no canonical key


def _remote_key(host: str, path: str) -> "str | None":
    path = path.strip("/")
    path = path[:-4] if path.endswith(".git") else path
    return f"{host.lower()}/{path.lower()}" if host and path else None


def read_remote(repo: Path) -> "tuple[str | None, str | None]":
    try:
        out = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(repo), "config", "--get",
                              "remote.origin.url"], capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
                             env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.SubprocessError):
        return None, None
    return clean_remote(out.stdout) if out.returncode == 0 else (None, None)


def crew_name(dirname: str, taken: set) -> str:
    """The directory name fitted to crew's repo-name rule, made unique against ``taken``."""
    name = re.sub(r"[^a-zA-Z0-9._-]+", "-", dirname)
    name = re.sub(r"^[^a-zA-Z0-9]+", "", name)[:CREW_NAME_MAX - 4] or "repo"
    candidate, n = name, 2
    while candidate.lower() in taken:
        candidate, n = f"{name}-{n}", n + 1
    taken.add(candidate.lower())
    return candidate


def _entry(root: Path, p: Path, reason: str) -> dict:
    return {"rel": p.relative_to(root).as_posix(), "path": str(p), "reason": reason}


def scan(root: Path, max_depth: int) -> "tuple[list, list]":
    """Breadth-first to ``max_depth``: (repo paths in walk order, skipped entries)."""
    repos, skipped, frontier = [], [], [(root, 0)]
    while frontier:
        d, depth = frontier.pop(0)
        try:
            children = sorted(p for p in d.iterdir() if p.is_dir())
        except OSError as exc:
            skipped.append(_entry(root, d, f"unreadable ({exc.__class__.__name__})"))
            continue
        for p in children:
            reason = skip_reason(p)
            marker = None if reason else git_marker(p)
            if reason or (marker and marker[0] == "broken"):
                skipped.append(_entry(root, p, reason or marker[1]))
            elif marker:
                repos.append(p)
            elif depth + 1 < max_depth:
                frontier.append((p, depth + 1))
    return repos, skipped


def describe_repos(root: Path, paths: list, skipped: list) -> list:
    """Repo records; a second checkout of an already-listed remote is moved to ``skipped``."""
    kept_by_key, taken, repos = {}, set(), []
    for p in sorted(paths, key=lambda q: (len(q.relative_to(root).parts), q.relative_to(root).as_posix())):
        rel = p.relative_to(root).as_posix()
        remote, key = read_remote(p)
        if key and key in kept_by_key:
            skipped.append(_entry(root, p, f"duplicate checkout of {key} (kept {kept_by_key[key]})"))
            continue
        if key:
            kept_by_key[key] = rel
        repos.append({"rel": rel, "path": str(p), "name": crew_name(p.name, taken), "remote": remote,
                      "remote_key": key, "languages": detect_project_env(p)["languages"]})
    return repos


def doc_candidates(top: Path, files_only: bool = False):
    """Every file under ``top`` worth judging for learning, as (path, None) or (dir, why skipped).

    Never descends into a dot-dir, a dependency/build dir, a symlink or any subtree holding ``.git``."""
    stack = [(top, 0)]
    while stack:
        d, depth = stack.pop()
        try:
            entries = sorted(d.iterdir(), reverse=True)
        except OSError as exc:
            yield d, f"unreadable ({exc.__class__.__name__})"
            continue
        for p in entries:
            if p.is_symlink():
                continue
            if p.is_file():
                yield p, None
            elif p.is_dir() and not files_only and not skip_reason(p):
                if (p / ".git").exists():
                    yield p, "holds a git repo (not learned)"
                elif depth + 1 < DOC_WALK_DEPTH:
                    stack.append((p, depth + 1))


def learn_targets(root: Path, repo_paths: set, skipped: list) -> list:
    """The root's own doc files plus each non-repo child folder holding at least one text doc."""
    skipped_paths = {s["path"] for s in skipped}
    targets = []
    if any(p.suffix.lower() in DOC_EXTS for p, why in doc_candidates(root, files_only=True) if why is None):
        targets.append({"rel": ".", "path": str(root), "kind": "root-files"})
    for child in sorted(p for p in root.iterdir() if p.is_dir()):
        if str(child) in repo_paths or str(child) in skipped_paths or skip_reason(child):
            continue
        if any(p.suffix.lower() in DOC_EXTS for p, why in doc_candidates(child) if why is None):
            targets.append({"rel": child.relative_to(root).as_posix(), "path": str(child), "kind": "folder"})
    return targets


def discover(root, max_depth: int = DEFAULT_MAX_DEPTH) -> dict:
    root = Path(root).resolve()
    out = {"root": str(root), "project": root.name, "max_depth": max_depth, "repos": [], "learn": [],
           "skipped": []}
    if inside_work_tree(root):
        return {"mode": "repo", **out}
    paths, skipped = scan(root, max_depth)
    repos = describe_repos(root, paths, skipped)
    learn = learn_targets(root, {r["path"] for r in repos}, skipped) if repos else []
    return {**out, "mode": "workspace" if repos else "none", "repos": repos, "learn": learn,
            "skipped": skipped}


# ── crew ────────────────────────────────────────────────────────────────────────────────────────────

class CrewError(Exception):
    pass


class Crew:
    """The crew daemon's project and repo routes. Never prints its origin or bearer."""

    def __init__(self, origin: str, token: "str | None"):
        self.origin = origin.rstrip("/")
        self.token = token

    def request(self, method: str, path: str, body: "dict | None" = None) -> dict:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"{self.origin}{API}{path}", data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            raise CrewError(f"{method} {API}{path} refused: HTTP {exc.code} {_refusal(exc)}") from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            why = getattr(exc, "reason", exc)
            raise CrewError(f"wicked-crew is unreachable ({why.__class__.__name__})") from None


def _refusal(exc: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(exc.read() or b"{}")
    except (OSError, ValueError):
        return ""
    if not isinstance(body, dict):
        return ""
    return " ".join(str(body[k])[:200] for k in ("code", "error") if body.get(k))


def ensure_project(crew: Crew, name: str) -> dict:
    """The active project with exactly this name, else a new one."""
    for p in crew.request("GET", "/projects").get("projects", []):
        if p.get("name") == name and p.get("status") != "archived" and p.get("id") != "default":
            return _project(p, "reused")
    created = crew.request("POST", "/projects", {"name": name, "description": PROJECT_DESCRIPTION})
    return _project(created["project"], "created")


def _project(p: dict, action: str) -> dict:
    return {"id": p["id"], "name": p["name"], "scope": p.get("scope") or f"project:{p['id']}", "action": action}


def join_repo(crew: Crew, project: dict, repo: dict, registered: list, taken: set) -> dict:
    """Attach a checkout crew already has; register any other into the project (crew onboards it)."""
    out = {"rel": repo["rel"], "name": repo["name"], "repo_id": None, "onboard_run_id": None}
    real = os.path.realpath(repo["path"])
    known = next((r for r in registered if os.path.realpath(r.get("root_path") or "") == real), None)
    try:
        if known is not None:
            crew.request("POST", f"/projects/{project['id']}/members",
                         {"kind": "crew.repo", "ref": known["id"], "attachedBy": "cli"})
            return {**out, "name": known.get("name"), "repo_id": known["id"], "action": "attached"}
        name = crew_name(repo["name"], taken)
        res = crew.request("POST", "/repos", {"name": name, "rootPath": repo["path"],
                                              "projectId": project["id"], "channel": "cli"})
    except CrewError as exc:
        return {**out, "action": "failed", "error": str(exc)}
    out.update(name=name, repo_id=(res.get("repo") or {}).get("id"), onboard_run_id=res.get("onboardRunId"),
               action="registered")
    for key, field in (("onboardError", "onboard_error"), ("projectAttachError", "project_attach_error")):
        if res.get(key):
            out[field] = str(res[key])[:300]
    return out


# ── learning ────────────────────────────────────────────────────────────────────────────────────────

def doc_problem(p: Path) -> "str | None":
    """Why this file is not learned, or None."""
    suffix = p.suffix.lower()
    if suffix in STREAM_EXTS:
        return "log or event stream (not learned)"
    if suffix not in DOC_EXTS:
        return "not a text doc"
    try:
        size = p.stat().st_size
        if size > DOC_MAX_BYTES:
            return f"too large ({size} bytes; the cap is {DOC_MAX_BYTES})"
        if size == 0:
            return "empty"
        with open(p, "rb") as fh:
            if b"\0" in fh.read(8192):
                return "binary content"
    except OSError as exc:
        return f"unreadable ({exc.__class__.__name__})"
    return None


def split_words(text: str) -> list:
    """Paragraph-packed pieces of at most CHUNK_WORDS words, in reading order."""
    if len(text.split()) <= CHUNK_WORDS:
        return [text] if text.strip() else []
    pieces, cur, count = [], [], 0
    for para in re.split(r"\n\s*\n", text):
        words = para.split()
        if count and count + len(words) > CHUNK_WORDS:
            pieces.append("\n\n".join(cur))
            cur, count = [], 0
        while len(words) > CHUNK_WORDS:  # one paragraph longer than a chunk: cut it by words
            pieces.append(" ".join(words[:CHUNK_WORDS]))
            words = words[CHUNK_WORDS:]
            para = " ".join(words)
        if words:
            cur.append(para)
            count += len(words)
    if cur:
        pieces.append("\n\n".join(cur))
    return [piece.strip() for piece in pieces if piece.strip()]


def chunk_doc(text: str, markdown: bool) -> list:
    """Markdown splits at its H1/H2 headings (outside code fences), then by size; other text by size."""
    if not markdown:
        return split_words(text.strip())
    sections, cur, fenced = [], [], False
    for line in text.splitlines():
        if line.lstrip().startswith(FENCE):
            fenced = not fenced
        elif not fenced and HEADING.match(line) and any(c.strip() for c in cur):
            sections.append("\n".join(cur))
            cur = []
        cur.append(line)
    sections.append("\n".join(cur))
    return [piece for s in sections for piece in split_words(s.strip())]


def learn(root: Path, targets: list, project: dict, client, max_files: int) -> dict:
    """Ingest every learnable doc of ``targets`` into the project's knowledge scope."""
    out = {"targets": [t["rel"] for t in targets], "files": 0, "chunks": 0, "failed": [], "skipped": [],
           "skipped_by_reason": {}, "dropped_by_cap": {"count": 0, "paths": []}}
    eligible = []
    for t in targets:
        for p, why in doc_candidates(Path(t["path"]), files_only=t["kind"] == "root-files"):
            why = why or doc_problem(p)
            if why:
                _note_skip(out, root, p, why)
            else:
                eligible.append(p)
    # Shallow first: a folder's top-level plans and notes outrank deep generated reports under the cap.
    eligible.sort(key=lambda q: (len(q.relative_to(root).parts), q.relative_to(root).as_posix()))
    dropped = eligible[max_files:]
    out["dropped_by_cap"] = {"count": len(dropped),
                             "paths": [q.relative_to(root).as_posix() for q in dropped[:DROPPED_LISTED]]}
    replace = "knowledge.forget" in (client.list_tools() or [])
    for n, p in enumerate(eligible[:max_files], 1):
        _ingest_one(out, root, p, project, client, replace)
        if n % PROGRESS_EVERY == 0:
            print(f"workspace: learned {n} of {min(len(eligible), max_files)} docs", file=sys.stderr, flush=True)
    return out


def _note_skip(out: dict, root: Path, p: Path, why: str) -> None:
    reason = why.split(" (", 1)[0]
    out["skipped_by_reason"][reason] = out["skipped_by_reason"].get(reason, 0) + 1
    if len(out["skipped"]) < SKIPPED_LISTED:
        out["skipped"].append({"rel": p.relative_to(root).as_posix(), "reason": why})


def _ingest_one(out: dict, root: Path, p: Path, project: dict, client, replace: bool) -> None:
    rel = p.relative_to(root).as_posix()
    chunks = chunk_doc(p.read_text(encoding="utf-8", errors="replace"),
                       markdown=p.suffix.lower() in (".md", ".markdown", ".mdx"))
    if not chunks:
        _note_skip(out, root, p, "empty")
        return
    args = {"title": rel, "chunks": chunks, "scope": project["scope"], "source": f"{root.name}/{rel}"}
    if replace:
        args["replace_source"] = True
    if client.call("knowledge.ingest", args, timeout=INGEST_TIMEOUT_S) is None:
        out["failed"].append({"rel": rel, "reason": "estate knowledge.ingest failed or estate is unreachable"})
        return
    out["files"] += 1
    out["chunks"] += len(chunks)


def knowledge_store() -> dict:
    """The knowledge store estate writes for this process, named by variable for a Postgres store."""
    pinned = os.environ.get("WICKED_KNOWLEDGE_DB", "")
    team = os.environ.get("WICKED_STORE_URL", "").strip()
    if pinned.strip():
        if re.match(r"^postgres(ql)?://", pinned.strip(), re.I):
            return {"target": "the configured Postgres store (WICKED_KNOWLEDGE_DB)", "source": "WICKED_KNOWLEDGE_DB"}
        return {"target": pinned, "source": "WICKED_KNOWLEDGE_DB"}
    if re.match(r"^postgres(ql)?://", team, re.I):
        return {"target": "the configured Postgres store (WICKED_STORE_URL)", "source": "WICKED_STORE_URL"}
    home = Path(os.environ.get("WICKED_HOME") or Path.home() / ".wicked").expanduser()
    return {"target": str(home / "knowledge.db"), "source": "default", "note": ISOLATED_HOME_NOTE}


# ── onboarding ──────────────────────────────────────────────────────────────────────────────────────

def onboard(root, crew_url: "str | None" = None, client=None, max_depth: int = DEFAULT_MAX_DEPTH,
            max_files: int = DEFAULT_MAX_FILES, only: "list | None" = None, token: "str | None" = None) -> dict:
    found = discover(root, max_depth)
    root = Path(found["root"])
    repos = [r for r in found["repos"] if not only or r["rel"] in only or r["name"] in only]
    summary = {"ok": False, "mode": found["mode"], "root": str(root), "discovered": len(found["repos"]),
               "project": None, "repos": [], "learn": None, "skipped": found["skipped"],
               "knowledge_store": knowledge_store(), "relationships": None}
    if found["mode"] != "workspace":
        return {**summary, "ok": True, "reason": "not a multi-repo workspace: setup's single-repo onboarding applies"}
    if not crew_url:
        return {**summary, "reason": NO_DAEMON}
    crew = Crew(crew_url, token if token is not None else os.environ.get("WICKED_CREW_TOKEN"))
    try:
        project = ensure_project(crew, found["project"])
        registered = crew.request("GET", "/repos").get("repos", [])
    except CrewError as exc:
        return {**summary, "reason": f"{exc}; {NO_DAEMON}"}
    summary["project"] = project
    real = {os.path.realpath(r["path"]) for r in repos}
    taken = {str(r.get("name", "")).lower() for r in registered
             if os.path.realpath(r.get("root_path") or "") not in real}
    for repo in repos:
        joined = join_repo(crew, project, repo, registered, taken)
        print(f"workspace: {joined['rel']}: {joined['action']}", file=sys.stderr, flush=True)
        summary["repos"].append(joined)
    summary["learn"] = learn(root, found["learn"], project, client, max_files)
    summary["relationships"] = (
        f"{sum(r['action'] != 'failed' for r in summary['repos'])} repos are members of project "
        f"'{project['name']}'; crew links them (wicked-estate link over their manifests and packages) as each "
        f"onboarding run completes: see GET {API}/projects/{project['id']}/graph/boundaries")
    summary["ok"] = (all(r["action"] != "failed" for r in summary["repos"]) and not summary["learn"]["failed"])
    return summary


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("discover", "onboard"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH)
    ob = sub.choices["onboard"]
    ob.add_argument("--only", help="comma-separated repo paths (relative to the root) or names to onboard")
    ob.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES)
    ob.add_argument("--crew-url", help="the wicked-crew daemon origin (default $WICKED_CREW_URL)")
    args = parser.parse_args()
    if args.cmd == "discover":
        result = discover(args.root, args.max_depth)
    else:
        import _estate_client as client  # noqa: E402  (scripts/ is on sys.path)
        only = [s.strip() for s in args.only.split(",") if s.strip()] if args.only else None
        result = onboard(args.root, args.crew_url or os.environ.get("WICKED_CREW_URL"), client,
                         args.max_depth, args.max_files, only)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(_cli())
