"""Setup advertises bundled repo learning, not the archived peer (garden#1670).

Execute setup's documented path probe with the shipped launcher and manifest.
These stdlib tests isolate the selected package, working directory and home data.
The probe establishes canonical path presence, not skill-content validation.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest


_REPO = Path(__file__).resolve().parents[2]
_SETUP = _REPO / "skills/core/refs/setup.md"
_SKILL = _REPO / "skills/repo-learn/SKILL.md"
_LAUNCHER = _REPO / "scripts/wicked-garden.mjs"
_MANIFEST = _REPO / ".claude-plugin/plugin.json"
_NAME = "wicked-garden-repo-learn"


class SetupRepoLearnTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.bundle = self.root / "selected-package"
        self.home = self.root / "home"
        self.project = self.root / "onboarded-repo"
        for path in (self.bundle / "skills", self.home, self.project, self.home / "tmp",
                     self.bundle / "scripts", self.bundle / ".claude-plugin"):
            path.mkdir(parents=True, exist_ok=True)
        self.launcher = self.bundle / "scripts/wicked-garden.mjs"
        self.launcher.write_bytes(_LAUNCHER.read_bytes())
        (self.bundle / ".claude-plugin/plugin.json").write_bytes(_MANIFEST.read_bytes())
        self.selected_root = self.bundle
        self.document = _SETUP.read_text(encoding="utf-8")

    def _section(self, number):
        match = re.search(r"(?ms)^###\s+" + re.escape(number)
                          + r"(?:\s|$).*?(?=^#{1,3}\s|\Z)", self.document)
        self.assertIsNotNone(match, f"setup section {number} must remain discoverable")
        return match.group(0)

    def _probe_args(self):
        blocks = re.findall(r"(?ms)^```[^\n]*\n(.*?)^```\s*$", self._section("2.5c"))
        probes = [block.strip() for block in blocks
                  if re.match(r"wicked-garden\s", block.strip())]
        self.assertEqual(len(probes), 1, "one launcher-backed repo-learning probe")
        words = shlex.split(probes[0])
        self.assertEqual(words, ["wicked-garden", "path", "skills/repo-learn/SKILL.md"],
                         "availability must use the canonical bundled-path probe")
        return words[1:]

    def _write_skill(self, folder, content):
        path = self.bundle / "skills" / folder / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def _snapshot(self):
        return {str(path.relative_to(self.root)):
                ("directory" if path.is_dir() else hashlib.sha256(path.read_bytes()).hexdigest())
                for path in self.root.rglob("*")}

    def _assert_probe(self, present, diagnostic="not found under the plugin root"):
        args = self._probe_args()
        path = os.pathsep.join(entry for entry in os.environ.get("PATH", "").split(os.pathsep)
                               if entry and Path(entry).is_absolute())
        node = shutil.which("node", path=path)
        self.assertIsNotNone(node, "Node is required to exercise the shipped launcher")
        # Allow only system/process settings; never inherit credential variables,
        # alternate home roots, Node injection options or other plugin roots.
        allowed = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "SYSTEMDRIVE",
                   "LANG", "LC_ALL", "LC_CTYPE", "TZ"}
        env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home),
                   APPDATA=str(self.home / "appdata"), LOCALAPPDATA=str(self.home / "localappdata"),
                   TMPDIR=str(self.home / "tmp"), TMP=str(self.home / "tmp"), TEMP=str(self.home / "tmp"),
                   WICKED_HOME=str(self.home / "wicked"), WICKED_GARDEN_ROOT=str(self.selected_root),
                   CLAUDE_PLUGIN_ROOT=str(self.bundle), CLAUDE_CONFIG_DIR=str(self.home / "claude-config"),
                   CODEX_HOME=str(self.home / "codex"), XDG_CONFIG_HOME=str(self.home / "config"),
                   XDG_CACHE_HOME=str(self.home / "cache"), PATH=path,
                   NoDefaultCurrentDirectoryInExePath="1", PYTHONDONTWRITEBYTECODE="1")
        before = self._snapshot()
        result = subprocess.run([str(Path(node).resolve()), str(self.launcher), *args], cwd=self.project,
                                env=env, capture_output=True, text=True, encoding="utf-8", timeout=10)
        self.assertEqual(self._snapshot(), before, "an availability probe must not write")
        if present:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(Path(result.stdout.strip()), self.bundle / "skills/repo-learn/SKILL.md")
            self.assertEqual(result.stderr, "")
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout, "", "a failed probe must not invent an availability result")
            self.assertIn(diagnostic, result.stderr)

    def test_actual_shipped_skill_is_ready_without_generated_home_playbooks(self):
        self._write_skill("repo-learn", _SKILL.read_bytes())
        self._assert_probe(True)

    def test_missing_canonical_skill_requires_catalog_fallback(self):
        self._assert_probe(False)

    def test_legacy_home_playbooks_do_not_make_canonical_skill_present(self):
        for path in (self.home / ".claude/skills/repo-analyst", self.home / "claude-config/skills/fix-bug"):
            path.mkdir(parents=True)
            (path / "SKILL.md").write_text("---\nname: legacy-playbook\n---\n", encoding="utf-8")
        self._assert_probe(False)

    def test_malformed_siblings_do_not_block_canonical_skill_presence(self):
        self._write_skill("invalid-utf8", b"\xff\xfe\x80")
        self._write_skill("unterminated", b"---name: wicked-garden-repo-learn---")
        (self.bundle / "skills/directory/SKILL.md").mkdir(parents=True)
        self._write_skill("repo-learn", _SKILL.read_bytes())
        self._assert_probe(True)

    def test_invalid_selected_root_does_not_fall_back_to_valid_bundle(self):
        self._write_skill("repo-learn", _SKILL.read_bytes())
        self.selected_root = self.root / "invalid-package"
        self.selected_root.mkdir()
        self._assert_probe(False, "is not a wicked-garden plugin root")

    def test_working_directory_skill_does_not_override_selected_package(self):
        decoy = self.project / "skills/repo-learn/SKILL.md"
        decoy.parent.mkdir(parents=True)
        decoy.write_bytes(_SKILL.read_bytes())
        self._assert_probe(False)

    def test_setup_does_not_offer_archived_peer_install_or_analyst(self):
        instructions = self._section("2.5c") + self._section("7.")
        self.assertNotRegex(instructions, r"(?i)npx\s+skills\s+add\s+\S*wicked-understanding")
        self.assertNotIn("`repo-analyst`", instructions)

    def test_optional_bundled_learning_is_available_from_the_onboarded_repo(self):
        section, summary = self._section("2.5c"), self._section("7.")
        self.assertIn(_NAME, section)
        self.assertRegex(section.lower(), r"\boptional\b")
        self.assertRegex(section.lower(), r"\bbundled\b")
        self.assertRegex(section.lower(), r"onboarded\s+(?:repo|repository)\b")
        self.assertIn(_NAME, summary)
        self.assertRegex(summary.lower(), r"\b(?:available|availability)\b")

    def test_availability_is_not_completion_and_uninspectable_fallback_is_unverified(self):
        section = self._section("2.5c").lower()
        self.assertRegex(section, r"\b(?:available|availability)\b")
        self.assertRegex(section, r"(?s)\b(?:not|does not)\b.{0,160}\b(?:learned|captured)\b")
        self.assertRegex(section, r"\b(?:catalog|skills? list)\b")
        self.assertIn("unverified", section)


if __name__ == "__main__":
    unittest.main()
