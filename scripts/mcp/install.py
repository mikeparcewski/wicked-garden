#!/usr/bin/env python3
"""The ``install`` action: install or update a built MCP server for running, idempotent by key.

    wicked-garden run scripts/mcp/install.py (--from-run | --dir <server dir>) [--key <key>]
        [--from-npm <pkg>@<version>] [--target worker|operator] [--dry-run]
        [--cli all|claude,codex,opencode,antigravity,pi|none]
        [--crew-url <origin>] [--install-root <dir>] [--json]
    wicked-garden run scripts/mcp/install.py --uninstall <key> [--target ...] [--cli ...] [--crew-url ...]

**Target** (core#820, operator ruling 2026-10-09): ``--target worker`` (the default) writes only
program-owned places: the staged copy under the install root, the crew registry, and the worker
seats' CLI configs under the worker home (``$WICKED_WORKER_HOME``, else ``~/.wicked-worker``:
``claude/.claude.json``, ``codex/config.toml``, ``opencode/config/opencode/``). ``--target
operator`` does all of that AND registers the server in the operator's own CLI configs.
``--dry-run`` writes nothing and prints ONE JSON line, the plan the consent gate shows:
``{"dry_run": true, "key", "key_check", "choices": [{"id", "label", "default"?, "writes": [{"path", "what",
"cli"?, "operator_owned"}]}], "skipped": [{"cli", "why"}]}``. ``key_check`` is ``not_checked`` when the
registry could not be read for a server that already uses the key (no daemon, one that gives the
plan no credential, or one without the list route); the registry row says so too (garden#1718). When the plan could not ask
wicked-installer (not on PATH, too old, did not run) every requested CLI is a skipped row with the
remedy, and the choice ids carry ``_no-cli`` (``worker_no-cli``): the gated step passes the id back
as ``--target``, and the install then writes no CLI config even if an installer has appeared since,
so it never writes more than the approved card listed (garden#1540).

**Daemon origin** (garden#1258): ``--crew-url``, else ``$WICKED_CREW_URL`` (crew sets it to its own
bound URL for every governed unit). There is no port default: a guessed ``:7701`` reached another
daemon's registry. Neither set exits 2 naming the remedy.

1. **Locate** the server: ``--from-run`` finds the one ``mcp-server.config.json`` under
   the run's worktree (the cwd; ``$WICKED_TREE`` when it names a directory), outside node_modules/dist; ``--dir`` names it. A tree holding
   several configs installs the one the run's diff added or changed against the base the engine recorded for the
   run (``$WICKED_RUN_BASE``, the commit its worktree was minted from; garden#1678); a diff touching none or several,
   or no usable recorded base, exits 2 naming the candidates and the reason. The key and version come from that config.
2. **Stage** into ``<root>/<key>/next/`` (root: ``--install-root``, ``$WICKED_MCP_INSTALL_ROOT``,
   else ``$WICKED_HOME/mcp-servers``, else ``~/.wicked/mcp-servers``; an empty variable counts as unset): ``npm ci --ignore-scripts && npm run build`` in the server
   dir, copy dist/ + package.json + package-lock.json + tools.json + mcp-server.config.json,
   ``npm ci --omit=dev --ignore-scripts`` there. ``--from-npm`` installs the package instead.
   A server delivered WITHOUT a package-lock.json (a seat with no npm registry cannot write one) is
   copied to a transient ``<root>/<key>/resolve/`` (removed afterwards, like ``next/``), resolved
   there with ``npm install --package-lock=true --ignore-scripts`` and built there; the staged copy
   installs from that lock. The delivered tree is not written. The plan and the record say so
   (``"lockfile": "resolved at install"``): the versions were chosen at install time, not reviewed
   in the run.
3. **Smoke** with ``probe.py``. A failure naming ``<SERVER>_TOKEN`` is a pending credential
   (disclosed, not failed); any other failure exits 1 with ``next/`` removed and nothing else
   touched. A server whose config has ``rest.enabled`` (scaffold ``--rest``) is also smoked with
   ``rest_smoke.py`` (its REST surface, one tool route called with a bearer), the same way; the
   record's ``restSmoke`` says how.
4. **Swap** ``current/`` → ``previous/``, ``next/`` → ``current/``. The registered command
   ``node <root>/<key>/current/dist/server.js`` is stable across updates.
5. **Register** with wicked-crew (``POST /api/v1/mcp/servers/preview`` with
   ``auth: {ref: "env:<SERVER>_TOKEN"}`` — a reference, never a value — then
   ``POST /api/v1/mcp/servers {previewHash}``); saving over the same key is the update — but
   only of THIS install: before anything is staged, a registry entry under the key that is a
   different server (another ``kind``, command or args — e.g. a REST server named the same)
   refuses the install (exit 1) naming it, and nothing is written; the check runs again right
   before the save, so a key claimed while staging is never overwritten either. A registry that
   answers the check with any error refuses the install; one that does not answer right before the
   save is not saved to (``"registered": false`` with the reason).
6. **CLI configs** through ``wicked-installer mcp upsert`` (never written here), run only from
   PATH: it is never downloaded, so the install writes exactly what the plan listed (garden#1540).
   No installer on PATH, or one without the verb, is reported with the remedy, not failed; the
   plan lists the same CLIs as skipped, with the remedy, so the consent card still opens.
7. **Record** ``<root>/<key>/installed.json`` and print one JSON record.

Exit 0 staged (a pending credential or an absent daemon are disclosed in the record), 1 a
staging, smoke or registry failure, 2 bad arguments. Never reads, prints or sends a secret
value; never writes ``.env``. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))

from _unit_http import is_loopback, send  # noqa: E402

PROBE = HERE / "probe.py"
REST_SMOKE = HERE / "rest_smoke.py"
CONFIG_NAME = "mcp-server.config.json"
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
NPM_SPEC_RE = re.compile(r"^(?P<pkg>(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*)@(?P<version>[^@\s]+)$")
SKIP_DIRS = {"node_modules", "dist", ".git"}
STAGE_FILES = ("package.json", "package-lock.json", "tools.json", CONFIG_NAME)
CLIS = ("claude", "codex", "opencode", "antigravity", "pi")
# What an installer result that writes nothing says (the plan's skipped rows and the install's ``clis``). The
# installer is never downloaded here: the plan could not list what a downloaded one would write (garden#1540).
SKIPPED = "skipped: "
# Each is (the reason, the fix). ``skip`` says it once, with a remedy the reader can act on where they read it
# (garden#1543): the consent card offers no rerun of its own step, so the plan's remedy is decline, fix, start over.
NO_INSTALLER = ("wicked-installer is not installed on this host", "run npm install -g wicked-installer")
NO_VERB = ("the installed wicked-installer is too old to manage MCP servers",
           "run npm install -g wicked-installer@latest")
ON_PLAN = "To add the server to the CLIs: decline, {fix}, then start the run again"
ON_INSTALL = "To add the server to the CLIs: {fix}, then install the server again"
ON_UNINSTALL = "To remove the server from the CLIs: {fix}, then run the uninstall again"
NPM_TIMEOUT_S = 600
PROBE_TIMEOUT_S = 30
HTTP_TIMEOUT_S = 60


class Failure(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


# ── small helpers ──────────────────────────────────────────────────────────────────────────

def env_prefix(key: str) -> str:
    return key.upper().replace("-", "_")


def env_name_for(key: str) -> str:
    """The ONE variable the server reads its credential from (a NAME, never a value)."""
    return f"{env_prefix(key)}_TOKEN"


def credential_free(config: dict) -> bool:
    """A server with no upstream has nothing to authenticate to: its committed config names no ``baseUrl`` and no
    auth scheme (``auth`` absent, null, or ``{"scheme": "none"}``), a local-computation server. It smokes and
    registers with no secret variable. Any other server, and an --from-npm install (no config to read), reads the
    one ``<SERVER>_TOKEN`` variable."""
    if not config or "baseUrl" in config:
        return False
    auth = config.get("auth")
    return auth is None or (isinstance(auth, dict) and auth.get("scheme") == "none")


def crew_origin(flag: str | None) -> str:
    """The daemon THIS run belongs to — never a guessed port (garden#1258)."""
    origin = flag or os.environ.get("WICKED_CREW_URL")
    if not origin:
        raise Failure(2, "no wicked-crew origin: $WICKED_CREW_URL is unset (crew sets it for every "
                         "governed unit) and no --crew-url was given; pass --crew-url <the daemon's "
                         "URL> — never assume a port")
    if _UNIT_TOKEN and not is_loopback(origin):
        raise Failure(2, f"{origin} is not a loopback address: the unit's capability goes only to one "
                         "(localhost, 127.x.x.x or [::1]); nothing was sent")
    return origin.rstrip("/")


TARGETS = ("worker", "operator")
# A choice approved from a plan that listed no CLI config: the install keeps that decision (garden#1540).
NO_CLI = "_no-cli"
CHOICE_LABELS = {"worker": "Install for workers", "operator": "Also install into my CLIs"}


def worker_home() -> Path:
    """The ONE worker home every daemon's seats run from (``$WICKED_WORKER_HOME``)."""
    env = os.environ.get("WICKED_WORKER_HOME")
    return Path(env) if env else Path.home() / ".wicked-worker"


def worker_home_args() -> list[str]:
    """wicked-installer's per-CLI home flags pointed at the worker seats' config roots — the
    layout the engine spawns seats with (wicked-apps-core ``seat_config_in``): claude's
    ``CLAUDE_CONFIG_DIR``, codex's ``CODEX_HOME``, opencode's ``XDG_CONFIG_HOME/opencode``,
    pi's agent dir, antigravity's root."""
    base = worker_home()
    return ["--claude-home", str(base / "claude"), "--codex-home", str(base / "codex"),
            "--opencode-home", str(base / "opencode" / "config" / "opencode"),
            "--pi-home", str(base / "pi"), "--gemini-home", str(base / "agy")]


def operator_owned(path: str, root: Path) -> bool:
    """Is ``path`` outside the program-owned roots (``~/.wicked*``, the worker home, the install
    root)? A URL (the registry) is the daemon's, never the operator's files."""
    if "://" in path:
        return False
    p = Path(os.path.abspath(os.path.expanduser(path)))
    owned = [worker_home(), root, wicked_home(), Path.home() / ".wicked"]
    if any(p == o or o in p.parents for o in (Path(os.path.abspath(x)) for x in owned)):
        return False
    try:
        rel = p.relative_to(Path.home())
    except ValueError:
        return True
    return not (rel.parts and rel.parts[0].startswith(".wicked"))


def wicked_home() -> Path:
    """The program's state home: ``$WICKED_HOME`` (empty counts as unset), else ``~/.wicked`` (garden#1532)."""
    env = os.environ.get("WICKED_HOME")
    return Path(env) if env else Path.home() / ".wicked"


def install_root(flag: Path | None) -> Path:
    """Absolute: the staged ``server.js`` path is the command the registry and the CLI configs launch from any
    directory, so a relative root (a relative ``$WICKED_HOME``) is resolved against the cwd here, once."""
    env = os.environ.get("WICKED_MCP_INSTALL_ROOT")
    root = flag if flag is not None else Path(env) if env else wicked_home() / "mcp-servers"
    return Path(os.path.abspath(root))


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


NPM_META = ("npm error path ", "npm error syscall ", "npm error errno ", "npm error command ", "npm error workspace ",
            "npm error location ", "npm error signal ", "npm error cwd ")


def _lines(output: str) -> list[str]:
    return [ln.strip() for ln in (output or "").splitlines()
            if ln.strip() not in ("", "npm error") and "A complete log of this run" not in ln]


def _why(stderr: str, stdout: str = "") -> str:
    """What went wrong, in one line. npm ends with a pointer at its debug log; its reason is the ``npm error code``
    line and the first line after it that is not metadata (path, syscall, errno, command), e.g. "npm error code
    EUSAGE npm error The `npm ci` command can only install with an existing package-lock.json...". A script that
    failed (``npm error code 1``: npm run build) printed its own reason, usually on stdout (tsc): its last line
    rides along. With nothing useful on stderr, the last line of stdout."""
    err, out = _lines(stderr), _lines(stdout)
    codes = [i for i, ln in enumerate(err) if ln.startswith("npm error code")]
    if codes:
        head = err[codes[0]]
        detail = next((ln for ln in err[codes[0] + 1:] if not ln.startswith(NPM_META)), None)
        parts = [head, *([detail] if detail else [])]
        if head == "npm error code 1" and out:
            parts.append(out[-1])
        return " ".join(parts)
    return (err or out or [""])[-1]


def _run(argv: list[str], cwd: Path, what: str, timeout: float = NPM_TIMEOUT_S) -> None:
    try:
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise Failure(1, f"{what} failed: {err}") from err
    if done.returncode != 0:
        raise Failure(1, f"{what} exited {done.returncode}: {_why(done.stderr, done.stdout)[:300]}")


def _npm() -> str:
    npm = shutil.which("npm")
    if npm is None:
        raise Failure(1, "npm is not on PATH (Node >= 22 is required to build the server)")
    return npm


def _strip_userinfo(url: str) -> str:
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    if parts.username or parts.password:
        host = parts.hostname or ""
        if parts.port:
            host = f"{host}:{parts.port}"
        return urllib.parse.urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment))
    return url


