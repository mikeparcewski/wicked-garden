# review — independent assessment with hard verdict

When an artifact (code, design, spec, incident response) needs an
external quality check. Produces a verdict: APPROVE / CONDITIONAL /
REJECT, with a remediation list when not APPROVE.

## Phase shape

| Phase                  | Goal                                       |
|------------------------|--------------------------------------------|
| scope                  | Name what's being reviewed and what isn't. |
| assess                 | Apply the relevant rubric / quality bar.   |
| findings               | List what's wrong, what's missing, what's good (in that order). |
| remediate-or-accept    | Pick: fix the findings, accept them with a CONDITIONAL, or reject. |

## Produces

- **Verdict**: `APPROVE` / `CONDITIONAL` / `REJECT`.
- **Remediation list**: each item has an id, severity, and a concrete
  action. Empty when APPROVE.

The final-verdict gate checks the captured exit code of the JSON validator and the
recorded remediation list, never trusting a self-asserted
"done". The gate engine ships inside wicked-garden; wicked-vault (the evidence backend) is the one **required** peer (installed by the `wicked-garden-core` skill's `setup` action); if the engine cannot resolve — or the vault behind it is absent — the gate **fails closed** (`gate: "unavailable"`, `satisfied: false`) rather than passing
on a claim alone. Because final-verdict is a **hard** gate, the contract
also demands an **independent attestation** — the verdict must be signed
off by an evaluator that is NOT the worker who did the reviewed work
(anti-self-grade, G10).
`--no-require` permits an unverified claim-only fallback
only when the checker cannot run. It cannot stand in for required evidence.

## HITL

`hard:final-verdict` — the verdict is a hard gate. Auto-approve is
banned (banned-reviewer enforcement applies — `auto-approve-*`,
`fast-pass`, `just-finish-auto` are rejected at the gate).

## How to run

### scope

Confirm this is the right review first: this archetype is the only
review that produces a **binding verdict**. For a code-quality pass use
`engineering:review`; for an AI agent system use `agentic:review`; for
a UI use `product:ux-review` (see `docs/domains.md` → "review appears
in three domains").

1. Name what's in scope: this PR, this commit, this design doc.
2. Name what's out of scope: don't drift into adjacent code that wasn't
   changed.
3. Pick the rubric: code review uses R1–R6; design review uses
   testability + boundary clarity; spec review uses SMART+T.
4. If a vault is resolvable (`wicked-garden run scripts/qe/vault_gate.py resolve` →
   `resolvable: true`), declare the re-derivable contract for this phase
   so the final-verdict gate has a bar to check against:
   `wicked-vault init` (once per repo) then
   `wicked-vault declare-contract --scope <scope> --phase review --spec contract.json`.
   `required_evidence` should pin `verdict` to `exit_code_eq:0` on a
   verdict-schema validation (`scripts/qe/verdict_schema.py`) and
   `remediation-list` to a `regex_match` for the agreed format, including
   an explicit empty list for APPROVE. Set `require_attestation: true` on
   both claims. Use the resolved `argv_prefix` for `wicked-vault` if needed.
   Report any unavailable gate.

### assess

1. Apply the rubric. Take notes; don't write the findings yet.
2. Use the right specialist — `pr-review-toolkit:code-reviewer` (an external
   subagent, where your harness has it), a garden worker skill
   (`wicked-garden-qe-semantic-reviewer`, `wicked-garden-engineering-solution-architect`,
   etc.), or the Evaluator section of the `wicked-garden-governed-worker` floor. Match
   the artifact to the specialist.

   **Hand-off** — open the chosen worker skill by name and carry out its SKILL.md with
   the artifact as the argument; on Claude Code this is the Skill tool, on any other seat
   open the named skill from your catalog and run it inline, keeping its output separate
   from yours, then continue here.
3. **Parity items compare values (garden#1253).** For every item that says the
   work matches an existing surface ("the same as the form", "like the Desk
   row"), derive the value that surface produces — from its own code path or
   the run's recorded output — and quote it beside the new code's value, both
   with `file:line`. Presence of the field, or a test the author wrote pinning
   a value, is not evidence; a difference is a blocker (the governed-worker
   floor's rule E4).
4. **Duplicates of a built-in are findings (POL-2101).** Flag every piece of
   custom code that re-implements what the chosen framework or library already
   provides, even when the author gave a reason. Cite the code and the built-in,
   both with `file:line` or the stack's doc at the pinned version, and judge the
   reason against what the change actually needs. An unjustified duplicate is at
   least `minor`. Code that swaps out the framework the user or a policy chose is a
   `blocker` (the governed-worker floor's rule E5).
5. For high-stakes reviews, run a council via the
   `wicked-garden-jam-council` skill — independent multi-model verdicts
   catch what a single reviewer misses.

### findings

1. Write the findings list. Each finding:
   - `id`: F-1, F-2, ...
   - `severity`: blocker / major / minor / nit
   - `claim`: what's wrong, in one sentence.
   - `fix`: a concrete action.
2. Order: blockers first, then major, then minor. Nits last (or
   collapsed into a "nit-pile" comment).

### remediate-or-accept

1. Decide the verdict:
   - **APPROVE**: no blockers, no majors, the code is shippable as-is.
   - **CONDITIONAL**: blockers/majors that have a clear fix path. In
     `conditions` use one object per condition with a unique nonempty
     string `id` and a `description` or `reason`. Use a new ID for a new
     condition so the next archetype can pin it to the resolution artifact.
   - **REJECT**: fundamental issues. Don't bandaid; send back to the
     author.
2. Write the verdict JSON. Validate with `scripts/qe/verdict_schema.py`
   — confirms shape (verdict enum, reviewer not banned, score in
   range, invariants per verdict type).
3. Run `wicked-garden run scripts/qe/content_sanitizer.py json --input verdict.json`.
   Inspect sanitizer warnings and check structured finding fields such as
   `claim` and `fix` separately. Save the `cleaned` object as `verdict.json`
   and validate that file before appending.
4. Append the sanitized verdict to the audit log with
   `wicked-garden run scripts/qe/verdict_audit.py append <project_dir> --verdict-file verdict.json`.
   Confirm the saved audit entry matches the sanitized verdict. Give that
   verdict to the independent evaluator alongside the captured validation
   result. Repeat validation and review after edits.
   Then record both produces as re-derivable evidence (vault present;
   **wicked-vault ≥ 0.8.0** <!-- vault-floor -->):
   `wicked-vault record --scope <scope> --phase review --claim verdict
   --kind verdict --source "wicked-garden run scripts/qe/verdict_schema.py verdict.json"
   --criteria "verdict matches the schema"
   --verifier exit_code_eq:0 --actor "${WICKED_VAULT_ACTOR:-garden-prove}" --run`
   and `wicked-vault record --scope <scope> --phase review --claim remediation-list
   --kind doc --artifact "<list-path>" --criteria "<required list structure>"
   --verifier "regex_match:<pattern>" --actor "${WICKED_VAULT_ACTOR:-garden-prove}"`.
   The **`--actor`** is mandatory for a hard gate: the vault refuses an
   `attest` over evidence recorded under a weak/ambient identity
   (`created_by_source='env-user'`; fail-closed since 0.4.0), so without an
   explicit actor the independent sign-off below fails closed and the gate
   can never reach PASS. The gate checks the captured validation result.
   A valid schema can still describe a REJECT. Read the verdict itself.
   Then have an **independent** evaluator sign off via the
   `wicked-vault:analyze-evidence` skill, which records an
   `opinion_attestation` over the frozen criteria. The evaluator must
   NOT be the agent that did the reviewed work — the gate fails closed
   on a self-grade. This is the "never let work self-grade its own done"
   guarantee.
5. On CONDITIONAL: initialise the conditions manifest with
   `wicked-garden run scripts/qe/conditions_manifest.py init <project_dir> --archetype review --phase remediate-or-accept --from-verdict verdict.json`.
   Run `wicked-garden run scripts/qe/conditions_manifest.py status <project_dir>`.
   Check that the saved `conditions` contain each expected ID exactly once
   and no others. Check any carried-over resolutions. Stop on a mismatch.
   The `init` count includes input rows skipped for missing IDs.
   For each resolved condition use `wicked-garden run scripts/qe/conditions_manifest.py mark <project_dir> --id <id> --satisfied-by <worker> --evidence <reference>`.
6. Don't soften — REJECT means REJECT.

## When to stop

Review is done when the produces-gate is satisfied. Check the gate —
don't self-assert it:
`wicked-vault list --scope <scope> --phase review` identifies the artifacts.
An independent evaluator must inspect each required artifact. For a passing review,
the evaluator runs `wicked-vault attest <artifact-id> --opinion pass --evaluator <reviewer-id> --rationale "<reason>"`.
The evaluator must be distinct from the creator. Check the same contract with
`wicked-garden run scripts/qe/vault_gate.py gate <project_dir> --scope <scope> --phase review --with-attestations`
(exit 0 = satisfied). Resolve any missing evidence, independent judgment or
backend error before treating the gate as passed. Use the actual verdict
to decide whether to hand off to `build` for fixes or `ship` after APPROVE.

## Anti-patterns

- **Don't sandbag with nits.** If the only findings are nits, APPROVE.
  Don't gate on cosmetic preferences.
- **Don't write a fix during review.** The reviewer's job is the
  verdict; the fix is the author's.
- **Don't auto-approve for speed.** Banned-reviewer enforcement exists
  for a reason. Time pressure is not a CONDITIONAL.
