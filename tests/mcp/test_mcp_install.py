"""The `install` action (scripts/mcp/install.py): install or update a built MCP server for
running, idempotent by key. DES-mcp-server-workflow rev 2 §4b.

No network: a stub `npm` on PATH "builds" by writing dist/server.js (the real zero-dependency
Node template, so the smoke probe is real), a stub `wicked-installer` records its argv and
prints the envelope, and a local http.server plays the daemon's registry routes.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from daemon_fixture import FakeDaemon, closed_origin

pytestmark = [
    pytest.mark.skipif(sys.platform == "win32", reason="stub executables are POSIX scripts"),
    pytest.mark.skipif(shutil.which("node") is None, reason="needs node for the smoke probe"),
]

REPO = Path(__file__).resolve().parent.parent.parent
INSTALL = REPO / "scripts" / "mcp" / "install.py"
NODE_TEMPLATE = REPO / "skills" / "mcp-scaffold" / "assets" / "node" / "server.mjs"
PREVIEW = "/api/v1/mcp/servers/preview"
SAVE = "/api/v1/mcp/servers"
VAR = "ACME_NOTES_TOKEN"

BROKEN_SERVER = "process.stderr.write('boom: cannot load the thing\\n'); process.exit(3);\n"
NEEDS_TOKEN = ("if (!process.env.ACME_NOTES_TOKEN) {\n"
               "  process.stderr.write('ACME_NOTES_TOKEN is not set\\n'); process.exit(1);\n}\n")

STUB_NPM = textwrap.dedent('''\
    #!PYTHON
    import json, os, shutil, sys
    with open(os.environ["STUB_LOG"], "a") as fh:
        fh.write(json.dumps({"tool": "npm", "argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
    if sys.argv[1:3] == ["run", "build"]:
        os.makedirs("dist", exist_ok=True)
        shutil.copyfile(os.environ["STUB_SERVER_SOURCE"], os.path.join("dist", "server.js"))
    elif sys.argv[1:2] == ["ci"] and (os.environ.get("STUB_NPM_CI_FAIL") or not os.path.isfile("package-lock.json")):
        # npm 11's own refusal, as it prints it (j6-cert, 2026-10-27).
        sys.stderr.write("npm error code EUSAGE\\nnpm error\\nnpm error The `npm ci` command can only install with an "
                         "existing package-lock.json or\\nnpm error npm-shrinkwrap.json with lockfileVersion >= 1.\\n"
                         "npm error\\nnpm error Run \\"npm help ci\\" for more info\\n"
                         "npm error A complete log of this run can be found in: /tmp/x-debug-0.log\\n")
        sys.exit(1)
    elif sys.argv[1:2] == ["install"] and "--prefix" not in sys.argv and not os.environ.get("STUB_NPM_NO_LOCK"):
        with open("package-lock.json", "w") as fh:
            fh.write('{"lockfileVersion": 3, "resolvedBy": "stub"}')
    ''')
STUB_INSTALLER = textwrap.dedent('''\
    #!PYTHON
    import json, os, sys
    with open(os.environ["STUB_LOG"], "a") as fh:
        fh.write(json.dumps({"tool": "wicked-installer", "argv": sys.argv[1:]}) + "\\n")
    if os.environ.get("STUB_INSTALLER_MODE") == "noverb":
        sys.stderr.write("wicked-installer: unknown command 'mcp'\\n")
        sys.exit(2)
    verb, key = sys.argv[2], sys.argv[3]
    argv = sys.argv[1:]
    def home(flag, default):
        return argv[argv.index(flag) + 1] if flag in argv else os.path.expanduser(default)
    result = "planned" if "--dry-run" in argv else "written"
    print(json.dumps({"verb": verb, "key": key, "clis": [
        {"cli": "claude", "result": result,
         "target": os.path.join(home("--claude-home", "~"), ".claude.json"), "detail": None},
        {"cli": "codex", "result": result,
         "target": os.path.join(home("--codex-home", "~/.codex"), "config.toml"), "detail": None},
        {"cli": "pi", "result": "unsupported", "target": home("--pi-home", "~/.pi/agent"),
         "detail": "unsupported: no MCP target"}]}))
    ''')


def _stub(path: Path, text: str) -> None:
    path.write_text(text.replace("PYTHON", sys.executable), encoding="utf-8")
    path.chmod(0o755)


@pytest.fixture
def rig(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _stub(bin_dir / "npm", STUB_NPM)
    _stub(bin_dir / "wicked-installer", STUB_INSTALLER)
    tree = tmp_path / "tree"
    srv = tree / "servers" / "acme"
    srv.mkdir(parents=True)
    (srv / "mcp-server.config.json").write_text(json.dumps(
        {"key": "acme-notes", "version": "0.1.0", "transport": "stdio",
         "baseUrl": "https://api.example.com"}), encoding="utf-8")
    (srv / "package.json").write_text('{"name": "acme-notes", "version": "0.1.0"}', encoding="utf-8")
    (srv / "package-lock.json").write_text('{"lockfileVersion": 3}', encoding="utf-8")
    (srv / "tools.json").write_text('{"tools": []}', encoding="utf-8")
    source = tmp_path / "server-source.js"
    source.write_text(NODE_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    log = tmp_path / "stub.log"
    log.write_text("", encoding="utf-8")
    env = {k: v for k, v in os.environ.items()
           if k not in ("WICKED_CREW_URL", "WICKED_REPO", "WICKED_WORKER_HOME", "WICKED_MCP_TOKEN", VAR)}
    # A temp HOME: the worker target must never name a path outside it (core#820).
    (tmp_path / "home").mkdir()
    env.update({"HOME": str(tmp_path / "home"), "PATH": f"{bin_dir}{os.pathsep}{env.get('PATH', '')}", "STUB_LOG": str(log),
                "STUB_SERVER_SOURCE": str(source), "WICKED_TREE": str(tree),
                "WICKED_MCP_INSTALL_ROOT": str(tmp_path / "root")})

    class Rig:
        pass
    r = Rig()
    r.tmp, r.tree, r.srv, r.source, r.env = tmp_path, tree, srv, source, env
    r.home = tmp_path / "home"
    r.worker_args = ["--claude-home", str(r.home / ".wicked-worker" / "claude"),
                     "--codex-home", str(r.home / ".wicked-worker" / "codex"),
                     "--opencode-home", str(r.home / ".wicked-worker" / "opencode" / "config" / "opencode"),
                     "--pi-home", str(r.home / ".wicked-worker" / "pi"),
                     "--gemini-home", str(r.home / ".wicked-worker" / "agy")]
    r.root = tmp_path / "root" / "acme-notes"

    def run(*args: str, **extra_env: str):
        done = subprocess.run([sys.executable, str(INSTALL), *args], capture_output=True,
                              text=True, timeout=180, env={**env, **extra_env}, cwd=tree)
        try:
            out = json.loads(done.stdout)
        except ValueError:
            out = {"_stdout": done.stdout, "_stderr": done.stderr}
        return done.returncode, out

    def calls(tool: str):
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()
                if json.loads(line)["tool"] == tool]
    r.run, r.calls = run, calls
    return r


def _registry(daemon: FakeDaemon, diff=None, servers=None):
    daemon.routes[("GET", SAVE)] = (200, {"servers": servers or [], "discovered": []})
    daemon.routes[("POST", PREVIEW)] = (200, {"previewHash": "ph-1", "diff": diff, "policies": {"read": "allow"},
                                              "tools": [{"name": "echo"}, {"name": "counter_increment"}]})
    daemon.routes[("POST", SAVE)] = (200, {"name": "acme-notes"})


def test_first_install_stages_registers_writes_clis_and_records(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 0, out
    current_js = rig.root / "current" / "dist" / "server.js"
    assert current_js.is_file() and not (rig.root / "next").exists()
    assert out["smoke"] == "ok" and out["probe"]["ok"] is True
    assert out["registered"] is True
    assert out["registry"] == {"server": "acme-notes", "tools": 2, "policies": {"read": "allow"}}
    assert out["command"] == "node" and out["args"] == [str(current_js)]
    assert out["envNames"] == [VAR]
    listed, relisted, preview, save = daemon.requests
    assert (listed["method"], listed["path"]) == ("GET", SAVE), "the key is checked before staging"
    assert (relisted["method"], relisted["path"]) == ("GET", SAVE), "and again before the save"
    assert preview["path"] == PREVIEW and preview["body"] == {
        "name": "acme-notes", "kind": "mcp-stdio", "command": "node", "args": [str(current_js)],
        "auth": {"ref": f"env:{VAR}", "env": VAR}}
    assert save["path"] == SAVE and save["body"] == {"previewHash": "ph-1"}
    (inst,) = rig.calls("wicked-installer")
    assert inst["argv"] == ["mcp", "upsert", "acme-notes", "--command", "node", "--arg",
                            str(current_js), "--cli", "all", "--json", *rig.worker_args], \
        "the default target registers in the worker homes only (core#820)"
    assert out["target"] == "worker" and "operatorClis" not in out
    assert out["clis"][0]["result"] == "written"
    npm = [c["argv"] for c in rig.calls("npm")]
    assert npm == [["ci", "--ignore-scripts"], ["run", "build"], ["ci", "--omit=dev", "--ignore-scripts"]]
    assert out["lockfile"] == "delivered"
    record = json.loads((rig.root / "installed.json").read_text(encoding="utf-8"))
    assert record["key"] == "acme-notes" and record["version"] == "0.1.0"
    assert record["source"]["dir"] == str(rig.srv)
    assert record["registered"] is True and record["smoke"] == "ok"
    for f in ("package.json", "package-lock.json", "tools.json", "mcp-server.config.json"):
        assert (rig.root / "current" / f).is_file()


def test_every_registry_call_presents_its_unit_capability_and_sends_no_bearer(rig):
    """wicked-crew#2169: the daemon identifies the consented step by its unit capability; no Authorization is sent."""
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, WICKED_MCP_TOKEN="wmt_0123456789abcdef")
    assert code == 0, out
    assert len(daemon.requests) == 4
    for req in daemon.requests:
        h = req["headers"]
        assert h["x-wicked-unit-token"] == "wmt_0123456789abcdef"
        assert "authorization" not in h


