# decide — pick between options with an ADR

When 2+ paths are viable AND the choice is load-bearing (changing it later
is expensive). Produces an ADR-shaped artifact that records the chosen
path and the reasons.

## Phase shape

| Phase   | Goal                                                       |
|---------|------------------------------------------------------------|
| brief   | One-paragraph framing: the problem, the stakes, the constraints. |
| options | 2–4 named alternatives, each with a one-paragraph description. |
| score   | Qualitative scoring on the dimensions that matter for this decision. |
| record  | Write the ADR. Pick a path. Note the trade-offs you accepted. |

## Produces

- An **ADR** (Architecture Decision Record) at `docs/decisions/{N}-{slug}.md`
  or `docs/adr/{N}-{slug}.md`, following whatever ADR convention the repo
  uses. New repos: use the standard ADR template.
- A **decision artifact**: which option was picked, and the explicit
  trade-offs accepted by picking it.

The select gate **re-derives** these through the garden's in-process gate engine (`scripts/qe/vault_gate.py` → `scripts/loom/`, which shells `wicked-vault cross-check`): the ADR's bytes are re-hashed and its
structure verifier re-run, never trusting a cached "ADR written". The
check is **deterministic document-structure** — it proves the ADR
contains the required sections, not that the call was wise. The gate engine ships inside wicked-garden; wicked-vault (the evidence backend) is the one **required** peer (installed by the `wicked-garden-core` skill's `setup` action); if the engine cannot resolve — or the vault behind it is absent — the gate **fails closed** (`gate: "unavailable"`,
`satisfied: false`) rather than self-asserting a PASS.
`--no-require` permits an unverified claim-only fallback
only when the checker cannot run. It cannot stand in for required evidence.
(The optional `wicked-vault:analyze-evidence` skill
exists for "was this the right call" sign-off; it's optional here and
not part of this discrete gate.)

## HITL

`discrete:select-gate` — the user (or a council) picks. Don't auto-select.

## How to run

### brief

1. Restate the problem in one paragraph. What changes if we pick wrong?
2. Name the constraints: budget, time, team capability, blast radius,
   reversibility.
3. If reversibility is HIGH and blast radius is LOW, **stop and ask**
   whether this even needs an ADR. Cheap-to-reverse decisions don't
   benefit from this archetype's overhead.
4. If a vault is resolvable
   (`wicked-garden run scripts/qe/vault_gate.py resolve` → `resolvable: true`), declare the
   re-derivable contract so the select gate has a bar to check against:
   `wicked-vault init` (once per repo) then
   `wicked-vault declare-contract --scope <scope> --phase decide --spec contract.json`.
   `required_evidence` pins `adr` (kind `adr-doc`) to a `regex_match`
   verifier proving the ADR carries every required section — Status,
   Context, Decision, Consequences — and pins `decision-artifact` to a
   presence/structure check (`regex_match`, or `commit_exists` once the
   ADR is committed). Use the resolved `argv_prefix` for `wicked-vault`
   if needed. If unavailable, report the missing check.

### options

1. Generate 2–4 distinct options. Don't pad — false alternatives weaken
   the decision.
2. For each option:
   - One-paragraph description.
   - Cost: time + complexity + ongoing maintenance.
   - Reversibility: how hard is undoing this in 6 months?
   - Failure mode: what's the worst plausible outcome?

### score

1. Pick 3–5 dimensions that actually matter for this decision (not a
   generic checklist). Examples: latency, operational complexity,
   contract stability, team familiarity, vendor lock-in.
2. Score each option qualitatively (LOW/MEDIUM/HIGH) on each dimension.
3. The score is a *thinking aid*, not a winner-picker. The user picks.

### record

1. Use the `wicked-garden-jam-council` skill for a multi-model second opinion when
   the stakes warrant it.
2. Write the ADR. Use the headings Status, Context, Options considered,
   Decision, Consequences and Trade-offs accepted.
3. Commit the ADR with the implementing change, not separately. The ADR
   is the explanation for the diff.
4. Record the ADR as re-derivable evidence (vault present):
   `wicked-vault record --scope <scope> --phase decide --claim adr
   --kind adr-doc --source "<path to the ADR>" --artifact "<path to the ADR>"
   --criteria "ADR has Status / Context / Decision / Consequences"
   --verifier 'regex_match:^#+[ \t]+Status\b[\s\S]*^#+[ \t]+Context\b[\s\S]*^#+[ \t]+Decision\b[\s\S]*^#+[ \t]+Consequences\b'`.
   Pin the same ordered headings in the contract. Record `decision-artifact`
   separately with the agreed verifier. For an existing commit use
   `--verifier "commit_exists:<sha>"`. Check the ADR content separately.
   The gate checks the captured bytes. Record again after edits.

## When to stop

Decide is done when the produces-gate is satisfied AND the chosen option
is named. Check the gate — don't self-assert it:
`wicked-garden run scripts/qe/vault_gate.py gate <project_dir> --scope <scope> --phase decide`
(exit 0 = satisfied). This is a re-derived PASS over the declared
contract — the ADR was re-hashed and its structure verifier re-run. A
REJECT means the recorded ADR doesn't clear its contract (a missing
section, an uncommitted artifact) — fix the document, not the claim. An
`unavailable` verdict calls for checking the error and vault setup. Then hand off to `build` (implement the chosen
path), `migrate` (when the choice is a shape change), or `ship` (when the
choice is a rollout strategy).

## Anti-patterns

- **Don't run decide for cheap-reversible choices.** A feature flag that
  defaults to off does not need an ADR. The overhead exceeds the benefit.
- **Don't pad to 4 options.** Three honest options beats four with one
  filler.
- **Don't quantify when you don't have data.** Qualitative scoring is
  fine; spurious numbers are worse than honest LOW/MEDIUM/HIGH.
