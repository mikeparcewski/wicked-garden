# Run a browser check from JSON

Use this package when a build needs to repeat a known journey. A person or an agent writes the
specification. The runner follows its steps in Playwright, checks the result and records what
happened. A changed selector needs a change to the specification.

This is a private package in the Garden source tree. You can point it at your own application
without Studio, Crew, Interactive or a model. You need Node 22.5 or newer, the package dependencies
and, for a browser run, a compatible Chromium installation. For SQLite assertions use a Node
version with `node:sqlite` enabled.

The Garden test workflow runs on Linux. Windows support for this runner
remains unverified. Check the browser and SQLite assertions on the target host.

## Check a specification first

From `scripts/qe/runner` in a complete source checkout, run `npm ci`. Save this as
`receipt.spec.json`. It assumes a test server on port 4173 with one `h1` containing
“Receipt” at `/orders/42`. Adjust the address, fixture and selector for your application.

```json
{
  "spec_version": "1.0",
  "scenario": {"id": "receipt", "name": "Read a receipt", "project": "orders"},
  "target": {"kind": "browser", "base_url": "http://127.0.0.1:4173"},
  "steps": [
    {"action": "goto", "path": "/orders/42"},
    {"action": "waitFor", "selector": "h1", "timeout_ms": 5000}
  ],
  "assertions": [
    {"id": "title", "type": "pageText", "selector": "h1", "contains": "Receipt"}
  ]
}
```

```sh
node bin/qe-run.mjs receipt.spec.json --lint-only
```

Look for `"lint":"ok"`, the scenario ID and a fixture namespace. This checks the file and
its environment substitutions. It does not visit the page or check that its selectors exist.
Remove the assertion in a scratch copy to see the rejection and exit code 4.

## Run against a disposable target

Start your test application separately with synthetic data. If the matching browser is missing,
`npx playwright install chromium` downloads it. From the same runner directory, give the runner
a private output directory you control.

```sh
scratch="$(mktemp -d)" || exit 1
WICKED_QE_LEDGER_DIR="$scratch" WICKED_BUS_DATA_DIR="$scratch/bus" node bin/qe-run.mjs receipt.spec.json
```

When `wicked-bus` is on PATH, the ledger can emit `wicked.test.*` events for selected
operations such as creating a scenario or run. Delivery is best effort. Keep
`WICKED_BUS_DATA_DIR` pointed at the scratch directory. Never point a run at the Crew
you work with (port 7701) or at your own `~/.wicked-crew`.

Read `claim`, `claim_reason`, `evidence_dir` and `manifest` in the printed JSON. A heading
of “Order details” instead of “Receipt” should fail the assertion. A missing heading can time
out during the wait. Keep the output path until you finish inspecting the evidence.

| Exit | Interpretation |
|---|---|
| 0 | Lint succeeded, or the executor reported PASS on a real run. |
| 1 | The executor reported FAIL. Inspect the failed checks. |
| 2 | INCONCLUSIVE. Check the recorded error and text scan results. |
| 3 | The runner could not complete, for example because Chromium was unavailable. |
| 4 | The specification failed to load or pass lint. |

The bundled `specs/s1-smoke.spec.json` expects an isolated Crew instance and its SQLite
path in `QE_SMOKE_CREW_DB`. Set `QE_SMOKE_BASE_URL` to that instance. The second example,
`specs/th6-acceptance-dod.spec.json`, uses `QE_DOD_CREW_DB` and `QE_DOD_BASE_URL`.
Never substitute an active project database.

## Author a repeatable check

- Use `${env:NAME}` for a required setting or `${env:NAME:-fallback}` for a default.
  Include `${env:QE_FIXTURE_NS}` in names you create. Each invocation generates a namespace
  unless you supply one. Fixture names do not isolate shared state. Give exclusive
  scenarios separate disposable targets or serialize them with `maxConcurrency: 1`
  in the Crew campaign request.
- The viewport is 1440 × 700 and Chromium runs headless. The runner captures console messages.
  Wait for a selector, text or a captured request. Fixed sleeps are rejected.
- `goto`, `click`, `fill` and `press` drive the page. `waitFor` and `waitForText` wait for
  a condition. `screenshot` saves an image. `readBack` fetches application state.
  `expectWire` and `expectNewWire` wait for captured traffic.
- Check content. A status alone is insufficient. Assertion types include `pageText`, `console`,
  `wire`, `ws`, `readBack`, `dbAssert` for a SQLite SELECT and `cliCrossCheck` for an argument
  vector. Review specifications as executable input. A child program can change files or contact
  services, and a browser action can submit a form.
- For JavaScript, [the module](src/index.mjs) exports `loadSpec`, `runSpec`, `lintSpec`,
  `wireCapture` and the assertion and redaction helpers. Call `loadSpec` before `runSpec`.
  The [CLI](bin/qe-run.mjs) shows how to pass `repoRoot`, `specPath`, `video` and `trace`.

## Keep and interpret the results

By default the ledger lives at `.wicked-qe` under `--repo-root` or the current directory.
An absolute `WICKED_QE_LEDGER_DIR` overrides that location. A relative one resolves under
the selected root. Inspect `evidence/<run_id>/` for `wire.json`, `console.json`, `steps.json`,
`result.json` and the manifest. A startup error can leave only a partial directory.

The [writer](src/evidence.mjs) filters captured text and scans serialized artifacts.
A pattern hit can replace details with a quarantine record and change the claim to
INCONCLUSIVE. Configure extra `target.redact.fields` and `target.redact.patterns` for your
application. Inspect screenshots and optional `--video` and `--trace` output separately.
Images, trace snapshots and arbitrary application data can contain private information.

The runner records its own claim. A reviewer must still assess the evidence before a workflow
records an accepted verdict. The printed `gate.cmd` is a template. For CI, start with the
[workflow examples](../../../docs/examples/README.md). Run `npm test` in this package to
exercise its own tests.