def test_the_unit_capability_reaches_no_child_process(rig):
    """An `npm run build` of the server being installed must not inherit the unit's capability."""
    (rig.tmp / "bin" / "npm").write_text((rig.tmp / "bin" / "npm").read_text(encoding="utf-8").replace(
        'with open(os.environ["STUB_LOG"], "a") as fh:',
        'if os.environ.get("WICKED_MCP_TOKEN"):\n    sys.exit(77)\nwith open(os.environ["STUB_LOG"], "a") as fh:', 1), encoding="utf-8")
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, WICKED_MCP_TOKEN="wmt_0123456789abcdef")
    assert code == 0, out


def test_a_hand_install_sends_no_unit_capability(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
    assert code == 0, out
    assert not [h for r in daemon.requests for h in r["headers"] if h.startswith("x-wicked-")]


@pytest.mark.parametrize("auth", [{}, {"auth": None}, {"auth": {"scheme": "none"}}], ids=["absent", "null", "none"])
def test_a_credential_free_server_registers_with_no_secret_variable(rig, auth):
    # A local-computation server (no upstream: its config names neither auth nor baseUrl) has nothing to
    # authenticate to. It registered as pending "UNIT_CONVERT_TOKEN missing" and never reached the registry
    # (j6-cert, unit-convert, 2026-10-26): it now smokes and registers with no secret variable. The second run of
    # the same workflow wrote `"auth": {"scheme": "none"}`, so every spelling of "no scheme" counts.
    (rig.srv / "mcp-server.config.json").write_text(json.dumps(
        {"key": "acme-notes", "version": "0.1.0", "transport": "stdio", "rateLimitPerMin": 600, **auth}),
        encoding="utf-8")
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
    assert code == 0, out
    current_js = rig.root / "current" / "dist" / "server.js"
    assert out["smoke"] == "ok" and out["registered"] is True and out["envNames"] == []
    (preview,) = [r for r in daemon.requests if r["path"] == PREVIEW]
    assert preview["body"] == {"name": "acme-notes", "kind": "mcp-stdio", "command": "node", "args": [str(current_js)]}


def test_second_install_updates_in_place(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        (rig.srv / "tools.json").write_text('{"tools": [], "v": 2}', encoding="utf-8")
        _registry(daemon, diff={"registered": [], "gone": []})
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 0, out
    assert out["registered"] == "updated"
    assert json.loads((rig.root / "previous" / "tools.json").read_text(encoding="utf-8")) == {"tools": []}
    assert json.loads((rig.root / "current" / "tools.json").read_text(encoding="utf-8"))["v"] == 2
    first, second = rig.calls("wicked-installer")
    assert first["argv"] == second["argv"], "the CLI entry never changes on an update"
    posts = [r for r in daemon.requests if r["method"] == "POST"]
    assert posts[0]["body"]["args"] == posts[2]["body"]["args"]


def test_secret_missing_is_disclosed_not_failed(rig):
    with FakeDaemon() as daemon:
        daemon.routes[("GET", SAVE)] = (200, {"servers": [], "discovered": []})
        daemon.routes[("POST", PREVIEW)] = (409, {"code": "secret_missing", "message": "env ref unresolved"})
        code, out = rig.run("--dir", str(rig.srv), "--crew-url", daemon.origin, "--json")

    assert code == 0, out
    assert out["registered"] is False and out["missing"] == [VAR]
    assert len(out["remedy"]) == 2
    assert VAR in out["remedy"][0] and "Add existing" in out["remedy"][1]
    assert [r["path"] for r in daemon.requests if r["method"] == "POST"] == [PREVIEW], "nothing is saved"
    assert (rig.root / "current" / "dist" / "server.js").is_file()


def test_no_daemon_is_disclosed_not_failed(rig):
    origin = closed_origin()
    code, out = rig.run("--from-run", "--crew-url", origin)

    assert code == 0, out
    assert out["registered"] is False and out["reason"] == f"no daemon at {origin}"
    assert json.loads((rig.root / "installed.json").read_text(encoding="utf-8"))["registered"] is False


def test_a_missing_credential_at_smoke_is_pending_not_failed(rig):
    body = NODE_TEMPLATE.read_text(encoding="utf-8")
    if body.startswith("#!"):
        body = body.split("\n", 1)[1]  # the guard goes first; a shebang may only be line 1
    rig.source.write_text(NEEDS_TOKEN + body, encoding="utf-8")
    code, out = rig.run("--from-run", "--crew-url", closed_origin())

    assert code == 0, out
    assert out["smoke"] == "pending_credential"
    assert (rig.root / "current" / "dist" / "server.js").is_file()


def test_a_probe_failure_exits_1_and_leaves_current_untouched(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        before = (rig.root / "current" / "dist" / "server.js").read_text(encoding="utf-8")
        rig.source.write_text(BROKEN_SERVER, encoding="utf-8")
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 1 and out["ok"] is False and "smoke" in out["error"]
    assert (rig.root / "current" / "dist" / "server.js").read_text(encoding="utf-8") == before
    assert not (rig.root / "next").exists() and not (rig.root / "previous").exists()
    assert len([r for r in daemon.requests if r["method"] == "POST"]) == 2, \
        "the failed install never reached the registry"


def test_an_installer_without_the_verb_is_skipped(rig):
    code, out = rig.run("--from-run", "--crew-url", closed_origin(), STUB_INSTALLER_MODE="noverb")

    assert code == 0, out
    assert out["clis"].startswith("skipped: the installed wicked-installer is too old")
    assert "npm install -g wicked-installer@latest" in out["clis"]


def test_registry_refusal_exits_1_with_the_daemons_message(rig):
    with FakeDaemon() as daemon:
        daemon.routes[("GET", SAVE)] = (200, {"servers": [], "discovered": []})
        daemon.routes[("POST", PREVIEW)] = (400, {"error": "args[0] must be absolute"})
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, "--cli", "none")

    assert code == 1
    assert "args[0] must be absolute" in out["error"]
    assert out["clis"] == "skipped: --cli none"


def test_uninstall_deletes_the_registration_clis_and_root(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        daemon.routes[("DELETE", "/api/v1/mcp/servers/acme-notes")] = (200, {"ok": True})
        code, out = rig.run("--uninstall", "acme-notes", "--crew-url", daemon.origin)

    assert code == 0, out
    assert out["registered"] == "removed" and out["uninstalled"] is True
    assert daemon.requests[-1]["method"] == "DELETE"
    assert rig.calls("wicked-installer")[-1]["argv"] == ["mcp", "remove", "acme-notes", "--json",
                                                         *rig.worker_args]
    assert not rig.root.exists()


def test_two_configs_in_the_tree_exit_2_naming_both(rig):
    other = rig.tree / "other"
    other.mkdir()
    (other / "mcp-server.config.json").write_text('{"key": "other"}', encoding="utf-8")
    (rig.tree / "node_modules" / "x").mkdir(parents=True)
    (rig.tree / "node_modules" / "x" / "mcp-server.config.json").write_text('{"key": "nm"}', encoding="utf-8")
    code, out = rig.run("--from-run", "--crew-url", closed_origin())

    assert code == 2
    assert str(rig.srv / "mcp-server.config.json") in out["error"]
    assert str(other / "mcp-server.config.json") in out["error"]
    assert "node_modules" not in out["error"] and "--dir" in out["error"]


def _git(repo: Path, *argv: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *argv],
                   check=True, capture_output=True, timeout=60)


def _server(rig, where: Path, key: str) -> Path:
    where.mkdir(parents=True, exist_ok=True)
    for name in ("package.json", "package-lock.json", "tools.json"):
        shutil.copyfile(rig.srv / name, where / name)
    (where / "mcp-server.config.json").write_text(json.dumps(
        {"key": key, "version": "0.1.0", "transport": "stdio", "baseUrl": "https://api.example.com"}),
        encoding="utf-8")
    return where


@pytest.fixture
def repo(rig):
    """garden#1678: a repo whose base commit (main) already holds two servers, the root and giphy/, with the
    run's worktree branch cut from it."""
    root = rig.tmp / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _server(rig, root, "root-srv")
    _server(rig, root / "giphy", "giphy")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "checkout", "-q", "-b", "wicked/run")
    return root


def _plan_from_run(rig, root: Path, base: str | None = None, path: str | None = None):
    """``install.py --from-run`` as the engine's install Tool phase runs it: in the worktree, with the worktree's
    tree id and the run's recorded base (``WICKED_RUN_BASE``) when ``base`` is given."""
    env = {**rig.env, "WICKED_TREE": "0" * 40}
    if base is not None:
        env["WICKED_RUN_BASE"] = base
    if path is not None:
        env["PATH"] = path
    return subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json",
                           "--crew-url", "http://127.0.0.1:1"], capture_output=True, text=True, timeout=120,
                          env=env, cwd=root)


