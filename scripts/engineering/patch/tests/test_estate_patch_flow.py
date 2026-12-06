"""Functional test for the A3 retarget (ADR 0005): the wicked-patch flow runs
END-TO-END against a wicked-estate store — not just the adapter in isolation.

    estate store -> estate_db.py (translate) -> patch.py plan / rename / apply

Runs the real CLIs as subprocesses on a copy of the fixture repo. The store is
built by the real `wicked-estate index` when the binary is on PATH, otherwise
from the authentic checked-in dump (fixtures/estate_store.sql) — so CI executes
the full flow either way. `patch.py apply` runs the real safety gate (git-clean
+ graph freshness) inside a throwaway git repo.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

_PATCH_DIR = Path(__file__).resolve().parents[1]
_FIXTURES = Path(__file__).resolve().parent / "fixtures"
_PY = sys.executable
sys.path.insert(0, str(_PATCH_DIR))

from generators import ChangeSpec, ChangeType, GeneratorRegistry, PatchSet  # noqa: E402
from patch import save_patches  # noqa: E402


def _run(args, cwd, input_text=None):
    return subprocess.run(
        [_PY, *args], cwd=str(cwd), input=input_text,
        capture_output=True, text=True, timeout=120,
    )


def _git(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.email=a3@test", "-c", "user.name=a3", *args],
        cwd=str(repo), capture_output=True, text=True, timeout=60,
    )


@unittest.skipUnless(shutil.which("git"), "the apply flow's safety gate needs git")
class EstatePatchFlowTests(unittest.TestCase):
    """One repo per test: index -> translate -> plan/rename/apply -> assert files."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name) / "repo"
        shutil.copytree(_FIXTURES / "estate_repo", self.repo)
        store = self.repo / ".codegraph" / "estate.db"
        store.parent.mkdir(parents=True)
        if shutil.which("wicked-estate"):
            subprocess.run(
                ["wicked-estate", "index", str(self.repo), "--db", str(store)],
                check=True, capture_output=True, text=True, timeout=120,
            )
        else:
            conn = sqlite3.connect(str(store))
            conn.executescript((_FIXTURES / "estate_store.sql").read_text(encoding="utf-8"))
            conn.commit()
            conn.close()
        # translate via the adapter CLI, exercising default store discovery
        result = _run([str(_PATCH_DIR / "estate_db.py")], cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.counts = json.loads(result.stdout)
        self.db = self.repo / ".wicked" / "patch-symbols.db"
        self.assertTrue(self.db.exists())
        for line in _git(self.repo, "init", "-q"), _git(self.repo, "add", "-A"), \
                _git(self.repo, "commit", "-qm", "fixture"):
            self.assertEqual(line.returncode, 0, line.stderr)

    def tearDown(self):
        self._tmp.cleanup()

    def _patch(self, *args, input_text=None):
        return _run([str(_PATCH_DIR / "patch.py"), "--db", str(self.db), *args],
                    cwd=self.repo, input_text=input_text)

    def test_translation_carried_the_graph(self):
        self.assertGreaterEqual(self.counts["symbols"], 12)
        self.assertGreaterEqual(self.counts["symbol_calls"], 4)
        self.assertGreaterEqual(self.counts["symbol_imports"], 1)

    def test_plan_propagates_across_files_via_estate_call_edges(self):
        """`plan` on add() must reach both callers: multiply (same file) and
        total (src/app.py) — those edges exist ONLY in the estate graph."""
        result = self._patch("plan", "src/calc.py::add", "--change", "rename_field")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("src/calc.py", result.stdout)
        self.assertIn("total", result.stdout)
        self.assertIn("multiply", result.stdout)
        self.assertIn("in 2 files", result.stdout)

    def test_rename_refuses_unresolved_reads_in_an_unrelated_typescript_order(self):
        """A same-name interface is not evidence that it shares the Python field's identity."""
        before = {f: (self.repo / f).read_bytes() for f in ("src/app.py", "src/util.ts")}
        result = self._patch("rename", "src/app.py::Order",
                             "--old", "status", "--new", "provider_status",
                             "--output", "patches.json", "--apply", input_text="y\n")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("src/util.ts:6", result.stdout + result.stderr)
        self.assertIn("Patches: 0", result.stdout)
        self.assertFalse((self.repo / "patches.json").exists())
        self.assertFalse((self.repo / "manifest.json").exists())
        self.assertEqual({f: (self.repo / f).read_bytes() for f in before}, before)
        self.assertEqual(_git(self.repo, "status", "--porcelain").stdout, "")

    def test_apply_refuses_a_patch_whose_old_text_moved(self):
        """wicked-garden#1654: a file committed between generate and apply shifts its lines; apply
        refuses the whole set and writes nothing, not even the file whose patches still match."""
        # Test apply's independent atomicity with real generator output and the real serializer
        # (patch.save_patches). This does not claim that an ambiguous cross-language rename is safe.
        spec = ChangeSpec(change_type=ChangeType.RENAME_FIELD, target_symbol_id="src/app.py::Order",
                          old_name="status", new_name="provider_status")
        patch_set = PatchSet(change_spec=spec)
        with closing(sqlite3.connect(self.db)) as conn:
            conn.row_factory = sqlite3.Row
            for symbol_id in ("src/app.py::Order", "src/util.ts::Order"):
                symbol = dict(conn.execute("SELECT * FROM symbols WHERE id = ?", (symbol_id,)).fetchone())
                symbol["metadata"] = json.loads(symbol["metadata"] or "{}")
                file_path = symbol["file_path"]
                patch_set.patches.extend(GeneratorRegistry.generate(
                    spec, symbol, (self.repo / file_path).read_text(), file_path, self.db))
        self.assertEqual(patch_set.files_affected, {"src/app.py", "src/util.ts"})
        save_patches(patch_set, str(self.repo / "patches.json"))
        util_path = self.repo / "src" / "util.ts"
        util_path.write_text("// a line added after the patches were made\n" + util_path.read_text())
        self.assertEqual(_git(self.repo, "add", "-A").returncode, 0)
        self.assertEqual(_git(self.repo, "commit", "-qm", "moved").returncode, 0)
        before = {f: (self.repo / f).read_bytes() for f in ("src/app.py", "src/util.ts")}

        result = self._patch("apply", "patches.json", input_text="y\n")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("src/util.ts", result.stdout)
        self.assertIn("do not hold the text the patch was made from", result.stdout)
        self.assertEqual({f: (self.repo / f).read_bytes() for f in before}, before)
        self.assertEqual(sorted(p.name for p in self.repo.rglob("*.wicked-backup")), [])
        self.assertEqual(_git(self.repo, "status", "--porcelain").stdout, "")


if __name__ == "__main__":
    unittest.main()
