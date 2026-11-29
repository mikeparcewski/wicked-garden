#!/usr/bin/env python3
"""tests/hooks/test_post_tool_no_instruction_sync.py — no CLAUDE.md/AGENTS.md sync nudge.

The repos keep one agent-instruction file, AGENTS.md. The PostToolUse write
handler used to answer an AGENTS.md edit with "[Sync] AGENTS.md was updated but
CLAUDE.md does not exist yet. Create CLAUDE.md ...", which told the agent to
keep a second full copy of the instructions in CLAUDE.md (CLAUDE.md is now at
most a one-line `@AGENTS.md` import). The handler now only marks the file
stale; an instruction-file edit gets no system message.

Stdlib-only (T-rules: stdlib + deterministic). Each test asserts a single
behaviour (T4) with a descriptive name (T5).
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
for _p in (str(_REPO / "scripts"), str(_REPO / "hooks" / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import post_tool  # noqa: E402
from _session import SessionState  # noqa: E402


class TestNoInstructionFileSync(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._old = {k: os.environ.get(k) for k in ("TMPDIR", "CLAUDE_SESSION_ID")}
        os.environ["TMPDIR"] = self._tmp.name
        os.environ["CLAUDE_SESSION_ID"] = f"test-no-sync-{id(self)}"
        self.root = Path(self._tmp.name) / "repo"
        self.root.mkdir()

    def tearDown(self) -> None:
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def _edit(self, rel: str) -> dict:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# x\n", encoding="utf-8")
        return post_tool._handle_write_edit({"file_path": str(path)})

    def test_agents_md_edit_without_claude_md_gets_no_message(self) -> None:
        self.assertEqual(self._edit("AGENTS.md"), {"continue": True})

    def test_claude_md_edit_without_agents_md_gets_no_message(self) -> None:
        self.assertEqual(self._edit(".claude/CLAUDE.md"), {"continue": True})

    def test_agents_md_edit_with_claude_md_present_gets_no_message(self) -> None:
        (self.root / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
        self.assertEqual(self._edit("AGENTS.md"), {"continue": True})

    def test_instruction_file_edit_is_still_marked_stale(self) -> None:
        self._edit("AGENTS.md")
        self.assertIn(str(self.root / "AGENTS.md"), SessionState.load().stale_files or [])


if __name__ == "__main__":
    unittest.main()
