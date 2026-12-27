---
phase_relevance: ["test", "review"]
archetype_relevance: ["ship", "review"]
---

<!-- Action ref of the `wicked-garden-qe` router (TH-23 / test-R19b,
     ADR 0006 "qe campaign"). Loaded on demand via Read() from the router's
     `campaign` action — not a skill. -->

# qe campaign CI — the GH Actions recipe (PR subset + governed nightly)

Phase-3 assembly: a campaign's persisted strategy (`campaign-recon.json` +
committed deterministic specs/scenarios) re-executes on a schedule, and the
diff against earlier graded runs identifies regressions.

| Lane | Trigger | What runs | Cost | Verdicts |
|---|---|---|---|---|
| **PR** | `pull_request` | The sample lints and runs committed browser specs. It skips separate Tool steps. | The runner needs no model. The spec and target can contact services. | **Executor claims** only. No grades or rerun diff in this lane. |
| **Nightly** | `schedule` (cron) | Crew runs a campaign. Supply the accept trio, review the scoreboard and record the gate verdict. A nonzero gate exit skips the sample’s rerun diff. | Real seats and tokens. Arrange independent limits before scheduling. | `campaign-rerun.mjs` exits 1 for regression or other blockers. |

Copy-paste starting points (edit for the target repo, they are recipes not
turnkey): `docs/examples/qe-campaign-pr.yml` (plugin root: `wicked-garden path docs/examples/qe-campaign-pr.yml`)
and `docs/examples/qe-campaign-nightly.yml` (plugin root: `wicked-garden path docs/examples/qe-campaign-nightly.yml`).

## Lane 1 — PR: deterministic subset

