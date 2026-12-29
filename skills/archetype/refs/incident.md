# incident — live-fire response to production failure

Mitigate first, RCA second, follow-up third. The cost band is variable —
a quick rollback may take 5 minutes; a complex multi-service incident
may consume a day. The phase order is **non-negotiable**: do not
investigate before mitigating unless investigation IS the mitigation.

## Phase shape

| Phase        | Goal                                                |
|--------------|-----------------------------------------------------|
| triage       | Classify severity + scope. Page who needs paging.   |
| investigate  | Find proximate cause. Just enough to mitigate.      |
| mitigate     | Stop the bleeding. Rollback / feature flag / scaling / circuit break. |
| resolve      | Permanent fix. May be the same as mitigate, may not. |
| followup     | RCA writeup, action items, tests/alerting that would have caught this. |

## Produces

- **Mitigation**: the action that stopped the impact (rollback hash,
  feature flag toggle, scaling change, etc.).
- **RCA**: root cause analysis writeup at `docs/postmortems/INC-{N}.md`.
- **Followup list**: action items with owners. Each gets a github issue
  or tracked task.

The mitigate gate **re-derives** these through the garden's in-process gate engine (`scripts/qe/vault_gate.py` → `scripts/loom/`, which shells `wicked-vault cross-check`): the evidence is re-hashed and its verifier
re-run, never trusting a cached "mitigated". The honesty move here is the
mitigation pin — a claimed mitigation that doesn't actually make the
symptom check pass must REJECT. The gate engine ships inside wicked-garden; wicked-vault (the evidence backend) is the one **required** peer (installed by the `wicked-garden-core` skill's `setup` action); if the engine cannot resolve — or the vault behind it is absent — the gate **fails closed** (`gate: "unavailable"`, `satisfied: false`) rather than
self-asserting a PASS.
`--no-require` permits an unverified claim-only fallback
only when the checker cannot run. It cannot stand in for required evidence.

## HITL

`hard:mitigate` — mitigate is a hard gate. Don't move past it without
confirming the bleeding stopped. Don't skip to followup before resolve.

## How to run

### triage

1. Classify severity: SEV-1 (revenue/data impact), SEV-2 (degraded
   primary path), SEV-3 (degraded secondary path).
2. Page the right people. SEV-1 is a phone call, not a slack message.
3. Open an incident channel + tracking ticket. The ticket is the
   single source of truth for the timeline.
4. If a vault is resolvable
   (`wicked-garden run scripts/qe/vault_gate.py resolve` → `resolvable: true`), declare the
   re-derivable contract so the mitigate gate has a bar to check against:
   `wicked-vault init` (once per repo) then
   `wicked-vault declare-contract --scope <scope> --phase incident --spec contract.json`.
   Use the resolved `argv_prefix` for `wicked-vault` if needed. First pin
   `mitigation` to the symptom check (`exit_code_eq:0`). Set `require_attestation: true`
   on every required claim. Add `rca` and `followup-list` to the contract during
   followup, when those artifacts exist. Report any unavailable gate.

### investigate

1. Look at dashboards FIRST — the `wicked-garden-platform-health` module and the
   `wicked-garden-platform` skill's `traces` / `incident` actions. Hypothesize from data, not memory.
2. Run the `wicked-garden-platform` skill's `incident` action for triage workflows.
3. **Time-box investigation to 15 minutes during SEV-1.** If you don't
   have a mitigation hypothesis in 15 min, escalate; don't keep
   investigating.
4. Capture the **symptom check** — the command that reproduces the break
   (it fails now). Record a new run of that command after mitigation.
   The gate checks its captured exit code.

### mitigate

1. Pick the cheapest reversible action that stops the impact:
   - Rollback to last-known-good (cheapest).
   - Feature flag off (cheap if instrumented).
   - Scale up (when capacity is the issue).
   - Circuit break a downstream (when a dependency is the issue).
2. **Confirm the bleeding stopped.** Watch the same dashboards that
   surfaced the incident. Don't declare mitigated based on logs alone.
3. Record the mitigation as re-derivable evidence (vault present;
   **wicked-vault ≥ 0.8.0** <!-- vault-floor -->):
   `wicked-vault record --scope <scope> --phase incident --claim mitigation
   --kind mitigation-check --source "<the symptom-check command>"
   --criteria "symptom check passes post-mitigation"
   --verifier exit_code_eq:0 --actor "${WICKED_VAULT_ACTOR:-garden-prove}"
   --run`. The **`--actor`** is mandatory because `mitigate` is a hard
   gate: the vault refuses an `attest` over evidence recorded under a
   weak/ambient identity (fail-closed since 0.4.0), so without an explicit
   actor the independent attestation fails closed and the gate can never
   PASS. The `--run` flag executes the symptom check now. Obtain
   independent judgment and check the mitigation gate as described below.
   A tracker claim cannot satisfy this gate.
4. Update the incident channel: "MITIGATED via {action} at {time}".

### resolve

1. The permanent fix may be the same as the mitigation (rollback that
   stays rolled back) or different (rollback unblocks impact, then
   forward-fix the bug).
2. Test the fix in staging when possible. Cowboying a fix into prod
   during an incident is how you get a second incident.
3. Land the fix; close the incident channel.

### followup

1. Write the RCA within 48h. Use the standard postmortem template.
2. Use `wicked-garden-qe-incident-to-scenario-synthesizer` to convert the
   incident into a regression scenario that would catch the same break.
3. Track action items in github. Don't bury them in a Slack thread.
4. Extend `contract.json` with `rca` and `followup-list`, preserving the mitigation
   requirement. Pin the matching patterns and require independent attestation
   for both new claims. Repeat `declare-contract` for the same scope and phase.
   Record the docs evidence (vault present; **wicked-vault ≥ 0.8.0** <!-- vault-floor -->):
   `wicked-vault record --scope <scope> --phase incident --claim rca
   --kind doc --artifact docs/postmortems/INC-{N}.md
   --criteria "Root Cause heading present"
   --verifier "regex_match:## Root Cause"
   --actor "${WICKED_VAULT_ACTOR:-garden-prove}"` and
   `wicked-vault record --scope <scope> --phase incident
   --claim followup-list --kind doc --artifact <followup-list>
   --criteria "task-list marker present"
   --verifier "regex_match:- \[" --actor "${WICKED_VAULT_ACTOR:-garden-prove}"`.
   The **`--actor`** keeps this incident's evidence attestable by an
   independent reviewer (the vault refuses weak identities since 0.4.0).
   Confirm the RCA content and the owner of every item during review.

## When to stop

`mitigate` is a **hard gate**. Confirm recovery before moving past it and
check the full contract again after recording the RCA and followup list.
`wicked-vault list --scope <scope> --phase incident` identifies the artifacts.
An independent evaluator must inspect each required artifact. For a passing review,
the evaluator runs `wicked-vault attest <artifact-id> --opinion pass --evaluator <reviewer-id> --rationale "<reason>"`.
The evaluator must be distinct from the creator. Check the same contract with
`wicked-garden run scripts/qe/vault_gate.py gate <project_dir> --scope <scope> --phase incident --with-attestations`
(exit 0 = satisfied). This checks the stored evidence. A new symptom check
requires a fresh capture and review. If the gate is unavailable, inspect its
error and restore the backend. A self-grade cannot satisfy the gate.

Incident is done when the gate is satisfied and the followup list is
owned and tracked. Hand off to `build` (forward-fix work), `migrate`
(when the fix is a shape change), or `review` (when the followup includes
auditing prevention).

## Anti-patterns

- **Don't investigate before you mitigate.** SEV-1 with users impacted
  is not the time for root-cause analysis.
- **Don't skip the RCA.** "We know what happened" is what every team
  says before the same incident recurs.
- **Don't blame.** Blameless postmortems aren't soft — they produce
  better followups.
