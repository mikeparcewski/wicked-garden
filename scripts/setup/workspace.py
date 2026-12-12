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
``$WICKED_CREW_TOKEN``, sent as a header to that origin only (redirects are refused) and never printed.
Prints one JSON object. Stdlib only.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import stat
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
GIT_MARKER_MAX_BYTES = 4096
FIRST_BLOCK_BYTES = 8192
CHUNK_WORDS = 800
SKIPPED_LISTED = 200
DROPPED_LISTED = 20
PROGRESS_EVERY = 50
GIT_TIMEOUT_S = 10
HTTP_TIMEOUT_S = 30
REFRESH_TIMEOUT_S = 900
INGEST_TIMEOUT_S = 60.0
API = "/api/v1"
SKIP_DIRS = frozenset({"node_modules", "target", "venv", "dist", "build", "out", "__pycache__", "vendor",
                       "bower_components", "site-packages"})
# The documentation formats main's ingest doctrine names (skills/mem-ingest: Markdown and plain text).
DOC_EXTS = frozenset({".md", ".txt"})
MARKDOWN_EXTS = frozenset({".md"})
# Credential-shaped basenames (case-insensitive), refused before any read: estate's chunk input applies
# no filename exclusions, and redaction cannot catch an opaque secret.
CREDENTIAL_WORDS = ("credential", "secret", "token", "password", "passwd")
CREDENTIAL_NAMES = frozenset({".env", ".netrc", ".npmrc", ".pypirc"})
CREDENTIAL_PREFIXES = (".env.", "id_rsa", "id_ed25519", "id_ecdsa")
CREDENTIAL_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx")
CREDENTIAL_REASON = "credential-shaped name"
STREAM_EXTS = frozenset({".log", ".jsonl"})
CREW_NAME_MAX = 128
CREW_ID_WORDS = 4
# Hosts whose repository paths are case-insensitive, so two spellings are one repository.
CASE_INSENSITIVE_HOSTS = frozenset({"github.com", "gitlab.com", "bitbucket.org"})
HEADING = re.compile(r"^#{1,2}\s")
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
FENCE_CLOSE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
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
        if marker.stat().st_size > GIT_MARKER_MAX_BYTES:
            return "broken", "an oversized .git file (not a gitdir pointer)"
        with open(marker, "rb") as fh:
            text = fh.read(GIT_MARKER_MAX_BYTES).decode("utf-8", errors="replace")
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
    """(credential-free remote, canonical key) for a git remote URL; (None, None) for a form not understood.

    The key is host[:port]/path without ``.git``, the host lowercased. On github.com, gitlab.com and
    bitbucket.org every spelling of one repository is one key (path lowercased, login dropped); on any
    other host a home-relative scp path keeps its login (``alice@h:repo`` and ``bob@h:repo`` differ, and
    neither equals ``ssh://h/repo``). ``<transport>::<address>`` is read as its address."""
    url = url.strip()
    if "::" in url and "://" not in url.split("::", 1)[0]:
        url = url.split("::", 1)[1]
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://([^/?#]*)([^?#]*)", url)
    if m:
        scheme, authority, path = m.group(1).lower(), m.group(2), m.group(3)
        login, _, host = authority.rpartition("@")
        login = login.split(":", 1)[0]
        keep_login = login and scheme not in ("http", "https")
        return f"{scheme}://{login + '@' if keep_login else ''}{host}{path}", _remote_key(host, path)
    m = re.match(r"^(?:([^@/:]+)@)?([^:/@]{2,}):([^?#@]+)$", url)  # scp-style; a 1-letter host is a drive
    if m:
        login, host, path = m.group(1), m.group(2), m.group(3)
        home = None if path.startswith("/") else (login or "")
        return f"{login + '@' if login else ''}{host}:{path}", _remote_key(host, path, home)
    if re.match(r"^([/.~]|[A-Za-z]:[\\/])", url) and "@" not in url:
        return url, None  # a local path remote: no credentials, no canonical key
    return None, None


