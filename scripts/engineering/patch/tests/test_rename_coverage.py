"""Rename coverage beyond the stored graph (wicked-garden#1658).

The base trees and stores are the authentic index fixtures documented by
test_patch_scope_broker and fixtures/estate_store.sql:1-8. Tests deliberately add
tracked reads the stored graph does not know, without inventing graph JSON.
"""

from __future__ import annotations

import builtins
import errno
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing, nullcontext
from pathlib import Path
from unittest import mock

_TESTS = Path(__file__).resolve().parent
_PATCH_DIR = _TESTS.parent
for _path in (_PATCH_DIR, _TESTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import estate_db
from generators import ChangeSpec, ChangeType
from generators.propagation_engine import PropagationEngine
from test_patch_scope_broker import MANY_HEAD, _commit_repo, _env, _git, _many_repo, _plan_json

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

    def _run(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, str(_PATCH_DIR / "patch.py"), "--db", str(self.db), *args],
            cwd=self.repo, env=_env(), input=input_text, capture_output=True, text=True, timeout=60,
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

    def _same_patches_with_warning(self, result, out, relative, expected):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        saved = json.loads(out.read_text())
        self.assertEqual(saved["patches"], expected)
        self.assertEqual(saved["errors"], [])
        self.assertIn(f"not scanned {relative}", "\n".join(saved["warnings"]))

    def _generate_in_repo(self):
        cwd = Path.cwd()
        engine = PropagationEngine(self.db)
        try:
            os.chdir(self.repo)
            return engine.generate_patches(ChangeSpec(
                change_type=ChangeType.RENAME_FIELD, target_symbol_id=self.target,
                old_name="level", new_name="priority"))
        finally:
            os.chdir(cwd)
            engine.close()

    def _restore_fixture_tree(self):
        # Only this test's disposable repository is reset; restore index stages and sparse flags too.
        _git(self.repo, "reset", "--hard", MANY_HEAD)
        _git(self.repo, "sparse-checkout", "disable")
        _git(self.repo, "clean", "-fd")

    def _make_unscannable(self, relative, kind):
        path = self.repo / relative
        if kind == "symlink":
            path.write_text("outside.py\n", encoding="utf-8")
            blob = _git(self.repo, "hash-object", "-w", "--", relative)
            _git(self.repo, "-c", "core.symlinks=false", "update-index", "--add", "--cacheinfo",
                 f"120000,{blob},{relative}")
            self.assertFalse(path.is_symlink())  # Git's symlink mode also applies to regular-file checkouts.
        elif kind == "submodule":
            path.unlink()
            path.mkdir()
            _git(self.repo, "update-index", "--add", "--cacheinfo", f"160000,{MANY_HEAD},{relative}")
        elif kind == "deleted":
            path.unlink()
        elif kind == "sparse":
            _git(self.repo, "commit", "--allow-empty", "-qm", "sparse fixture")
            _git(self.repo, "sparse-checkout", "set", "--no-cone", "/*", f"!/{relative}")
            self.assertFalse(path.exists())
            self.assertTrue(_git(self.repo, "ls-files", "-v", "--", relative).startswith("S "))
        elif kind == "skip-worktree":
            _git(self.repo, "update-index", "--skip-worktree", "--", relative)
            self.assertTrue(path.is_file())
            self.assertTrue(_git(self.repo, "ls-files", "-v", "--", relative).startswith("S "))
        elif kind == "conflict":
            blob = _git(self.repo, "hash-object", "-w", "--", relative)
            _git(self.repo, "update-index", "--force-remove", "--", relative)
            result = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "update-index", "--index-info"], cwd=self.repo,
                input="".join(f"100644 {blob} {stage}\t{relative}\n" for stage in (1, 2, 3)),
                env=_env(), capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(_git(self.repo, "ls-files", "--unmerged", "--", relative).splitlines()), 3)
        elif kind == "binary":
            path.write_bytes(b"\0")
        elif kind == "non-utf8":
            path.write_bytes(b"\xff")
        else:
            raise AssertionError(f"unknown fixture state {kind}")

    def test_a_tracked_read_missing_from_the_graph_refuses(self):
        reader = self._track("src/reader.py", "def read(hub: Hub):\n    return hub.level\n")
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
            "def read(hub: Hub):\n    return (hub.field_level_extra, hub.field_level2, hub.field_levelé)\n",
        )
        self._track("src/reader.ts", "const hub: Hub = source; const longer = hub.fieldLevel$extra;\n")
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
        source = self.repo / "src/hub.py"
        before = source.read_bytes()
        for state, content in (("missing", None), ("binary", b"\0")):
            with self.subTest(state=state):
                try:
                    if content is None:
                        source.unlink()
                    else:
                        source.write_bytes(content)
                    result, out = self._rename()
                    self._refused(result, out, "src/hub.py")
                finally:
                    source.write_bytes(before)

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

    def test_an_unrelated_sensor_status_warns_without_blocking_the_hub_rename(self):
        hub = self.repo / "src/hub.py"
        hub.write_text(hub.read_text().replace("self.level", "self.status"), encoding="utf-8")
        sensor = self._track(
            "src/sensor.py", "class Sensor:\n    status: str\n\n    def read(self):\n        return self.status\n")
        before = sensor.read_bytes()
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "add an unrelated sensor")

        result, out = self._rename("status", "provider_status")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        saved = json.loads(out.read_text())
        self.assertEqual({p["file"] for p in saved["patches"]}, {"src/hub.py"})
        self.assertIn("WARNINGS:", result.stdout)
        self.assertIn("src/sensor.py:5", "\n".join(saved["warnings"]))
        applied = self._run("apply", str(out), input_text="y\n")
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertIn("self.provider_status = level", hub.read_text())
        self.assertEqual(sensor.read_bytes(), before)

    def test_a_valid_nul_free_pdf_asset_does_not_block_the_rename(self):
        # Minimal PDF writer: three real indirect objects, measured byte offsets, xref and trailer.
        # The binary header uses high bytes but no NUL, matching the coordinator's R-B reproduction.
        data = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] /Resources << >> >>",
        ]
        offsets = []
        for number, obj in enumerate(objects, 1):
            offsets.append(len(data))
            data += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
        xref = len(data)
        data += b"xref\n0 4\n0000000000 65535 f \n"
        for offset in offsets:
            data += f"{offset:010d} 00000 n \n".encode()
        data += f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        asset = self._track("docs/manual.pdf", data)
        self.assertNotIn(b"\0", data)

        result, out = self._rename()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual({p["file"] for p in json.loads(out.read_text())["patches"]}, {"src/hub.py"})
        self.assertEqual(asset.read_bytes(), data)

    def test_non_utf8_python_windows_and_unknown_text_warn_and_proceed(self):
        # Undecodable files Git treats as text are named uncertainties, not rename blockers.
        asset = self.repo / "cache.sqlite"
        with closing(sqlite3.connect(asset)) as conn, conn:
            conn.execute("CREATE TABLE cache (key TEXT PRIMARY KEY, value TEXT)")
        _git(self.repo, "add", "cache.sqlite")
        result, _ = self._rename()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for relative, content in (
            ("src/reader.pyw", b"# coding: cp1252\n# caf\xe9\ndef read(hub: Hub):\n    return hub.level\n"),
            ("src/reader.custom", b"# Hub caf\xe9\nhub.level\n"),
            ("src/reader.py", b"# Hub \xff\nhub.level\n"),
        ):
            with self.subTest(path=relative):
                reader = self._track(relative, content)
                try:
                    result, out = self._rename()
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    saved = json.loads(out.read_text())
                    self.assertEqual({p["file"] for p in saved["patches"]}, {"src/hub.py"})
                    self.assertIn("WARNINGS:", result.stdout)
                    self.assertIn(relative, "\n".join(saved["warnings"]))
                    self.assertEqual(reader.read_bytes(), content)
                finally:
                    reader.write_text("# cleared for the next case\n", encoding="utf-8")
        result, _ = self._rename()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_comments_and_line_continuations_cannot_hide_attribute_reads(self):
        hub = self.repo / "src/hub.py"
        original = hub.read_text()
        for relative, content, field_line in (
            ("src/reader.ts", "const hub: Hub = source; const value = hub./* explanation\n */level;\n", 2),
            ("src/reader.py", "def read(hub: Hub):\n    return hub.\\\n        level\n", 3),
            ("src/hub.py", original + "        return self.\\\n            level\n", 5),
        ):
            with self.subTest(path=relative):
                reader = self._track(relative, content)
                try:
                    result, out = self._rename()
                    self._refused(result, out, f"{relative}:{field_line}")
                    self.assertEqual(reader.read_text(), content)
                finally:
                    reader.write_text(original if reader == hub else "# cleared for the next case\n",
                                      encoding="utf-8")

    def test_refusal_invalidates_existing_output_and_apply_rejects_it(self):
        result, out = self._rename()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(json.loads(out.read_text())["patches"])
        manifest = out.parent / "manifest.json"
        self.assertFalse(json.loads(manifest.read_text())["has_errors"])
        self._track("src/reader.py", "def read(hub: Hub):\n    return hub.level\n")
        _git(self.repo, "commit", "-qm", "add a field reader")
        before = {relative: (self.repo / relative).read_bytes()
                  for relative in ("src/hub.py", "src/reader.py")}

        # A fresh refusal still creates nothing; only an existing saved artifact is invalidated.
        result, new_out = self._rename()
        self._refused(result, new_out, "src/reader.py:2")
        result = self._run("rename", self.target, "--old", "level", "--new", "priority",
                           "--output", str(out))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        with self.subTest(artifact="patches"):
            saved = json.loads(out.read_text())
            self.assertEqual(saved["patches"], [])
            self.assertTrue(saved["errors"])
        with self.subTest(artifact="manifest"):
            saved_manifest = json.loads(manifest.read_text())
            self.assertTrue(saved_manifest["has_errors"])
            self.assertEqual(saved_manifest["patch_count"], 0)
        for extra in (("--dry-run",), ()):
            with self.subTest(apply=extra):
                applied = self._run("apply", str(out), *extra, input_text="y\n")
                self.assertNotEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                self.assertEqual({relative: (self.repo / relative).read_bytes() for relative in before}, before)
        self.assertEqual({relative: (self.repo / relative).read_bytes() for relative in before}, before)

    def test_bom_text_and_late_nul_source_cannot_escape_coverage(self):
        self._track(".gitattributes", "src/reader.custom diff\n")
        hub = self.repo / "src/hub.py"
        original = hub.read_bytes()
        for label, relative, content in (
            ("utf16", "src/reader.custom", "hub = Hub(); hub.level\n".encode("utf-16")),
            ("utf32", "src/reader.custom", "hub = Hub(); hub.level\n".encode("utf-32")),
            ("late-nul", "src/hub.py", original + b"#" + b"x" * 8192 + b"\0\n"),
        ):
            with self.subTest(encoding=label):
                reader = self._track(relative, content)
                try:
                    result, out = self._rename()
                    self._refused(result, out, relative)
                    self.assertEqual(reader.read_bytes(), content)
                finally:
                    reader.write_bytes(original if reader == hub else b"# cleared for the next case\n")

    def test_equivalent_absolute_paths_and_repository_whitespace_remain_supported(self):
        # Windows filesystem APIs discard trailing spaces; Unicode and internal spaces remain
        # real path cases there. Other platforms additionally exercise a real trailing space.
        name = "répo with space" + (" " if os.name != "nt" else "")
        moved = self.tmp / name
        self.repo.rename(moved)
        self.repo = moved
        absolute = str(self.repo / "src" / ".." / "src" / "hub.py")
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("UPDATE symbols SET file_path = ? WHERE file_path = 'src/hub.py'", (absolute,))

        result, out = self._rename()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        patches = json.loads(out.read_text())["patches"]
        self.assertTrue(patches)
        self.assertEqual({Path(p["file"]).resolve() for p in patches}, {(self.repo / "src/hub.py").resolve()})
        self.assertIn("self.priority = level", patches[0]["new"])

    def test_common_field_and_accessor_spellings_outside_the_graph_refuse(self):
        hub = self.repo / "src/hub.py"
        original = hub.read_text()
        for old, source_field, relative, read in (
            ("fieldLevel", "field_level", "templates/reader.j2", "{% set hub = Hub() %} {{ hub.field_level }}"),
            ("fieldLevel", "field_level", "reader", "hub = Hub(); hub.field_level"),
            ("field_level", "field_level", "src/reader.ts", "const hub: Hub = source; const value = hub.fieldLevel;"),
            ("field_level", "field_level", "src/reader.cs", "Hub hub = source; var value = hub.FieldLevel;"),
            ("level", "level", "src/reader.java", "Hub hub = source; hub.getLevel();"),
            ("level", "level", "src/reader.java", "Hub hub = source; hub.setLevel(1);"),
            ("level", "level", "src/reader.java", "Hub hub = source; hub.isLevel();"),
        ):
            with self.subTest(old=old, read=read):
                hub.write_text(original.replace("self.level", f"self.{source_field}"), encoding="utf-8")
                reader = self._track(relative, read + "\n")
                try:
                    result, out = self._rename(old)
                    self._refused(result, out, f"{relative}:1")
                    self.assertEqual(reader.read_text(), read + "\n")
                finally:
                    reader.write_text("# cleared for the next case\n", encoding="utf-8")
                    hub.write_text(original, encoding="utf-8")

    def test_unrelated_unscannable_entries_warn_without_changing_the_rename(self):
        result, out = self._rename()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        expected = json.loads(out.read_text())["patches"]
        for kind in ("symlink", "submodule", "deleted", "sparse", "skip-worktree", "conflict"):
            with self.subTest(kind=kind):
                relative = "docs/unrelated.txt"
                self._track(relative, "unrelated documentation\n")
                try:
                    self._make_unscannable(relative, kind)
                    result, out = self._rename()
                    self._same_patches_with_warning(result, out, relative, expected)
                finally:
                    self._restore_fixture_tree()

    def test_source_edit_and_planned_paths_still_refuse_unscannable_entries(self):
        # Hub is both the source and the proposed edit. The real call graph plans callers.py,
        # which contains no level attribute and therefore contributes no generated patch.
        for relative in ("src/hub.py", "src/callers.py"):
            for kind in ("symlink", "submodule", "deleted", "sparse", "skip-worktree", "conflict",
                         "binary", "non-utf8"):
                with self.subTest(path=relative, kind=kind):
                    try:
                        self._make_unscannable(relative, kind)
                        result, out = self._rename()
                        self._refused(result, out, relative)
                    finally:
                        self._restore_fixture_tree()

    def test_unreadable_unrelated_entries_warn_but_required_files_refuse(self):
        self._track("docs/unreadable.txt", "unrelated documentation\n")
        expected = [patch.to_dict() for patch in self._generate_in_repo().patches]
        original_open = Path.open
        original_builtin_open = builtins.open
        for relative in ("docs/unreadable.txt", "src/hub.py", "src/callers.py"):
            blocked = (self.repo / relative).resolve()

            def unreadable(path, *args, **kwargs):
                if path.resolve() == blocked:
                    raise PermissionError("fixture read denied")
                return original_open(path, *args, **kwargs)

            def builtin_unreadable(file, *args, **kwargs):
                if isinstance(file, (str, bytes, os.PathLike)) and Path(os.fsdecode(file)).resolve() == blocked:
                    raise PermissionError("fixture read denied")
                return original_builtin_open(file, *args, **kwargs)

            with self.subTest(path=relative), mock.patch.object(Path, "open", unreadable), \
                    mock.patch.object(builtins, "open", builtin_unreadable):
                patches = self._generate_in_repo()
                if relative.startswith("docs/"):
                    self.assertEqual(patches.errors, [])
                    self.assertEqual([patch.to_dict() for patch in patches.patches], expected)
                    self.assertIn(f"not scanned {relative}", "\n".join(patches.warnings))
                else:
                    self.assertTrue(patches.has_errors)
                    self.assertEqual(patches.patches, [])
                    self.assertIn(relative, "\n".join(patches.errors))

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
        expected = [patch.to_dict() for patch in self._generate_in_repo().patches]
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "reader.py").write_text("return hub.level\n", encoding="utf-8")
        original_resolve = Path.resolve
        reader_path = reader.resolve()
        reader.unlink()
        reader.parent.rmdir()
        simulated_link = False
        try:
            reader.parent.symlink_to(outside, target_is_directory=True)
        except NotImplementedError:
            simulated_link = True
        except OSError as error:
            if (getattr(error, "winerror", None) != 1314
                    and error.errno not in {errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP}):
                raise
            simulated_link = True
        if simulated_link:
            # Windows may withhold symlink privileges; some filesystems cannot create links.
            # Model the same external resolution and keep the no-external-open assertion active.
            reader.parent.mkdir()
            reader.write_text("# inside the repository\n", encoding="utf-8")

        def external_reader(path, *args, **kwargs):
            resolved = original_resolve(path, *args, **kwargs)
            return original_resolve(outside / "reader.py") if resolved == reader_path else resolved

        original_open = Path.open
        original_builtin_open = builtins.open
        original_run = subprocess.run
        attempted_outside = []

        def reject_outside(path, via):
            if path.resolve().is_relative_to(outside.resolve()):
                attempted_outside.append(via)
                raise AssertionError(f"coverage attempted an outside read through {via}")

        def inside_only(path, *args, **kwargs):
            reject_outside(path, "Path.open")
            return original_open(path, *args, **kwargs)

        def builtin_inside_only(file, *args, **kwargs):
            if isinstance(file, (str, bytes, os.PathLike)):
                reject_outside(Path(os.fsdecode(file)), "builtins.open")
            return original_builtin_open(file, *args, **kwargs)

        def bounded_git_read(args, *positional, **kwargs):
            if args[0] == "git" and "grep" in args:
                paths = args[args.index("--") + 1:] if "--" in args else []
                if not paths:
                    attempted_outside.append("unrestricted git grep")
                    raise AssertionError("Git grep must exclude the unrelated symlinked path")
                for path in paths:
                    reject_outside(Path(path.removeprefix(":(literal)")), "git grep")
            return original_run(args, *positional, **kwargs)

        for required in (False, True):
            with self.subTest(required=required):
                if required:
                    # Real translated caller rows make this path planned without adding graph JSON.
                    with closing(sqlite3.connect(self.db)) as conn, conn:
                        conn.execute("UPDATE symbols SET file_path = 'linked/reader.py' "
                                     "WHERE file_path = 'src/callers.py'")
                attempted_outside.clear()
                resolution = mock.patch.object(Path, "resolve", external_reader) if simulated_link else nullcontext()
                with resolution, mock.patch.object(Path, "open", inside_only), \
                        mock.patch.object(builtins, "open", builtin_inside_only), \
                        mock.patch.object(subprocess, "run", bounded_git_read):
                    patches = self._generate_in_repo()
                # The generator catches read errors: a mock assertion alone would be swallowed.
                self.assertEqual(attempted_outside, [], "nothing outside the repo may even be opened")
                if required:
                    self.assertTrue(patches.has_errors)
                    self.assertEqual(patches.patches, [])
                    self.assertIn("linked/reader.py", "\n".join(patches.errors))
                else:
                    self.assertEqual(patches.errors, [])
                    self.assertEqual([patch.to_dict() for patch in patches.patches], expected)
                    self.assertIn("not scanned linked/reader.py", "\n".join(patches.warnings))


if __name__ == "__main__":
    unittest.main()
