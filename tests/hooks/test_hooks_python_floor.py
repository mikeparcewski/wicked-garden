"""The hook floor check finds the modules hooks load, and refuses one that does not (garden#1723).

The real run is CI's `validate` job, on Python 3.9: `python scripts/ci/hooks_python_floor.py`.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))

import hooks_python_floor as floor  # noqa: E402

MODULES = floor.hook_modules()


def test_every_hook_and_what_it_loads_is_checked():
    found = {p.relative_to(ROOT).as_posix() for p in MODULES}
    assert {p.relative_to(ROOT).as_posix() for p in (ROOT / "hooks" / "scripts").rglob("*.py")} <= found
    # Imported at the top, imported inside a function, imported by an import, and run as a script.
    assert {"scripts/_session.py", "scripts/crew/_task_reader.py", "scripts/_paths.py",
            "scripts/platform/prereq_doctor.py", "scripts/_estate_client.py"} <= found


def test_the_scripts_the_setup_action_runs_are_checked():
    found = {p.relative_to(ROOT).as_posix() for p in MODULES}
    assert {"scripts/_run.py", "scripts/platform/prereq_doctor.py", "scripts/setup/onboarding.py",
            "scripts/setup/detect_state.py", "scripts/setup/workspace.py", "scripts/statusline.py"} <= found


def test_a_module_that_does_not_load_is_reported(tmp_path):
    good, syntax, load = tmp_path / "good.py", tmp_path / "syntax.py", tmp_path / "load.py"
    good.write_text("import json\n", encoding="utf-8")
    syntax.write_text("def f(:\n", encoding="utf-8")
    load.write_text("X = 1 | None\n", encoding="utf-8")  # what `str | None` does on 3.9
    assert floor.load_error(good) is None
    assert "SyntaxError" in floor.load_error(syntax)
    assert "TypeError" in floor.load_error(load)


@pytest.mark.skipif(sys.version_info[:2] == floor.FLOOR, reason="this is the floor")
def test_another_interpreter_is_refused_not_passed():
    assert floor.main() == 2


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_union_annotations_are_never_evaluated(path):
    """`str | None` in an annotation needs the future import before 3.10. This also covers functions
    inside functions, which loading a module does not run."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if any(isinstance(n, ast.ImportFrom) and n.module == "__future__"
           and any(a.name == "annotations" for a in n.names) for n in tree.body):
        return
    unions = sorted({b.lineno for n in ast.walk(tree) for field in ("annotation", "returns")
                     if isinstance(getattr(n, field, None), ast.AST)
                     for b in ast.walk(getattr(n, field)) if isinstance(b, ast.BinOp)})
    assert not unions, f"add `from __future__ import annotations` (lines {unions})"
