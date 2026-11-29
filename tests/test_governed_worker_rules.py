"""The governed-worker floor carries the rules runs were lost without (garden#1229, #1223).

Text-presence pins: the floor is the one brief every seat reads before every turn, so a rule
that silently drops out of it is a regression even when no code changes.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

FLOOR = Path(__file__).resolve().parents[1] / "skills" / "governed-worker" / "SKILL.md"


def _rule(rule_id: str) -> str:
    body = FLOOR.read_text(encoding="utf-8")
    m = re.search(rf"^- \*\*{rule_id} — (.*?)(?=^- \*\*|^\S|\Z)", body, re.M | re.S)
    assert m, f"{rule_id} is missing from the governed-worker floor"
    return " ".join(m.group(1).split())


def test_c7_keeps_tool_debris_under_the_notes_root():  # garden#1229
    rule = _rule("C7")
    assert "notes root" in rule and "$WICKED_NOTES_ROOT" in rule
    for kind in ("Reporter output", "coverage", "screenshots", "logs", "scratch files"):
        assert kind in rule, kind
    assert "never in the repository" in rule
    assert "--outputFile" in rule and "delete the file before the turn ends" in rule


def test_c6_no_turn_ends_with_tasks_pending():  # garden#1223
    rule = _rule("C6")
    assert "foreground" in rule and "exit code" in rule
    assert '"Running in the background" is never a closing line' in rule


def test_c2_pre_existing_cites_the_base_run_or_is_a_failure():  # garden#1223
    rule = _rule("C2")
    assert "base tree" in rule and "exit code" in rule and "or it is a failure" in rule


def test_e3_verdict_items_stay_in_scope_unless_a_human_strikes_them():  # garden#1223
    rule = _rule("E3")
    assert "human ruling strikes it by name" in rule


def test_e4_parity_items_are_judged_on_values_from_both_sides():  # garden#1253
    rule = _rule("E4")
    assert "derive the value X actually produces" in rule
    assert "quote it with `file:line`" in rule and "compare the two" in rule
    assert "a test the creator wrote pinning a value is never the evidence" in rule
    assert "Values that differ are a Critical" in rule
    # The corpus case rides the rule: a creator-pinned `before:1` against the form's `before:2` FAILs.
    assert "Example (FAIL)" in rule and "`before:1`" in rule and "`before:2`" in rule and "the item FAILs" in rule


def test_review_archetype_points_parity_items_at_e4():  # garden#1253
    review = (FLOOR.parents[1] / "archetype" / "refs" / "review.md").read_text(encoding="utf-8")
    assert "Parity items compare values (garden#1253)" in review and "rule E4" in review


def test_c8_checks_the_chosen_stack_before_writing_code():  # operator ruling 2026-10-12, POL-2101
    rule = _rule("C8")
    assert "The user and the steering policies choose the framework or library" in rule
    assert "POL-2101" in rule and "never swap in another" in rule
    assert "at the version the repo pins" in rule
    assert "Record the check in your output" in rule
    assert "say why the built-in does not fit" in rule
    assert "fastmcp" in rule
    # wicked-core#1381: one citable line, the shape the engine's prompt asks for.
    assert "`STACK-CHECK: looked at <docs or source> :: offers <what it provides for this job, or nothing this change needs>`" in rule


def test_e5_evaluators_flag_every_duplicate_of_a_built_in():  # operator ruling 2026-10-12, POL-2101
    rule = _rule("E5")
    assert "even when the creator gave a reason" in rule and "`file:line`" in rule
    assert "judge the creator's reason" in rule
    assert "An unjustified duplicate is at least a Concern" in rule
    assert "records no built-in check (C8)" in rule
    # wicked-core#1381: the evaluator's own check is a record the rule judge accepts.
    assert "Record your own check of the change the same way, on one line: `STACK-CHECK:" in rule
    assert 'A bare "kept" or "no duplicate" is not a record.' in rule
    # wicked-core#1316/#1836: the reviewer's line in the exact form the record judge reads, both halves.
    assert (
        "`STACK-CHECK: looked at <docs or source> :: offers <what it provides for this change, "
        "or nothing this change needs>`, both halves" in rule
    )


def test_e7_process_rules_are_reported_never_critical():  # wicked-core#1316
    rule = _rule("E7")
    assert "A BROKEN rule is a Critical, and the verdict is FAIL" in rule
    assert "Shipped `RVWL-*` process rules (how the loop ran, not the change) are only reported" in rule
    assert "the engine's rule check judges a rewritten one like any other rule" in rule
    # The description (shown before the body loads) carries the same exception.
    head = FLOOR.read_text(encoding="utf-8").split("\n---", 1)[0]
    assert "a broken rule fails, a shipped RVWL process rule is only reported" in head
    assert "a BROKEN one is a Concern, never a Critical, and never makes the verdict FAIL on its own" in rule


def test_engineering_review_and_plan_carry_the_built_in_check():  # POL-2101
    eng = FLOOR.parents[1] / "engineering"
    review = (eng / "refs" / "review.md").read_text(encoding="utf-8")
    assert "## Duplicates of a built-in — always flag" in review
    assert "### Duplicates of a Built-in" in review and "POL-2101" in review
    plan = (eng / "refs" / "plan.md").read_text(encoding="utf-8")
    assert "### Built-ins Checked" in plan and "POL-2101" in plan
    archetype = FLOOR.parents[1] / "archetype" / "refs"
    assert "POL-2101" in (archetype / "build.md").read_text(encoding="utf-8")
    assert "Duplicates of a built-in are findings (POL-2101)" in (archetype / "review.md").read_text(
        encoding="utf-8"
    )


def test_e6_delivery_only_criteria_are_deferred_not_failed():  # operator-approved fix, 2026-10-19
    rule = _rule("E6")
    for artifact in ("CI results on the opened pull request", "the pull request's title or body", "a merge"):
        assert artifact in rule, artifact
    assert "is DEFERRED: neither PASS nor FAIL" in rule
    assert "Judge every part you can check before delivery" in rule
    # Deny-dominates: a failing in-run part is never lifted by the deferral.
    assert "FAILs when its in-run part fails; a deferral never lifts a failing in-run part" in rule
    assert "`ITEM <n>: DEFERRED — <the artifact it waits for>`" in rule
    assert "A deferred item never fails the unit by itself" in rule
    assert "a promise that CI will pass is never a PASS" in rule
    assert "The deliver gate shows each deferred check to the operator" in rule
    assert "not a creator's deferral (E3)" in rule
    body = " ".join(FLOOR.read_text(encoding="utf-8").split())
    assert "a DEFERRED item (E6) is neither, so it never makes the verdict FAIL" in body


def test_the_output_contract_carries_the_stack_check_line():  # wicked-core#1381
    body = " ".join(FLOOR.read_text(encoding="utf-8").split())
    assert "the built-in check (C8) as its one `STACK-CHECK:` line" in body
    assert "an evaluator of code adds its own `STACK-CHECK:` line (E5)" in body


def test_new_rules_have_provenance_rows():
    # The table lives in refs/ so the floor stays under the skill size cap (tests/test_skill_portability.py).
    assert "(`refs/provenance.md`)" in FLOOR.read_text(encoding="utf-8")
    body = (FLOOR.parent / "refs" / "provenance.md").read_text(encoding="utf-8")
    for rule_id in ("A7", "A9", "C6", "C7", "C8", "E3", "E4", "E5", "E6", "Working agreement"):
        assert re.search(rf"^\| {rule_id} \|", body, re.M), rule_id


def test_a7_every_role_proposes_what_it_witnessed():  # operator report 2026-10-31: only pi proposed memories
    rule = _rule("A7")
    assert "whatever your role" in rule
    # A fixed moment to check, power mode included: a soft "when you learn something" was read and skipped
    # by both a power-mode claude orchestrator and a codex evaluator on the rig (run e0ba4073).
    assert "Before your final message (in power mode, before each `CHECKPOINT:` or `HANDOFF:` line)" in rule
    for what in ("failed because of the repository's own setup",
                 "and what made it pass", "a trap in the repository's own tools",
                 "a rule the operator stated that holds beyond this run"):
        assert what in rule, what
    # Sandbox limits and per-run verdicts are not memories (approve-queue triage 2026-11-18): seats re-filed
    # the same ones every run. The seat image owns sandbox limits; the run record owns a verdict.
    assert "toolchain, the environment" not in rule and "a ruling or steer the operator gave in this run" not in rule
    assert "a limit of the seat's own sandbox" in rule and "which belongs to the seat image" in rule
    assert "a verdict or ruling on this run" in rule
    # A reviewer's finding with an environmental cause is a memory too (the codex evaluator's miss).
    assert "A finding you report is a memory as well" in rule and "so an evaluator proposes it too" in rule
    assert "`wicked-garden run scripts/mem/estate_memory.py --readonly propose '" in rule
    assert "never pass provenance" in rule
    assert "Not a memory: what the code does" in rule and "the change you made" in rule
    assert "At most three per unit in all, across every turn" in rule
    # A power-mode unit checks at every checkpoint, and recall never returns a pending proposal, so the
    # rule itself must stop a re-proposal (xreview r2 P2).
    assert "Propose each learning once" in rule and "covers only what happened since the last one" in rule
    assert "never re-proposes what this unit already proposed or recorded" in rule
    assert "never a pending proposal" in rule
    assert "an evaluator or a neutral unit proposes too" in rule
    assert "when N is 0 say what you checked" in rule
    assert "an evaluator's VERDICT line is still last" in rule
    # The manual alternative covers a missing launcher too (Copilot on #1372), recorded once (A5).
    assert "When the launcher or Python is missing, the shim answers" in rule
    assert "`memory (not proposed: <reason>): <text>` in your output once and go on (A5)" in rule
    # The capture-report line stays a capture-phase contract, so an evaluator's VERDICT stays last.
    assert "A unit of a declared capture phase also ends with the machine-readable line" in _rule("A4")
    body = " ".join(FLOOR.read_text(encoding="utf-8").split())
    assert "memories proposed N (A7), with what you checked when N is 0" in body
    assert "every role proposes a memory for what it witnessed" in body


def _a7_propose_argv(text: str) -> list:
    """A7's own propose command, as a seat would run it, with the launcher resolved to this checkout."""
    m = re.search(r"`wicked-garden run (scripts/mem/estate_memory\.py --readonly propose) '[^`]*'`", _rule("A7"))
    assert m, "A7 names no propose command"
    script, *args = shlex.split(m.group(1))
    return [sys.executable, str(FLOOR.parents[2] / script), *args, text]