def test_from_run_picks_the_config_the_runs_diff_added_in_a_repo_with_servers(rig, repo):
    _server(rig, repo / "notes", "notes-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add notes")

    done = _plan_from_run(rig, repo, _rev(repo, "main"))

    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["key"] == "notes-srv"


def test_from_run_with_one_config_in_the_tree_is_unchanged(rig):
    done = _plan_from_run(rig, rig.tree)

    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["key"] == "acme-notes"


def test_from_run_refuses_when_the_diff_touched_two_configs_naming_them(rig, repo):
    _server(rig, repo / "notes", "notes-srv")
    _server(rig, repo / "docs", "docs-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add two")

    done = _plan_from_run(rig, repo, _rev(repo, "main"))

    assert done.returncode == 2, done.stdout + done.stderr
    error = done.stdout + done.stderr
    assert str(repo / "notes" / "mcp-server.config.json") in error
    assert str(repo / "docs" / "mcp-server.config.json") in error
    assert str(repo / "giphy") not in error and "--dir" in error


def test_from_run_refuses_when_the_diff_touched_no_config(rig, repo):
    (repo / "README.md").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "docs only")

    done = _plan_from_run(rig, repo, _rev(repo, "main"))

    assert done.returncode == 2, done.stdout + done.stderr
    error = done.stdout + done.stderr
    assert "touched 0" in error and "--dir" in error
    assert str(repo / "mcp-server.config.json") in error
    assert str(repo / "giphy" / "mcp-server.config.json") in error


@pytest.mark.parametrize("stage", ["untracked", "staged", "unstaged"])
def test_from_run_picks_a_config_the_run_has_not_committed_yet(rig, repo, stage):
    # The run's changes may be uncommitted: HEAD is itself a valid base (garden#1678).
    if stage == "unstaged":
        cfg = repo / "giphy" / "mcp-server.config.json"
        cfg.write_text(json.dumps({"key": "giphy-v2", "version": "0.2.0", "transport": "stdio",
                                   "baseUrl": "https://api.example.com"}), encoding="utf-8")
        expected = "giphy-v2"
    else:
        _server(rig, repo / "notes", "notes-srv")
        expected = "notes-srv"
        if stage == "staged":
            _git(repo, "add", "-A")

    done = _plan_from_run(rig, repo, _rev(repo, "main"))

    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["key"] == expected


def test_source_provenance_is_git_s_own_value_without_its_newline(rig, repo, monkeypatch):
    # #1680 R-A: the new selection helper must not replace the one _source() records provenance with.
    import importlib.util
    monkeypatch.delenv("WICKED_REPO", raising=False)
    spec = importlib.util.spec_from_file_location("mcp_install_under_test", INSTALL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True, timeout=60).stdout.strip()
    src = mod._source(repo, None)
    assert src["commit"] == head
    assert src["branch"] == "wicked/run"
    assert src["repo"] is None


