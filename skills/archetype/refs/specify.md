# specify — turn an ask into testable acceptance criteria

When the implementation path is clear-ish but the success criteria are
fuzzy. Produces SMART acceptance criteria — Specific, Measurable,
Achievable, Relevant, Time-bound — that downstream `build` can verify.

## Phase shape

| Phase    | Goal                                                       |
|----------|------------------------------------------------------------|
| elicit   | Surface the user's intent through targeted questions.      |
| structure | Convert intent into REQ-/AC- numbered acceptance criteria.|
| validate | Confirm with the user that the ACs match their intent.    |

## Produces

- **SMART acceptance criteria** in the form `AC-N: when X, then Y`.
- One-line invariants: "A response time over 500ms is a regression".
- Optional: a `requirements.md` artifact in the project dir.

The validate gate **re-derives** this through the garden's in-process gate engine (`scripts/qe/vault_gate.py` → `scripts/loom/`, which shells `wicked-vault cross-check`): the recorded `smart-acceptance-criteria`
artifact is re-hashed and its structural verifier re-run, never trusting
a self-asserted "the ACs are testable". The gate engine ships inside wicked-garden; wicked-vault (the evidence backend) is the one **required** peer (installed by the `wicked-garden-core` skill's `setup` action); if the engine cannot resolve — or the vault behind it is absent — the gate **fails closed** (`gate: "unavailable"`, `satisfied: false`) rather
than claiming a PASS.
`--no-require` permits an unverified claim-only fallback
only when the checker cannot run. It cannot stand in for required evidence.
A pattern can check a heading.
Review each criterion for measurability. For independent review, use the
`wicked-vault:analyze-evidence` skill if installed. To require an attestation,
set `require_attestation: true` on the claim and pass `--with-attestations` to the gate.

## HITL

`discrete:validate-gate` — the validate phase is a hard checkpoint. Don't
proceed past validate without explicit user agreement on the AC set.

## How to run

### elicit

1. Use `/wicked-garden-product elicit` if requirements analysis is needed,
   or jump in directly when the surface is small.
2. Ask 3–5 questions. Each should be answerable in one line and target a
   specific dimension: scope, success metric, failure mode, edge case,
   non-goal.
3. **Don't ask open-ended "tell me more about X".** Force the user to pick
   between concrete options.

### structure

1. If a vault is resolvable
   (`wicked-garden run scripts/qe/vault_gate.py resolve` → `resolvable: true`), declare the
   re-derivable contract for this phase so the validate gate has a bar to
   check against: `wicked-vault init` (once per repo) then
   `wicked-vault declare-contract --scope <scope> --phase specify --spec contract.json`
   — `required_evidence` should pin `smart-acceptance-criteria`
   (kind `spec-doc`) to the same `regex_match` as the record below. It checks
   for an AC label. Review the assertions separately. Use the resolved `argv_prefix`
   for `wicked-vault` if needed. If unavailable, report the missing check.
2. Convert each elicited fact into one acceptance criterion: `AC-N: when
   <trigger>, then <observable>`.
3. Add invariants for things that should NOT change: `INV-N: <thing> must
   stay under <threshold>`.
4. Keep ACs minimal — 3–7 is the sweet spot. More than 10 means you're
   treating ACs as design.
5. Record the AC artifact as re-derivable evidence (vault present;
   **wicked-vault ≥ 0.8.0** <!-- vault-floor -->):
   `wicked-vault record --scope <scope> --phase specify
   --claim smart-acceptance-criteria --kind spec-doc
   --source "<path/to/requirements.md>" --artifact "<path/to/requirements.md>"
   --criteria "at least one numbered AC label"
   --verifier 'regex_match:^AC-\d+:'
   --actor "${WICKED_VAULT_ACTOR:-garden-prove}"`. The **`--actor`**
   records under an explicit identity so that if AC quality needs an
   independent sign-off (the optional `--with-attestations` judgment tier
   above), the vault will let that attestation through instead of
   refusing it as a weak/ambient identity (fail-closed since 0.4.0). The verifier re-runs against
   the captured artifact later. If the checker cannot run, report the missing evidence.

### validate

1. Show the user the AC list.
2. Ask: "is anything missing? is anything wrong? is anything overspecified?"
3. **Hard gate**: do not exit specify until the user explicitly approves the
   AC set. "Looks good" is enough; silence is not.
4. If they want changes, loop back to elicit or structure as appropriate.

## When to stop

Specify is done when the user has signed off on the AC list AND the
produces-gate is satisfied. Check the gate — don't self-assert it:
`wicked-garden run scripts/qe/vault_gate.py gate <project_dir> --scope <scope> --phase specify`
(exit 0 = satisfied). This is a re-derived PASS over the declared
contract: the AC artifact is re-hashed and its structural verifier
re-run. Inspect any REJECT and fix the failing condition. If the backend
is `unavailable`, check its error and the `wicked-garden-core` skill's `setup` action. Then hand off
to `build` (when the next step is implementation), `decide` (when you've
uncovered competing options), or `explore` (when the act of writing ACs
revealed the problem isn't well understood).

## Anti-patterns

- **Don't write design inside ACs.** "AC-1: implementation uses Redis"
  is a design choice, not an acceptance criterion. Use `decide` for that.
- **Don't merge multiple criteria into one.** Split them so each is
  individually testable.
- **Don't auto-pass the validate gate.** The whole point is the user
  agrees this is what they wanted.