class _Broker:
    """crew's broker (`POST /api/v1/mcp/call`), answering a proposal with an id."""

    def __init__(self):
        self.seen = []
        seen = self.seen

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                seen.append((self.path, body))
                out = {"outcome": "ok", "subject": body.get("subject"), "callId": "c1", "ruleIds": [],
                       "result": {"content": [{"type": "text", "text": json.dumps({"id": "prop-7"})}],
                                  "isError": False}}
                raw = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


def test_a7_command_lands_a_codex_seats_memory_in_the_queue(tmp_path):
    """A non-pi seat (codex, an evaluator unit on the container floor) runs A7's command: one
    `proposal.submit` of kind memory reaches crew's broker, scoped to the run's project, with no
    caller provenance (crew stamps run_id / run_unit / run_agent from the unit the token is bound to)."""
    broker = _Broker()
    try:
        env = {k: v for k, v in os.environ.items() if not k.startswith("WICKED_")}
        env.update({
            "WICKED_RUN_ID": "run-7", "WICKED_RUN_UNIT": "3", "WICKED_RUN_AGENT": "codex",
            "WICKED_RUN_PROJECT": "tiny-math", "WICKED_ESTATE_BROKER": "1",
            "WICKED_CREW_URL": broker.url, "WICKED_MCP_TOKEN": "wmt_unit3",
            "WICKED_ESTATE_READONLY": "1", "WICKED_ESTATE_PERSISTENT": "0",
        })
        text = ("In tiny-math, `npm test` runs `node --test test/`, which newer Node treats as a module path "
                "and fails with MODULE_NOT_FOUND; run `node --test test/*.test.js` to run the suite.")
        res = subprocess.run(_a7_propose_argv(text), env=env, cwd=tmp_path, capture_output=True, text=True,
                             timeout=60)
        assert res.returncode == 0, res.stderr
        out = json.loads(res.stdout)
        assert out["ok"] is True and out["id"] == "prop-7", out
        calls = [b for path, b in broker.seen if path == "/api/v1/mcp/call"]
        assert len(calls) == 1, broker.seen
        call = calls[0]
        assert call["token"] == "wmt_unit3"
        assert call["subject"] == "mcp:estate/proposal.submit"
        assert call["args"]["kind_type"] == "memory"
        assert call["args"]["payload"]["content"] == text
        assert call["args"]["facets"]["project"] == "tiny-math"
        assert "provenance" not in call["args"]
    finally:
        broker.server.shutdown()
        broker.server.server_close()