def test_from_run_refuses_when_git_cannot_list_the_diff(rig, repo):
    # #1680 R-A: a failed `git diff` must not leave only the untracked config visible and pick it.
    cfg = repo / "giphy" / "mcp-server.config.json"
    cfg.write_text(json.dumps({"key": "giphy-v2", "version": "0.2.0", "transport": "stdio",
                               "baseUrl": "https://api.example.com"}), encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "edit giphy")
    _server(rig, repo / "notes", "notes-srv")
    stub = rig.tmp / "failing-git"
    stub.mkdir()
    _stub(stub / "git", "#!/bin/sh\ncase \" $* \" in *\" diff \"*) exit 1;; esac\n"
                        f"exec {shutil.which('git')} \"$@\"\n")
    done = _plan_from_run(rig, repo, _rev(repo, "main"), f"{stub}{os.pathsep}{rig.env['PATH']}")
    assert done.returncode == 2, done.stdout + done.stderr
    error = done.stdout + done.stderr
    assert str(repo / "notes" / "mcp-server.config.json") in error
    assert str(repo / "giphy" / "mcp-server.config.json") in error


def test_from_run_picks_the_added_config_when_diff_relative_is_set_in_a_subdirectory_tree(rig, tmp_path):
    # #1680 R-A: `diff.relative=true` must not turn repo paths into tree paths.
    root = tmp_path / "rel"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _server(rig, root / "servers" / "a", "a-srv")
    _server(rig, root / "servers" / "b", "b-srv")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "config", "diff.relative", "true")
    _git(root, "checkout", "-q", "-b", "wicked/run")
    _server(rig, root / "servers" / "c", "c-srv")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "add c")

    done = _plan_from_run(rig, root / "servers", _rev(root, "main"))

    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["key"] == "c-srv"


def test_from_run_uses_the_run_s_branch_point_when_origin_main_is_behind_local_main(rig, repo):
    # #1680 R-A: a stale origin/main must not pull local main's own unpushed server into the run's diff.
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "main")
    _server(rig, repo / "docs", "docs-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "local main adds docs")
    _git(repo, "checkout", "-q", "-b", "wicked/run2")
    _server(rig, repo / "notes", "notes-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "run adds notes")

    done = _plan_from_run(rig, repo, _rev(repo, "main"))

    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["key"] == "notes-srv"


def test_from_run_refuses_when_a_merge_base_fails(rig, repo):
    # #1680 R-B: a failed merge-base must refuse, never fall back to a base whose diff holds a server added before
    # the run. Here the run changed only README, and git fails the recorded base's ancestry check.
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "main")
    _server(rig, repo / "docs", "docs-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "local main adds docs")
    _git(repo, "checkout", "-q", "-b", "wicked/run2")
    (repo / "README.md").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "run changes README only")
    stub = rig.tmp / "merge-base-fails"
    stub.mkdir()
    _stub(stub / "git", "#!/bin/sh\ncase \" $* \" in *\" merge-base \"*) exit 128;; esac\n"
                        f"exec {shutil.which('git')} \"$@\"\n")
    done = _plan_from_run(rig, repo, _rev(repo, "main"), f"{stub}{os.pathsep}{rig.env['PATH']}")
    assert done.returncode == 2, done.stdout + done.stderr
    error = done.stdout + done.stderr
    assert "merge-base --is-ancestor" in error and "--dir" in error
    assert str(repo / "docs" / "mcp-server.config.json") in error


def test_from_run_refuses_when_the_run_added_only_a_link_to_a_config(rig, repo):
    # #1680 R-B: a changed symlink is not the config it points at; adding only such a link touched no config.
    (repo / "alias.json").symlink_to(Path("giphy") / "mcp-server.config.json")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add a link to giphy's config")

    done = _plan_from_run(rig, repo, _rev(repo, "main"))

    assert done.returncode == 2, done.stdout + done.stderr
    error = done.stdout + done.stderr
    assert "touched 0" in error and "--dir" in error


def _rev(repo: Path, ref: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True, check=True,
                          timeout=60).stdout.strip()


def test_from_run_diffs_against_the_base_the_engine_recorded_with_main_absent_and_origin_main_stale(rig, repo):
    # #1680 R-B round 2: refs only guess the branch point. With local main gone and origin/main behind the commit
    # the run was cut from, a README-only run must not count docs/ (added before the run) as its change.
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "main")
    _server(rig, repo / "docs", "docs-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "main adds docs before the run")
    recorded = _rev(repo, "HEAD")
    _git(repo, "checkout", "-q", "-b", "wicked/run3")
    _git(repo, "branch", "-D", "main", "wicked/run")
    (repo / "README.md").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "run changes README only")

    done = subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json",
                           "--crew-url", "http://127.0.0.1:1"], capture_output=True, text=True, timeout=120,
                          env={**rig.env, "WICKED_TREE": "0" * 40, "WICKED_RUN_BASE": recorded}, cwd=repo)

    assert done.returncode == 2, done.stdout + done.stderr
    error = done.stdout + done.stderr
    assert "touched 0" in error and "--dir" in error
    assert str(repo / "docs" / "mcp-server.config.json") in error


def test_from_run_refuses_with_the_reason_when_the_run_has_no_usable_recorded_base(rig, repo):
    # #1680 R-B round 2: no base is guessed from refs. No recorded base, or one off the run's history, refuses.
    _server(rig, repo / "notes", "notes-srv")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add notes")
    _git(repo, "checkout", "-q", "main")
    (repo / "elsewhere.md").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "main moves on")
    off_history = _rev(repo, "HEAD")
    _git(repo, "checkout", "-q", "wicked/run")

    for base, why in ((None, "recorded no base"), (off_history, "not an ancestor"), ("f" * 40, "not a commit")):
        done = _plan_from_run(rig, repo, base)
        assert done.returncode == 2, done.stdout + done.stderr
        error = done.stdout + done.stderr
        assert why in error and "--dir" in error, error
        assert str(repo / "notes" / "mcp-server.config.json") in error


def test_key_mismatch_and_bad_cli_are_argument_errors(rig):
    assert rig.run("--dir", str(rig.srv), "--key", "nope")[0] == 2
    assert rig.run("--dir", str(rig.srv), "--cli", "emacs")[0] == 2


def test_no_secret_value_is_ever_sent_or_recorded(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, **{VAR: "s3cr3t-value-xyz"})

    assert code == 0, out
    blob = json.dumps(out) + "".join(r["raw"] for r in daemon.requests) + \
        (rig.root / "installed.json").read_text(encoding="utf-8") + \
        (rig.tmp / "stub.log").read_text(encoding="utf-8")
    assert "s3cr3t-value-xyz" not in blob
    assert not any(p.name == ".env" for p in rig.tmp.rglob(".env"))


