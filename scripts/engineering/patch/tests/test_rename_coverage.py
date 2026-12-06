"""Rename coverage beyond the stored graph (wicked-garden#1658).

The base trees and stores are the authentic index fixtures documented by
test_patch_scope_broker and fixtures/estate_store.sql:1-8. Tests deliberately add
tracked reads the stored graph does not know, without inventing graph JSON.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

_TESTS = Path(__file__).resolve().parent
_PATCH_DIR = _TESTS.parent
for _path in (_PATCH_DIR, _TESTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import estate_db  # noqa: E402
from generators import ChangeSpec, ChangeType  # noqa: E402
from generators.propagation_engine import PropagationEngine  # noqa: E402
from test_patch_scope_broker import MANY_HEAD, _commit_repo, _env, _git, _many_repo, _plan_json  # noqa: E402

_FIXTURES = _TESTS / "fixtures"


@unittest.skipUnless(shutil.which("git"), "rename coverage enumerates tracked files with git")
class RenameCoverageTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "repo"
        _many_repo(self.repo)
        self.assertEqual(_commit_repo(self.repo), MANY_HEAD)
        self.store = self.tmp / "estate.db"
        self.db = self.tmp / "patch-symbols.db"
        self._load_store("estate_scope_many_store.sql", self.store)
        self.target = "src/hub.py::Hub"
        self._outputs = 0

    def _load_store(self, dump, store):
        with closing(sqlite3.connect(store)) as conn, conn:
            conn.executescript((_FIXTURES / dump).read_text(encoding="utf-8"))
        estate_db.build_patch_db(store, self.db)

    def _track(self, relative, content):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        _git(self.repo, "add", relative)
        return path

    def _run(self, *args):
        return subprocess.run(
            [sys.executable, str(_PATCH_DIR / "patch.py"), "--db", str(self.db), *args],
            cwd=self.repo, env=_env(), capture_output=True, text=True, timeout=60,
        )

    def _rename(self, old="level", new="priority"):
        self._outputs += 1
        out = self.tmp / f"output-{self._outputs}" / "patches.json"
        out.parent.mkdir()
        result = self._run("rename", self.target, "--old", old, "--new", new, "--output", str(out))
        return result, out

    def _refused(self, result, out, *locations):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for location in locations:
            self.assertIn(location, result.stdout + result.stderr)
        self.assertIn("Patches: 0", result.stdout)
        self.assertFalse(out.exists(), "coverage failure must not save applicable partial patches")
        self.assertFalse((out.parent / "manifest.json").exists())

    def test_a_tracked_read_missing_from_the_graph_refuses(self):
        reader = self._track("src/reader.py", "def read(hub):\n    return hub.level\n")
        before = reader.read_bytes()
        plan = self._run("plan", self.target, "--change", "rename_field", "--json")
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertNotIn("src/reader.py", _plan_json(plan.stdout)["files_affected"])

        result, out = self._rename()

        self._refused(result, out, "src/reader.py:2")
        self.assertEqual(reader.read_bytes(), before)
        self.assertIn("self.level = level", (self.repo / "src/hub.py").read_text())

    def test_an_uncovered_attribute_in_an_already_planned_file_refuses(self):
        hub = self.repo / "src/hub.py"
        hub.write_text(hub.read_text() + "        return self. level\n", encoding="utf-8")
        before = hub.read_bytes()

        result, out = self._rename()

        self._refused(result, out, "src/hub.py:4")
        self.assertEqual(hub.read_bytes(), before)

    def test_python_name_conversion_checks_whitespace_and_identifier_boundaries(self):
        hub = self.repo / "src/hub.py"
        hub.write_text(hub.read_text().replace("self.level", "self.field_level"), encoding="utf-8")
        reader = self._track(
            "src/reader.py",
            "def read(hub):\n    return (hub.field_level_extra, hub.field_level2, hub.field_levelé)\n",
        )
        self._track("src/reader.ts", "const longer = hub.fieldLevel$extra;\n")
        result, out = self._rename("fieldLevel")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        patches = json.loads(out.read_text())["patches"]
        self.assertEqual({p["file"] for p in patches}, {"src/hub.py"})
        self.assertIn("self.priority = level", patches[0]["new"])

        reader.write_text(reader.read_text() + "    return hub. field_level\n", encoding="utf-8")
        result, out = self._rename("fieldLevel")

        self._refused(result, out, "src/reader.py:3")
        self.assertNotIn("src/reader.py:2", result.stdout)
        self.assertNotIn("src/reader.ts:", result.stdout)

    def test_missing_or_nontext_supported_source_refuses(self):
        for state, content in (("missing", None), ("non-utf8", b"\xff"), ("binary", b"\0")):
            with self.subTest(state=state):
                source = self._track("src/unreadable.py", "# tracked source\n")
                if content is None:
                    source.unlink()
                else:
                    source.write_bytes(content)

                result, out = self._rename()

                self._refused(result, out, "src/unreadable.py")
                self.assertIn("self.level = level", (self.repo / "src/hub.py").read_text())

    def test_a_tracked_binary_database_asset_does_not_block_complete_coverage(self):
        asset = self.repo / "cache.sqlite"
        with closing(sqlite3.connect(asset)) as conn, conn:
            conn.execute("CREATE TABLE cache (key TEXT PRIMARY KEY, value TEXT)")
        _git(self.repo, "add", "cache.sqlite")
        before = asset.read_bytes()

        result, out = self._rename()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        patches = json.loads(out.read_text())["patches"]
        self.assertEqual({p["file"] for p in patches}, {"src/hub.py"})
        self.assertIn("self.priority = level", patches[0]["new"])
        self.assertEqual(asset.read_bytes(), before)

    def test_an_explicit_stored_mapping_propagates_but_a_shared_name_does_not(self):
        self.repo = self.tmp / "orders"
        shutil.copytree(_FIXTURES / "estate_repo", self.repo)
        _commit_repo(self.repo)
        self.store = self.tmp / "orders-estate.db"
        self._load_store("estate_store.sql", self.store)
        self.target = "src/app.py::Order"
        plan = self._run("plan", self.target, "--change", "rename_field", "--json")
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertNotIn("src/util.ts", _plan_json(plan.stdout)["files_affected"])
        result, out = self._rename("status", "provider_status")
        self._refused(result, out, "src/util.ts:6")

        # Copy the authentic stored edge at estate_store.sql:77, change its endpoints/kind,
        # and run the real adapter (estate_db.build_patch_db) over that explicit relationship.
        # Every other field retains the indexer's stored shape; no graph JSON is hand-built.
        with closing(sqlite3.connect(self.store)) as conn, conn:
            conn.row_factory = sqlite3.Row
            symbols = dict(conn.execute("SELECT sym, sid FROM symbols"))
            source = "ts-python . . . src/app/Order#"
            target = "ts-typescript . . . src/util/Order#"
            row = dict(conn.execute("SELECT * FROM edges WHERE source = 8 AND target = 9").fetchone())
            data = json.loads(row["data"])
            data.update(source=source, target=target, kind={"other": "maps_to"})
            row.update(source=symbols[source], target=symbols[target],
                       kind=json.dumps(data["kind"]), data=json.dumps(data))
            columns = list(row)
            conn.execute(f"INSERT INTO edges ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                         [row[column] for column in columns])
        estate_db.build_patch_db(self.store, self.db)

        plan = self._run("plan", self.target, "--change", "rename_field", "--json")
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertEqual(set(_plan_json(plan.stdout)["files_affected"]), {"src/app.py", "src/util.ts"})
        result, out = self._rename("status", "provider_status")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        patches = json.loads(out.read_text())["patches"]
        self.assertEqual({p["file"] for p in patches}, {"src/app.py", "src/util.ts"})
        self.assertTrue(any("o.provider_status" in p["new"] for p in patches))

    def test_a_symlinked_parent_cannot_read_outside_the_repository(self):
        reader = self._track("linked/reader.py", "# inside the repository\n")
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "reader.py").write_text("return hub.level\n", encoding="utf-8")
        reader.unlink()
        reader.parent.rmdir()
        reader.parent.symlink_to(outside, target_is_directory=True)
        original_open = Path.open

        def inside_only(path, *args, **kwargs):
            self.assertFalse(path.resolve().is_relative_to(outside.resolve()),
                             "coverage read outside the repository")
            return original_open(path, *args, **kwargs)

        cwd = Path.cwd()
        engine = PropagationEngine(self.db)
        try:
            os.chdir(self.repo)
            with mock.patch.object(Path, "open", inside_only):
                patches = engine.generate_patches(ChangeSpec(
                    change_type=ChangeType.RENAME_FIELD, target_symbol_id=self.target,
                    old_name="level", new_name="priority"))
        finally:
            os.chdir(cwd)
            engine.close()
        self.assertTrue(patches.has_errors)
        self.assertEqual(patches.patches, [])
        self.assertIn("linked/reader.py", "\n".join(patches.errors))


if __name__ == "__main__":
    unittest.main()
