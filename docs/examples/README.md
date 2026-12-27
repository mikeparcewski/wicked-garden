# Adapt a browser check for CI

First [lint one specification and run it against a test app](../../scripts/qe/runner/README.md).
Keep the spec under version control. These GitHub Actions files are starting points. Copy the one
you need into `.github/workflows/` only after replacing the placeholders and reviewing every step.

| Example | What you supply | What to verify |
|---|---|---|
| [Pull request](qe-campaign-pr.yml) | A checkout with the runner in the expected location, a campaign directory with matching specs, and a step that starts and waits for an isolated test target. | The loop finds at least one file, lint runs before execution, the target URL matches your server, and a failing assertion fails the job. |
| [Nightly](qe-campaign-nightly.yml) | Garden’s `scripts/qe` in the checkout with `wicked-ledger` installed (no step installs them; without them the gate stops with exit 3), compatible Crew and worker installations, scratch storage, a campaign launch body, the review process and the actual project, run and verdict values. | Check the API routes and response fields against your Crew version. Check the terminal status and the verdict separately. |

The sample startup commands that print `<EDIT...>` launch nothing. Bound the
readiness check for each service. The nightly example polls a running campaign
within its time budget and grades only `completed` campaigns. Check Crew if the
poll fails or the campaign pauses. Stopping the poll does not cancel a run.
Replace the grading placeholder even on success. A completed campaign still
needs a verdict. Keep one ledger location for execution, review and comparison.

Treat a pull request’s workflow, target and specification as code that can execute commands.
Keep untrusted input away from credentials and shared services. The pull request template
uploads evidence even after a failure. Review artifact access, retention and what you capture
before enabling uploads. Text filtering cannot remove private material from every picture or trace.
