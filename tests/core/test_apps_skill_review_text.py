"""The apps skill's review and QE steps ask only for what crew produces (crew#2236, crew#2237).

crew's apps-turn check renders no page and leaves the checked files uncommitted in the worktree (the engine
takes the tree from them); the publish check's evidence holds the shots under out/. A skill that tells the
reviewer to read a contact sheet, or to judge `HEAD^{tree}`, makes every turn fail on something crew never
produced, and a QE seat that copies only the report loses the screenshots.
"""

from __future__ import annotations

import re
from pathlib import Path

SKILL = (Path(__file__).resolve().parents[2] / "skills" / "apps" / "SKILL.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    m = re.search(rf"^## {re.escape(title)}.*?(?=^## |\Z)", SKILL, re.S | re.M)
    assert m, title
    return m.group(0)


def test_review_does_not_ask_for_a_contact_sheet_crew_never_makes():
    review = section("Review")
    assert "fixture contact sheet" not in review
    assert re.search(r"no contact sheet", review)


def test_review_judges_the_checked_files_and_names_the_tree_the_check_gives():
    review = section("Review")
    assert "uncommitted on purpose" in review
    assert "never\n   judge HEAD's tree" in review
    assert "apps_check: ok tree=<id>" in review
    # The old instruction named HEAD's tree as the judged tree.
    assert "using `git rev-parse HEAD^{tree}` or the tree id" not in review


def test_qe_copies_the_whole_publish_evidence_dir_with_the_shots():
    qe = section("QE")
    assert "cp -R" in qe
    assert "out/shot-*.png" in qe