def test_a8_a_chat_that_can_make_artifacts_proposes_them():  # DES-CHAT-ARTIFACTS-001 A2 corpus, 2026-11-02
    rule = _rule("A8")
    # Scope: only the seat answering a person in a studio chat whose instructions describe the block for that operation.
    assert "only when you are the seat answering a person in a studio chat" in rule
    assert "whose instructions describe a `wicked-make` block" in rule
    assert "Never write the artifact yourself" in rule
    for where in ("not into a file", "not through a tool call", "not in your output", "not even as a draft or an outline"):
        assert where in rule, where
    assert "The person's click on the card starts the governed run" in rule
    # The two rules a chat seat quoted when it wrote the note itself point at A8 for an artifact ask.
    assert "N1's \"into your output\" and A1's \"deliver that content in your output\" do not apply" in rule
    assert "never \"read-only\"" in rule
    # The chat instructions' own ask-first / propose-nothing cases stand, and the one question is not a headless wait.
    # Checked FIRST, before any block: an ambiguous ask (or an operation the chat does not describe) gets the chat's
    # prescribed question or no proposal, never a block and never an assumption (codex r2).
    for case in ("first, where those instructions say to ask or to propose nothing", "an ambiguous ask", "a demo with no address",
                 "a change when it is unclear which document", "an operation they do not describe", "do exactly that",
                 "not a headless wait (A3)", "Otherwise answer with a sentence or two"):
        assert case in rule, case
    assert rule.index("an ambiguous ask") < rule.index("end with the block")
    assert "Either reply is the chat's answer to the person" in rule
    # The chat's reviewer judges the same way (live, run 914186a9's chat: a reviewer held "the release note is not written").
    assert 'An evaluator reviewing such a chat answer judges it the same way' in rule
    assert '"the artifact was not written" is never a finding' in rule
    # The reply is the chat's answer, not a governed-unit report; other units keep their role's duties.
    assert "not the Output contract" in rule
    assert "A creator, evaluator or `learn` unit whose task merely mentions or quotes the block keeps its own role's duties" in rule
    assert "a unit with no such chat instructions ignores this rule" in rule
    assert "A8 answers it" in _rule("A1")
    assert "answered by A8" in _rule("N1")
    floor = FLOOR.read_text(encoding="utf-8")
    assert "a chat answer, A8 and A9,\nfollows the chat's own instructions instead" in floor