def test_uninstall_keeps_everything_when_the_registry_refuses(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        daemon.routes[("DELETE", "/api/v1/mcp/servers/acme-notes")] = (500, {"error": "store locked"})
        code, out = rig.run("--uninstall", "acme-notes", "--crew-url", daemon.origin)

    assert code == 1 and "store locked" in out["error"]
    assert (rig.root / "current" / "dist" / "server.js").is_file()


def _theirs(**over):
    return {"name": "acme-notes", "kind": "rest", "command": None, "args": [],
            "url": "https://petstore.example/v3", **over}


@pytest.mark.parametrize("existing", [
    _theirs(),                                                     # another kind (the dogfood case)
    _theirs(kind="mcp-stdio", command="node", args=["/elsewhere/server.js"], url=None),
])
def test_a_different_server_under_the_key_refuses_before_writing(rig, existing):
    """garden#1250: the same key is an update only of THIS install; another server under the
    key (a REST entry named the same, or a stdio server elsewhere) refuses, writing nothing."""
    with FakeDaemon() as daemon:
        _registry(daemon, servers=[existing])
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 1, out
    assert "different server under the key 'acme-notes'" in out["error"]
    assert existing["kind"] in out["error"] and "--uninstall acme-notes" in out["error"]
    assert [r["method"] for r in daemon.requests] == ["GET"], "nothing was previewed or saved"
    assert rig.calls("npm") == [] and rig.calls("wicked-installer") == []
    assert not rig.root.exists(), "nothing staged"


def test_the_same_install_under_the_key_is_the_update(rig):
    current_js = rig.root / "current" / "dist" / "server.js"
    with FakeDaemon() as daemon:
        _registry(daemon, diff={"registered": [], "gone": []}, servers=[
            _theirs(kind="mcp-stdio", command="node", args=[str(current_js)], url=None)])
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 0, out
    assert out["registered"] == "updated"


def test_an_unreadable_registry_refuses_before_writing(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        daemon.routes[("GET", SAVE)] = (503, {"error": "registry unavailable"})
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 1, out
    assert "cannot read the registry" in out["error"] and "registry unavailable" in out["error"]
    assert rig.calls("npm") == [] and not rig.root.exists()


def _dry_run(rig, daemon):
    return subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json", "--crew-url", daemon.origin],
                          capture_output=True, text=True, timeout=120, env=rig.env, cwd=rig.tree)


@pytest.mark.parametrize("status", [401, 403])
def test_the_dry_run_plans_on_a_daemon_that_gives_it_no_credential(rig, status):
    """wicked-crew#2201: under auth required the plan unit holds no capability (it is armed for the consented install alone), so
    the registry read answers 401. The plan only shows writes: it must still plan, and the install re-checks the key with its own."""
    with FakeDaemon() as daemon:
        _registry(daemon)
        daemon.routes[("GET", SAVE)] = (status, {"error": "Authentication required: send Authorization: Bearer <token>"})
        done = _dry_run(rig, daemon)
    assert done.returncode == 0, done.stdout + done.stderr
    plan = json.loads(done.stdout.strip().splitlines()[-1])
    assert plan["dry_run"] is True and plan["key"] == "acme-notes" and [c["id"] for c in plan["choices"]] == ["worker", "operator"]
    assert not rig.root.exists() and rig.calls("npm") == []
    _says_unchecked(plan, f"HTTP {status}")


def _says_unchecked(plan, why):
    """garden#1718: the person consents to what the card lists, so every choice says the key went unchecked."""
    assert plan["key_check"] == "not_checked"
    for choice in plan["choices"]:
        row, = [w["what"] for w in choice["writes"] if "registry entry" in w["what"]]
        assert "NOT CHECKED" in row and "key acme-notes" in row and why in row


def test_the_dry_run_with_no_daemon_says_the_key_went_unchecked(rig):
    code, plan = rig.run("--from-run", "--dry-run", "--json", "--crew-url", closed_origin())
    assert code == 0, plan
    _says_unchecked(plan, "no daemon at")


@pytest.mark.parametrize("dry", [True, False])
def test_a_registry_with_no_list_route_refuses_before_writing(rig, dry):
    """garden#1718: a 404 is an answer that checked nothing; it is not a free key."""
    with FakeDaemon() as daemon:
        _registry(daemon)
        del daemon.routes[("GET", SAVE)]
        if dry:
            done = _dry_run(rig, daemon)
            code, said = done.returncode, done.stdout + done.stderr
        else:
            code, out = rig.run("--from-run", "--crew-url", daemon.origin)
            said = out["error"]
    assert code == 1, said
    assert "cannot read the registry" in said and "HTTP 404" in said
    assert [r["method"] for r in daemon.requests] == ["GET"] and not rig.root.exists()


def test_a_check_that_fails_right_before_the_save_saves_nothing(rig):
    """The daemon drops only the second read of the list: the key is unknown, so nothing is previewed or saved."""
    lists = iter([(200, {"servers": [], "discovered": []})])
    with FakeDaemon() as daemon:
        _registry(daemon)
        daemon.routes[("GET", SAVE)] = lambda _req: next(lists)  # the second read raises: the connection is cut
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
    assert code == 0, out
    assert out["registered"] is False and "no daemon at" in out["reason"]
    assert [r["method"] for r in daemon.requests] == ["GET", "GET"], "nothing previewed or saved"


def test_the_dry_run_still_refuses_a_registry_that_errors(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        daemon.routes[("GET", SAVE)] = (503, {"error": "registry unavailable"})
        done = _dry_run(rig, daemon)
    assert done.returncode == 1 and "cannot read the registry" in done.stdout + done.stderr


def test_the_install_itself_still_refuses_on_a_401(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        daemon.routes[("GET", SAVE)] = (401, {"error": "Authentication required"})
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
    assert code == 1, out
    assert "cannot read the registry" in out["error"] and "HTTP 401" in out["error"]
    assert rig.calls("npm") == [] and not rig.root.exists()


def test_a_key_claimed_while_staging_is_never_overwritten(rig):
    """The check runs again right before the save (codex review): a different server that took
    the key while this one staged refuses the registration; nothing is previewed or saved."""
    lists = iter([[], [_theirs()]])
    with FakeDaemon() as daemon:
        _registry(daemon)
        daemon.routes[("GET", SAVE)] = lambda _req: (200, {"servers": next(lists), "discovered": []})
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 1, out
    assert out["registered"] is False and "different server under the key" in out["error"]
    assert [r["method"] for r in daemon.requests] == ["GET", "GET"], "nothing previewed or saved"


def test_from_run_finds_the_server_in_the_worktree_when_wicked_tree_is_a_tree_id(rig):
    # The engine runs the install Tool phase IN the run's worktree (the cwd) and sets WICKED_TREE to that worktree's
    # git tree id (wicked-core#776), never a path; read as a path, the id found no mcp-server.config.json.
    with FakeDaemon() as daemon:
        _registry(daemon)
        done = subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json",
                               "--crew-url", daemon.origin], capture_output=True, text=True, timeout=120,
                              env={**rig.env, "WICKED_TREE": "e7f75f7c794795ef010e7d25dc7070b9e98338c3"},
                              cwd=rig.tree)
    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout.strip().splitlines()[-1])["key"] == "acme-notes"


# ── core#820: --target worker|operator and --dry-run; garden#1258: no port default ─────────

def _under(path: str, root: Path) -> bool:
    p = Path(path)
    return p == root or root in p.parents


