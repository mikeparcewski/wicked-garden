"""Python rename scope from authentic estate rows (wicked-garden#1658).

The Hub tree and store are the recorded index fixture documented in
test_patch_scope_broker._many_repo and fixtures/estate_scope_many_store.sql:1-3.
Additional classes model source the graph has not indexed; their rows are never
invented. Each call uses the same symbol conversion as PropagationEngine.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
_PATCH_DIR = _TESTS.parent
for _path in (_PATCH_DIR, _TESTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import estate_db
from generators import ChangeSpec, ChangeType
from generators.propagation_engine import PropagationEngine
from generators.python_generator import PythonGenerator
from safety import TransactionalApplicator
from test_patch_scope_broker import _commit_repo, _many_repo

_FIXTURES = _TESTS / "fixtures"


class PythonRenameScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = self.tmp / "repo"
        _many_repo(self.repo)
        self.hub = self.repo / "src/hub.py"
        # Keep the real class/function spans while using the field from the report.
        self.hub.write_text(
            self.hub.read_text(encoding="utf-8").replace("level", "status"),
            encoding="utf-8",
        )
        store = self.tmp / "estate.db"
        self.db = self.tmp / "symbols.db"
        with closing(sqlite3.connect(store)) as conn, conn:
            conn.executescript((_FIXTURES / "estate_scope_many_store.sql").read_text())
        estate_db.build_patch_db(store, self.db)
        self.engine = PropagationEngine(self.db)
        self.addCleanup(self.engine.close)
        self.spec = ChangeSpec(
            change_type=ChangeType.RENAME_FIELD,
            target_symbol_id="src/hub.py::Hub",
            old_name="status",
            new_name="provider_status",
        )
        self.source = self.engine.plan_propagation(self.spec).source_symbol

    def _patches(self, extra):
        self.hub.write_text(self.hub.read_text(encoding="utf-8") + extra, encoding="utf-8")
        return self.engine._generate_file_patches(self.spec, str(self.hub), [self.source])

    def test_class_rename_preserves_an_unrelated_class_in_the_same_file(self):
        patches = self._patches(
            "\nclass Sensor:\n"
            "    status: str\n"
            "    def read(self):\n"
            "        return self.status\n"
        )

        self.assertEqual([patch.line_start for patch in patches], [3])
        self.assertEqual(patches[0].new_content, "        self.provider_status = status")

    @unittest.skipUnless(shutil.which("git"), "coverage enumerates tracked files")
    def test_engine_generation_preserves_the_unrelated_class(self):
        sensor = (
            "\nclass Sensor:\n"
            "    status: str\n"
            "    def read(self):\n"
            "        return self.status\n"
        )
        self.hub.write_text(self.hub.read_text() + sensor, encoding="utf-8")
        _commit_repo(self.repo)
        previous = Path.cwd()
        os.chdir(self.repo)
        try:
            patches = self.engine.generate_patches(self.spec)
            self.assertEqual(patches.errors, [])
            self.assertEqual([(p.file_path, p.line_start) for p in patches.patches],
                             [("src/hub.py", 3)])
            applicator = TransactionalApplicator(patches.patches)
            rendered = applicator._patched_text("src/hub.py", patches.patches)
        finally:
            os.chdir(previous)

        self.assertIn("self.provider_status = status", rendered)
        self.assertTrue(rendered.endswith(sensor))

    def test_recorded_start_distinguishes_duplicate_class_names(self):
        patches = self._patches(
            "\nclass Hub:\n"
            "    def read(self):\n"
            "        return self.status\n"
        )

        self.assertEqual([patch.line_start for patch in patches], [3])

    def test_nested_class_fields_do_not_belong_to_the_outer_target(self):
        patches = self._patches(
            "\n    class Sensor:\n"
            "        status: str\n"
            "        def read(self):\n"
            "            return self.status\n"
        )

        self.assertEqual([patch.line_start for patch in patches], [3])

    def test_moved_class_identity_does_not_fall_back_to_all_matching_classes(self):
        self.hub.write_text("# source moved\n" + self.hub.read_text(), encoding="utf-8")

        patches = self._patches(
            "\nclass Hub:\n"
            "    def read(self):\n"
            "        return self.status\n"
        )

        self.assertEqual(patches, [])

    def test_indexed_caller_scope_preserves_an_unrelated_class(self):
        store = self.tmp / "callers-estate.db"
        db = self.tmp / "callers-symbols.db"
        with closing(sqlite3.connect(store)) as conn, conn:
            conn.executescript((_FIXTURES / "estate_scope_store.sql").read_text())
        estate_db.build_patch_db(store, db)
        engine = PropagationEngine(db)
        self.addCleanup(engine.close)
        caller = self.repo / "src/service.py"
        caller.write_text(
            (_FIXTURES / "estate_scope_repo/src/service.py").read_text()
            + "\nclass Sensor:\n"
              "    def read(self):\n"
              "        return self.status\n",
            encoding="utf-8",
        )
        spec = ChangeSpec(
            change_type=ChangeType.RENAME_FIELD,
            target_symbol_id="src/service.py::handle#2",
            old_name="status",
            new_name="provider_status",
        )
        source = engine.plan_propagation(spec).source_symbol

        patches = engine._generate_file_patches(spec, str(caller), [source])

        self.assertEqual([patch.line_start for patch in patches], [14])
        self.assertEqual(patches[0].new_content, "        return order.provider_status")

    def test_unique_class_without_recorded_start_has_a_resolved_scope(self):
        symbol = asdict(self.source)
        symbol.pop("line_start")

        lines = PythonGenerator.rename_scope_lines(symbol, self.hub.read_text())

        self.assertEqual(lines, {1, 2, 3})

    def test_duplicate_class_without_recorded_start_is_refused(self):
        symbol = asdict(self.source)
        symbol.pop("line_start")
        content = self.hub.read_text() + "\nclass Hub:\n    status = 'other'\n"

        with self.assertRaisesRegex(ValueError, "does not identify a unique Python class"):
            PythonGenerator.rename_scope_lines(symbol, content)


if __name__ == "__main__":
    unittest.main()
