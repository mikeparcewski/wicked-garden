"""The QE scenario, its cases and its evidence agree before the reviewer sees them (garden#1688, #1716).

A scenario narrower than its declared cases made the reviewer judge good, passing cases defective. A
criterion no step could evidence parked the run. The writer and executor now close both gaps. Pinned
here on the skill text every seat reads, with the reviewer rules that must NOT have been loosened.
"""

from __future__ import annotations

import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "skills"


def _flat(*parts: str) -> str:
    return " ".join(SKILLS.joinpath(*parts).read_text(encoding="utf-8").split())


WRITER = _flat("qe-acceptance-test-writer", "SKILL.md")
EXECUTOR = _flat("qe-acceptance-test-executor", "SKILL.md")
REVIEWER = _flat("qe-acceptance-test-reviewer", "SKILL.md")
ACCEPT = _flat("qe", "refs", "accept.md")


def test_the_plan_needs_a_step_that_can_evidence_each_criterion():
    assert "Every criterion has evidence a step produces" in WRITER
    assert "needs a step that runs the repository's test command and captures its output" in WRITER
    assert "Never drop or reword a criterion to make the map complete" in WRITER


def test_the_executor_compares_scenario_and_cases_before_it_declares_them():
    compare = EXECUTOR.index("Compare the cases with `{EVIDENCE_DIR}/scenario.md` before you declare them")
    assert compare < EXECUTOR.index("Write `{EVIDENCE_DIR}/acceptance/acceptance.json`")
    assert "SCENARIO GAP" in WRITER and "SCENARIO GAP" in EXECUTOR  # the writer's word reaches the executor


def test_a_gap_is_closed_by_adding_never_by_removing_a_claim():
    assert "Only add: never remove or reword a claim, and never add one that is not in that list" in EXECUTOR
    assert "never by removing a claim" in ACCEPT


def test_the_scenario_copy_exists_before_the_executor_needs_it():
    assert re.search(r"`\{EVIDENCE_DIR\}/scenario\.md` before the executor starts", ACCEPT)


def test_a_criterion_the_executor_added_never_earns_a_pass_with_or_without_a_record():
    heading = "## Added from the run's acceptance list"
    rule = "An added criterion never counts towards a PASS, compared or not"
    for text in (EXECUTOR, ACCEPT, REVIEWER):  # both places that let a seat add one name the heading the reviewer looks for
        assert heading in text
    assert REVIEWER.count(rule) == 1 and rule not in ACCEPT  # one rule, in one place
    # Not in the section that applies only when the review carries an engine acceptance record.
    record = REVIEWER.index("## Engine acceptance record (listener scenarios)")
    assert record < REVIEWER.index("## Process") < REVIEWER.index("This holds for every review") < REVIEWER.index(rule)
    assert "compare it with the run's acceptance list when your input holds that list" in REVIEWER
    assert "A criterion the list does not hold is no claim of the scenario" in REVIEWER
    assert "with none of those left the verdict is FAIL with `reason: inconclusive`" in REVIEWER


def test_the_reviewer_still_refuses_bad_cases_and_missing_evidence():
    defective = REVIEWER[REVIEWER.index("A case is **defective**"):REVIEWER.index("A defective case is never a PASS")]
    for reason in ("sends no request to `ACCEPT_URL`", "asserts nothing about a response",
                   "asserts something the scenario does not claim", "true whatever the server does"):
        assert reason in defective, reason
    assert "A PASS needs every listener scenario backed by a case marked `pass` that is not defective" in REVIEWER
    assert "missing evidence or CONTEXT_CONTAMINATION is FAIL" in ACCEPT