def test_learns_hand_off_line_is_scoped_to_a_learn_run():  # the chat seat must not read it as "deliver in output"
    learn = (FLOOR.parents[1] / "learn" / "SKILL.md").read_text(encoding="utf-8")
    assert "In a wicked-crew `learn` run, each phase is one unit" in learn
    assert "In a wicked-crew run, each phase is one unit" not in learn


def test_a9_a_chat_answer_carries_no_run_counts():  # knowledge journey 2026-11-04: the chat's answer ended with Counts
    rule = _rule("A9")
    # Scope: the seat answering a person in a studio chat; every run unit keeps the contract.
    assert "only when you are the seat answering a person in a studio chat" in rule
    assert "it follows those instructions, not the Output contract below" in rule
    for line in ('no "derived / submitted / failed" line', 'no "memories proposed" line', "not even as its last line"):
        assert line in rule, line
    # The memory still gets proposed; only the count leaves the reply. The chat's reviewer does not hold it.
    assert "A7 still holds: propose what you witnessed with its command" in rule
    assert "An evaluator reviewing such a chat answer never finds the missing counts" in rule
    assert "A unit of a governed run keeps the Output contract, Counts included (A4, A7)" in rule
    # The two rules that asked a chat seat for the counts now say where they apply.
    assert "in a unit's report (a chat answer carries none, A9)" in _rule("A4")
    assert "In a unit's report, report it under Counts as `memories proposed N` (a chat answer carries no count, A9)" in _rule("A7")
    floor = FLOOR.read_text(encoding="utf-8")
    assert "a chat answer carries no run counts" in floor.split("---", 2)[1]  # the description a host loads



