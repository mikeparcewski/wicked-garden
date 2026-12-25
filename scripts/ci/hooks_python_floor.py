#!/usr/bin/env python3
"""The hooks, and the setup they send a person to, must load on the oldest Python the README promises
(3.9, stock macOS python3).

A hook that cannot load there exits with an error on stderr and does nothing, and the session goes on
without it (garden#1723).
Run this WITH that interpreter:

    python3.9 scripts/ci/hooks_python_floor.py

It finds every hook script, every script the setup action's text names, and the modules of ours that
their import statements name (at any depth, inside functions too) or that they name as a script to run, then compiles and imports each one in its own
process. Importing runs no function body: a newer library call inside one is not caught here. Exit 0 all
load, 1 at least one does not, 2 the interpreter is not the floor (so a bumped version in the
workflow cannot turn this into a check of nothing).
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

FLOOR = (3, 9)
ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / "hooks" / "scripts"
SCRIPTS = ROOT / "scripts"
SETUP = ROOT / "skills" / "core" / "refs" / "setup.md"

_LOAD = """
import importlib.util, sys
path = sys.argv[1]
sys.path[:0] = sys.argv[2:]
spec = importlib.util.spec_from_file_location("hook_module_under_test", path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
"""


def _index() -> dict[str, set[Path]]:
    """Every name a hook can reach one of our files by: `_session`, `crew._task_reader`, `prereq_doctor.py`."""
    index: dict[str, set[Path]] = {}
    for base in (SCRIPTS, HOOKS):
        for path in base.rglob("*.py"):
            rel = path.relative_to(base)
            if "tests" in rel.parts:
                continue
            parts = rel.with_suffix("").parts
            names = {".".join(parts), parts[-1], path.name}
            if parts[-1] == "__init__":
                names = {".".join(parts[:-1])}
            for name in names:
                index.setdefault(name, set()).add(path)
    return index


def _names(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), str(path))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module)
            names.update(f"{node.module}.{a.name}" if node.module else a.name for a in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
            names.add(node.value.rsplit("/", 1)[-1])
    return names


def hook_modules() -> list[Path]:
    index = _index()
    seen: set[Path] = set()
    named = {ROOT / rel for rel in re.findall(r"\bscripts/[\w/]+\.py\b", SETUP.read_text(encoding="utf-8"))}
    todo = sorted({*HOOKS.rglob("*.py"), *named})
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        for name in _names(path):
            todo.extend(index.get(name, ()))
    return sorted(seen)


def load_error(path: Path) -> str | None:
    """Why `path` does not load on this interpreter, or None."""
    done = subprocess.run(
        [sys.executable, "-B", "-c", _LOAD, str(path), str(path.parent), str(SCRIPTS), str(SCRIPTS / "crew")],
        capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    if done.returncode == 0:
        return None
    return (done.stderr.strip().splitlines() or [f"exit {done.returncode}"])[-1]


def main() -> int:
    if sys.version_info[:2] != FLOOR:
        print(f"run this with Python {FLOOR[0]}.{FLOOR[1]}, not {sys.version.split()[0]}", file=sys.stderr)
        return 2
    paths = hook_modules()
    failed = 0
    for path in paths:
        why = load_error(path)
        if why:
            failed += 1
            print(f"{path.relative_to(ROOT)}: {why}")
    print(f"{len(paths) - failed} of {len(paths)} hook and setup modules load on Python {FLOOR[0]}.{FLOOR[1]}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
