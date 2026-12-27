---
name: wicked-garden-prove
description: |
  Prove a claim by re-deriving it (run + gate) instead of asserting "done" —
  the one-line re-derivation verb — plus the compile action that emits a
  self-contained, vault-backed build gate into any repo.

  Use when: "prove it", "prove tests pass", "prove the build is clean",
  "re-derive done", "run the produces-gate", "gate this claim",
  "--with-attestations", "compile", "emit a build gate", "stamp a gate into
  a repo", "compile a repo-native build gate", "--trigger hook,ci", or any
  former /wicked-garden:{prove|compile} invocation.
metadata:
  role: router
  phases: "bootstrap,build,review,operate"
  archetypes: "*"
---

# Prove

**Run this skill inline — never as a hand-off.** prove is designed to run in the
parent context so the gate stays a reflex verb, not a dispatch ritual.

## Runtime
Script-backed steps use the `wicked-garden` launcher: `wicked-garden run <plugin-root-relative path, e.g. scripts/…> [args]`. It is on PATH after `npm i -g wicked-garden`; otherwise use `npx wicked-garden run …`; inside a wicked-crew run it is `"$WICKED_GARDEN_ROOT/scripts/wicked-garden"`.
If none of these is available, or Python 3 is missing, skip the script-backed step, say so, and follow the manual alternative where one is given next to it — never invent the script's output.
Relative paths in this skill are relative to the directory that contains this SKILL.md.

## Action: prove (default)

The one-line re-derivation verb. Before you tell the user something is "done"
/ "tests pass" / "the build is clean", **prove it** — don't assert it. This
runs the command, freezes its real exit code as wicked-vault evidence, and gates
by re-running the verifier. Exit 0 only on a re-derived PASS; fail-closed (exit
3) when the loom/vault backend is unresolvable — never a vacuous pass.

It collapses the gate ritual (vault init → declare-contract → record --run →
gate) into one call. Use a separate scope when preserving an existing contract.
This action replaces the contract for its scope and phase with a single claim.

Instructions:
- Run it inline (the `--by` command executes in `--project-dir`, default `.`):
  ```bash
  wicked-garden run \
    scripts/qe/prove.py \
    <claim> --by "<command>" [--verifier exit_code_eq:0] [--project-dir <dir>]
  ```
  e.g. `prove.py tests-pass --by "pytest -q"` · `prove.py build-clean --by "npm run build"`
- **Validate the OUTPUT, not just an exit code.** `--verifier` re-runs against the
  command's output. `regex_match:<re>` and `not_contains:<re>` scan stdout and stderr
  with JavaScript regular expressions. `jq_pred:<expr>` uses `jq` on JSON stdout.
  `commit_exists:<sha>` checks a git commit. This works on **final and interim**
  artifacts — prove an intermediate produce the moment it exists, not only at the end:
  ```
  prove.py adr-has-decision --by "cat decision.md" --verifier "regex_match:## Decision" --kind doc
  prove.py sample-has-no-placeholder --by "cat sample.txt" --verifier "not_contains:[Tt][Oo][Dd][Oo]" --kind doc
  prove.py enough-options    --by "cat options.json" --verifier "jq_pred:.options | length >= 2" --kind doc
  ```
  For an absence check, confirm the file was read successfully. A missing
  input can leave the requested text absent even when the command failed.
- Read the JSON verdict: `satisfied` is the truth; `re_derived: true` means it
  was recomputed from frozen evidence (not your claim); `gate: "unavailable"`
  means the backend is down and the gate failed closed.
- Inspect the individual claims on REJECT. Check for missing evidence or
  an independent opinion before diagnosing a failed test.

**Hard gates (incident, migrate, modernize, review).** `--with-attestations`
sets `require_attestation: true` on this claim. Identify the recorded artifact with
`wicked-vault list --scope <scope> --phase <phase>` (defaults `prove` and `verify`).
After independent review, a passing judgment is recorded by the evaluator with
`wicked-vault attest <artifact-id> --opinion pass --evaluator <reviewer-id> --rationale "<reason>"`.
The evaluator must differ from the creator. To check the same evidence after review, run
`wicked-garden run scripts/qe/vault_gate.py gate <project_dir> --scope <scope> --phase <phase> --with-attestations`.
Running `prove.py` again captures a new artifact that needs its own review.

## Action: compile

Trigger phrases: "compile", "emit a build gate", "stamp a gate into a repo".

Emit a **self-contained, vault-backed build gate** into a target repo. Detects
the repo's test/lint/build commands and writes `<repo>/.wicked/` (contract +
`gate.py` + README). The gate re-derives each claim through wicked-vault and
runs with **no wicked-garden runtime present**. Optionally installs the
triggers that fire it (pre-push hook / GitHub Actions). At runtime the gate
tries `WICKED_VAULT_BIN`, an executable on `PATH` and then `npx --yes wicked-vault`.

> The emitted gate is deliberately **vault-direct** (shells `wicked-vault`,
> not the loom engine). The garden's own gate uses its in-process loom engine
> (`scripts/loom/`); the emitted gate can't assume it in a foreign repo, so it
> depends only on the vault.

### Run

Parse the arguments: first non-flag token is the repo path (default `.`); pass
`--trigger <value>` through verbatim when present. Then:

```bash
wicked-garden run scripts/compiler/compile.py "<repo-path>" <flags>
```

Parse the JSON manifest and report, concisely:
- the emitted **claims** (`tests-pass` / `lint-clean` / `build-clean`) and their commands;
- if `needs_review: true`, check `.wicked/bindings.json` for missing, ambiguous or
  low-confidence commands. Review the commands in `gate.py` alongside `contract.json`.
- any trigger statuses (created / appended / updated / skipped).
- next step: run `python3 <repo>/.wicked/gate.py` (exit 0 = PASS); note wicked-vault must be resolvable (`npx wicked-vault` or a global install).

Never hand-edit the emitted bindings block — re-run this action after the repo changes shape.