def test_a9_a_chat_answer_carries_no_notes_about_the_seat():  # garden#1406: skill-loading and shim notes in answers
    rule = _rule("A9")
    for what in ("not which skills you loaded or did not re-invoke", "how a result reached you",
                 "or what your instructions describe"):
        assert what in rule, what
    # HIDE: what could not be checked still reaches the person, as a fact about the answer.
    assert "Say in one line what could not be checked" in rule
    # Scope unchanged: the chat seat only; a governed unit keeps its contract.
    assert "only when you are the seat answering a person in a studio chat" in rule
    assert "A unit of a governed run keeps the Output contract, Counts included (A4, A7)" in rule
    floor = FLOOR.read_text(encoding="utf-8")
    assert "no run counts or seat notes" in floor.split("---", 2)[1]
    provenance = (FLOOR.parent / "refs" / "provenance.md").read_text(encoding="utf-8")
    assert re.search(r"^\| A9 \|.*garden#1406", provenance, re.M)


def test_e7_evaluators_judge_the_rules_they_are_handed():  # operator ruling 2026-11-05, run 9d2b6565
    rule = _rule("E7")
    # A third-party check: the creator's own claim is never the evidence.
    assert "the creator never marks its own compliance" in rule
    assert "is never the evidence" in rule
    # One verdict per rule, each with its evidence; BROKEN fails the gate.
    for verdict in ("`RULE <id>: KEPT", "`RULE <id>: BROKEN", "`RULE <id>: N/A"):
        assert verdict in rule, verdict
    assert "A BROKEN rule is a Critical, and the verdict is FAIL, naming the rule" in rule
    # The corpus case: a bug fix with no test that fails without it breaks learn-tests-with-fixes.
    assert "RULE learn-tests-with-fixes: BROKEN" in rule and "`VERDICT: FAIL`" in rule
    assert "the rule is KEPT, citing the test" in rule
    # A rule outside the change is not applicable, and nothing is invented.
    assert "outside it" in rule and "never invent a rule" in rule
    # (xreview r1) N/A needs the rule's own scope to exclude the change: no file names means every file.
    assert "N/A needs the rule itself to exclude the change" in rule
    assert "a rule that names no files covers every file" in rule
    assert "files it does not name" not in rule
    # (xreview r1) A delivery-only rule is DEFERRED per E6, never a FAIL by itself; one VERDICT line stays last.
    assert "`RULE <id>: DEFERRED" in rule and "(E6)" in rule and "never fails the unit by itself" in rule
    assert "the last line stays one `VERDICT:` line" in rule
    desc = FLOOR.read_text(encoding="utf-8").split("\n", 3)[2]
    assert "judge the steering rules they are handed" in desc


PULL_COMMAND = (
    "`wicked-garden run scripts/_estate_client.py --readonly call "
    """'{"tool":"rules.recall","arguments":{"ids":["<id>"]}}'`"""
)


def test_e7_pulls_each_rule_statement_and_an_unreadable_rule_is_unassessed():  # ctx-pull, run 8d005505 units 7-8
    """The brief names rules by id; the evaluator pulls each statement before judging it. Run 8d005505
    unit 8 could not read a rule and wrote N/A. Falsifier: drop the pull line or the UNASSESSED line."""
    rule = _rule("E7")
    # The exact command, spelled in the skill's own text (portable: no other file needed).
    assert PULL_COMMAND in rule
    assert "pull each rule's whole statement before you judge it" in rule
    assert "the same set the run's rule judge reads" in rule
    # A rule it cannot read is UNASSESSED, never N/A or KEPT, and never guessed from its id.
    assert "`RULE <id>: UNASSESSED — <why it could not be read>`" in rule
    assert "never N/A and never KEPT" in rule
    assert "`missing`" in rule
    assert "never guess what a rule says from its id" in rule
    # The command is the one the read-only fence allows: the shim, `--readonly`.
    assert "_estate_client.py --readonly" in PULL_COMMAND