def _remote_key(host: str, path: str, home: "str | None" = None) -> "str | None":
    host = host.lower()
    path = path.strip("/")
    path = path[:-4] if path.endswith(".git") else path
    if not host or not path:
        return None
    if host in CASE_INSENSITIVE_HOSTS:
        return f"{host}/{path.lower()}"
    return f"{host}/~{home}/{path}" if home is not None else f"{host}/{path}"


def read_remote(repo: Path) -> "tuple[str | None, str | None]":
    try:
        out = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(repo), "config", "--get",
                              "remote.origin.url"], capture_output=True, timeout=GIT_TIMEOUT_S,
                             env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        url = out.stdout.decode("utf-8")
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return None, None  # no remote we can read faithfully: no key, nothing shown
    return clean_remote(url) if out.returncode == 0 else (None, None)


def crew_id(name: str) -> str:
    """wicked-core's repo id for a registered name: its first four kebab words (core src/repo.rs `slug`)."""
    words = [w for w in re.sub(r"[^a-z0-9]", "-", name.lower()).split("-") if w][:CREW_ID_WORDS]
    return "-".join(words) or "repo"


def crew_name(dirname: str, taken_ids: set) -> str:
    """The directory name fitted to crew's repo-name rule, whose crew id is not in ``taken_ids``.

    A disambiguator goes inside the id's four words (``a-b-c-d-x`` taken becomes ``a-b-c-2``), so two
    names never share an id: crew would re-point that id's checkout instead of adding a repo."""
    name = re.sub(r"[^a-zA-Z0-9._-]+", "-", dirname)
    name = re.sub(r"^[^a-zA-Z0-9]+", "", name)[:CREW_NAME_MAX] or "repo"
    candidate, n = name, 2
    while crew_id(candidate) in taken_ids:
        suffix = f"-{n}"
        head = "-".join(crew_id(name).split("-")[:CREW_ID_WORDS - 1])[:CREW_NAME_MAX - len(suffix)]
        candidate, n = (head.rstrip("-") or "repo") + suffix, n + 1
    taken_ids.add(crew_id(candidate))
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

    Never descends into a dot-dir, a dependency/build dir, a symlink or any subtree holding ``.git``,
    and reports a subtree deeper than DOC_WALK_DEPTH levels instead of entering it."""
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
                elif depth + 1 >= DOC_WALK_DEPTH:
                    yield p, f"deeper than {DOC_WALK_DEPTH} levels (not learned)"
                else:
                    stack.append((p, depth + 1))


def learn_targets(root: Path, repo_paths: set, skipped: list) -> list:
    """The root's own doc files plus each non-repo child folder holding a text doc (or a subtree too deep
    to learn, so the summary reports it)."""
    skipped_paths = {s["path"] for s in skipped}
    targets = []
    if any(p.suffix.lower() in DOC_EXTS for p, why in doc_candidates(root, files_only=True) if why is None):
        targets.append({"rel": ".", "path": str(root), "kind": "root-files"})
    for child in sorted(p for p in root.iterdir() if p.is_dir()):
        if str(child) in repo_paths or str(child) in skipped_paths or skip_reason(child):
            continue
        if any((why is None and p.suffix.lower() in DOC_EXTS) or (why or "").startswith("deeper than")
               for p, why in doc_candidates(child)):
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


def select(repos: list, only: "list | None") -> "tuple[list, str | None]":
    """The repos ``only`` names (each an exact relative path, else an exact name), or an error."""
    if only is None:
        return repos, None
    if not only:
        return [], "an empty selection names no repo"
    chosen, problems = [], []
    for sel in only:
        hits = [r for r in repos if r["rel"] == sel] or [r for r in repos if r["name"] == sel]
        if len(hits) != 1:
            problems.append(f"{sel!r} names {'no' if not hits else 'more than one'} discovered repo")
        elif hits[0] not in chosen:
            chosen.append(hits[0])
    return chosen, ("; ".join(problems) if problems else None)


# ── crew ────────────────────────────────────────────────────────────────────────────────────────────

class CrewError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the bearer to another origin: refuse it."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        fp.close()
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, None)


class Crew:
    """The crew daemon's project and repo routes. Never prints its origin or bearer."""

    def __init__(self, origin: str, token: "str | None"):
        self.origin = origin.rstrip("/")
        self.token = token
        self._opener = urllib.request.build_opener(_NoRedirect)

    def request(self, method: str, path: str, body: "dict | None" = None,
                timeout: float = HTTP_TIMEOUT_S) -> dict:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"{self.origin}{API}{path}", data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as exc:
            why = _refusal(exc)
            exc.close()
            raise CrewError(f"{method} {API}{path} refused: HTTP {exc.code} {why}".rstrip()) from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
            why = getattr(exc, "reason", exc)
            raise CrewError(f"wicked-crew is unreachable ({why.__class__.__name__})") from None


