"""Python rename scope from authentic estate rows (wicked-garden#1661).

The Hub tree and store are the recorded index fixture documented in
test_patch_scope_broker._many_repo and fixtures/estate_scope_many_store.sql:1-3.
Additional classes model source the graph has not indexed; their rows are never
invented. Each call uses the same symbol conversion as PropagationEngine.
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
from test_patch_scope_broker import _commit_repo, _env, _many_repo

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
            conn.executescript((_FIXTURES / "estate_scope_many_store.sql").read_text(encoding="utf-8"))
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
        self.original = self.hub.read_text(encoding="utf-8")

    def _generate(self, content=None, spec=None):
        if content is not None:
            self.hub.write_text(content, encoding="utf-8")
        _commit_repo(self.repo)
        previous = Path.cwd()
        os.chdir(self.repo)
        try:
            return self.engine.generate_patches(spec or self.spec)
        finally:
            os.chdir(previous)

    def _assert_refused(self, patches, location="src/hub.py"):
        self.assertTrue(patches.has_errors, patches.warnings)
        self.assertEqual(patches.patches, [])
        self.assertIn(location, "\n".join(patches.errors))

    def _set_hub_start(self, start):
        # Retain the authentic symbol identity, changing only its recorded source location.
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE symbols SET line_start = ? WHERE id = ?", (start, self.source.id))

    def _cli(self, *args, db=None, input_text=None):
        return subprocess.run(
            [sys.executable, str(_PATCH_DIR / "patch.py"), "--db", str(db or self.db), *args],
            cwd=self.repo, env=_env(), input=input_text, capture_output=True,
            text=True, encoding="utf-8", timeout=60,
        )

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
        self.hub.write_text(self.hub.read_text(encoding="utf-8") + sensor, encoding="utf-8")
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
        self.assertIn("src/hub.py:8", "\n".join(patches.warnings))

    @unittest.skipUnless(shutil.which("git"), "CLI apply checks the tracked repository")
    def test_host_cli_generation_and_apply_preserve_the_unrelated_class(self):
        sensor = (
            "\nclass Sensor:\n"
            "    status: str\n"
            "    def read(self):\n"
            "        return self.status\n"
        )
        self.hub.write_text(self.hub.read_text(encoding="utf-8") + sensor, encoding="utf-8")
        _commit_repo(self.repo)
        output = self.tmp / "patches.json"
        cli = [sys.executable, str(_PATCH_DIR / "patch.py"), "--db", str(self.db)]

        generated = subprocess.run(
            [*cli, "rename", "src/hub.py::Hub", "--old", "status", "--new", "provider_status",
             "--output", str(output)],
            cwd=self.repo, env=_env(), capture_output=True, text=True, encoding="utf-8", timeout=60,
        )

        self.assertEqual(generated.returncode, 0, generated.stdout + generated.stderr)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual([(patch["file"], patch["line_start"]) for patch in saved["patches"]],
                         [("src/hub.py", 3)])
        applied = subprocess.run(
            [*cli, "apply", str(output)], cwd=self.repo, env=_env(), input="y\n",
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        content = self.hub.read_text(encoding="utf-8")
        self.assertIn("self.provider_status = status", content)
        self.assertTrue(content.endswith(sensor))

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
        self.hub.write_text("# source moved\n" + self.original, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unique Python class"):
            self._patches("\nclass Hub:\n    def read(self):\n        return self.status\n")

    def test_indexed_caller_scope_preserves_an_unrelated_class(self):
        store = self.tmp / "callers-estate.db"
        db = self.tmp / "callers-symbols.db"
        with closing(sqlite3.connect(store)) as conn, conn:
            conn.executescript((_FIXTURES / "estate_scope_store.sql").read_text(encoding="utf-8"))
        estate_db.build_patch_db(store, db)
        engine = PropagationEngine(db)
        self.addCleanup(engine.close)
        caller = self.repo / "src/service.py"
        caller.write_text(
            (_FIXTURES / "estate_scope_repo/src/service.py").read_text(encoding="utf-8")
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

        lines = PythonGenerator.rename_scope_lines(symbol, self.hub.read_text(encoding="utf-8"))

        self.assertEqual(lines, {1, 2, 3})

    def test_duplicate_class_without_recorded_start_is_refused(self):
        symbol = asdict(self.source)
        symbol.pop("line_start")
        content = self.hub.read_text(encoding="utf-8") + "\nclass Hub:\n    status = 'other'\n"

        with self.assertRaisesRegex(ValueError, "does not identify a unique Python class"):
            PythonGenerator.rename_scope_lines(symbol, content)

    def test_captured_receivers_and_class_evaluation_contexts_refuse(self):
        # These appended declarations are unindexed source, not fabricated graph responses.
        cases = {
            "class body": "            class Snapshot:\n                value = self.status\n",
            "class decorator": "            @register(self.status)\n            class Snapshot:\n                pass\n",
            "class keyword": "            class Snapshot(metaclass=choose(self.status)):\n                pass\n",
            "captured method": "            class Snapshot:\n                def read(this):\n                    return self.status\n",
            "method default": "            class Snapshot:\n                def read(this, value=self.status):\n                    return value\n",
            "method decorator": "            class Snapshot:\n                @register(self.status)\n                def read(this):\n                    return 1\n",
            "static method": "            class Snapshot:\n                @staticmethod\n                def read(self):\n                    return self.status\n",
            "nested function parameter": "            class Snapshot:\n                def read(self):\n                    def other(self):\n                        return self.status\n                    return other\n",
        }
        for label, nested in cases.items():
            with self.subTest(context=label):
                content = self.original + "\n    def snapshot(self):\n" + nested
                patches = self._generate(content)
                self._assert_refused(patches)

    def test_a_selected_method_does_not_waive_its_sibling_reads(self):
        # Resolve the real constructor row exported by estate; no new relationship is inserted.
        with closing(sqlite3.connect(self.db)) as conn:
            target = conn.execute("SELECT id FROM symbols WHERE name = '__init__' "
                                  "AND file_path = 'src/hub.py'").fetchone()[0]
        spec = ChangeSpec(change_type=ChangeType.RENAME_FIELD, target_symbol_id=target,
                          old_name="status", new_name="provider_status")
        content = self.original + "\n    def read(self):\n        return self.status\n"
        patches = self._generate(content, spec)
        self._assert_refused(patches)
        self.assertIn("src/hub.py:6", "\n".join(patches.errors))

    def test_reverse_transitive_uncertain_and_shadowed_inheritance_refuse(self):
        base = "class Base:\n    def read(self):\n        return self.status\n\n"
        cases = {
            "reverse": base + self.original.replace("class Hub:", "class Hub(Base):"),
            "transitive": base + "class Mid(Base):\n    pass\n\n" + self.original.replace("class Hub:", "class Hub(Mid):"),
            "uncertain": base + self.original.replace("class Hub:", "class Hub(select_base()):"),
            "shadowed object": self.original + "\nobject = Hub\n\nclass Sensor(object):\n    def read(self):\n        return self.status\n",
        }
        for label, content in cases.items():
            with self.subTest(inheritance=label):
                start = next(i for i, line in enumerate(content.split("\n"), 1) if line.startswith("class Hub"))
                self._set_hub_start(start)
                self._assert_refused(self._generate(content))

    def test_selected_declaration_decorators_are_renamed_at_either_recorded_start(self):
        with closing(sqlite3.connect(self.db)) as conn:
            method_id = conn.execute("SELECT id FROM symbols WHERE name = '__init__' "
                                     "AND file_path = 'src/hub.py'").fetchone()[0]
        method_spec = ChangeSpec(change_type=ChangeType.RENAME_FIELD, target_symbol_id=method_id,
                                 old_name="status", new_name="provider_status")
        method = self.engine.plan_propagation(method_spec).source_symbol
        cases = (
            (self.source, "@register(config.status)\n" + self.original, (1, 2), {1, 4}),
            (method, "class Hub:\n    @register(config.status)\n    def __init__(self, status):\n        self.status = status\n", (2, 3), {2, 4}),
        )
        for stored, content, starts, expected in cases:
            for start in starts:
                with self.subTest(kind=stored.type, start=start):
                    symbol = asdict(stored)
                    symbol["line_start"] = start
                    patches = PythonGenerator().generate(self.spec, symbol, content)
                    self.assertEqual({p.line_start for p in patches}, expected)
                    self.hub.write_text(content, encoding="utf-8")
                    for patch in patches:
                        patch.file_path = str(self.hub)
                    rendered = TransactionalApplicator(patches)._patched_text(str(self.hub), patches)
                    self.assertIn("register(config.provider_status)", rendered)
                    self.assertIn("self.provider_status = status", rendered)

    def test_decorated_indexed_caller_is_part_of_the_full_rename(self):
        caller = self.repo / "src/callers.py"
        original = caller.read_text(encoding="utf-8")
        # Replace an existing blank physical line so all other authentic caller starts remain valid.
        content = original.replace("\n\ndef use_000():", "\n@register(Hub.status)\ndef use_000():", 1)
        content = content.replace("return Hub(0)", "return Hub(0).status", 1)
        caller.write_text(content, encoding="utf-8")
        patches = self._generate()
        self.assertEqual(patches.errors, [])
        caller_patches = [p for p in patches.patches if p.file_path == "src/callers.py"]
        self.assertEqual({p.line_start for p in caller_patches}, {3, 5})
        rendered = TransactionalApplicator(caller_patches)._patched_text(str(caller), caller_patches)
        self.assertIn("@register(Hub.provider_status)", rendered)
        self.assertIn("return Hub(0).provider_status", rendered)

    def test_physical_python_lines_keep_unrelated_warning_offsets(self):
        sensor = "class Sensor:\n    def read(self):\n        return self.status\n"
        for separator in ("\u2028", "\u2029", "\f", "\v"):
            with self.subTest(separator=repr(separator)):
                content = self.original + f'\nmarker = "é{separator}é"\n' + sensor
                patches = self._generate(content)
                self.assertEqual(patches.errors, [])
                self.assertEqual([p.line_start for p in patches.patches], [3])
                line = content[:content.rindex("self.status")].count("\n") + 1
                self.assertIn(f"src/hub.py:{line}", "\n".join(patches.warnings))
                rendered = TransactionalApplicator(patches.patches)._patched_text(str(self.hub), patches.patches)
                self.assertTrue(rendered.endswith(sensor))

    def test_utf8_bom_declaration_generates_and_applies_a_real_patch(self):
        self.hub.write_text("\ufeffclass Hub:\n    status: str\n", encoding="utf-8")
        _commit_repo(self.repo)
        output = self.tmp / "bom-patches.json"
        result = self._cli("rename", self.source.id, "--old", "status", "--new", "provider_status",
                           "--output", str(output))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual([p["line_start"] for p in saved["patches"]], [2])
        applied = self._cli("apply", str(output), input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertEqual(self.hub.read_text(encoding="utf-8"), "\ufeffclass Hub:\n    provider_status: str\n")

    def test_aliased_planned_paths_preserve_each_stored_identity(self):
        # Both path spellings refer to the authentic 120-caller file. The first caller's stale
        # identity must survive coalescing with the later, valid canonical-path caller group.
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE symbols SET file_path = './src/callers.py', name = 'stale_use_000' "
                         "WHERE name = 'use_000' AND file_path = 'src/callers.py'")
        patches = self._generate()
        self._assert_refused(patches, "callers.py")

    def test_unsupported_symbol_kinds_cannot_open_the_whole_file(self):
        content = self.original + "\nclass Sensor:\n    def read(self):\n        return self.status\n"
        for kind in ("import", "field", "attribute", "property", "variable", "unrecognized_kind"):
            with self.subTest(kind=kind):
                # Explicit malformed/unsupported input derived from a real row, not a fake export.
                symbol = asdict(self.source)
                symbol.update(type=kind, line_start=3, line_end=3)
                with self.assertRaisesRegex(ValueError, "(?i)(unsupported|cannot|refus)"):
                    PythonGenerator().generate(self.spec, symbol, content)

    def test_valid_aliased_callers_keep_both_edits_after_cli_apply(self):
        caller = self.repo / "src/callers.py"
        content = caller.read_text(encoding="utf-8")
        for number in (0, 1):
            content = content.replace(f"return Hub({number})", f"return Hub({number}).status", 1)
        caller.write_text(content, encoding="utf-8")
        # Keep both authentic caller identities and physical lines. Only one stored path
        # spelling changes; the real exporter/adapter's other rows and edges stay intact.
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE symbols SET file_path = './src/callers.py' "
                         "WHERE name = 'use_000' AND file_path = 'src/callers.py'")
        _commit_repo(self.repo)
        output = self.tmp / "aliased-patches.json"
        result = self._cli("rename", self.source.id, "--old", "status", "--new", "provider_status",
                           "--output", str(output))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual({p["line_start"] for p in saved["patches"]
                          if (self.repo / p["file"]).resolve() == caller.resolve()}, {5, 9})
        applied = self._cli("apply", str(output), input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertEqual(caller.read_text(encoding="utf-8"),
                         content.replace(".status", ".provider_status"))
        self.assertIn("self.provider_status = status", self.hub.read_text(encoding="utf-8"))

    def test_no_match_stale_ambiguous_and_invalid_python_identities_refuse(self):
        no_match = self.original.replace("status", "mode")
        cases = (
            (dict(asdict(self.source), line_start=99), no_match),
            ({key: value for key, value in asdict(self.source).items() if key != "line_start"},
             no_match + "\nclass Hub:\n    mode = 'other'\n"),
            (asdict(self.source), "class Hub:\n    invalid !\n"),
        )
        for symbol, content in cases:
            with self.subTest(start=symbol.get("line_start"), content=content):
                with self.assertRaises((ValueError, SyntaxError)):
                    PythonGenerator().generate(self.spec, symbol, content)

    def test_moved_identity_cli_refuses_without_saved_output(self):
        self.hub.write_text("# moved\n" + self.original.replace("status", "mode"), encoding="utf-8")
        _commit_repo(self.repo)
        output = self.tmp / "stale-patches.json"
        result = self._cli("rename", self.source.id, "--old", "status", "--new", "provider_status",
                           "--output", str(output))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("unique Python class", result.stdout + result.stderr)
        self.assertFalse(output.exists())
        self.assertFalse((output.parent / "manifest.json").exists())

    def test_inherited_and_arbitrary_receivers_remain_named_refusals(self):
        for extra in (
            "\nclass Sensor(Hub):\n    def read(self):\n        return self.status\n",
            "\nclass Sensor:\n    def read(self, other):\n        return other.status\n",
        ):
            with self.subTest(source=extra):
                content = self.original + extra
                patches = self._generate(content)
                self._assert_refused(patches)
                line = content[:content.rindex(".status")].count("\n") + 1
                self.assertIn(f"src/hub.py:{line}", "\n".join(patches.errors))

    def test_full_class_to_indexed_caller_propagation_preserves_sensor(self):
        # estate_scope_store.sql:94 is the real second Checkout.handle -> Order call edge.
        # Copy only its two complete source files; no ExportScope or graph response is invented.
        self.repo = self.tmp / "orders"
        (self.repo / "src").mkdir(parents=True)
        for name in ("app.py", "service.py"):
            shutil.copyfile(_FIXTURES / "estate_scope_repo/src" / name, self.repo / "src" / name)
        sensor = "\nclass Sensor:\n    def read(self):\n        return self.status\n"
        caller = self.repo / "src/service.py"
        caller.write_text(caller.read_text(encoding="utf-8") + sensor, encoding="utf-8")
        _commit_repo(self.repo)
        store, db = self.tmp / "order-estate.db", self.tmp / "order-symbols.db"
        with closing(sqlite3.connect(store)) as conn, conn:
            conn.executescript((_FIXTURES / "estate_scope_store.sql").read_text(encoding="utf-8"))
        estate_db.build_patch_db(store, db)
        output = self.tmp / "order-patches.json"
        result = self._cli("rename", "src/app.py::Order", "--old", "status", "--new", "provider_status",
                           "--output", str(output), db=db)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual({(p["file"], p["line_start"]) for p in saved["patches"]},
                         {("src/app.py", 8), ("src/app.py", 11), ("src/service.py", 14)})
        self.assertIn("src/service.py:18", "\n".join(saved["warnings"]))
        applied = self._cli("apply", str(output), db=db, input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertIn("return order.provider_status", caller.read_text(encoding="utf-8"))
        self.assertTrue(caller.read_text(encoding="utf-8").endswith(sensor))


if __name__ == "__main__":
    unittest.main()
