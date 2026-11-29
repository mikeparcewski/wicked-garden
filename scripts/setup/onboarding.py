#!/usr/bin/env python3
"""onboarding.py — onboarding-gate state mutations for the wicked-garden-core setup action.

Section 6 of the setup action flips a handful of SessionState fields
once onboarding finishes (or is skipped). The mutation was inlined in
markdown; this module wraps it so the command body stays slim and the
fields stay in one place. Section 6.5 (the `.claude/CLAUDE.md` hint) is
``inject-hint``.

Stdlib-only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SCRIPTS_ROOT))


_VALID_MODES = ("full", "quick", "skip")

# The hint block setup step 6.5 writes. skills/core/refs/setup.md carries the same block for
# hosts without the launcher (tests/core/test_setup_inject_hint.py pins the two equal).
HINT_BLOCK = """## Wicked Garden

This project uses the [wicked-garden](https://github.com/mikeparcewski/wicked-garden) plugin.

Before implementing manually, check if wicked-garden has a skill for it:
- Code review: invoke the `wicked-garden-engineering` skill (`review` action)
- Brainstorm/decide: invoke the `wicked-garden-jam` skill (`quick "your question"`)
- Security/compliance: invoke the `wicked-garden-platform` skill (`security` action)
- Any task: describe it (the hook routes to a work-shape archetype) or invoke
  the `wicked-garden-archetype` skill directly, e.g. `build "description"`

Invoke the `wicked-garden-core` skill for help with all available skills.
"""
_HINT_HEADING = "## Wicked Garden"
_NEW_FILE_HEADER = "# Project Instructions"
_AGENTS_IMPORT = "@../AGENTS.md"


def clear_gate(mode: str, complete: bool) -> dict:
    """Update SessionState onboarding fields and return the post-update dict.

    ``mode`` is one of ``full``, ``quick``, ``skip``. ``complete`` is True
    for full / quick paths and False for skip.
    """
    if mode not in _VALID_MODES:
        raise ValueError(f"mode must be one of {_VALID_MODES}, got {mode!r}")
    from _session import SessionState  # type: ignore

    state = SessionState.load()
    state.update(
        needs_onboarding=False,
        setup_in_progress=False,
        setup_confirmed=True,
        onboarding_mode=mode,
        onboarding_complete=bool(complete),
    )
    return {
        "needs_onboarding": False,
        "setup_in_progress": False,
        "setup_confirmed": True,
        "onboarding_mode": mode,
        "onboarding_complete": bool(complete),
    }


def mark_setup_complete() -> dict:
    """Section 4 helper: write setup_complete + setup_confirmed to SessionState."""
    from _session import SessionState  # type: ignore

    state = SessionState.load()
    state.update(setup_complete=True, setup_confirmed=True)
    return {"setup_complete": True, "setup_confirmed": True}


def write_local_config() -> dict:
    """Write the default local-mode config.json. Idempotent — overwrites."""
    config_dir = Path.home() / ".something-wicked" / "wicked-garden"
    config_dir.mkdir(parents=True, exist_ok=True)
    payload = {"mode": "local", "setup_complete": True}
    (config_dir / "config.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    return {"path": str(config_dir / "config.json"), "config": payload}


def save_domain_pref(selection: str) -> dict:
    """Persist the chosen issue tracker to config.json domain_prefs.delivery."""
    config_path = Path.home() / ".something-wicked" / "wicked-garden" / "config.json"
    config: dict = {}
    if config_path.exists():
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            config = {}
    config.setdefault("domain_prefs", {})["delivery"] = selection
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return {"path": str(config_path), "selection": selection}


def _write_atomic(target: Path, data: bytes) -> None:
    """Replace ``target`` in one rename, so a reader never sees a truncated file."""
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, target)


def inject_hint(root: Path) -> dict:
    """Setup step 6.5: put the wicked-garden hint in ``<root>/.claude/CLAUDE.md``.

    Claude Code reads a project's AGENTS.md only while no CLAUDE.md exists (``.claude/CLAUDE.md``
    counts), so a file this step creates in a project that has an AGENTS.md and no root CLAUDE.md
    starts with ``@../AGENTS.md`` (wicked-garden#1642). A file that exists without the hint section
    gets the hint appended and nothing else. A file an earlier setup created (``# Project
    Instructions`` followed directly by the hint section) that lacks the import gets only the
    import added. Otherwise unchanged. Existing bytes are kept as they are; added text uses the
    file's own line ending.
    """
    target = root / ".claude" / "CLAUDE.md"
    wants_import = (root / "AGENTS.md").is_file() and not (root / "CLAUDE.md").exists()
    head = f"{_AGENTS_IMPORT}\n\n" if wants_import else ""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(target, "xb") as fh:  # exclusive create: never overwrite a file made meanwhile
            fh.write(f"{head}{_NEW_FILE_HEADER}\n\n{HINT_BLOCK}".encode("utf-8"))
        return {"path": str(target), "action": "created", "imports_agents_md": wants_import}
    except FileExistsError:
        pass
    data = target.read_bytes()
    nl = b"\r\n" if b"\r\n" in data else b"\n"
    lines = [line.strip() for line in data.decode("utf-8").splitlines() if line.strip()]
    if _HINT_HEADING not in lines:
        sep = b"" if data.endswith(nl * 2) or not data else (nl if data.endswith(nl) else nl * 2)
        _write_atomic(target, data + sep + HINT_BLOCK.encode("utf-8").replace(b"\n", nl))
        return {"path": str(target), "action": "appended", "imports_agents_md": False}
    has_import = _AGENTS_IMPORT in lines
    garden_created = lines[:2] == [_NEW_FILE_HEADER, _HINT_HEADING]
    if wants_import and garden_created and not has_import:
        _write_atomic(target, _AGENTS_IMPORT.encode("utf-8") + nl * 2 + data)
        return {"path": str(target), "action": "import-added", "imports_agents_md": True}
    return {"path": str(target), "action": "unchanged", "imports_agents_md": has_import}


def _cli() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    gate = sub.add_parser("clear-gate", help="Clear onboarding gate after onboarding")
    gate.add_argument("--mode", required=True, choices=_VALID_MODES)
    gate.add_argument("--complete", action="store_true")
    sub.add_parser("mark-setup-complete", help="Set setup_complete + setup_confirmed in SessionState")
    sub.add_parser("write-local-config", help="Write the default local-mode config.json")
    pref = sub.add_parser("save-domain-pref", help="Persist chosen issue tracker")
    pref.add_argument("selection", help="github | linear | jira | ado | rally | local")
    hint = sub.add_parser("inject-hint", help="Setup step 6.5: the .claude/CLAUDE.md hint")
    hint.add_argument("--root", default=".", help="project root (default: the working directory)")
    args = parser.parse_args()
    if args.cmd == "clear-gate":
        result = clear_gate(args.mode, args.complete)
    elif args.cmd == "mark-setup-complete":
        result = mark_setup_complete()
    elif args.cmd == "write-local-config":
        result = write_local_config()
    elif args.cmd == "save-domain-pref":
        result = save_domain_pref(args.selection)
    elif args.cmd == "inject-hint":
        result = inject_hint(Path(args.root).resolve())
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