def _refusal(exc: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(exc.read() or b"{}")
    except (OSError, ValueError, AttributeError):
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


def join_repo(crew: Crew, project: dict, repo: dict, registered: list, taken_ids: set) -> dict:
    """Attach a checkout crew already has; register any other into the project (crew onboards it)."""
    out = {"rel": repo["rel"], "name": repo["name"], "repo_id": None, "onboard_run_id": None, "member": False}
    real = os.path.realpath(repo["path"])
    known = next((r for r in registered if os.path.realpath(r.get("root_path") or "") == real), None)
    try:
        if known is not None:
            crew.request("POST", f"/projects/{project['id']}/members",
                         {"kind": "crew.repo", "ref": known["id"], "attachedBy": "cli"})
            return {**out, "name": known.get("name"), "repo_id": known["id"], "action": "attached", "member": True}
        name = crew_name(repo["name"], taken_ids)
        res = crew.request("POST", "/repos", {"name": name, "rootPath": repo["path"],
                                              "projectId": project["id"], "channel": "cli"})
    except CrewError as exc:
        return {**out, "action": "failed", "error": str(exc)}
    repo_id = (res.get("repo") or {}).get("id")
    out.update(name=name, repo_id=repo_id, onboard_run_id=res.get("onboardRunId"), action="registered",
               member=res.get("projectAttached") is True)
    return {**out, **_partial(res, project, repo_id)}


def _partial(res: dict, project: dict, repo_id: "str | None") -> dict:
    """Crew's 201 with a step that did not happen: the error and how to finish it."""
    extra, todo = {}, []
    for key, field in (("onboardError", "onboard_error"), ("projectAttachError", "project_attach_error")):
        if res.get(key):
            extra[field] = str(res[key])[:300]
    if not res.get("onboardRunId"):
        todo.append(f"start its onboarding: POST {API}/repos/{repo_id}/onboard (or Onboard in studio)")
    if res.get("projectAttached") is not True:
        todo.append(f"add it to the project (a person's call): POST {API}/projects/{project['id']}/members "
                    f"{{\"kind\": \"crew.repo\", \"ref\": \"{repo_id}\"}}")
    if todo:
        extra["to_finish"] = todo
    return extra


def repo_ok(r: dict) -> bool:
    return r["action"] != "failed" and r["member"] and (r["action"] == "attached" or bool(r["onboard_run_id"]))


def refresh_graph(crew: Crew, project: dict, joined: list) -> dict:
    """Build the project graph when no onboarding run will: crew refreshes it after each one completes."""
    if any(r["onboard_run_id"] for r in joined):
        return {"ok": True, "detail": "crew refreshes the project graph as each onboarding run completes"}
    if not any(r["action"] == "attached" for r in joined):
        return {"ok": True, "detail": "not needed (no repo joined)"}
    retry = f"retry with POST {API}/projects/{project['id']}/graph/refresh"
    try:
        res = crew.request("POST", f"/projects/{project['id']}/graph/refresh", {}, timeout=REFRESH_TIMEOUT_S)
    except CrewError as exc:
        return {"ok": False, "detail": f"failed: {exc}; {retry}"}
    return _refresh_outcome(res, retry)


def _refresh_outcome(res: dict, retry: str) -> dict:
    """crew's ProjectGraphRefreshResult: a 200 can still carry failed members or a failed link."""
    link = res.get("link") or {}
    problems = [f"{f.get('label') or f.get('repoId')}: {str(f.get('error'))[:200]}" for f in res.get("failed") or []]
    if link.get("error"):
        problems.append(f"link: {str(link['error'])[:200]}")
    if link.get("incomplete"):
        problems.append(f"link incomplete for {', '.join(map(str, link['incomplete']))}")
    if problems:
        return {"ok": False, "detail": f"failed: {'; '.join(problems)}; {retry}"}
    return {"ok": True, "detail": f"refreshed: {len(res.get('indexed') or [])} indexed, "
                                  f"{len(res.get('skipped') or [])} unchanged, {link.get('links', 0)} cross-repo links"}


# ── learning ────────────────────────────────────────────────────────────────────────────────────────

def credential_shaped(name: str) -> bool:
    n = name.lower()
    return (any(w in n for w in CREDENTIAL_WORDS) or n in CREDENTIAL_NAMES
            or n.startswith(CREDENTIAL_PREFIXES) or n.endswith(CREDENTIAL_SUFFIXES))


def doc_problem(p: Path) -> "str | None":
    """Why this file is not learned, judged by its name, size and first block, or None.

    The whole file is read and checked again at ingest (``read_doc``)."""
    if credential_shaped(p.name):
        return CREDENTIAL_REASON
    suffix = p.suffix.lower()
    if suffix in STREAM_EXTS:
        return "log or event stream (not learned)"
    if suffix not in DOC_EXTS:
        return "not a text doc"
    try:
        size = p.stat().st_size
    except OSError as exc:
        return f"unreadable ({exc.__class__.__name__})"
    if size > DOC_MAX_BYTES:
        return f"too large ({size} bytes; the cap is {DOC_MAX_BYTES})"
    if size == 0:
        return "empty"
    try:
        with open(p, "rb") as fh:
            return "binary content" if b"\0" in fh.read(FIRST_BLOCK_BYTES) else None
    except OSError as exc:
        return f"unreadable ({exc.__class__.__name__})"


def read_doc(p: Path, top: Path) -> "tuple[str | None, str | None]":
    """(text, None) or (None, why): the file as it is now, re-checked. It must still resolve inside ``top``
    (no symlinked ancestor), not be a symlink itself, be a regular file (a FIFO never blocks the read),
    and stay under the size cap with no NUL byte anywhere."""
    if credential_shaped(p.name):
        return None, CREDENTIAL_REASON
    hops = [top, *(top.joinpath(*p.relative_to(top).parts[:i]) for i in range(1, len(p.relative_to(top).parts)))]
    if any(os.path.islink(d) for d in hops):  # lstat: the folder itself, or any folder below it
        return None, "a symlinked folder on its path (not followed)"
    if not os.path.realpath(p).startswith(os.path.realpath(top) + os.sep):
        return None, "resolves outside its folder (not followed)"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(p, flags)
    with os.fdopen(fd, "rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            return None, "not a regular file"
        data = fh.read(DOC_MAX_BYTES + 1)
    if len(data) > DOC_MAX_BYTES:
        return None, f"too large (over {DOC_MAX_BYTES} bytes)"
    if b"\0" in data:
        return None, "binary content"
    return data.decode("utf-8", errors="replace"), None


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
    """Markdown splits at its H1/H2 headings (outside code fences), then by size; other text by size.

    A fence closes only on the same character repeated at least as many times as it opened with."""
    if not markdown:
        return split_words(text.strip())
    sections, cur, fence = [], [], None
    for line in text.splitlines():
        m = FENCE_OPEN.match(line)
        if m and fence is None:
            fence = m.group(1)
        elif m and FENCE_CLOSE.match(line) and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
            fence = None
        elif fence is None and HEADING.match(line) and any(c.strip() for c in cur):
            sections.append("\n".join(cur))
            cur = []
        cur.append(line)
    sections.append("\n".join(cur))
    return [piece for s in sections for piece in split_words(s.strip())]


def learn(root: Path, targets: list, project: dict, client, max_files: int) -> dict:
    """Ingest every learnable doc of ``targets`` into the project's knowledge scope."""
    out = {"targets": {t["rel"]: {"files": 0, "chunks": 0} for t in targets}, "files": 0, "chunks": 0,
           "failed": [], "skipped": [], "skipped_by_reason": {}, "skipped_listed_max": SKIPPED_LISTED,
           "dropped_by_cap": {"count": 0, "paths": []}}
    eligible = []
    for t in targets:
        for p, why in doc_candidates(Path(t["path"]), files_only=t["kind"] == "root-files"):
            why = why or doc_problem(p)
            if why:
                _note_skip(out, root, p, why)
            else:
                eligible.append((p, t))
    # Shallow first: a folder's top-level plans and notes outrank deep generated reports under the cap.
    eligible.sort(key=lambda e: (len(e[0].relative_to(root).parts), e[0].relative_to(root).as_posix()))
    dropped = eligible[max_files:]
    out["dropped_by_cap"] = {"count": len(dropped),
                             "paths": [p.relative_to(root).as_posix() for p, _ in dropped[:DROPPED_LISTED]]}
    replace = "knowledge.forget" in (client.list_tools() or [])
    out["replace_by_source"] = replace
    for n, (p, target) in enumerate(eligible[:max_files], 1):
        _ingest_one(out, root, p, target, project, client, replace)
        if n % PROGRESS_EVERY == 0:
            print(f"workspace: learned {n} of {min(len(eligible), max_files)} docs", file=sys.stderr, flush=True)
    return out


def _note_skip(out: dict, root: Path, p: Path, why: str) -> None:
    reason = why.split(" (", 1)[0]
    out["skipped_by_reason"][reason] = out["skipped_by_reason"].get(reason, 0) + 1
    if why != CREDENTIAL_REASON and len(out["skipped"]) < SKIPPED_LISTED:  # credential names: counted only
        out["skipped"].append({"rel": p.relative_to(root).as_posix(), "reason": why})


def _ingest_one(out: dict, root: Path, p: Path, target: dict, project: dict, client, replace: bool) -> None:
    rel = p.relative_to(root).as_posix()
    try:
        text, why = read_doc(p, Path(target["path"]))
    except OSError as exc:
        out["failed"].append({"rel": rel, "reason": f"could not read it ({exc.__class__.__name__})"})
        return
    chunks = chunk_doc(text, markdown=p.suffix.lower() in MARKDOWN_EXTS) if text is not None else []
    if why or not chunks:
        _note_skip(out, root, p, why or "empty")
        return
    args = {"title": rel, "chunks": chunks, "scope": project["scope"], "source": f"{root.name}/{rel}"}
    if replace:
        args["replace_source"] = True
    if client.call("knowledge.ingest", args, timeout=INGEST_TIMEOUT_S) is None:
        out["failed"].append({"rel": rel, "reason": "estate knowledge.ingest failed or estate is unreachable"})
        return
    for bucket in (out, out["targets"][target["rel"]]):
        bucket["files"] += 1
        bucket["chunks"] += len(chunks)


def knowledge_store() -> dict:
    """The knowledge store estate opens for this environment (estate-mcp main.rs: WICKED_KNOWLEDGE_DB, else
    ``$WICKED_HOME/knowledge.db``, else ``$HOME/.wicked/knowledge.db``); a Postgres pin is named by variable."""
    pinned = os.environ.get("WICKED_KNOWLEDGE_DB")
    if pinned is not None:
        if not pinned.strip():
            return {"target": "a temporary store (WICKED_KNOWLEDGE_DB is set but empty): learned notes will "
                              "not persist; unset it or point it at a file", "source": "WICKED_KNOWLEDGE_DB"}
        if re.match(r"^postgres(ql)?://", pinned.strip(), re.I):
            return {"target": "the configured Postgres store (WICKED_KNOWLEDGE_DB)", "source": "WICKED_KNOWLEDGE_DB"}
        return {"target": pinned, "source": "WICKED_KNOWLEDGE_DB"}
    if "WICKED_HOME" in os.environ:
        home = os.environ["WICKED_HOME"]
    else:
        home = f"{os.environ['HOME']}/.wicked" if "HOME" in os.environ else ".wicked"
    return {"target": f"{home}/knowledge.db", "source": "default", "note": ISOLATED_HOME_NOTE}


# ── onboarding ──────────────────────────────────────────────────────────────────────────────────────

def _shown(rel: str) -> str:
    """A path for a terminal line: JSON-quoted, so control characters in a file name stay inert."""
    return json.dumps(rel)


def onboard(root, crew_url: "str | None" = None, client=None, max_depth: int = DEFAULT_MAX_DEPTH,
            max_files: int = DEFAULT_MAX_FILES, only: "list | None" = None, token: "str | None" = None) -> dict:
    found = discover(root, max_depth)
    root = Path(found["root"])
    summary = {"ok": False, "mode": found["mode"], "root": str(root), "discovered": len(found["repos"]),
               "project": None, "repos": [], "learn": None, "skipped": found["skipped"],
               "knowledge_store": knowledge_store(), "relationships": None, "graph_refresh": None}
    if found["mode"] != "workspace":
        return {**summary, "ok": True, "reason": "not a multi-repo workspace: setup's single-repo onboarding applies"}
    repos, problem = select(found["repos"], only)
    if problem:
        return {**summary, "reason": f"--only: {problem}; nothing was changed"}
    if not crew_url:
        return {**summary, "reason": NO_DAEMON}
    crew = Crew(crew_url, token if token is not None else os.environ.get("WICKED_CREW_TOKEN"))
    try:
        project = ensure_project(crew, found["project"])
        registered = crew.request("GET", "/repos").get("repos", [])
    except CrewError as exc:
        return {**summary, "reason": f"{exc}; {NO_DAEMON}"}
    summary["project"] = project
    # Every id crew holds stays reserved, an attached checkout's included: a new repo never takes one.
    taken_ids = {str(r.get("id", "")) for r in registered} | {crew_id(str(r.get("name", ""))) for r in registered}
    for repo in repos:
        joined = join_repo(crew, project, repo, registered, taken_ids)
        print(f"workspace: {_shown(joined['rel'])}: {joined['action']}", file=sys.stderr, flush=True)
        summary["repos"].append(joined)
    summary["learn"] = learn(root, found["learn"], project, client, max_files)
    summary["graph_refresh"] = refresh_graph(crew, project, summary["repos"])
    summary["relationships"] = (
        f"{sum(r['member'] for r in summary['repos'])} repos are members of project '{project['name']}'; crew "
        f"links them (wicked-estate link over their manifests and packages) into the project graph: see "
        f"GET {API}/projects/{project['id']}/graph/boundaries")
    summary["ok"] = (all(repo_ok(r) for r in summary["repos"]) and not summary["learn"]["failed"]
                     and summary["graph_refresh"]["ok"])
    return summary


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("discover", "onboard"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.add_argument("--max-depth", type=int, default=DEFAULT_MAX_DEPTH)
    ob = sub.choices["onboard"]
    ob.add_argument("--only", help="comma-separated repos to onboard: each a relative path, else a name")
    ob.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES)
    ob.add_argument("--crew-url", help="the wicked-crew daemon origin (default $WICKED_CREW_URL)")
    args = parser.parse_args()
    if args.cmd == "discover":
        result = discover(args.root, args.max_depth)
    else:
        import _estate_client as client  # noqa: E402  (scripts/ is on sys.path)
        only = None if args.only is None else [s.strip() for s in args.only.split(",") if s.strip()]
        result = onboard(args.root, args.crew_url or os.environ.get("WICKED_CREW_URL"), client,
                         args.max_depth, args.max_files, only)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(_cli())
