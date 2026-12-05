"""wicked-garden#1654: apply checks each replaced range's old text and refuses the whole set,
unwritten, on any mismatch."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from generators import Patch  # noqa: E402
from safety import TransactionalApplicator  # noqa: E402


def _patch(path: Path, line: int, old: str, new: str) -> Patch:
    return Patch(file_path=str(path), line_start=line, line_end=line, old_content=old,
                 new_content=new, description="test")


class OldTextCheckTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.a = Path(self._tmp.name) / "a.py"
        self.b = Path(self._tmp.name) / "b.py"
        self.a.write_text("x = 1\ny = 2\n", encoding="utf-8")
        self.b.write_text("z = 3\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_the_same_edit_from_two_symbols_is_made_once(self):
        same = [_patch(self.a, 1, "x = 1", "x = 10"), _patch(self.a, 1, "x = 1", "x = 10")]
        result = TransactionalApplicator(same).apply()
        self.assertTrue(result.success, result.error)
        self.assertEqual(self.a.read_text(encoding="utf-8"), "x = 10\ny = 2\n")

    def test_two_different_edits_to_one_line_are_refused_unwritten(self):
        clash = [_patch(self.b, 1, "z = 3", "z = 4"),
                 _patch(self.a, 1, "x = 1", "x = 10"), _patch(self.a, 1, "x = 1", "x = 11")]
        for dry_run in (True, False):
            result = TransactionalApplicator(clash).apply(dry_run=dry_run)
            self.assertFalse(result.success)
            self.assertIn("lines 1-1 do not hold the text", result.error)
        self.assertEqual(self.a.read_text(encoding="utf-8"), "x = 1\ny = 2\n")
        self.assertEqual(self.b.read_text(encoding="utf-8"), "z = 3\n")

    def test_a_range_past_the_end_of_the_file_is_refused(self):
        result = TransactionalApplicator([_patch(self.b, 9, "", "w = 1")]).apply()
        self.assertFalse(result.success)
        self.assertIn("lines 9-9 do not hold", result.error)
        self.assertEqual(self.b.read_text(encoding="utf-8"), "z = 3\n")


if __name__ == "__main__":
    unittest.main()
