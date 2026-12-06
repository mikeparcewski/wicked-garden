"""Static field reads must not survive a successful partial rename (garden#1661).

The scratch source is indexed with the installed wicked-estate CLI when available.
The CI fallback is its authentic SQLite export, with writer provenance in the SQL
header. Both paths use the real adapter, patch CLI, serializer and applicator.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
_PATCH_DIR = _TESTS.parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from test_patch_scope_broker import _commit_repo, _env, _plan_json

_FIXTURES = _TESTS / "fixtures"


class StaticKeyRenameTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        self.repo = self.tmp / "repo"
        shutil.copytree(_FIXTURES / "static_key_repo", self.repo)
        self.source = self.repo / "src/hub.py"
        self.original = self.source.read_text(encoding="utf-8")
        self.store = self.tmp / "estate.db"
        self.db = self.tmp / "symbols.db"
        self.env = _env()
        # The lane runner supplies its scratch home. Standalone CI uses this disposable home.
        self.env["WICKED_HOME"] = os.environ.get("WICKED_HOME", str(self.tmp / "wicked-home"))
        Path(self.env["WICKED_HOME"]).mkdir(parents=True, exist_ok=True)
        self._index_current_source(initial=True)

    def _index_current_source(self, *, initial=False):
        head = _commit_repo(self.repo)
        if initial:
            # Check the exact original writer revision before reducing the positive seed
            # or intentionally adding new syntax to exercise incomplete graph coverage.
            header = (_FIXTURES / "static_key_store.sql").read_text(encoding="utf-8").splitlines()[:5]
            recorded = re.search(r"at ([0-9a-f]{40})\.", "\n".join(header))
            self.assertIsNotNone(recorded, "the authentic SQL header must identify its source commit")
            self.assertEqual(head, recorded.group(1), "fixture moved: regenerate the real estate export")
        executable = shutil.which("wicked-estate")
        # Every intentional revision gets a new scratch store, in both execution modes.
        if self.store.exists():
            self.store.unlink()
        if executable:
            indexed = subprocess.run(
                [executable, "index", str(self.repo), "--db", str(self.store)],
                cwd=self.repo, env=self.env, capture_output=True, text=True,
                encoding="utf-8", timeout=60,
            )
            self.assertEqual(indexed.returncode, 0, indexed.stdout + indexed.stderr)
        else:
            # This is the real full-source store, not graph JSON synthesized for the test.
            # Variants deliberately exercise a partial graph against the recorded baseline:
            # the positive seed removes readers and review regressions replace/add readers.
            # Hub's recorded name/start stays put; no graph rows or hashes are fabricated.
            with closing(sqlite3.connect(self.store)) as connection, connection:
                connection.executescript((_FIXTURES / "static_key_store.sql").read_text(encoding="utf-8"))
        self._translate_store()

    def _translate_store(self):
        translated = subprocess.run(
            [sys.executable, str(_PATCH_DIR / "estate_db.py"), "--estate-db", str(self.store),
             "--out", str(self.db)],
            cwd=self.repo, env=self.env, capture_output=True, text=True,
            encoding="utf-8", timeout=60,
        )
        self.assertEqual(translated.returncode, 0, translated.stdout + translated.stderr)
        with closing(sqlite3.connect(self.db)) as connection:
            source = connection.execute("SELECT name, type FROM symbols WHERE id = 'src/hub.py::Hub'").fetchone()
        self.assertEqual(source, ("Hub", "class"))

    def _cli(self, *arguments, input_text=None):
        return subprocess.run(
            [sys.executable, str(_PATCH_DIR / "patch.py"), "--db", str(self.db), *arguments],
            cwd=self.repo, env=self.env, input=input_text, capture_output=True, text=True,
            encoding="utf-8", timeout=60,
        )

    def _rename(self, output, old="status"):
        return self._cli("rename", "src/hub.py::Hub", "--old", old, "--new", "provider_status",
                         "--output", str(output))

    def _assert_refusal_and_no_mutation(self, result, output, existing):
        before = self.source.read_bytes()
        key_lines = sorted(node.lineno for node in ast.walk(ast.parse(self.original))
                           if isinstance(node, ast.Constant) and node.value == "status")
        self.assertEqual(len(key_lines), 8, "all four read forms have inline and multiline cases")
        with self.subTest(contract="generation refuses"):
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        with self.subTest(contract="zero patches"):
            self.assertIn("Patches: 0", result.stdout)
        for line in key_lines:
            with self.subTest(contract="named static read", line=line):
                self.assertIn(f"src/hub.py:{line}", result.stdout + result.stderr)
        manifest = output.parent / "manifest.json"
        if existing:
            with self.subTest(contract="saved output invalidated"):
                saved = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(saved["patches"], [])
                self.assertTrue(saved["errors"])
            with self.subTest(contract="manifest invalidated"):
                saved_manifest = json.loads(manifest.read_text(encoding="utf-8"))
                self.assertTrue(saved_manifest["has_errors"])
                self.assertEqual(saved_manifest["patch_count"], 0)
        else:
            with self.subTest(contract="new output absent"):
                self.assertFalse(output.exists())
                self.assertFalse(manifest.exists())
        # Run both real apply modes even on the red implementation. They must reject the
        # refused output; any unexpected successful apply only touches this scratch source.
        for extra in (("--dry-run",), ()):
            applied = self._cli("apply", str(output), *extra, input_text="y\n")
            with self.subTest(contract="apply rejects", mode=extra):
                self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            with self.subTest(contract="source unchanged", mode=extra):
                self.assertEqual(self.source.read_bytes(), before)
        # Execute only the fixed scratch fixture to expose a silent successful partial apply:
        # asdict/__dict__ fail, getattr fails, and hasattr changes from True to False.
        checked = subprocess.run(
            [sys.executable, "-c",
             "import json, runpy; n=runpy.run_path('src/hub.py'); "
             "print(json.dumps({name: value(n['Hub']('ready')) for name, value in n.items() "
             "if name.startswith('read_')}))"],
            cwd=self.repo, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        with self.subTest(contract="all original readers still work"):
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            values = json.loads(checked.stdout)
            self.assertEqual(len(values), 8)
            self.assertEqual(values, {name: True if "hasattr" in name else "ready" for name in values})

    def test_fresh_index_static_reads_refuse_new_output_and_apply(self):
        output = self.tmp / "new-output" / "patches.json"
        output.parent.mkdir()
        before = self.source.read_bytes()
        result = self._rename(output)
        self.assertEqual(self.source.read_bytes(), before, "generation cannot mutate source")
        self._assert_refusal_and_no_mutation(result, output, existing=False)

    def test_static_read_refusal_invalidates_a_real_earlier_success(self):
        self.source.write_text(self.original.split("\ndef read_asdict", 1)[0], encoding="utf-8")
        self._index_current_source()
        output = self.tmp / "existing-output" / "patches.json"
        output.parent.mkdir()
        seeded = self._rename(output)
        self.assertEqual(seeded.returncode, 0, seeded.stdout + seeded.stderr)
        self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["patches"])

        self.source.write_text(self.original, encoding="utf-8")
        self._index_current_source()
        before = self.source.read_bytes()
        result = self._rename(output)
        self.assertEqual(self.source.read_bytes(), before, "refused rerun cannot mutate source")
        self._assert_refusal_and_no_mutation(result, output, existing=True)

    def _assert_variant_refused(self, expression, number, *, expected=None, imports=(), body=None, literal="status"):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        statements = [f"import {name}" for name in imports]
        statements.extend(body.splitlines() if body is not None else [f"return {expression}"])
        content = prefix + "\ndef read_variant(obj):\n" + "\n".join("    " + line for line in statements) + "\n"
        self.source.write_text(content, encoding="utf-8")
        self._index_current_source()
        key_line = next(node.lineno for node in ast.walk(ast.parse(content))
                        if isinstance(node, ast.Constant) and node.value == literal)
        output = self.tmp / f"variant-{number}" / "patches.json"
        output.parent.mkdir()
        before = self.source.read_bytes()
        result = self._rename(output)
        with self.subTest(contract="generation refuses"):
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Patches: 0", result.stdout)
        with self.subTest(contract="named literal"):
            self.assertIn(f"src/hub.py:{key_line}", result.stdout + result.stderr)
        with self.subTest(contract="no saved output"):
            self.assertFalse(output.exists())
            self.assertFalse((output.parent / "manifest.json").exists())
        for extra in (("--dry-run",), ()):
            applied = self._cli("apply", str(output), *extra, input_text="y\n")
            with self.subTest(contract="apply rejects", mode=extra):
                self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            with self.subTest(contract="source unchanged", mode=extra):
                self.assertEqual(self.source.read_bytes(), before)
        checked = subprocess.run(
            [sys.executable, "-c", "import runpy; n=runpy.run_path('src/hub.py'); "
             "print(repr(n['read_variant'](n['Hub']('ready'))))"],
            cwd=self.repo, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        with self.subTest(contract="original reader still works"):
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
            self.assertEqual(checked.stdout.strip(), expected if expected is not None
                             else "True" if "hasattr" in expression else "'ready'")

    def test_literal_unpacked_reflection_arguments_refuse(self):
        expressions = (
            'getattr(obj, *("status",))',
            'getattr(*(obj, "status"))',
            'hasattr(obj, *("status",))',
            'hasattr(*(obj, "status"))',
        )
        for number, expression in enumerate(expressions):
            with self.subTest(reader=expression):
                self._assert_variant_refused(expression, number)

    def test_expression_free_fstring_static_reads_refuse(self):
        expressions = (
            'asdict(obj)[f"status"]',
            'obj.__dict__[f"status"]',
            'getattr(obj, f"status")',
            'hasattr(obj, f"status")',
        )
        for number, expression in enumerate(expressions):
            with self.subTest(reader=expression):
                self._assert_variant_refused(expression, number)

    def test_mapping_methods_and_each_membership_position_refuse(self):
        cases = (
            ('asdict(obj).get("status")', "'ready'"),
            ('obj.__dict__.pop("status")', "'ready'"),
            ('asdict(obj).setdefault("status", "fallback")', "'ready'"),
            ('dict.get(asdict(obj), "status")', "'ready'"),
            ('dict.pop(asdict(obj), "status")', "'ready'"),
            ('dict.setdefault(asdict(obj), "status", "fallback")', "'ready'"),
            ('"status" in asdict(obj)', "True"),
            ('"status" not in asdict(obj)', "False"),
            ('"a" < "status" in asdict(obj)', "True"),
            ('"a" < "status" not in asdict(obj)', "False"),
        )
        for number, (expression, expected) in enumerate(cases):
            with self.subTest(reader=expression):
                self._assert_variant_refused(expression, number, expected=expected)

    def test_setters_operator_getters_and_mapping_patterns_refuse(self):
        cases = (
            ('(setattr(obj, "status", "updated"), asdict(obj))[1]', "{'status': 'updated'}", (), None, "status"),
            ('(delattr(obj, "status"), vars(obj))[1]', "{}", (), None, "status"),
            ('operator.attrgetter("status")(obj)', "'ready'", ("operator",), None, "status"),
            ('operator.itemgetter("status")(asdict(obj))', "'ready'", ("operator",), None, "status"),
            ('operator.attrgetter("child.status")(type("Box", (), {"child": obj})())',
             "'ready'", ("operator",), None, "child.status"),
            ("mapping pattern", "'ready'", (),
             'match asdict(obj):\n    case {"status": value}:\n        return value\nreturn "missing"', "status"),
        )
        for number, (expression, expected, imports, body, literal) in enumerate(cases):
            with self.subTest(reader=expression):
                self._assert_variant_refused(expression, number, expected=expected,
                                             imports=imports, body=body, literal=literal)

    def test_empty_keys_default_values_and_setter_values_are_not_field_reads(self):
        cases = (
            ("_", '{"": "ready"}[""]', "'ready'"),
            ("field_", '{"": "ready"}[""]', "'ready'"),
            ("status", 'asdict(obj).get("mode", "status")', "'status'"),
            ("status", '(setattr(obj, "mode", "status"), obj.mode)[1]', "'status'"),
        )
        for number, (old, expression, expected) in enumerate(cases):
            with self.subTest(old=old, expression=expression):
                prefix = self.original.split("\ndef read_asdict", 1)[0].replace("status: str", f"{old}: str")
                self.source.write_text(prefix + f"\ndef read_value(obj):\n    return {expression}\n", encoding="utf-8")
                self._index_current_source()
                output = self.tmp / f"value-{number}" / "patches.json"
                output.parent.mkdir()
                result = self._rename(output, old=old)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["warnings"], [])
                applied = self._cli("apply", str(output), input_text="y\n")
                self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                checked = subprocess.run(
                    [sys.executable, "-c", "import runpy; n=runpy.run_path('src/hub.py'); "
                     "print(repr(n['read_value'](n['Hub']('ready'))))"],
                    cwd=self.repo, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=30,
                )
                self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
                self.assertEqual(checked.stdout.strip(), expected)

    def _assert_annotation_variant_renames(self, content, label):
        # Keep the authentic Hub declaration at its recorded line. The installed writer
        # indexes each revision; CI's recorded channel intentionally retains a partial graph.
        self.source.write_text(content, encoding="utf-8")
        self._index_current_source()
        output = self.tmp / label / "patches.json"
        output.parent.mkdir()
        before = self.source.read_bytes()
        result = self._rename(output)
        self.assertEqual(self.source.read_bytes(), before, "generation cannot mutate source")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertTrue(saved["patches"])
        self.assertEqual(saved["errors"], [])
        self.assertEqual(saved["warnings"], [])
        manifest = json.loads((output.parent / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["has_errors"])
        preview = self._cli("apply", str(output), "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        self.assertEqual(self.source.read_bytes(), before)
        applied = self._cli("apply", str(output), input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        expected = content.replace("    status:", "    provider_status:", 1)
        self.assertNotEqual(content, expected, "the intended declaration must be present")
        applied_content = self.source.read_text(encoding="utf-8")
        self.assertEqual(applied_content, expected)
        original_strings = [node.value for node in ast.walk(ast.parse(content))
                            if isinstance(node, ast.Constant) and isinstance(node.value, str)]
        applied_strings = [node.value for node in ast.walk(ast.parse(applied_content))
                           if isinstance(node, ast.Constant) and isinstance(node.value, str)]
        self.assertEqual(applied_strings, original_strings)

    def test_typing_constructs_and_builtin_generics_preserve_strings(self):
        # These aliases are outside annotation positions, so their type constructors
        # matter. No typing_extensions import is executed or dependency installed.
        cases = (
            ('from typing import Optional', 'Optional["Status"]'),
            ('from typing import Literal', 'Literal["status"]'),
            ('from typing import Literal as Choice', 'Choice["status"]'),
            ('import typing', 'typing.Literal["status"]'),
            ('import typing as t', 't.Literal["status"]'),
            ('from typing_extensions import Literal as Choice', 'Choice["status"]'),
            ('import typing_extensions', 'typing_extensions.Literal["status"]'),
            ('import typing_extensions as te', 'te.Literal["status"]'),
            ('', 'list["status"]'),
            ('', 'dict[str, "status"]'),
            ('', 'tuple["status"]'),
            ('', 'type["status"]'),
            ('', 'set["status"]'),
        )
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        for number, (imports, expression) in enumerate(cases):
            with self.subTest(type_expression=expression, imports=imports):
                content = prefix + f"\n{imports}\nAlias = {expression}\n"
                self._assert_annotation_variant_renames(content, f"typing-{number}")

    def test_annotation_positions_preserve_strings_and_other_dataclass_fields(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        # The unknown Box constructor proves that annotation position alone is enough;
        # it is neither a recognized typing import nor a builtin generic.
        cases = (
            prefix + '\ndef convert(value: Box["status"]):\n    return value\n',
            prefix + '\ndef convert() -> Box["status"]:\n    return None\n',
            prefix + '\nvalue: Box["status"]\n',
            prefix + '\ndef convert():\n    value: Box["status"] = None\n    return value\n',
            prefix.replace('status: str', 'status: Box["status"]'),
            prefix.replace('status: str', 'status: str\n    payload: Box["status"]'),
            prefix.replace('from dataclasses import asdict, dataclass',
                           'from dataclasses import asdict, dataclass; from typing import Literal')
                  .replace('status: str', 'status: str\n    payload: Literal["status"]'),
        )
        for number, content in enumerate(cases):
            with self.subTest(position=number):
                self._assert_annotation_variant_renames(content, f"annotation-{number}")

    def test_runtime_static_names_are_case_sensitive(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        expressions = (
            '{"Status": "ready"}["Status"]',
            'getattr(obj, "Status", "fallback")',
            'hasattr(obj, "Status")',
        )
        for number, expression in enumerate(expressions):
            with self.subTest(expression=expression):
                content = prefix + f"\ndef read_other(obj):\n    return {expression}\n"
                self._assert_annotation_variant_renames(content, f"case-sensitive-{number}")

    def test_annotation_exemptions_do_not_hide_runtime_values_on_the_same_line(self):
        cases = (
            ('asdict(obj)["status"]', None),
            ('obj.__dict__["status"]', None),
            ('getattr(obj, "status")', None),
            ('default', 'def read_variant(obj, value: list["status"] = getattr(Hub("ready"), "status")):\n'
                        '    return value\n'),
        )
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        for number, (expression, function) in enumerate(cases):
            with self.subTest(runtime=expression):
                function = function or ('def read_variant(obj):\n'
                                        f'    value: list["status"] = {expression}\n'
                                        '    return value\n')
                content = prefix + "\n" + function
                self.source.write_text(content, encoding="utf-8")
                self._index_current_source()
                output = self.tmp / f"annotation-runtime-{number}" / "patches.json"
                output.parent.mkdir()
                before = self.source.read_bytes()
                result = self._rename(output)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Patches: 0", result.stdout)
                # Both literals occupy this line; it must remain checked for the runtime
                # RHS/default even when the annotation subtree is exempted.
                line = next(node.lineno for node in ast.walk(ast.parse(content))
                            if isinstance(node, ast.Constant) and node.value == "status")
                self.assertIn(f"src/hub.py:{line}", result.stdout + result.stderr)
                self.assertFalse(output.exists())
                self.assertFalse((output.parent / "manifest.json").exists())
                for extra in (("--dry-run",), ()):
                    applied = self._cli("apply", str(output), *extra, input_text="y\n")
                    self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                    self.assertEqual(self.source.read_bytes(), before)

    def test_dotted_annotation_strings_are_preserved_by_real_apply(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            'from dataclasses import asdict, dataclass; from typing import Literal',
        )
        cases = (
            '    tag: Literal["job.status"]\n',
            '    tag: Literal["self.status"]\n',
            '    Kind = Literal["job.status"]\n',
            '    Kind = Literal["self.status"]\n',
            '    def typed(self, value: Literal["job.status"]) -> Literal["self.status"]:\n'
            '        return value\n',
        )
        for number, addition in enumerate(cases):
            with self.subTest(annotation=addition):
                self._assert_annotation_variant_renames(prefix + addition, f"dotted-type-{number}")
        for number, (imports, expression) in enumerate((
            ('from typing import Literal as L', 'L["job.status"]'),
            ('import typing as t', 't.Literal["job.status"]'),
        )):
            with self.subTest(imports=imports):
                content = prefix.replace('from typing import Literal', imports)
                self._assert_annotation_variant_renames(
                    content + f"    Kind = {expression}\n", f"dotted-import-{number}",
                )

    def _assert_dotted_runtime_is_not_silently_changed(
        self, content, label, expected, *, allow_refusal=True,
        expected_runtime_lines=(), forbidden_type_lines=(),
    ):
        self.source.write_text(content, encoding="utf-8")
        self._index_current_source()
        output = self.tmp / label / "patches.json"
        output.parent.mkdir()
        before = self.source.read_bytes()
        literal_lines = set()
        for node in ast.walk(ast.parse(content)):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            if re.search(r"\.status\b", node.value):
                # A multiline literal may be diagnosed at its AST start or at the
                # physical line containing the dotted text; both identify the string.
                literal_lines.update(range(node.lineno, node.end_lineno + 1))
        self.assertTrue(literal_lines)
        result = self._rename(output)
        self.assertEqual(self.source.read_bytes(), before, "generation cannot mutate source")
        if result.returncode:
            self.assertTrue(allow_refusal, result.stdout + result.stderr)
            self.assertIn("Rename refused", result.stdout + result.stderr)
            self.assertIn("Patches: 0", result.stdout)
            self.assertTrue(any(f"src/hub.py:{line}" in result.stdout + result.stderr
                                for line in literal_lines))
            self.assertFalse(output.exists())
            self.assertFalse((output.parent / "manifest.json").exists())
            for extra in (("--dry-run",), ()):
                applied = self._cli("apply", str(output), *extra, input_text="y\n")
                self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                self.assertEqual(self.source.read_bytes(), before)
            return
        saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertTrue(saved["patches"])
        self.assertEqual(saved["errors"], [])
        # Continue through real apply on the red implementation even when its warning
        # is absent: this captures the actual silent mutation, not just missing wording.
        with self.subTest(contract="named runtime warning"):
            warnings = "\n".join(saved["warnings"])
            if expected_runtime_lines:
                for line in expected_runtime_lines:
                    self.assertIn(
                        f"Rename warning: preserved dotted string at src/hub.py:{line} (status); review manually",
                        warnings,
                    )
            else:
                self.assertTrue(any(
                    f"Rename warning: preserved dotted string at src/hub.py:{line} (status); review manually"
                    in warnings for line in literal_lines
                ), warnings)
            for line in forbidden_type_lines:
                self.assertNotIn(f"src/hub.py:{line} (status)", warnings)
        manifest = json.loads((output.parent / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["has_errors"])
        preview = self._cli("apply", str(output), "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        self.assertEqual(self.source.read_bytes(), before)
        applied = self._cli("apply", str(output), input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        with self.subTest(contract="quoted text unchanged after real apply"):
            self.assertEqual(self.source.read_text(encoding="utf-8"), expected)

    def test_dotted_literal_annotation_and_value_never_silently_change(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            'from dataclasses import asdict, dataclass; from typing import Literal',
        )
        cases = (
            ('    tag: Literal["job.status"] = "job.status"\n', (8,), ()),
            ('    tag: Literal["self.status"] = "self.status"\n', (8,), ()),
            # Public #1665 repro uses this type-alias form rather than a direct annotation.
            # These exact lines are an independent oracle, not production AST helpers:
            # the authentic prefix is seven lines; only KIND's value on line 9 may warn.
            ('    Kind = Literal["job.status"]\n    KIND: Kind = "job.status"\n', (9,), (8,)),
        )
        self.assertEqual(prefix.count("\n"), 7)
        for number, (addition, runtime_lines, type_lines) in enumerate(cases):
            with self.subTest(annotation_and_value=addition):
                content = prefix + addition
                expected = content.replace("    status:", "    provider_status:", 1)
                self._assert_dotted_runtime_is_not_silently_changed(
                    content, f"dotted-value-{number}", expected, allow_refusal=False,
                    expected_runtime_lines=runtime_lines, forbidden_type_lines=type_lines,
                )

    def test_dotted_runtime_strings_beside_attributes_are_not_silently_changed(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            'from dataclasses import asdict, dataclass; from typing import Literal',
        )
        cases = (
            ('return "self.status"', 'return "self.status"'),
            ('return "job.status"', 'return "job.status"'),
            ('return "self.status", self.status', 'return "self.status", self.provider_status'),
            ('return "job.status", job.status', 'return "job.status", job.provider_status'),
            ('value: Literal["self.status"] = "self.status"; return self.status',
             'value: Literal["self.status"] = "self.status"; return self.provider_status'),
        )
        for number, (statement, changed_statement) in enumerate(cases):
            with self.subTest(statement=statement):
                content = prefix + f"    def read(self, job):\n        {statement}\n"
                expected = prefix.replace("    status:", "    provider_status:", 1)
                expected += f"    def read(self, job):\n        {changed_statement}\n"
                self._assert_dotted_runtime_is_not_silently_changed(content, f"dotted-runtime-{number}", expected)

    def test_fstring_expression_and_multiline_dotted_text_have_distinct_spans(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        cases = (
            ('return f"{self.status} job.status"', 'return f"{self.provider_status} job.status"'),
            ('return """first line\njob.status\nlast line"""',
             'return """first line\njob.status\nlast line"""'),
        )
        for number, (statement, changed_statement) in enumerate(cases):
            with self.subTest(statement=statement):
                content = prefix + f"    def read(self, job):\n        {statement}\n"
                expected = prefix.replace("    status:", "    provider_status:", 1)
                expected += f"    def read(self, job):\n        {changed_statement}\n"
                self._assert_dotted_runtime_is_not_silently_changed(
                    content, f"dotted-span-{number}", expected, allow_refusal=False,
                )

    def test_actual_attribute_nodes_still_rename_through_real_apply(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        for number, receiver in enumerate(("self", "job")):
            with self.subTest(receiver=receiver):
                content = prefix + f"    def read(self, job):\n        return {receiver}.status\n"
                self.source.write_text(content, encoding="utf-8")
                self._index_current_source()
                output = self.tmp / f"actual-attribute-{number}" / "patches.json"
                output.parent.mkdir()
                result = self._rename(output)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                saved = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(saved["errors"], [])
                self.assertEqual(saved["warnings"], [])
                self.assertTrue(saved["patches"])
                applied = self._cli("apply", str(output), input_text="y\n")
                self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                expected = content.replace("    status:", "    provider_status:", 1)
                expected = expected.replace(f"return {receiver}.status", f"return {receiver}.provider_status")
                self.assertEqual(self.source.read_text(encoding="utf-8"), expected)

    def test_decoded_strings_and_multiline_code_like_text_are_preserved(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        cases = (
            r'return "job.\x73tatus"',
            r'return "job\x2estatus"',
            'return "job." "status"',
            'return """job.status\n    status: str\n    status = 1\n    data["status"]\n"""',
        )
        for number, statement in enumerate(cases):
            with self.subTest(statement=statement):
                content = prefix + f"    def read(self):\n        {statement}\n"
                expected = content.replace("    status:", "    provider_status:", 1)
                self._assert_dotted_runtime_is_not_silently_changed(
                    content, f"decoded-{number}", expected, allow_refusal=False,
                    expected_runtime_lines=(9,),
                )

    def test_non_ascii_and_bom_offsets_edit_only_real_attribute_or_key(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        cases = (('self.status', 'self.provider_status'),
                 ('asdict(self)["status"]', 'asdict(self)["provider_status"]'))
        for bom in ("", "\ufeff"):
            for number, (expression, changed) in enumerate(cases):
                with self.subTest(bom=bool(bom), expression=expression):
                    content = bom + prefix + f'    def read(self):\n        return "café 雪", {expression}\n'
                    self.source.write_text(content, encoding="utf-8")
                    self._index_current_source()
                    output = self.tmp / f"utf8-{bool(bom)}-{number}" / "patches.json"
                    output.parent.mkdir()
                    result = self._rename(output)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    saved = json.loads(output.read_text(encoding="utf-8"))
                    self.assertEqual(saved["warnings"], [])
                    self.assertEqual(saved["errors"], [])
                    self.assertTrue(saved["patches"])
                    applied = self._cli("apply", str(output), input_text="y\n")
                    self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                    expected = content.replace("    status:", "    provider_status:", 1)
                    expected = expected.replace(f'"café 雪", {expression}', f'"café 雪", {changed}')
                    self.assertEqual(self.source.read_bytes(), expected.encode("utf-8"))

    def test_prose_with_whitespace_after_dot_does_not_warn(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        for number, expression in enumerate(('"Updated job. status is active."',
                                             '"""Updated job.\nstatus is active."""')):
            with self.subTest(expression=expression):
                content = prefix + f"    def prose(self):\n        return {expression}\n"
                self._assert_annotation_variant_renames(content, f"prose-{number}")

    def test_bytes_and_supported_type_alias_bound_literals_do_not_warn(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            'from dataclasses import asdict, dataclass; from typing import Literal',
        )
        cases = [('bytes-literal', '    tag: Literal[b"job.status"]\n')]
        # PEP 695 syntax is not parseable before Python 3.12; bytes runs on every
        # supported interpreter. No production exception or fabricated AST is used.
        if sys.version_info >= (3, 12):
            cases.extend((
                ('type-alias', '    type Kind = "job.status"\n'),
                ('type-bound', '    def typed[T: "job.status"](self, value: T):\n        return value\n'),
            ))
        if sys.version_info >= (3, 13):
            cases.append(('type-default', '    type Kind[T = "job.status"] = list[T]\n'))
        for label, addition in cases:
            with self.subTest(type_construct=label):
                self._assert_annotation_variant_renames(prefix + addition, f"type-literal-{label}")

    def test_unrelated_static_and_debug_accesses_emit_one_warning_per_line(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        self.source.write_text(prefix, encoding="utf-8")
        self._index_current_source()
        reader = self.repo / "src/reader.py"
        cases = (
            ('import operator\ndef read(job):\n    return operator.attrgetter("job.status")(job)\n',
             3, 'unlinked static field access'),
            ('def read(job):\n    return f"{job.status=}"\n', 2, 'unlinked attribute read'),
        )
        for number, (content, line, reason) in enumerate(cases):
            with self.subTest(reader=content):
                self.source.write_text(prefix, encoding="utf-8")
                reader.write_text(content, encoding="utf-8")
                _commit_repo(self.repo)  # Intentional unrelated, graph-absent tracked reader.
                output = self.tmp / f"one-warning-{number}" / "patches.json"
                output.parent.mkdir()
                result = self._rename(output)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                saved = json.loads(output.read_text(encoding="utf-8"))
                warnings = [warning for warning in saved["warnings"] if "src/reader.py:" in warning]
                with self.subTest(contract="one diagnostic per source line"):
                    self.assertEqual(warnings, [
                        f"Rename warning: {reason} at src/reader.py:{line} (status); review manually",
                    ])
                applied = self._cli("apply", str(output), input_text="y\n")
                self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                self.assertEqual(reader.read_text(encoding="utf-8"), content)
                self.assertEqual(self.source.read_text(encoding="utf-8"),
                                 prefix.replace("    status:", "    provider_status:", 1))

    def test_unplanned_related_escaped_fstring_attributes_refuse_at_field_line(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        reader = self.repo / "src/reader.py"
        expressions = (r'f"\t{job.status}"', r'f"\n{job.status}"',
                       r'f"\" {job.status}"', r'f"\x61{job.status}"', r'f"{job.status=}"')
        for number, expression in enumerate(expressions):
            with self.subTest(expression=expression):
                reader.unlink(missing_ok=True)
                self.source.write_text(prefix, encoding="utf-8")
                self._index_current_source()
                output = self.tmp / f"escaped-reader-{number}" / "patches.json"
                output.parent.mkdir()
                seeded = self._rename(output)
                self.assertEqual(seeded.returncode, 0, seeded.stdout + seeded.stderr)
                self.assertTrue(json.loads(output.read_text(encoding="utf-8"))["patches"])
                content = f"from hub import Hub\ndef read(job):\n    return {expression}\n"
                reader.write_text(content, encoding="utf-8")
                _commit_repo(self.repo)
                plan = self._cli("plan", "src/hub.py::Hub", "--change", "rename_field", "--json")
                self.assertEqual(plan.returncode, 0, plan.stdout + plan.stderr)
                self.assertNotIn("src/reader.py", _plan_json(plan.stdout)["files_affected"])
                before = {path: path.read_bytes() for path in (self.source, reader)}
                result = self._rename(output)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("Rename refused: unresolved attribute read at src/reader.py:3 (status)",
                              result.stdout + result.stderr)
                self.assertIn("Patches: 0", result.stdout)
                self.assertNotIn("Traceback", result.stderr)
                saved = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(saved["patches"], [])
                self.assertTrue(saved["errors"])
                manifest = json.loads((output.parent / "manifest.json").read_text(encoding="utf-8"))
                self.assertTrue(manifest["has_errors"])
                self.assertEqual(manifest["patch_count"], 0)
                for extra in (("--dry-run",), ()):
                    applied = self._cli("apply", str(output), *extra, input_text="y\n")
                    self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                    self.assertEqual({path: path.read_bytes() for path in before}, before)

    def _assert_adjudicated_documentation_rename(self, content, expected, label, patch_count, warnings=()):
        # Each case keeps the authentic Hub class start and is freshly indexed by the
        # installed real writer. No recorded fixture, row or revision is rewritten.
        self.source.write_bytes(content.encode("utf-8"))
        self._index_current_source()
        output = self.tmp / label / "patches.json"
        output.parent.mkdir()
        before = self.source.read_bytes()
        result = self._rename(output)
        self.assertEqual(self.source.read_bytes(), before, "generation cannot mutate source")
        with self.subTest(contract="successful generation"):
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        if result.returncode:
            return  # The red refusal has no saved output to parse or apply.
        saved = json.loads(output.read_text(encoding="utf-8"))
        with self.subTest(contract="complete saved patch set"):
            self.assertEqual(len(saved["patches"]), patch_count)
            self.assertIn(f"Patches: {patch_count}", result.stdout)
            self.assertEqual(saved["errors"], [])
        with self.subTest(contract="exact diagnostics"):
            self.assertEqual(saved["warnings"], list(warnings))
        manifest = json.loads((output.parent / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["has_errors"])
        self.assertEqual(manifest["patch_count"], len(saved["patches"]))
        preview = self._cli("apply", str(output), "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        self.assertEqual(self.source.read_bytes(), before, "dry-run cannot mutate source")
        applied = self._cli("apply", str(output), input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        with self.subTest(contract="exact applied source"):
            # The existing applicator normalizes input line endings. Compare complete
            # text independently of that platform behavior; BOM and quoted text remain.
            self.assertEqual(self.source.read_text(encoding="utf-8"), expected)
            self.assertEqual(self.source.read_bytes().startswith(b"\xef\xbb\xbf"), content.startswith("\ufeff"))

    def test_adjudication_trailing_comment_and_attribute_rename_together(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        content = prefix + '    def read(self):\n        return self.status  # self.status\n'
        expected = prefix.replace('    status:', '    provider_status:', 1)
        expected += '    def read(self):\n        return self.provider_status  # self.provider_status\n'
        self._assert_adjudicated_documentation_rename(content, expected, "adjudication-trailing", 2)

    def test_adjudication_own_line_comment_renames(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        content = prefix + ('    def read(self):\n'
                            '        # self.status is set by the loader\n'
                            '        return self.status\n')
        expected = prefix.replace('    status:', '    provider_status:', 1)
        expected += ('    def read(self):\n'
                     '        # self.provider_status is set by the loader\n'
                     '        return self.provider_status\n')
        self._assert_adjudicated_documentation_rename(content, expected, "adjudication-own-line", 3)

    def test_adjudication_comment_only_reference_renames(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        content = prefix + ('    def read(self):\n'
                            '        # hub.status\n'
                            '        return "ready"\n')
        expected = prefix.replace('    status:', '    provider_status:', 1)
        expected += ('    def read(self):\n'
                     '        # hub.provider_status\n'
                     '        return "ready"\n')
        self._assert_adjudicated_documentation_rename(content, expected, "adjudication-comment-only", 2)

    def test_adjudication_hash_in_string_is_preserved_before_comment(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        cases = (("", "#", "\n"), ("\ufeff", "café # 雪", "\r\n"))
        for number, (bom, quoted, newline) in enumerate(cases):
            with self.subTest(bom=bool(bom), quoted=quoted, newline=repr(newline)):
                content = bom + prefix + f'    def read(self):\n        return self.status, "{quoted}"  # self.status\n'
                expected = bom + prefix.replace('    status:', '    provider_status:', 1)
                expected += f'    def read(self):\n        return self.provider_status, "{quoted}"  # self.provider_status\n'
                self._assert_adjudicated_documentation_rename(
                    content.replace("\n", newline), expected, f"adjudication-hash-{number}", 2,
                )

    def test_adjudication_mixed_literal_attribute_and_comment_preserve_runtime_text(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            'from dataclasses import asdict, dataclass; from typing import Literal',
        )
        content = prefix + (
            '    def read(self):\n'
            '        x = ("job.status", self.status); tag: Literal["job.status"] = "job.status"  # self.status\n'
            '        return x\n'
        )
        expected = prefix.replace('    status:', '    provider_status:', 1) + (
            '    def read(self):\n'
            '        x = ("job.status", self.provider_status); tag: Literal["job.status"] = "job.status"  # self.provider_status\n'
            '        return x\n'
        )
        self.assertEqual(prefix.count("\n"), 7)
        self._assert_adjudicated_documentation_rename(
            content, expected, "adjudication-mixed", 2,
            warnings=('Rename warning: preserved dotted string at src/hub.py:9 (status); review manually',),
        )

    def test_adjudication_class_docstring_renames_as_main_did(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        content = prefix.replace('class Hub:\n', 'class Hub:\n    """Hub.status is set by the loader."""\n')
        content += '    def read(self):\n        return self.status\n'
        expected = prefix.replace('    status:', '    provider_status:', 1)
        expected = expected.replace('class Hub:\n', 'class Hub:\n    """Hub.provider_status is set by the loader."""\n')
        expected += '    def read(self):\n        return self.provider_status\n'
        self._assert_adjudicated_documentation_rename(content, expected, "adjudication-class-docstring", 3)

    def test_adjudication_method_docstring_renames_as_main_did(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        content = prefix + ('    def read(self):\n'
                            '        """Read self.status from the hub."""\n'
                            '        return self.status\n')
        expected = prefix.replace('    status:', '    provider_status:', 1)
        expected += ('    def read(self):\n'
                     '        """Read self.provider_status from the hub."""\n'
                     '        return self.provider_status\n')
        self._assert_adjudicated_documentation_rename(content, expected, "adjudication-method-docstring", 3)

    def test_nested_helper_docstring_renames_without_changing_other_strings(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            '"""Module note about job.status."""; from dataclasses import asdict, dataclass',
        )
        for asynchronous in (False, True):
            with self.subTest(asynchronous=asynchronous):
                modifier = "async " if asynchronous else ""
                call = "await helper()" if asynchronous else "helper()"
                body = (f'    {modifier}def read(self):\n'
                        f'        {modifier}def helper():\n'
                        '            """Read self.status from the hub."""\n'
                        '            label = "job.status"\n'
                        '            return self.status, label\n'
                        f'        return {call}\n')
                unrelated = ('\ndef unrelated():\n'
                             '    """Keep job.status in an unrelated function."""\n'
                             '    return "job.status"\n')
                expected = prefix.replace('    status:', '    provider_status:', 1)
                expected += body.replace('"""Read self.status', '"""Read self.provider_status')
                expected = expected.replace('return self.status, label', 'return self.provider_status, label')
                self._assert_adjudicated_documentation_rename(
                    prefix + body + unrelated, expected + unrelated,
                    f"nested-helper-docstring-{asynchronous}", 3,
                    warnings=tuple(f"Rename warning: preserved dotted string at src/hub.py:{line} (status); review manually"
                                   for line in (1, 11, 16, 17)),
                )

    def test_conditional_method_docstring_renames_without_changing_other_strings(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0].replace(
            'from dataclasses import asdict, dataclass',
            '"""Module note about job.status."""; from dataclasses import asdict, dataclass',
        )
        for asynchronous in (False, True):
            with self.subTest(asynchronous=asynchronous):
                modifier = "async " if asynchronous else ""
                body = ('    if True:\n'
                        f'        {modifier}def read(self):\n'
                        '            """Read self.status from the hub."""\n'
                        '            label = "job.status"\n'
                        '            return self.status, label\n')
                unrelated = ('\ndef unrelated():\n'
                             '    """Keep job.status in an unrelated function."""\n'
                             '    return "job.status"\n')
                expected = prefix.replace('    status:', '    provider_status:', 1)
                expected += body.replace('"""Read self.status', '"""Read self.provider_status')
                expected = expected.replace('return self.status, label', 'return self.provider_status, label')
                self._assert_adjudicated_documentation_rename(
                    prefix + body + unrelated, expected + unrelated,
                    f"conditional-method-docstring-{asynchronous}", 3,
                    warnings=tuple(f"Rename warning: preserved dotted string at src/hub.py:{line} (status); review manually"
                                   for line in (1, 11, 15, 16)),
                )

    def test_outer_rename_preserves_nested_class_docstrings_and_field_reads(self):
        prefix = self.original.split("\ndef read_asdict", 1)[0]
        for asynchronous in (False, True):
            with self.subTest(asynchronous=asynchronous):
                modifier = "async " if asynchronous else ""
                outer = (f'    {modifier}def read(self):\n'
                         '        """Read self.status from the hub."""\n'
                         '        return self.status\n')
                inner = ('\n    class Inner:\n'
                         '        """Keep Inner.status independent."""\n'
                         '        status: str\n'
                         f'        {modifier}def read(self):\n'
                         '            """Keep self.status independent."""\n'
                         '            return self.status\n')
                expected = prefix.replace('    status:', '    provider_status:', 1)
                expected += (f'    {modifier}def read(self):\n'
                             '        """Read self.provider_status from the hub."""\n'
                             '        return self.provider_status\n')
                self._assert_adjudicated_documentation_rename(
                    prefix + outer + inner, expected + inner,
                    f"nested-class-docstring-control-{asynchronous}", 3,
                    warnings=(
                        'Rename warning: unlinked attribute read at src/hub.py:17 (status); review manually',
                        'Rename warning: preserved dotted string at src/hub.py:13 (status); review manually',
                        'Rename warning: preserved dotted string at src/hub.py:16 (status); review manually',
                    ),
                )

    def test_related_parse_failure_refuses_and_unrelated_parse_failure_warns(self):
        self.source.write_text(self.original.split("\ndef read_asdict", 1)[0], encoding="utf-8")
        self._index_current_source()
        reader = self.repo / "src/reader.py"
        for related, content in ((True, "from hub import Hub\nbroken = (\n"), (False, "broken = (\n")):
            with self.subTest(related=related):
                reader.write_text(content, encoding="utf-8")
                _commit_repo(self.repo)  # Deliberately absent from the last real/recorded index.
                output = self.tmp / f"parse-{related}" / "patches.json"
                output.parent.mkdir()
                result = self._rename(output)
                if related:
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("src/reader.py", result.stdout + result.stderr)
                    self.assertIn("Patches: 0", result.stdout)
                    self.assertFalse(output.exists())
                else:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    saved = json.loads(output.read_text(encoding="utf-8"))
                    self.assertTrue(saved["patches"])
                    self.assertIn("not scanned src/reader.py", "\n".join(saved["warnings"]))

    def test_cross_file_qualified_calls_refuse_and_unrelated_keys_warn(self):
        self.source.write_text(self.original.split("\ndef read_asdict", 1)[0], encoding="utf-8")
        self._index_current_source()
        reader = self.repo / "src/reader.py"
        cases = (
            (True, 'builtins.getattr(obj, "status")'),
            (True, 'builtins.hasattr(obj, "status")'),
            (True, 'obj.__dict__.get("status")'),
            (True, 'builtins.setattr(obj, "status", "updated")'),
            (False, 'obj["status"]'),
        )
        for number, (related, expression) in enumerate(cases):
            with self.subTest(related=related, expression=expression):
                content = "import builtins\n" + ("from hub import Hub\n" if related else "# unrelated mapping\n")
                content += f"def read(obj):\n    return {expression}\n"
                reader.write_text(content, encoding="utf-8")
                _commit_repo(self.repo)
                output = self.tmp / f"cross-file-{number}" / "patches.json"
                output.parent.mkdir()
                result = self._rename(output)
                if related:
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("src/reader.py:4", result.stdout + result.stderr)
                    self.assertIn("Patches: 0", result.stdout)
                    self.assertFalse(output.exists())
                else:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    saved = json.loads(output.read_text(encoding="utf-8"))
                    self.assertTrue(saved["patches"])
                    warnings = "\n".join(saved["warnings"])
                    self.assertIn("unlinked static field", warnings)
                    self.assertIn("src/reader.py:4", warnings)

    def test_virtual_overlay_accepts_a_covered_key_and_refuses_residual_keys(self):
        cases = ((True, 'asdict(self)["status"]'), (False, 'getattr(self, "status")'),
                 (False, '(self.status, asdict(self)["status"])'))
        for number, (covered, expression) in enumerate(cases):
            with self.subTest(covered=covered, expression=expression):
                prefix = self.original.split("\ndef read_asdict", 1)[0]
                self.source.write_text(prefix + f"    def read(self):\n        return {expression}\n", encoding="utf-8")
                self._index_current_source()
                output = self.tmp / f"overlay-{number}" / "patches.json"
                output.parent.mkdir()
                result = self._rename(output)
                if covered:
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    saved = json.loads(output.read_text(encoding="utf-8"))
                    self.assertEqual(len(saved["patches"]), 2)
                    applied = self._cli("apply", str(output), input_text="y\n")
                    self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                    checked = subprocess.run(
                        [sys.executable, "-c", "import runpy; n=runpy.run_path('src/hub.py'); print(n['Hub']('ready').read())"],
                        cwd=self.repo, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=30,
                    )
                    self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
                    self.assertEqual(checked.stdout.strip(), "ready")
                else:
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("src/hub.py:", result.stdout + result.stderr)
                    self.assertIn("Patches: 0", result.stdout)
                    self.assertFalse(output.exists())

    def test_recorded_store_always_runs_the_real_cli_refusal(self):
        # Exercise the authentic recorded channel even when the real binary is installed;
        # do not hide the binary or skip the live-index path exercised by every setUp.
        self.store = self.tmp / "recorded-estate.db"
        self.db = self.tmp / "recorded-symbols.db"
        with closing(sqlite3.connect(self.store)) as connection, connection:
            connection.executescript((_FIXTURES / "static_key_store.sql").read_text(encoding="utf-8"))
        self._translate_store()
        output = self.tmp / "recorded-output" / "patches.json"
        output.parent.mkdir()
        self._assert_refusal_and_no_mutation(self._rename(output), output, existing=False)

    def test_real_ast_recursion_refuses_and_invalidates_previous_output(self):
        self.source.write_text(self.original.split("\ndef read_asdict", 1)[0], encoding="utf-8")
        self._index_current_source()
        existing = self.tmp / "before-recursion" / "patches.json"
        existing.parent.mkdir()
        seeded = self._rename(existing)
        self.assertEqual(seeded.returncode, 0, seeded.stdout + seeded.stderr)
        self.assertTrue(json.loads(existing.read_text(encoding="utf-8"))["patches"])

        # This valid long operator chain reaches Python's real AST-construction recursion
        # limit, not a mock exception. Add it after indexing: the file is tracked and names
        # Hub, but it is absent from the graph and is not a planned generator input.
        reader = self.repo / "src/reader.py"
        # Python 3.15's parser tolerates deeper chains than older supported interpreters.
        # Bound the real probe to two sizes and at most about 320 KB of source; never mock
        # ast.parse or change the runtime recursion limit to manufacture the failure.
        for terms in (5000, 160000):
            content = "from hub import Hub\nvalue = " + "+".join(["1"] * terms) + "\n"
            try:
                ast.parse(content)
            except RecursionError:
                break
        else:
            self.fail("bounded source did not reach this interpreter's AST recursion limit")
        reader.write_text(content, encoding="utf-8")
        _commit_repo(self.repo)
        plan = self._cli("plan", "src/hub.py::Hub", "--change", "rename_field", "--json")
        self.assertEqual(plan.returncode, 0, plan.stdout + plan.stderr)
        self.assertNotIn("src/reader.py", _plan_json(plan.stdout)["files_affected"])
        before = {path: path.read_bytes() for path in (self.source, reader)}

        fresh = self.tmp / "after-recursion" / "patches.json"
        fresh.parent.mkdir()
        for output in (fresh, existing):
            with self.subTest(output="existing" if output == existing else "new"):
                result = self._rename(output)
                with self.subTest(contract="named refusal"):
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("Rename refused", result.stdout + result.stderr)
                    self.assertIn("src/reader.py", result.stdout + result.stderr)
                    self.assertIn("Patches: 0", result.stdout)
                    self.assertNotIn("Traceback (most recent call last)", result.stderr)
                if output == existing:
                    with self.subTest(contract="earlier output invalidated"):
                        saved = json.loads(output.read_text(encoding="utf-8"))
                        self.assertEqual(saved["patches"], [])
                        self.assertTrue(saved["errors"])
                    with self.subTest(contract="earlier manifest invalidated"):
                        manifest = json.loads((output.parent / "manifest.json").read_text(encoding="utf-8"))
                        self.assertTrue(manifest["has_errors"])
                        self.assertEqual(manifest["patch_count"], 0)
                else:
                    self.assertFalse(output.exists())
                    self.assertFalse((output.parent / "manifest.json").exists())
                for extra in (("--dry-run",), ()):
                    applied = self._cli("apply", str(output), *extra, input_text="y\n")
                    with self.subTest(contract="apply rejects", mode=extra):
                        self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                    with self.subTest(contract="source unchanged", mode=extra):
                        self.assertEqual({path: path.read_bytes() for path in before}, before)


if __name__ == "__main__":
    unittest.main()