What belongs here: runner specs (`*.spec.json` — model-free by construction)
and campaign scenarios whose steps are plain deterministic commands (the
`tool` shape of TH-9's mapping). What does NOT: anything needing a seat, a
governed run, or a grade.

Use the PR example above from a checkout containing `scripts/qe/runner` and
its `package-lock.json`. The published Garden package excludes that lockfile,
which `npm ci` needs. Replace the startup placeholder and verify the isolated
target is ready before the spec loop runs.

Honesty rules for this lane:

- The job's verdict is the **executor claim** (exit code). Never write
  reviewer `verdicts` rows from a PR job — that is self-grading with extra
  steps (TH-10).
- Claims cap at `machinery-verified`. A PR lane certifies machinery, not
  user journeys.
- The subset must stay **isolated**: the job boots its own target instance
  (fresh state dirs, ephemeral port) per the environment-manifest preflight
  (TH-8) — never a shared/staging daemon, or PRs race each other.

## Lane 2 — nightly campaign

The nightly lane is a REAL campaign: crew schedules the ladder as a durable
DAG (`POST /api/v1/campaigns` — deterministic rungs as `tool` nodes running
their committed spec/scenario **by file path** — the 1022-byte rule — and
exploratory rungs as `agent` nodes), the accept trio grades evidence, the
gate records verdicts, and the rerun diff is the output that matters.

### Budget controls (TH-20)

Require independent limits before scheduling paid work. Crew’s campaign API
limits concurrent work. It does not start the separate supervisor or enforce
its spending cap, job count, campaign deadline, job timeout or cancellation
policy. See wicked-crew `docs/campaign-budgets.md`.

The example uses `WICKED_CAMPAIGN_BUDGET_SECS` for polling and
`WICKED_UNIT_TIMEOUT_SECS` for individual engine turns. Keep the Actions
timeouts too. Ending the poll or CI job does not request cancellation in
Crew. Check the campaign and its jobs separately.

### Flake policy (TH-21)

- After grading, set `QE_RUN_IDS` to all QE ledger run IDs for this campaign,
  comma-separated, including retries. An empty selection includes all history.
  `npx wicked-garden@12 run scripts/qe/lib/campaign-scoreboard.mjs --runs "$QE_RUN_IDS" --json --out scoreboard.json`
  — mixed graded outcomes are a `flake_signal` blocker; quarantine records
  (hunter-owned, owner + deadline) exclude WITH REASON, never silently.
- Verify coverage and check `certification.blockers`. Never record PASS with
  missing runs or blockers. The gate takes a reviewed verdict (`PASS`, `FAIL`,
  `CONDITIONAL` or `SYSTEM_ERROR`) and a QE run ID with evidence. Attaching
  exclusions does not derive the verdict. PASS can emit a deployment signal.
  `npx wicked-garden@12 run scripts/qe/lib/gate.mjs … --exclusions-from scoreboard.json`.
- Diagnostic re-runs are bounded and BOTH verdicts land in the ledger —
  never retry-to-green ([refs/campaign-flake-policy.md](campaign-flake-policy.md)).

### Rerun diff (the actual regression signal)

Set `LAST_NIGHTLY_ISO` to a UTC timestamp. For each matching ledger scenario the
diff prefers the latest graded run since that cutoff and compares it with
the latest graded run before it. The sample uses a 24-hour window.

```bash
npx wicked-garden@12 run scripts/qe/lib/campaign-rerun.mjs \
  --strategy ".wicked-qe/campaigns/<name>" \
  --since "$LAST_NIGHTLY_ISO" --require-rerun --json --out rerun-diff.json
# exit 0 clean · 1 regression/ungraded/not-rerun blockers · 3 usage/system error
```

Per-scenario deltas: `regression` (PASS → deny — fails the job) · `fixed` ·
`still-failing` · `unchanged-pass` · `new` · `not-rerun` (listed loudly;
fails under `--require-rerun` — silently shrinking coverage is the classic
laundering move) · `ungraded-current` (blocks: grade it, never diff an
executor claim).

### Ledger continuity between nightlies

The diff consumes ledger **history** (runs + verdicts under stable scenario
ids, TH-6), and CI runners are ephemeral — persist the ledger root across
runs. The sample caches `.wicked-qe/`. After eviction, a current graded
run without a baseline appears as `new`. The diff fails if no ledger scenarios
match. The uploaded evidence and reports omit the ledger rows required to
restore history. Preserve those separately if you use an artifact.

Never commit `.wicked-qe/` to the repo from CI.

### Degradation rungs in the nightly

Degradation scenarios ([refs/campaign-degradation.md](campaign-degradation.md))
require `isolation: exclusive`. Verify that every affected dependency is
isolated. Use separate disposable targets or set `maxConcurrency: 1` in the
Crew request. Keep these scenarios out of the PR lane until they are fully
deterministic (generated stubs `exit 1` by doctrine).

## Both lanes: non-negotiables

- **Isolated instance per job** — the job boots its own daemon on an
  ephemeral/79xx port with scratch state dirs and runs the environment-
  manifest preflight fail-closed (TH-8). CI must never point at a real or
  shared instance.
- **Redaction stays on** (TH-19). A secret scan hit can quarantine text and
  mark a claim INCONCLUSIVE. Check screenshots, videos and traces separately.
  Review access and retention before enabling uploads.
- **Attempt the upload after failures** (`if: always()`). Lint or startup can
  fail before a bundle exists. Treat missing evidence as a gap.

## References

- `docs/examples/qe-campaign-pr.yml` (under the plugin root: `wicked-garden path docs/examples/qe-campaign-pr.yml`) ·
  `docs/examples/qe-campaign-nightly.yml`
- `scripts/qe/lib/campaign-rerun.mjs` — the diff tool
- [refs/campaign.md](campaign.md) · [refs/campaign-grading.md](campaign-grading.md) ·
  [refs/campaign-flake-policy.md](campaign-flake-policy.md) ·
  [refs/campaign-degradation.md](campaign-degradation.md)
- wicked-crew `docs/campaign-budgets.md` (TH-20 knobs) · wicked-crew
  `e2e/campaign/` (the first dogfood corpus)
