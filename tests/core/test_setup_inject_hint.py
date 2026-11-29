"""Setup step 6.5 (wicked-garden#1642): the CLAUDE.md hint must not hide a project's AGENTS.md.

Claude Code reads a project's AGENTS.md only while no CLAUDE.md exists in the working directory
or above it, and `.claude/CLAUDE.md` counts. So when setup creates `.claude/CLAUDE.md` in a
project that keeps its instructions in AGENTS.md (and has no CLAUDE.md), the new file has to
import AGENTS.md before the hint, or the project's own instructions stop loading. A project
that already has a CLAUDE.md keeps today's behaviour. An install whose earlier setup created
the file without the import gets the import added on the next run, and nothing else changes.

The step runs as `wicked-garden run scripts/setup/onboarding.py inject-hint`; the manual path
in `skills/core/refs/setup.md` carries the same hint block, which the last test pins.
"""

from __future__ import annotations

import importlib.util
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO / "scripts" / "setup" / "onboarding.py"

_spec = importlib.util.spec_from_file_location("garden_setup_onboarding", _SCRIPT)
onboarding = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(onboarding)

IMPORT = "@../AGENTS.md"


class InjectHintTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.hint = self.root / ".claude" / "CLAUDE.md"

    def _write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def _read(self) -> str:
        return self.hint.read_text(encoding="utf-8")

    def test_agents_md_only_project_gets_the_import_first(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        result = onboarding.inject_hint(self.root)
        text = self._read()
        self.assertEqual(result["action"], "created")
        self.assertEqual(text.splitlines()[0], IMPORT)
        self.assertIn("## Wicked Garden", text)
        self.assertLess(text.index(IMPORT), text.index("## Wicked Garden"))

    def test_project_without_agents_md_gets_no_import(self) -> None:
        onboarding.inject_hint(self.root)
        text = self._read()
        self.assertNotIn(IMPORT, text)
        self.assertTrue(text.startswith("# Project Instructions\n"))
        self.assertIn("## Wicked Garden", text)

    def test_project_with_root_claude_md_keeps_todays_behaviour(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        self._write("CLAUDE.md", "# Mine\n")
        onboarding.inject_hint(self.root)
        self.assertNotIn(IMPORT, self._read())

    def test_existing_user_file_gets_the_hint_appended_and_nothing_else(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        self._write(".claude/CLAUDE.md", "# My notes\n\nkeep me\n")
        result = onboarding.inject_hint(self.root)
        text = self._read()
        self.assertEqual(result["action"], "appended")
        self.assertTrue(text.startswith("# My notes\n\nkeep me\n"))
        self.assertNotIn(IMPORT, text)
        self.assertIn("## Wicked Garden", text)

    def test_earlier_garden_created_file_gets_only_the_import_added(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        old = "# Project Instructions\n\n\n" + onboarding.HINT_BLOCK
        self._write(".claude/CLAUDE.md", old)
        result = onboarding.inject_hint(self.root)
        self.assertEqual(result["action"], "import-added")
        self.assertEqual(self._read(), IMPORT + "\n\n" + old)

    def test_second_run_changes_nothing(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        onboarding.inject_hint(self.root)
        first = self._read()
        result = onboarding.inject_hint(self.root)
        self.assertEqual(result["action"], "unchanged")
        self.assertEqual(self._read(), first)

    def test_user_file_that_already_has_the_hint_is_left_alone(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        mine = "# Mine\n\n" + onboarding.HINT_BLOCK
        self._write(".claude/CLAUDE.md", mine)
        self.assertEqual(onboarding.inject_hint(self.root)["action"], "unchanged")
        self.assertEqual(self._read(), mine)

    def test_user_file_with_the_header_is_not_repaired_on_a_second_run(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        self._write(".claude/CLAUDE.md", "# Project Instructions\n\nmy rules\n")
        self.assertEqual(onboarding.inject_hint(self.root)["action"], "appended")
        after_first = self._read()
        self.assertEqual(onboarding.inject_hint(self.root)["action"], "unchanged")
        self.assertEqual(self._read(), after_first)
        self.assertNotIn(IMPORT, after_first)

    def test_import_below_the_header_counts_as_present(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        text = "# Project Instructions\n\n" + IMPORT + "\n\n" + onboarding.HINT_BLOCK
        self._write(".claude/CLAUDE.md", text)
        self.assertEqual(onboarding.inject_hint(self.root)["action"], "unchanged")
        self.assertEqual(self._read(), text)

    def test_a_mention_of_the_heading_is_not_the_section(self) -> None:
        self._write(".claude/CLAUDE.md", "Our docs mention `## Wicked Garden` once.\n")
        self.assertEqual(onboarding.inject_hint(self.root)["action"], "appended")
        self.assertIn("\n## Wicked Garden\n", self._read())

    def test_crlf_file_keeps_its_bytes_and_line_endings_on_append(self) -> None:
        original = b"# My notes\r\n\r\nkeep me\r\n"
        self.hint.parent.mkdir(parents=True)
        self.hint.write_bytes(original)
        onboarding.inject_hint(self.root)
        data = self.hint.read_bytes()
        self.assertTrue(data.startswith(original))
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_crlf_garden_file_gets_only_the_import_bytes_added(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        old = ("# Project Instructions\n\n" + onboarding.HINT_BLOCK).replace("\n", "\r\n").encode()
        self.hint.parent.mkdir(parents=True)
        self.hint.write_bytes(old)
        self.assertEqual(onboarding.inject_hint(self.root)["action"], "import-added")
        self.assertEqual(self.hint.read_bytes(), IMPORT.encode() + b"\r\n\r\n" + old)

    def _garden_file_without_import(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        self._write(".claude/CLAUDE.md", "# Project Instructions\n\n" + onboarding.HINT_BLOCK)

    @unittest.skipIf(os.name == "nt", "POSIX file modes")
    def test_file_mode_is_kept_on_append_and_import_added(self) -> None:
        for name, setup, action in (
            ("append", lambda: self._write(".claude/CLAUDE.md", "# My notes\n"), "appended"),
            ("import-added", self._garden_file_without_import, "import-added"),
        ):
            with self.subTest(name):
                if self.hint.exists():
                    self.hint.unlink()
                setup()
                os.chmod(self.hint, 0o600)
                self.assertEqual(onboarding.inject_hint(self.root)["action"], action)
                self.assertEqual(stat.S_IMODE(os.stat(self.hint).st_mode), 0o600)

    def test_symlinked_hint_file_stays_a_symlink_and_its_target_changes(self) -> None:
        real = self.root / "shared-claude.md"
        self.hint.parent.mkdir(parents=True)
        try:
            os.symlink(real, self.hint)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        for name, text, action in (
            ("append", "# My notes\n", "appended"),
            ("import-added", "# Project Instructions\n\n" + onboarding.HINT_BLOCK, "import-added"),
        ):
            with self.subTest(name):
                self._write("AGENTS.md", "# Repo rules\n")
                real.write_text(text, encoding="utf-8")
                self.assertEqual(onboarding.inject_hint(self.root)["action"], action)
                self.assertTrue(self.hint.is_symlink())
                after = real.read_text(encoding="utf-8")
                self.assertIn("## Wicked Garden", after)
                if action == "import-added":
                    self.assertEqual(after.splitlines()[0], IMPORT)

    def test_cli_entry_point_creates_the_import(self) -> None:
        self._write("AGENTS.md", "# Repo rules\n")
        run = subprocess.run(
            [sys.executable, str(_SCRIPT), "inject-hint", "--root", str(self.root)],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self._read().splitlines()[0], IMPORT)

    def test_manual_path_in_setup_md_carries_the_same_hint_block(self) -> None:
        doc = (_REPO / "skills" / "core" / "refs" / "setup.md").read_text(encoding="utf-8")
        section = doc.split("### 6.5", 1)[1].split("### 6.6", 1)[0]
        block = re.search(r"```markdown\n(.*?)```", section, re.S).group(1)
        self.assertEqual(block.strip(), onboarding.HINT_BLOCK.strip())

    def test_setup_md_step_carries_no_relative_parent_ref(self) -> None:
        # wicked-crew's skill publisher reads any `../<path>` in skill text as a file reference and
        # warns `unresolved-ref` when the plugin lacks it (selftest S02); the import is described
        # in words there and spelled only in onboarding.py.
        doc = (_REPO / "skills" / "core" / "refs" / "setup.md").read_text(encoding="utf-8")
        section = doc.split("### 6.5", 1)[1].split("### 6.6", 1)[0]
        self.assertNotIn("../", section)


if __name__ == "__main__":
    unittest.main()