def test_the_dry_run_plans_each_target_and_writes_nothing(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        done = subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json",
                               "--crew-url", daemon.origin], capture_output=True, text=True,
                              timeout=120, env=rig.env, cwd=rig.tree)
    assert done.returncode == 0, done.stderr
    lines = done.stdout.strip().splitlines()
    assert len(lines) == 1, "ONE JSON line on stdout"
    plan = json.loads(lines[0])
    assert plan["dry_run"] is True and plan["key"] == "acme-notes" and plan["key_check"] == "checked"
    worker, operator = plan["choices"]
    assert (worker["id"], worker["default"], operator["id"]) == ("worker", True, "operator")
    assert worker["label"] == "Install for workers" and operator["label"] == "Also install into my CLIs"
    # Worker: program-owned only — everything under the temp HOME's .wicked*, or the daemon.
    for w in worker["writes"]:
        assert w["operator_owned"] is False, w
        assert "://" in w["path"] or _under(w["path"], rig.tmp), w
    assert {w["what"] for w in worker["writes"]} >= {"install root", "wicked-crew MCP tools registry entry",
                                                      "claude MCP config", "codex MCP config (codex mcp add)"}
    claude = next(w for w in worker["writes"] if w.get("cli") == "claude")
    assert claude["path"] == str(rig.home / ".wicked-worker" / "claude" / ".claude.json")
    # Operator: every worker write, plus the operator's own configs, flagged.
    assert operator["writes"][:len(worker["writes"])] == worker["writes"]
    own = operator["writes"][len(worker["writes"]):]
    assert {w["path"] for w in own} == {str(rig.home / ".claude.json"), str(rig.home / ".codex" / "config.toml")}
    assert all(w["operator_owned"] is True for w in own)
    assert {"cli": "pi", "why": "unsupported"} in plan["skipped"]
    # Nothing was written: no npm, no staging, only dry-run installer calls, only a registry GET.
    assert rig.calls("npm") == [] and not (rig.tmp / "root").exists()
    assert all("--dry-run" in c["argv"] for c in rig.calls("wicked-installer"))
    assert {r["method"] for r in daemon.requests} == {"GET"}
    assert plan["lockfile"] == "delivered"


# ── j6-cert 2026-10-27: a server delivered with no package-lock.json ────────────────────────
# A container seat cannot reach the npm registry, so the server a /workflow-mcp-server run delivers has no lock
# (unit-convert, wicked-e2e-j6-plugins#2). `npm ci` refuses such a tree, and the install failed AFTER the operator
# consented: "npm ci (server dir) exited 1: npm error A complete log of this run can be found in: …".

def test_a_server_delivered_without_a_lockfile_resolves_one_and_says_so(rig):
    (rig.srv / "package-lock.json").unlink()
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
    assert code == 0, out
    resolve = rig.root / "resolve"
    npm = [(c["argv"], c["cwd"]) for c in rig.calls("npm")]
    assert npm == [(["install", "--package-lock=true", "--ignore-scripts", "--no-audit", "--no-fund"], str(resolve)),
                   (["run", "build"], str(resolve)),
                   (["ci", "--omit=dev", "--ignore-scripts"], str(rig.root / "next"))]
    assert out["lockfile"] == "resolved at install" and out["registered"] is True and out["smoke"] == "ok"
    record = json.loads((rig.root / "installed.json").read_text(encoding="utf-8"))
    assert record["lockfile"] == "resolved at install"
    assert json.loads((rig.root / "current" / "package-lock.json").read_text(encoding="utf-8"))["resolvedBy"] == "stub"
    # The delivered tree is not written (codex+agy r1): no lock, no build output there; the throwaway copy is gone.
    assert not (rig.srv / "package-lock.json").exists() and not (rig.srv / "dist").exists()
    assert not resolve.exists()


def test_a_retry_after_a_failed_no_lock_install_still_says_resolved_at_install(rig):
    # r1 (codex, agy): the lock used to be written into the delivered tree, so a retry read it as "delivered".
    (rig.srv / "package-lock.json").unlink()
    rig.source.write_text(BROKEN_SERVER, encoding="utf-8")
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
        assert code == 1 and "smoke" in out["error"], out
        assert not (rig.root / "resolve").exists() and not (rig.srv / "package-lock.json").exists()
        code, plan = rig.run("--from-run", "--dry-run", "--crew-url", daemon.origin)
        assert code == 0 and plan["lockfile"] == "resolved at install", plan
        rig.source.write_text(NODE_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)
    assert code == 0 and out["lockfile"] == "resolved at install", out


def test_an_npm_that_writes_no_lock_fails_before_building(rig):
    # r1 (codex, agy): `package-lock=false` in an npmrc makes `npm install` succeed with no lock.
    (rig.srv / "package-lock.json").unlink()
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, STUB_NPM_NO_LOCK="1")
    assert code == 1 and "wrote no package-lock.json" in out["error"], out
    assert [c["argv"][0] for c in rig.calls("npm")] == ["install"], "nothing is built or staged without a lock"
    assert not (rig.root / "current").exists() and not (rig.root / "resolve").exists()


def test_the_plan_discloses_a_lock_resolved_at_install(rig):
    (rig.srv / "package-lock.json").unlink()
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, plan = rig.run("--from-run", "--dry-run", "--crew-url", daemon.origin)
    assert code == 0, plan
    assert plan["lockfile"] == "resolved at install"
    assert rig.calls("npm") == [] and not (rig.srv / "package-lock.json").exists(), "the plan writes nothing"


def test_a_failed_npm_step_reports_npms_reason(rig):
    # Before: "npm ci (server dir) exited 1: npm error A complete log of this run can be found in: …".
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, STUB_NPM_CI_FAIL="1")
    assert code == 1
    assert out["error"].startswith("npm ci (server dir) exited 1: npm error code EUSAGE npm error The `npm ci` command")
    assert "complete log" not in out["error"]


def _install_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("mcp_install_under_test", INSTALL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_why_skips_npm_metadata_and_keeps_a_scripts_own_reason():
    why = _install_module()._why
    # A failed `npm run build`: npm's lines are metadata; tsc said what is wrong, on stdout (agy r1).
    assert why("npm error code 1\nnpm error path /srv\nnpm error command failed\nnpm error command sh -c tsc\n"
               "npm error A complete log of this run can be found in: /tmp/x.log\n",
               "src/a.ts(3,1): error TS2304: Cannot find name 'x'.\n") == \
        "npm error code 1 src/a.ts(3,1): error TS2304: Cannot find name 'x'."
    assert why("npm error code ENOENT\nnpm error syscall open\nnpm error path /srv/package.json\n"
               "npm error errno -2\nnpm error enoent Could not read package.json\n") == \
        "npm error code ENOENT npm error enoent Could not read package.json"
    # stderr holds only boilerplate: stdout's last line, never an empty reason.
    assert why("npm error\nnpm error A complete log of this run can be found in: /tmp/x.log\n", "boom\n") == "boom"
    assert why("boom\nlast words\n") == "last words" and why("", "") == ""


# ── garden#1540: no wicked-installer on PATH (the documented `npx -y wicked-installer` install leaves none) ──────
# The install-plan step exited 1 ("cannot plan the CLI configs: skipped: wicked-installer is not on PATH"), so the
# consent card never opened. The plan now lists every CLI as skipped with the remedy, and the install skips them the
# same way (it never downloads the installer: that would write CLI configs the card did not list).

STUB_NPX = textwrap.dedent('''\
    #!PYTHON
    import json, os, sys
    with open(os.environ["STUB_LOG"], "a") as fh:
        fh.write(json.dumps({"tool": "npx", "argv": sys.argv[1:]}) + "\\n")
    sys.exit(1)
    ''')


def _no_installer(rig) -> dict:
    """The rig's env with a PATH that holds npm, npx and node, but no wicked-installer (the host's own PATH may
    carry a global one, so it is dropped entirely)."""
    bare = rig.tmp / "bare-bin"
    bare.mkdir()
    _stub(bare / "npm", STUB_NPM)
    _stub(bare / "npx", STUB_NPX)
    (bare / "node").symlink_to(shutil.which("node"))
    return {"PATH": str(bare)}


def _plan(rig, *args: str, **env: str) -> tuple[subprocess.CompletedProcess, dict | None]:
    done = subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json", *args],
                          capture_output=True, text=True, timeout=120, env={**rig.env, **env}, cwd=rig.tree)
    lines = done.stdout.strip().splitlines()
    return done, json.loads(lines[0]) if len(lines) == 1 else None