def _git(dir_: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(["git", "-C", str(dir_), *args], capture_output=True, text=True,
                              timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None if done.returncode == 0 else None


# Taken out of the environment at import, so no child this script starts (an ``npm run build`` of a server being
# installed, a wicked-installer call) ever inherits the unit's capability.
_UNIT_TOKEN = os.environ.pop("WICKED_MCP_TOKEN", "")


def consent_headers() -> dict:
    """The consented install step presents its unit's capability to its own daemon (wicked-crew#2169): ``WICKED_MCP_TOKEN``,
    which the engine mints for this one attempt of this one unit and revokes when it ends. It goes in ``x-wicked-unit-token``,
    never ``Authorization``: it is no operator bearer, and crew only asks the engine which unit it names. Absent (an install
    by hand, or an engine that does not hand it) nothing is added; a daemon that predates this ignores the header."""
    return {"x-wicked-unit-token": _UNIT_TOKEN} if _UNIT_TOKEN else {}


def http_json(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
    """(status, parsed body). ``urllib.error.URLError`` propagates when nothing answers."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"content-type": "application/json",
                                          "accept": "application/json", **consent_headers()})
    status, raw = send(req, timeout=HTTP_TIMEOUT_S, secret=_UNIT_TOKEN)
    try:
        parsed = json.loads(raw or b"{}")
    except ValueError:
        parsed = {"message": raw.decode("utf-8", "replace")[:300]}
    return status, parsed if isinstance(parsed, dict) else {"value": parsed}


def _message(body: dict) -> str:
    return str(body.get("message") or body.get("error") or body.get("code") or "refused")


# ── 1. locate ──────────────────────────────────────────────────────────────────────────────

def find_configs(tree: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(tree):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        if CONFIG_NAME in filenames:
            found.append(Path(dirpath) / CONFIG_NAME)
    return found


def run_tree() -> Path:
    """The run's worktree for ``--from-run``. The engine runs an install Tool phase IN the worktree and hands
    ``$WICKED_TREE`` as that worktree's git tree id (wicked-core#776), never a path; reading the id as a path found
    no server config in any real run. A ``$WICKED_TREE`` that names a directory is still honoured, else the cwd."""
    named = os.environ.get("WICKED_TREE")
    return Path(named) if named and Path(named).is_dir() else Path.cwd()


# The one-file servers ``scaffold.py --lang node|python`` writes (and nothing else).
ONE_FILE_SERVERS = {"server.mjs": "node", "server.py": "python"}


def missing_config(server_dir: Path) -> str:
    """garden#1581: why a ``--dir`` with no config cannot install, naming the real gap. A one-file
    ``--lang node|python`` scaffold has no build and no config by design; install installs the
    TypeScript scaffold (it builds dist/server.js), so "scaffold the server first" was wrong there."""
    one = next((name for name in ONE_FILE_SERVERS if (server_dir / name).is_file()), None)
    if one:
        return (f"{server_dir} holds a one-file server ({one}, the scaffold's --lang {ONE_FILE_SERVERS[one]}) "
                f"and no {CONFIG_NAME}: install installs the TypeScript scaffold only (it builds dist/server.js "
                f"from package.json and reads its key from {CONFIG_NAME}). Scaffold with --lang typescript to "
                f"install a server, or run the one-file server directly")
    return (f"{server_dir} has no {CONFIG_NAME}: install needs a TypeScript scaffold "
            f"(scaffold.py --lang typescript) or --from-npm")


# The commit the run's worktree was minted from, as the engine recorded it for every Tool unit of the run
# (wicked-core ToolRunEnv, beside WICKED_TREE; garden#1678). Unset when the run recorded none.
RUN_BASE_ENV = "WICKED_RUN_BASE"
GIT_TIMEOUT_S = 30
# A caller's git environment would point ``git -C <tree>`` at another repository.
GIT_REPO_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES")


def _git_run(tree: Path, *argv: str) -> tuple[int, bytes] | None:
    """``git`` in ``tree``: its exit code and stdout bytes, or None when git is missing or times out. Raw, for
    NUL-separated path lists (``_git`` above is the one-line value form)."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_REPO_ENV}
    try:
        done = subprocess.run(["git", "-C", str(tree), *argv], capture_output=True, timeout=GIT_TIMEOUT_S,
                              env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.returncode, done.stdout


def _git_raw(tree: Path, *argv: str) -> bytes | None:
    """``_git_run``'s stdout when git ran and succeeded, else None."""
    done = _git_run(tree, *argv)
    return done[1] if done is not None and done[0] == 0 else None


def _paths(out: bytes) -> list[str]:
    return [os.fsdecode(p) for p in out.split(b"\0") if p]


def run_base(tree: Path) -> tuple[str | None, str]:
    """The run's base and, when it cannot be used, why: the commit the engine recorded (``$WICKED_RUN_BASE``),
    never one guessed from refs a run or a stale remote can move. It must be a commit in this repository and an
    ancestor of HEAD, or the run's diff against it would hold changes made outside the run."""
    base = os.environ.get(RUN_BASE_ENV, "").strip()
    if not base:
        return None, f"the engine recorded no base for this run (${RUN_BASE_ENV} is unset)"
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base):
        return None, f"${RUN_BASE_ENV} is not a commit id"
    if _git_raw(tree, "rev-parse", "--verify", "-q", f"{base}^{{commit}}") is None:
        return None, f"the recorded base {base} is not a commit in this repository"
    done = _git_run(tree, "merge-base", "--is-ancestor", base, "HEAD")
    if done is None or done[0] not in (0, 1):
        return None, f"git merge-base --is-ancestor {base} HEAD failed"
    if done[0] == 1:
        return None, f"the recorded base {base} is not an ancestor of the run's HEAD"
    return base, ""


def changed_configs(tree: Path, found: list[Path]) -> list[Path] | str:
    """garden#1678: the configs in ``found`` the run added or changed against its recorded base (``run_base``):
    committed, staged, unstaged and untracked changes alike. A config counts by its OWN path only, never by
    what a changed symlink points at. A str is why the run's changes cannot be read (no git, no base, a failed
    or timed-out git call), so the caller refuses and names every candidate."""
    base, why = run_base(tree)
    if base is None:
        return why
    top = _git_raw(tree, "rev-parse", "--show-toplevel")
    # Repo-relative whatever ``diff.relative`` says; no external diff or textconv runs for a name list.
    diff = _git_raw(tree, "diff", "--no-relative", "--no-ext-diff", "--no-textconv", "--name-only",
                    "--no-renames", "-z", base, "--")
    untracked = _git_raw(tree, "ls-files", "--others", "--exclude-standard", "--full-name", "-z")
    if not top or diff is None or untracked is None:
        return "git could not list the run's changes"
    # git's names never pass through a symlinked directory: compare each config by its directory's real path
    # and its own name, never by resolving the file itself (a changed link to a config is not that config).
    root = Path(os.fsdecode(top.rstrip(b"\r\n"))).resolve()
    paths = {root / name for name in _paths(diff) + _paths(untracked)}
    return [p for p in found if p.parent.resolve() / p.name in paths]


def locate(args) -> tuple[Path | None, dict]:
    if args.dir is not None:
        config_path = args.dir / CONFIG_NAME
        if not config_path.is_file():
            if args.from_npm:
                return None, {}
            raise Failure(2, missing_config(args.dir))
    elif args.from_run:
        tree = run_tree()
        found = find_configs(tree)
        if len(found) > 1:
            changed = changed_configs(tree, found)
            if isinstance(changed, str):
                names = ", ".join(str(p) for p in found)
                raise Failure(2, f"--from-run needs exactly one {CONFIG_NAME} under {tree}; found {len(found)} "
                                 f"({names}), and the run's changes cannot be read ({changed}) — "
                                 f"pass --dir <server dir>")
            if len(changed) == 1:
                found = changed
            else:
                names = ", ".join(str(p) for p in (changed or found))
                raise Failure(2, f"--from-run needs exactly one {CONFIG_NAME} added or changed by the run under "
                                 f"{tree}; its diff touched {len(changed)}, the candidates are {names} — "
                                 f"pass --dir <server dir>")
        if len(found) != 1:
            names = ", ".join(str(p) for p in found) or "none"
            raise Failure(2, f"--from-run needs exactly one {CONFIG_NAME} under {tree}; found "
                             f"{len(found)} ({names}) — pass --dir <server dir>")
        config_path = found[0]
    else:
        return None, {}
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise Failure(2, f"cannot read {config_path}: {err}") from err
    if not isinstance(config, dict) or not isinstance(config.get("key"), str):
        raise Failure(2, f"{config_path} has no string 'key'")
    return config_path.parent, config


# ── 3. smoke ───────────────────────────────────────────────────────────────────────────────

def smoke(server_js: Path, var: str | None) -> tuple[str, dict]:
    env_args = ["--env", var] if var else []
    argv = [sys.executable, str(PROBE), "--timeout", str(PROBE_TIMEOUT_S), *env_args, "--",
            "node", str(server_js)]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=PROBE_TIMEOUT_S + 30)
        report = json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError) as err:
        return "failed", {"ok": False, "error": f"probe did not run: {err}"}
    if report.get("ok") is True:
        return "ok", report
    if var and var in (report.get("stderrNames") or []):
        return "pending_credential", report
    return "failed", report


def rest_enabled(server_js: Path) -> bool:
    """The staged server's own config (beside dist/) turns its REST surface on (scaffold --rest)."""
    try:
        config = json.loads((server_js.parent.parent / CONFIG_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    rest = config.get("rest") if isinstance(config, dict) else None
    return isinstance(rest, dict) and rest.get("enabled") is True


def rest_smoke(server_js: Path, var: str | None) -> tuple[str, dict]:
    """garden#1339: a REST-enabled server is also started as its REST surface and one tool route
    is called with the bearer (rest_smoke.py: mounted, authenticated, validated; the tool never runs)."""
    env_args = ["--env", var] if var else []
    argv = [sys.executable, str(REST_SMOKE), "--timeout", str(PROBE_TIMEOUT_S), *env_args, "--",
            "node", str(server_js)]
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=PROBE_TIMEOUT_S + 30)
        report = json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError) as err:
        return "failed", {"ok": False, "error": f"rest smoke did not run: {err}"}
    if report.get("ok") is True:
        return "ok", report
    if var and var in (report.get("stderrNames") or []):
        return "pending_credential", report
    return "failed", report


# ── 0. key collision ───────────────────────────────────────────────────────────────────────

def installed_rel(npm_spec: str | None) -> Path:
    """server.js relative to ``current/`` — known before staging, so the registry check runs first."""
    if npm_spec:
        pkg = NPM_SPEC_RE.match(npm_spec).group("pkg")
        return Path("node_modules", *pkg.split("/"), "dist", "server.js")
    return Path("dist", "server.js")


def check_key(origin: str, key: str, server_js: Path, *, plan: bool = False) -> str | None:
    """Refuse when the registry holds a DIFFERENT server under ``key`` (garden#1250).

    The same key is the update only when the entry is this install (``mcp-stdio``, ``node``,
    the same staged path). Answers None when the key was checked, else why it was not: the caller
    says so, or does not save. In the install any refusal by the daemon, 404 included, is a Failure."""
    try:
        status, body = http_json("GET", f"{origin}/api/v1/mcp/servers")
    except (urllib.error.URLError, OSError):
        return f"no daemon at {origin}"
    if plan and status in (401, 403, 404):
        # The dry run holds no consent, so a daemon with auth required gives it no credential (the unit capability is armed
        # for the consented install step alone, wicked-core#2237). The plan only shows writes; the install checks the key
        # again with its capability, before staging and again before the save (wicked-crew#2201). A 404 is a daemon without
        # the list route: the plan can say so, the install refuses.
        return f"the registry gave the plan no list (HTTP {status})"
    if status >= 400:
        raise Failure(1, f"cannot read the registry to check the key {key!r} (HTTP {status}): "
                         f"{_message(body)}; nothing was installed")
    servers = body.get("servers") if isinstance(body.get("servers"), list) else []
    existing = next((s for s in servers if isinstance(s, dict) and s.get("name") == key), None)
    if existing is None:
        return None
    ours = {"kind": "mcp-stdio", "command": "node", "args": [str(server_js)]}
    if {k: existing.get(k) for k in ours} == ours:
        return None
    what = existing.get("kind") or "unknown-kind"
    where = existing.get("url") or " ".join([str(existing.get("command") or ""),
                                             *map(str, existing.get("args") or [])]).strip()
    raise Failure(1, f"the registry already holds a different server under the key {key!r} "
                     f"({what}{': ' + where if where else ''}); refusing to replace it. Pick "
                     f"another key in {CONFIG_NAME}, or remove the existing server first "
                     f"(studio MCP tools, or install.py --uninstall {key}); nothing was installed")


# ── 5. register ────────────────────────────────────────────────────────────────────────────

def register(origin: str, key: str, server_js: Path, var: str | None) -> dict:
    body: dict = {"name": key, "kind": "mcp-stdio", "command": "node", "args": [str(server_js)]}
    if var:
        body["auth"] = {"ref": f"env:{var}", "env": var}
    try:
        status, preview = http_json("POST", f"{origin}/api/v1/mcp/servers/preview", body)
    except (urllib.error.URLError, OSError):
        return {"registered": False, "reason": f"no daemon at {origin}"}
    if status == 409 and preview.get("code") == "secret_missing":
        return {"registered": False, "missing": [var], "remedy": [
            f"export {var} in the wicked-crew daemon's environment and re-run install",
            "or add the server in studio MCP tools -> Add existing with the secret, which stores "
            f"it in the OS keychain (keychain:wicked-mcp/{key})",
        ]}
    if status >= 400:
        raise Failure(1, f"the registry refused the preview (HTTP {status}): {_message(preview)}")
    preview_hash = preview.get("previewHash")
    if not isinstance(preview_hash, str):
        raise Failure(1, "the registry's preview carried no previewHash")
    try:
        status, saved = http_json("POST", f"{origin}/api/v1/mcp/servers", {"previewHash": preview_hash})
    except (urllib.error.URLError, OSError):
        return {"registered": False, "reason": f"no daemon at {origin} (lost after the preview)"}
    if status >= 400:
        raise Failure(1, f"the registry refused the save (HTTP {status}): {_message(saved)}")
    tools = preview.get("tools") if isinstance(preview.get("tools"), list) else []
    return {
        "registered": "updated" if preview.get("diff") is not None else True,
        "registry": {"server": key, "tools": len(tools), "policies": preview.get("policies")},
    }


# ── 6. CLI configs ─────────────────────────────────────────────────────────────────────────

def skip(cause: tuple[str, str], remedy: str) -> str:
    """One reason no CLI config is written, said once, then the remedy for where it is read (``ON_*``)."""
    reason, fix = cause
    return f"{SKIPPED}{reason}. {remedy.format(fix=fix)}"


def installer(argv: list[str], remedy: str):
    """Run ``wicked-installer <argv> --json`` from PATH: its envelope, or the reportable condition (a string, its
    remedy worded for the caller: ``ON_PLAN``, ``ON_INSTALL`` or ``ON_UNINSTALL``). Never ``npx -y``: a downloaded
    installer would write CLI configs the dry run could not list (garden#1540)."""
    exe = shutil.which("wicked-installer")
    if exe is None:
        return skip(NO_INSTALLER, remedy)
    try:
        done = subprocess.run([exe, *argv], capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as err:
        return skip((f"wicked-installer did not run ({err.__class__.__name__})",
                     "check that wicked-installer --version runs on this host"), remedy)
    text = f"{done.stdout}\n{done.stderr}".lower()
    if done.returncode == 2 or "unknown command" in text or "unknown verb" in text:
        try:
            envelope = json.loads(done.stdout)
        except ValueError:
            return skip(NO_VERB, remedy)
        if not isinstance(envelope, dict) or "clis" not in envelope:
            return skip(NO_VERB, remedy)
    try:
        envelope = json.loads(done.stdout)
    except ValueError:
        # Not a skip: the plan fails on it (no card opens), so the remedy names no card action.
        return (f"failed: wicked-installer exited {done.returncode} without a JSON result. Check that "
                "wicked-installer --version runs on this host, or reinstall it with npm install -g "
                "wicked-installer@latest")
    if isinstance(envelope, dict) and "clis" in envelope:
        return envelope["clis"]
    return envelope


def cli_list(raw: str) -> str:
    if raw in ("all", "none"):
        return raw
    names = [n.strip() for n in raw.split(",") if n.strip()]
    unknown = [n for n in names if n not in CLIS]
    if unknown or not names:
        raise Failure(2, f"--cli: unknown {', '.join(unknown) or '(empty)'}; use all, none or a "
                         f"comma list of {', '.join(CLIS)}")
    return ",".join(names)


# ── the flows ──────────────────────────────────────────────────────────────────────────────

def _source(server_dir: Path | None, npm_spec: str | None) -> dict:
    if npm_spec:
        return {"npm": npm_spec}
    assert server_dir is not None
    repo = os.environ.get("WICKED_REPO") or _git(server_dir, "remote", "get-url", "origin")
    return {"repo": _strip_userinfo(repo) if repo else None,
            "branch": _git(server_dir, "rev-parse", "--abbrev-ref", "HEAD"),
            "commit": _git(server_dir, "rev-parse", "HEAD"),
            "dir": str(server_dir)}


def lockfile_state(server_dir: Path | None, npm_spec: str | None) -> str | None:
    """Whether the server's dependency versions were delivered with it (``"delivered"``) or are chosen when it
    installs (``"resolved at install"``: no package-lock.json in the server dir). ``None`` for --from-npm."""
    if npm_spec or server_dir is None:
        return None
    return "delivered" if (server_dir / "package-lock.json").is_file() else "resolved at install"


def resolve_dir(next_dir: Path) -> Path:
    """Where a server delivered without a lock is copied, resolved and built: beside next/, and as transient."""
    return next_dir.with_name("resolve")


def stage(server_dir: Path | None, npm_spec: str | None, next_dir: Path) -> Path:
    """Build + copy into next/; the server.js path inside next/."""
    npm = _npm()
    if npm_spec:
        pkg = NPM_SPEC_RE.match(npm_spec).group("pkg")  # validated by the caller
        next_dir.mkdir(parents=True)
        _run([npm, "install", "--prefix", str(next_dir), "--ignore-scripts", "--no-audit",
              "--no-fund", npm_spec], next_dir, f"npm install {npm_spec}")
        server_js = next_dir / "node_modules" / Path(*pkg.split("/")) / "dist" / "server.js"
    else:
        assert server_dir is not None
        if lockfile_state(server_dir, None) == "delivered":
            build_dir = server_dir
            _run([npm, "ci", "--ignore-scripts"], build_dir, "npm ci (server dir)")
        else:
            # `npm ci` refuses a tree with no lock, and every server a container seat builds has none (the seat
            # cannot reach the registry; j6-cert, unit-convert, 2026-10-26). The lock is resolved in a throwaway
            # copy beside next/, never in the delivered tree: a lock left there would read as "delivered" on the
            # next plan, and it is a write the consent plan does not list.
            build_dir = resolve_dir(next_dir)
            shutil.copytree(server_dir, build_dir, ignore=shutil.ignore_patterns("node_modules", "dist", ".git"))
            _run([npm, "install", "--package-lock=true", "--ignore-scripts", "--no-audit", "--no-fund"], build_dir,
                 "npm install (no package-lock.json delivered)")
            if not (build_dir / "package-lock.json").is_file():
                raise Failure(1, "npm install wrote no package-lock.json, so the staged copy cannot be installed "
                                 "from a lock; nothing was installed")
        _run([npm, "run", "build"], build_dir, "npm run build")
        if not (build_dir / "dist").is_dir():
            raise Failure(1, f"npm run build left no dist/ in {server_dir}")
        next_dir.mkdir(parents=True)
        shutil.copytree(build_dir / "dist", next_dir / "dist")
        for name in STAGE_FILES:
            if (build_dir / name).is_file():
                shutil.copy2(build_dir / name, next_dir / name)
        if not (next_dir / "package-lock.json").is_file():
            raise Failure(1, f"{server_dir} has no package-lock.json (npm ci needs it)")
        _run([npm, "ci", "--omit=dev", "--ignore-scripts"], next_dir, "npm ci --omit=dev (staged copy)")
        server_js = next_dir / "dist" / "server.js"
    if not server_js.is_file():
        raise Failure(1, f"the staged server has no {server_js.relative_to(next_dir)}")
    return server_js


def swap(key_root: Path) -> None:
    current, previous, nxt = key_root / "current", key_root / "previous", key_root / "next"
    if current.exists():
        if previous.exists():
            shutil.rmtree(previous)
        current.rename(previous)
    nxt.rename(current)


def do_install(args) -> tuple[int, dict]:
    if args.from_npm and not NPM_SPEC_RE.match(args.from_npm):
        raise Failure(2, f"--from-npm {args.from_npm!r}: use <pkg>@<version>")
    server_dir, config = locate(args)
    key = config.get("key") or args.key
    if not key:
        raise Failure(2, "no server key: pass --dir/--from-run (the config's key) or --key with --from-npm")
    if args.key and args.key != key:
        raise Failure(2, f"--key {args.key} does not match the config's key {key}")
    if not NAME_RE.match(key):
        raise Failure(2, f"invalid server key {key!r}")
    if server_dir is None and not args.from_npm:
        raise Failure(2, "pass --from-run or --dir <server dir> (or --from-npm with --key)")
    clis = cli_list(args.cli)
    version = config.get("version")
    if args.from_npm:
        version = NPM_SPEC_RE.match(args.from_npm).group("version")
    var = None if credential_free(config) else env_name_for(key)
    root = install_root(args.install_root)
    key_root = root / key
    next_dir = key_root / "next"
    origin = crew_origin(args.crew_url)
    check_key(origin, key, key_root / "current" / installed_rel(args.from_npm))
    for stale in (next_dir, resolve_dir(next_dir)):  # a half-staged copy from an interrupted run
        if stale.is_symlink():
            stale.unlink()
        elif stale.exists():
            shutil.rmtree(stale)
    key_root.mkdir(parents=True, exist_ok=True)

    lock = lockfile_state(server_dir, args.from_npm)  # before staging: an `npm install` there writes one
    try:
        staged_js = stage(server_dir if not args.from_npm else None, args.from_npm, next_dir)
        smoke_state, probe_report = smoke(staged_js, var)
        if smoke_state == "failed":
            raise Failure(1, f"the staged server failed its smoke: {probe_report.get('error')}")
        rest_state, rest_report = None, None
        if rest_enabled(staged_js):
            if smoke_state == "pending_credential":  # it cannot start without the secret either way
                rest_state, rest_report = "pending_credential", {"ok": False, "skipped": "the stdio smoke is pending its credential"}
            else:
                rest_state, rest_report = rest_smoke(staged_js, var)
            if rest_state == "failed":
                raise Failure(1, f"the staged server's REST surface failed its smoke: {rest_report.get('error')}")
    except Failure:
        shutil.rmtree(next_dir, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(resolve_dir(next_dir), ignore_errors=True)
    swap(key_root)
    current_js = key_root / "current" / staged_js.relative_to(next_dir)

    record = {"key": key, "version": version, "source": _source(server_dir, args.from_npm),
              **({"lockfile": lock} if lock else {}),
              "command": "node", "args": [str(current_js)], "envNames": [var] if var else [],
              "installedAt": _now()}
    code = 0
    try:
        # Again right before the save: the key may have been claimed while this staged, or the
        # first check found no daemon to ask (the registry has no conditional save to lean on).
        # A key that cannot be checked now is not saved: the save could replace another server.
        unchecked = check_key(origin, key, current_js)
        reg = {"registered": False, "reason": unchecked} if unchecked else register(origin, key, current_js, var)
    except Failure as err:
        reg = {"registered": False, "error": str(err)}
        code = 1
    record["registered"] = reg.pop("registered")
    record["smoke"] = smoke_state
    if rest_state is not None:
        record["restSmoke"] = rest_state
    (key_root / "installed.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    out = {**record, **reg, "probe": probe_report, **({"restProbe": rest_report} if rest_report else {})}
    out.setdefault("registry", None)
    upsert = ["mcp", "upsert", key, "--command", "node", "--arg", str(current_js), "--cli", clis, "--json"]
    out["target"] = args.target
    if clis == "none":
        out["clis"] = "skipped: --cli none"
    elif args.no_cli:
        out["clis"] = (f"{SKIPPED}the approved install plan listed no CLI config (wicked-installer could not be "
                       "asked when it was planned). To add the server to the CLIs: start the run again once "
                       "wicked-installer --version runs on this host (npm install -g wicked-installer@latest)")
        if args.target == "operator":
            out["operatorClis"] = out["clis"]
    else:
        out["clis"] = installer([*upsert, *worker_home_args()], ON_INSTALL)
        if args.target == "operator":
            out["operatorClis"] = installer(upsert, ON_INSTALL)
    return code, out


def _cli_rows(envelope, clis: str, root: Path, writes: list, skipped: list) -> None:
    """Split one installer dry-run envelope into planned writes and skipped CLIs. An installer that cannot plan
    (not on PATH, too old, did not run) skips every requested CLI with its remedy: the install skips them the
    same way, so the consent card still opens and lists exactly what the install writes (garden#1540)."""
    if isinstance(envelope, str) and envelope.startswith(SKIPPED):
        why = envelope[len(SKIPPED):]
        for cli in CLIS if clis == "all" else clis.split(","):
            if not any(s["cli"] == cli and s["why"] == why for s in skipped):
                skipped.append({"cli": cli, "why": why})
        return
    if not isinstance(envelope, list):
        raise Failure(1, f"cannot plan the CLI configs: {envelope}")
    for row in envelope:
        if not isinstance(row, dict):
            continue
        cli, result, target = row.get("cli"), row.get("result"), row.get("target")
        if result == "planned" and isinstance(target, str):
            what = f"{cli} MCP config" + (" (codex mcp add)" if cli == "codex" else "")
            writes.append({"path": os.path.abspath(os.path.expanduser(target)), "what": what,
                           "cli": cli, "operator_owned": operator_owned(target, root)})
        else:
            why = str(result or "unknown")
            if row.get("detail") and result not in ("unsupported",):
                why = f"{why}: {row['detail']}"
            if not any(s["cli"] == cli and s["why"] == why for s in skipped):
                skipped.append({"cli": cli, "why": why})


def do_plan(args) -> dict:
    """``--dry-run``: what each target would write, from the installer's own dry run. Writes
    nothing; the registry is only READ (the same key check the install runs first)."""
    if args.from_npm and not NPM_SPEC_RE.match(args.from_npm):
        raise Failure(2, f"--from-npm {args.from_npm!r}: use <pkg>@<version>")
    server_dir, config = locate(args)
    key = config.get("key") or args.key
    if not key or not NAME_RE.match(key):
        raise Failure(2, f"invalid or missing server key {key!r}")
    if server_dir is None and not args.from_npm:
        raise Failure(2, "pass --from-run or --dir <server dir> (or --from-npm with --key)")
    clis = cli_list(args.cli)
    root = install_root(args.install_root)
    origin = crew_origin(args.crew_url)
    current_js = root / key / "current" / installed_rel(args.from_npm)
    unchecked = check_key(origin, key, current_js, plan=True)
    key_root = root / key
    base = [{"path": str(key_root / "current"), "what": "install root",
             "operator_owned": operator_owned(str(key_root), root)}]
    if (key_root / "current").exists():
        base.append({"path": str(key_root / "previous"), "what": "the copy installed now, kept for a roll-back",
                     "operator_owned": operator_owned(str(key_root), root)})
    base += [{"path": str(key_root / "installed.json"), "what": "the install record",
              "operator_owned": operator_owned(str(key_root), root)},
             {"path": f"{origin}/api/v1/mcp/servers/{key}", "what": "wicked-crew MCP tools registry entry" + (
                 f" (NOT CHECKED whether another server already uses the key {key}: {unchecked}; "
                 "the install checks before it writes)" if unchecked else ""),
              "operator_owned": False}]
    skipped: list = []
    worker_writes = list(base)
    operator_writes = list(base)
    suffix = ""
    if clis != "none":
        upsert = ["mcp", "upsert", key, "--command", "node", "--arg", str(current_js), "--cli", clis,
                  "--dry-run", "--json"]
        worker_plan = installer([*upsert, *worker_home_args()], ON_PLAN)
        _cli_rows(worker_plan, clis, root, worker_writes, skipped)
        operator_writes = list(worker_writes)
        operator_plan = installer(upsert, ON_PLAN)
        _cli_rows(operator_plan, clis, root, operator_writes, skipped)
        if any(isinstance(e, str) and e.startswith(SKIPPED) for e in (worker_plan, operator_plan)):
            suffix = NO_CLI
    lock = lockfile_state(server_dir, args.from_npm)
    return {"dry_run": True, "key": key, "key_check": "not_checked" if unchecked else "checked",
            **({"lockfile": lock} if lock else {}), "choices": [
        {"id": f"worker{suffix}", "label": CHOICE_LABELS["worker"], "default": True, "writes": worker_writes},
        {"id": f"operator{suffix}", "label": CHOICE_LABELS["operator"], "writes": operator_writes}],
        "skipped": skipped}


def do_uninstall(args) -> tuple[int, dict]:
    key = args.uninstall
    if not NAME_RE.match(key):
        raise Failure(2, f"invalid server key {key!r}")
    clis = cli_list(args.cli)
    origin = crew_origin(args.crew_url)
    out: dict = {"key": key, "uninstalled": True}
    try:
        status, body = http_json("DELETE", f"{origin}/api/v1/mcp/servers/{urllib.parse.quote(key)}")
        if status == 404:
            out["registered"] = "absent"
        elif status >= 400:
            # Keep everything local so a re-run can finish the job once the daemon agrees.
            raise Failure(1, f"the registry refused the delete (HTTP {status}): {_message(body)}; "
                             "nothing was removed")
        else:
            out["registered"] = "removed"
    except (urllib.error.URLError, OSError):
        out["registered"] = False
        out["reason"] = f"no daemon at {origin}"
    out["target"] = args.target
    if clis == "none":
        out["clis"] = "skipped: --cli none"
    else:
        out["clis"] = installer(["mcp", "remove", key, "--json", *worker_home_args()], ON_UNINSTALL)
        if args.target == "operator":
            out["operatorClis"] = installer(["mcp", "remove", key, "--json"], ON_UNINSTALL)
    key_root = install_root(args.install_root) / key
    out["removed"] = str(key_root) if key_root.exists() else None
    if key_root.exists():
        shutil.rmtree(key_root)
    return 0, out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--from-run", action="store_true",
                       help=f"find the one {CONFIG_NAME} in the run's worktree (the cwd, or $WICKED_TREE when it names a directory)")
    where.add_argument("--dir", type=Path, help="the server directory")
    where.add_argument("--uninstall", metavar="KEY", help="unregister and remove an installed server")
    parser.add_argument("--key", help="the server key (must equal the config's key)")
    parser.add_argument("--from-npm", metavar="PKG@VERSION", help="install a published package instead")
    parser.add_argument("--cli", default="all", help="all | none | " + ",".join(CLIS))
    parser.add_argument("--crew-url", help="the wicked-crew origin (default $WICKED_CREW_URL; no port is assumed)")
    parser.add_argument("--target", choices=[*TARGETS, *(t + NO_CLI for t in TARGETS)], default="worker",
                        help="worker (default): program-owned places only; operator: also your own CLI configs; "
                             f"a {NO_CLI} choice (from a plan that listed no CLI config) writes none")
    parser.add_argument("--dry-run", action="store_true",
                        help="write nothing; print the plan (each target's exact write list) as one JSON line")
    parser.add_argument("--install-root", type=Path, help="default $WICKED_MCP_INSTALL_ROOT, else $WICKED_HOME/mcp-servers, else ~/.wicked/mcp-servers")
    parser.add_argument("--json", action="store_true", help="print the record as one compact JSON line")
    args = parser.parse_args(argv)
    args.no_cli = args.target.endswith(NO_CLI)
    args.target = args.target.removesuffix(NO_CLI)
    if args.dry_run:
        if args.uninstall:
            print(json.dumps({"ok": False, "error": "--dry-run plans an install, not --uninstall"}))
            return 2
        try:
            print(json.dumps(do_plan(args)))
            return 0
        except Failure as err:
            sys.stderr.write(f"install.py --dry-run: {err}\n")
            return err.code
    try:
        code, out = do_uninstall(args) if args.uninstall else do_install(args)
    except Failure as err:
        code, out = err.code, {"ok": False, "error": str(err)}
    else:
        out = {"ok": code == 0, **out}
    print(json.dumps(out) if args.json else json.dumps(out, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
