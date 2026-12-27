# ship — progressive rollout with widening blast radius

For changes that are already built and tested but need controlled exposure
to production. Each phase widens blast radius; gates are explicit ramps.

## Phase shape

| Phase  | Goal                                                       |
|--------|------------------------------------------------------------|
| canary | Expose to a small slice (1–5% traffic, internal only, single region). |
| ramp   | Widen progressively (10% → 25% → 50%) with monitoring at each step. |
| full   | 100% exposure. Production traffic on the new path.         |
| soak   | Keep the new path running unchanged for 24–72h. Watch the long tail. |

## Produces

- **Rollout verdict**: APPROVE / ROLLBACK / HOLD at each gate.
- **SLO snapshot**: error rate, latency, saturation at each phase
  boundary, compared to the pre-rollout baseline.

The ramp gate **re-derives** these through the garden's in-process gate engine (`scripts/qe/vault_gate.py` → `scripts/loom/`, which shells `wicked-vault cross-check`): the SLO snapshot's verifier is re-run and
the rollout-verdict command's exit code re-checked, never trusting a
cached "looked clean". Because live observation verifiers
(`http_status_eq`, `pr_check_status`) aren't implemented yet, **capture
the SLO metrics to a snapshot file** and verify with `jq_pred` over that
captured JSON — deterministic and re-derivable, not a one-shot live
probe. The gate engine ships inside wicked-garden; wicked-vault (the evidence backend) is the one **required** peer (installed by the `wicked-garden-core` skill's `setup` action); if the engine cannot resolve — or the vault behind it is absent — the gate **fails closed** (`gate: "unavailable"`, `satisfied: false`) rather than
self-asserting an APPROVE.
`--no-require` permits an unverified claim-only fallback
only when the checker cannot run. It cannot stand in for required evidence.

## HITL

`discrete:ramp-gates` — each phase boundary is a discrete gate. Auto-pass
is allowed when SLO criteria are clean and prior phases passed; auto-fail
(rollback) is allowed when SLO criteria breach. **Manual override is
always available.** Keep the agreed criteria fixed during rollout.
Stop on missing evidence and roll back on a breach.

## How to run

### canary

1. Define the slice: which traffic, what %, what region.
2. Define the SLO criteria: error rate threshold, latency p95/p99
   threshold, saturation threshold. Pull baseline from the last 7d.
3. If a vault is resolvable
   (`wicked-garden run scripts/qe/vault_gate.py resolve` → `resolvable: true`), declare the
   re-derivable contract for this rollout so every ramp gate has a bar to
   check against: `wicked-vault init` (once per repo) then
   `wicked-vault declare-contract --scope <scope> --phase ship --spec
   contract.json`. `required_evidence` pins `slo-snapshot` (kind
   `metrics-snapshot`) to the exact verifier
   `jq_pred:(.error_rate | type == "number") and (.p95_ms | type == "number") and .error_rate >= 0 and .error_rate <= 0.01 and .p95_ms >= 0 and .p95_ms < 250`.
   Capture a single JSON object such as `{"error_rate":0.005,"p95_ms":180}`
   in the file. Pin `rollout-verdict` to `exit_code_eq:0` on the canary/ramp
   check command. It must exit 0 only on APPROVE and nonzero otherwise.
   Use the resolved `argv_prefix` for `wicked-vault` if needed. If unavailable, report the missing check.
4. Deploy. Watch for at least 1 hour OR 1000 requests, whichever is
   longer.
5. Compare to baseline. If clean: pass to ramp. If degraded:
   **rollback immediately**. Don't tune in production.

### ramp

1. Step the ramp at 10% → 25% → 50%. Don't skip steps.
2. At each step, the SLO criteria from canary still apply. New metrics
   may surface as load scales (saturation, queue depth, lock contention).
3. Each step gets at least 30 minutes of soak before stepping up.
4. At each step, **capture fresh SLO metrics to a snapshot file** (don't
   probe live), then record both produces as re-derivable evidence
   (vault present):
   `wicked-vault record --scope <scope> --phase ship --claim slo-snapshot
   --kind metrics-snapshot --artifact "<metrics.json>" --criteria "<the SLO bar>"
   --verifier 'jq_pred:(.error_rate | type == "number") and (.p95_ms | type == "number") and .error_rate >= 0 and .error_rate <= 0.01 and .p95_ms >= 0 and .p95_ms < 250'`
   and `wicked-vault record --scope <scope> --phase ship --claim
   rollout-verdict --kind check --source "<the canary/ramp check
   command>" --criteria "verdict is APPROVE" --verifier exit_code_eq:0
   --run`. Install `jq` for `jq_pred`. Each gate checks the captured snapshot
   and the recorded exit code, so capture both again at every ramp step.
   Confirm the latest active records cover that step. Missing evidence or
   a missing checker must stop the ramp.
5. The `ship` archetype owns the canonical rollout playbook.

### full

1. Step from 50% → 100%. The same SLO criteria apply.
2. Tag the release. Publish a one-line "shipped X" note for visibility.

### soak

1. Watch for 24–72h depending on the change's criticality.
2. The long tail surfaces issues canary missed: data drift, slow leaks,
   off-hours load patterns, third-party rate limits.
3. Soak ends when there's no anomaly outside the baseline noise band.

## When to stop

Each ramp step advances only when the produces-gate is satisfied — check
it, don't self-assert it:
`wicked-garden run scripts/qe/vault_gate.py gate <project_dir> --scope <scope> --phase ship`
(exit 0 = satisfied). Require a PASS over both claims at every ramp step.
Inspect any REJECT and **rollback**, don't widen. If `unavailable`, check the
error and vault setup before proceeding.

Ship is done when soak is clean. Hand off to `review` for a post-rollout
audit when the change was high-blast-radius, or close out otherwise.

## Anti-patterns

- **Don't skip ramp.** 0% → 100% is not a rollout; it's a deploy.
- **Don't auto-pass under degraded SLOs.** "It's only slightly worse"
  has rolled out exactly the kind of regression rollouts are meant to
  catch.
- **Don't ship and walk.** Soak is part of ship. A rollout that ends at
  full is incomplete.
- **Don't treat ramp as a build phase.** No code changes during ramp.
  Tuning happens in a follow-up build → ship cycle.