def test_the_dry_run_with_no_installer_on_path_plans_and_names_the_remedy(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        done, plan = _plan(rig, "--crew-url", daemon.origin, **_no_installer(rig))

    assert done.returncode == 0, done.stderr
    worker, operator = plan["choices"]
    assert [w["what"] for w in worker["writes"]] == ["install root", "the install record",
                                                     "wicked-crew MCP tools registry entry"]
    assert operator["writes"] == worker["writes"], "no CLI config is written for either choice"
    assert [worker["id"], operator["id"]] == ["worker_no-cli", "operator_no-cli"], "the approval keeps the skip"
    assert [s["cli"] for s in plan["skipped"]] == ["claude", "codex", "opencode", "antigravity", "pi"]
    for row in plan["skipped"]:
        assert "wicked-installer is not installed" in row["why"]
        assert "npm install -g wicked-installer" in row["why"], "every skipped row says what to do"
    assert rig.calls("npx") == [], "the dry run never downloads the installer"


def test_the_dry_run_skips_only_the_requested_clis(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        done, plan = _plan(rig, "--crew-url", daemon.origin, "--cli", "claude,codex", **_no_installer(rig))

    assert done.returncode == 0, done.stderr
    assert [s["cli"] for s in plan["skipped"]] == ["claude", "codex"]


def test_the_dry_run_with_an_installer_without_the_verb_plans_and_names_the_remedy(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        done, plan = _plan(rig, "--crew-url", daemon.origin, STUB_INSTALLER_MODE="noverb")

    assert done.returncode == 0, done.stderr
    assert len(plan["skipped"]) == 5
    assert all("npm install -g wicked-installer@latest" in s["why"] for s in plan["skipped"])


def test_the_install_with_no_installer_on_path_installs_and_never_downloads_one(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, "--target", "operator", **_no_installer(rig))

    assert code == 0, out
    assert out["registered"] is True and out["smoke"] == "ok"
    assert (rig.root / "current" / "dist" / "server.js").is_file()
    for field in ("clis", "operatorClis"):
        assert out[field].startswith("skipped: wicked-installer is not installed"), out[field]
        assert "npm install -g wicked-installer" in out[field]
    assert rig.calls("npx") == [], "no CLI config the plan did not list is written"


def test_a_choice_approved_with_no_cli_writes_none_after_an_installer_appears(rig):
    # The card listed no CLI config (no installer when it was planned); the user then ran the remedy and approved
    # the same card. The install must not write the CLI configs the card never listed.
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, "--target", "operator_no-cli")

    assert code == 0, out
    assert out["registered"] is True and out["target"] == "operator"
    assert rig.calls("wicked-installer") == [], "no CLI config the approved plan did not list"
    for field in ("clis", "operatorClis"):
        assert out[field].startswith("skipped: the approved install plan listed no CLI config"), out[field]
        # garden#1543: the installer may already work (it appeared after the plan), so the remedy is a fresh plan.
        assert out[field].endswith("To add the server to the CLIs: start the run again once wicked-installer "
                                   "--version runs on this host (npm install -g wicked-installer@latest)"), out[field]


def test_the_plan_lists_the_install_record_and_the_roll_back_copy(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin, "--cli", "none")[0] == 0
        done, plan = _plan(rig, "--crew-url", daemon.origin, "--cli", "none")

    assert done.returncode == 0, done.stderr
    paths = [w["path"] for w in plan["choices"][0]["writes"]]
    assert paths[:3] == [str(rig.root / "current"), str(rig.root / "previous"), str(rig.root / "installed.json")]
    assert [c["id"] for c in plan["choices"]] == ["worker", "operator"]


def test_uninstall_with_no_installer_on_path_still_removes_the_server(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        daemon.routes[("DELETE", "/api/v1/mcp/servers/acme-notes")] = (200, {"ok": True})
        code, out = rig.run("--uninstall", "acme-notes", "--crew-url", daemon.origin, **_no_installer(rig))

    assert code == 0, out
    assert out["registered"] == "removed" and not rig.root.exists()
    assert out["clis"].startswith("skipped: wicked-installer is not installed")
    assert rig.calls("npx") == []


# ── garden#1532 (same class): the install root follows the daemon's state home ──────────────────────────────────

def test_the_install_root_defaults_to_wicked_home(rig):
    env = {k: v for k, v in rig.env.items() if k != "WICKED_MCP_INSTALL_ROOT"}
    scratch = rig.tmp / "scratch-home"
    with FakeDaemon() as daemon:
        _registry(daemon)
        done = subprocess.run([sys.executable, str(INSTALL), "--from-run", "--dry-run", "--json", "--cli", "none",
                               "--crew-url", daemon.origin], capture_output=True, text=True, timeout=120,
                              env={**env, "WICKED_HOME": str(scratch)}, cwd=rig.tree)
    assert done.returncode == 0, done.stderr
    root_row = json.loads(done.stdout)["choices"][0]["writes"][0]
    assert root_row == {"path": str(scratch / "mcp-servers" / "acme-notes" / "current"), "what": "install root",
                        "operator_owned": False}


def test_a_relative_wicked_home_installs_to_an_absolute_launch_path(rig):
    env = {k: v for k, v in rig.env.items() if k != "WICKED_MCP_INSTALL_ROOT"}
    with FakeDaemon() as daemon:
        _registry(daemon)
        done = subprocess.run([sys.executable, str(INSTALL), "--from-run", "--json", "--cli", "none",
                               "--crew-url", daemon.origin], capture_output=True, text=True, timeout=180,
                              env={**env, "WICKED_HOME": "state"}, cwd=rig.tree)
    assert done.returncode == 0, done.stdout + done.stderr
    out = json.loads(done.stdout)
    current_js = rig.tree / "state" / "mcp-servers" / "acme-notes" / "current" / "dist" / "server.js"
    assert out["args"] == [str(current_js)] and current_js.is_file()


# --- garden#1339 (coord round 2): a --rest server is smoked as its REST surface too ---------------

REST_STUB = textwrap.dedent('''\
    import { createServer } from 'node:http';
    if (process.env.MCP_TRANSPORT === 'httpStream') {
      const BASE = '/api';
      const MODE = 'STUB_REST_MODE';  // stamped by _rest_rig: the smoke passes the server no test knobs
      createServer((req, res) => {
        const send = (status, body) => { res.writeHead(status, { 'content-type': 'application/json' }); res.end(body === undefined ? '' : JSON.stringify(body)); };
        if (req.headers.authorization !== `Bearer ${process.env.MCP_SERVER_BEARER}`) return send(401, { error: 'unauthorized' });
        if (req.method === 'GET' && req.url === BASE + '/openapi.json') {
          const op = { post: { requestBody: { content: { 'application/json': { schema: { type: 'object' } } } } } };
          return send(200, { openapi: '3.1.0', paths: { '/tools/echo': op } });
        }
        if (req.method === 'POST' && req.url === BASE + '/tools/echo' && MODE !== 'no-route') {
          let raw = '';
          req.on('data', (c) => { raw += c; });
          req.on('end', () => {
            const value = JSON.parse(raw || '{}');
            if (typeof value !== 'object' || value === null || Array.isArray(value)) return send(400, { error: 'invalid arguments', issues: [] });
            send(200, { content: [{ type: 'text', text: String(value.text) }] });
          });
          return;
        }
        res.writeHead(404); res.end();
      }).listen(Number(process.env.MCP_PORT), process.env.MCP_HOST);
    }
    ''')


def _rest_rig(rig, mode: str | None = None, needs_token: bool = False) -> None:
    config = json.loads((rig.srv / "mcp-server.config.json").read_text(encoding="utf-8"))
    config["rest"] = {"enabled": True, "basePath": "/api"}
    (rig.srv / "mcp-server.config.json").write_text(json.dumps(config), encoding="utf-8")
    body = NODE_TEMPLATE.read_text(encoding="utf-8")
    if body.startswith("#!"):
        body = body.split("\n", 1)[1]
    stub = REST_STUB.replace("STUB_REST_MODE", mode or "good")
    rig.source.write_text((NEEDS_TOKEN if needs_token else "") + stub + body, encoding="utf-8")


def test_a_rest_server_is_smoked_as_its_rest_surface(rig):
    _rest_rig(rig)
    code, out = rig.run("--from-run", "--crew-url", closed_origin())

    assert code == 0, out
    assert out["smoke"] == "ok" and out["restSmoke"] == "ok"
    assert out["restProbe"]["call"] == {"tool": "echo", "status": 400, "error": "invalid arguments"}
    assert out["restProbe"]["unauthenticated"] == 401
    record = json.loads((rig.root / "installed.json").read_text(encoding="utf-8"))
    assert record["restSmoke"] == "ok"


def test_a_broken_rest_surface_exits_1_and_leaves_current_untouched(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        before = (rig.root / "current" / "dist" / "server.js").read_text(encoding="utf-8")
        _rest_rig(rig, mode="no-route")
        code, out = rig.run("--from-run", "--crew-url", daemon.origin)

    assert code == 1 and out["ok"] is False and "REST surface" in out["error"], out
    assert (rig.root / "current" / "dist" / "server.js").read_text(encoding="utf-8") == before
    assert not (rig.root / "next").exists()


def test_a_rest_server_waiting_for_its_credential_is_pending_on_both_smokes(rig):
    _rest_rig(rig, needs_token=True)
    code, out = rig.run("--from-run", "--crew-url", closed_origin())

    assert code == 0, out
    assert out["smoke"] == "pending_credential" and out["restSmoke"] == "pending_credential"


def test_an_mcp_only_server_gets_no_rest_smoke(rig):
    code, out = rig.run("--from-run", "--crew-url", closed_origin())
    assert code == 0, out
    assert "restSmoke" not in out and "restProbe" not in out


# ── garden#1543: each reason is one plain sentence, with a remedy the reader can act on where they read it ─────────

NO_INSTALLER_CARD = ("wicked-installer is not installed on this host. To add the server to the CLIs: decline, "
                     "run npm install -g wicked-installer, then start the run again")
NO_VERB_CARD = ("the installed wicked-installer is too old to manage MCP servers. To add the server to the CLIs: "
                "decline, run npm install -g wicked-installer@latest, then start the run again")


def test_the_card_says_the_no_installer_reason_in_plain_words(rig):
    # The consent card cannot run its own step again, so the plan's remedy is the one the card allows: decline,
    # fix the host, start the run again.
    with FakeDaemon() as daemon:
        _registry(daemon)
        done, plan = _plan(rig, "--crew-url", daemon.origin, **_no_installer(rig))

    assert done.returncode == 0, done.stderr
    assert plan["skipped"] == [{"cli": cli, "why": NO_INSTALLER_CARD}
                               for cli in ("claude", "codex", "opencode", "antigravity", "pi")]


def test_the_card_says_the_too_old_reason_in_plain_words(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        done, plan = _plan(rig, "--crew-url", daemon.origin, STUB_INSTALLER_MODE="noverb")

    assert done.returncode == 0, done.stderr
    assert {row["why"] for row in plan["skipped"]} == {NO_VERB_CARD}


def test_the_install_record_names_the_install_not_the_card(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        code, out = rig.run("--from-run", "--crew-url", daemon.origin, "--target", "operator", **_no_installer(rig))

    assert code == 0, out
    want = ("skipped: wicked-installer is not installed on this host. To add the server to the CLIs: "
            "run npm install -g wicked-installer, then install the server again")
    assert out["clis"] == want and out["operatorClis"] == want


def test_the_uninstall_record_names_the_uninstall(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        daemon.routes[("DELETE", "/api/v1/mcp/servers/acme-notes")] = (200, {"ok": True})
        code, out = rig.run("--uninstall", "acme-notes", "--crew-url", daemon.origin, **_no_installer(rig))

    assert code == 0, out
    assert out["clis"] == ("skipped: wicked-installer is not installed on this host. To remove the server from the "
                           "CLIs: run npm install -g wicked-installer, then run the uninstall again")


def test_the_uninstall_record_with_a_too_old_installer_names_the_uninstall(rig):
    with FakeDaemon() as daemon:
        _registry(daemon)
        assert rig.run("--from-run", "--crew-url", daemon.origin)[0] == 0
        daemon.routes[("DELETE", "/api/v1/mcp/servers/acme-notes")] = (200, {"ok": True})
        code, out = rig.run("--uninstall", "acme-notes", "--crew-url", daemon.origin, STUB_INSTALLER_MODE="noverb")

    assert code == 0, out
    assert out["clis"] == ("skipped: the installed wicked-installer is too old to manage MCP servers. To remove the "
                           "server from the CLIs: run npm install -g wicked-installer@latest, then run the uninstall "
                           "again")


def test_no_reason_asks_for_a_step_the_reader_cannot_rerun():
    # "run this step again" named an action no surface offers (the card has only its choices and Decline).
    assert "step again" not in INSTALL.read_text(encoding="utf-8")


SCAFFOLD = REPO / "scripts" / "mcp" / "scaffold.py"


@pytest.mark.parametrize("lang, file", [("node", "server.mjs"), ("python", "server.py")])
def test_a_one_file_scaffold_is_refused_naming_the_real_gap_1581(rig, lang, file):
    # garden#1581's repro: the scaffold's own --lang node|python output, then install --dir on it.
    out = rig.tmp / f"one-file-{lang}"
    made = subprocess.run([sys.executable, str(SCAFFOLD), "--name", "notes-demo", "--lang", lang, "--out", str(out)],
                          capture_output=True, text=True, timeout=60)
    assert made.returncode == 0, made.stderr
    assert "typescript" in json.loads(made.stdout)["install"]
    code, plan = rig.run("--dir", str(out), "--target", "operator", "--cli", "claude", "--dry-run", "--json",
                         "--crew-url", closed_origin())
    assert code == 2
    error = plan["_stderr"]  # a refused --dry-run explains itself on stderr, as install.py --dry-run: <why>
    assert f"one-file server ({file}, the scaffold's --lang {lang})" in error
    assert "--lang typescript" in error and "scaffold the server first" not in error
    assert not (rig.tmp / "root").exists()


def test_a_dir_with_no_server_names_the_typescript_scaffold_1581(rig):
    empty = rig.tmp / "empty"
    empty.mkdir()
    code, plan = rig.run("--dir", str(empty), "--dry-run", "--json", "--crew-url", closed_origin())
    assert code == 2 and "--lang typescript" in plan["_stderr"] and "one-file" not in plan["_stderr"]
    code, record = rig.run("--dir", str(empty), "--json", "--crew-url", closed_origin())
    assert code == 2 and "--lang typescript" in record["error"]