def test_e7_judges_this_change_not_the_code_it_did_not_touch():  # wicked-core#1339, run 92749083
    """A mapping page that wrote only its rules file was failed on a JSDoc rule broken by existing
    code. Falsifier: drop the wording and an evaluator reads "covers every file" as licence to fail
    a change for lines it never touched."""
    rule = _rule("E7")
    flat = " ".join(rule.split())
    assert "judge THIS change" in flat
    assert "it breaks a rule when it introduces or activates the break" in flat
    assert "adds, modifies, deletes or renames" in flat
    assert "including through code it did not touch" in flat
    assert "`RULE <id>: N/A — pre-existing: <file:line> is not in this change`" in flat
    assert "never a Critical or a FAIL" in flat


def test_a7s_estate_read_returns_approved_knowledge_notes_too():  # garden#1587
    # A learning a person approved is a knowledge note. `recall` searches memories only, so a chat
    # seat that ran the floor's one estate read (A7's `recall`) answered "nothing recorded" while the
    # approved note sat in the knowledge store. The floor's read is `sources`: memories and notes.
    rule = _rule("A7")
    assert "`wicked-garden run scripts/mem/estate_memory.py --readonly sources '<a few words>'`" in rule
    assert "(sources returns approved memories and notes, never a pending proposal)" in rule
    assert "--readonly recall" not in FLOOR.read_text(encoding="utf-8")


def test_the_mem_recall_action_reads_both_stores():  # garden#1587 (round 1)
    # Fifteen skills hand off to the mem skill's `recall` action for what is on record (ground, repo-learn's
    # dedupe, QE's environment notes, audit's indexed code...). The action runs `sources`, so an approved
    # knowledge note comes back to every one of them; the bare script `recall` stays memory-only.
    mem = (FLOOR.parents[1] / "mem" / "SKILL.md").read_text(encoding="utf-8")
    rows = {m.group(1): m.group(2) for m in re.finditer(r"^\| `([a-z]+)` \| (.*?) \|", mem, re.M)}
    assert "approved knowledge notes" in rows["recall"] and "what do we know about X" in rows["recall"]
    section = mem[mem.index("## Recall"):]
    section = section[: section.index("\n## ", 1)]
    block = re.search(r"```bash\n(.*?)```", section, re.S).group(1)
    assert "estate_memory.py sources '" in block and " recall '" not in block
    assert "approved knowledge notes" in section
    description = mem.split("---", 2)[1]
    assert "recall (memories and approved notes;" in " ".join(description.split())


def test_the_floor_points_at_the_vendored_working_agreement():  # operator 2026-11-29: wicked-pact in garden
    body = FLOOR.read_text(encoding="utf-8")
    m = re.search(r"^## The working agreement\n(.*?)(?=^## )", body, re.M | re.S)
    assert m, "the working-agreement section is missing from the governed-worker floor"
    section = " ".join(m.group(1).split())
    # Skill-relative, so the same text resolves in the crew snapshot and in every flat skills-only install.
    assert "Every unit first follows the shared working agreement, read from `vendor/wicked-pact/PACT.md`" in section
    pact = FLOOR.parent / "vendor" / "wicked-pact" / "PACT.md"
    assert pact.read_text(encoding="utf-8").startswith("# Working agreement (wicked-pact)")
    assert "The agreement yields to the repository's own AGENTS.md" in section
    assert "where the agreement and this skill differ, this skill wins" in section
    assert 'does not run the agreement\'s "Before you finish" check (`check.py`, with its `review.md` prompt)' in section
    assert "the run's evaluator is the independent reviewer" in section
    assert "an evaluator keeps this skill's Output contract (its VERDICT line last)" in section
    # check.py's mechanical suppression scan is not lost: the evaluator owns it.
    assert "judges the change against the agreement's Never list" in section and "is a Critical" in section
    # The output contract carries the agreement's Done parts the run shape had no slot for.
    assert "the agreement's \"Done\" items 2 and 3" in " ".join(body.split())
