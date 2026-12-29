# Compile a repository check

Garden can generate a Python check that runs a repository’s own commands
and checks their recorded results. The generated code can run on a machine
without Garden. It still needs Python, the project’s toolchain and dependencies,
and a reachable `wicked-vault` executable. The default fallback can fetch that
package with `npx`.

Start in a disposable checkout. Compilation writes files into the project.
Review the generated commands before running them, especially on a project
you have just received.

## Generate and inspect

Run these commands from the repository root.

```sh
wicked-garden run scripts/compiler/compile.py .
python3 .wicked/gate.py --dry-run
```

You can also ask the [prove skill](../skills/prove/SKILL.md) to compile
the repository. The [detector](../scripts/compiler/phase0/detect.py) looks
for an ecosystem and candidate test, lint and build commands.
[The compiler](../scripts/compiler/compile.py) writes these files by
default.

| File under `.wicked/` | What to review |
|---|---|
| `bindings.json` | The detected commands and ecosystem. Check them against CI. |
| `contract.json` | The evidence that each required claim needs. |
| `gate.py` | The commands the check will run, including the working directory and verifier. |
| `claims_lint.py` | Generated when the detector finds structured `claims:` documentation. |
| `README.md` | Instructions for this generated check. |

Look for an unrecognized ecosystem, a missing command or a command that
only prints a message. A build can pass an exit-code check without testing
the behavior you care about. If you adjust the generated commands or
contract, review both files together and keep a copy of your changes
before regenerating.

## Run and interpret the result

```sh
python3 .wicked/gate.py
python3 .wicked/gate.py --check
```

The first command registers the current contract, executes the compiled
commands and records evidence. The second checks existing evidence
against the current contract without rerunning the project commands.
It still initializes the backend and declares the contract.
`--dry-run` only prints the compiled configuration.

For example, start with `npm test` passing. Change a test to fail and run
`python3 .wicked/gate.py --check` before recording new evidence. That
check can still report the earlier pass. Run `python3 .wicked/gate.py`
without `--check` to exercise the changed code and record the failure.

The [generated gate](../scripts/compiler/compile.py#L210) returns zero for
a successful check. Review the JSON and error output on failure. A missing
contract, unavailable checker or failing requirement can all stop the job.
A normal run with no runnable commands reports `unconfigured`. A dry run
returning zero tells you only that it could display the configuration.

The checker looks for an explicit `WICKED_VAULT_BIN`, then an executable
on `PATH`, then `npx --yes wicked-vault`. For reproducible CI, provision
the reviewed version before running the check and confirm which executable
the job uses.

## Add a trigger

By default compilation installs no trigger. Choose one or both explicitly.
This command regenerates the files and requests both.

```sh
wicked-garden run scripts/compiler/compile.py . --trigger hook,ci
```

Read the returned `triggers` entries. A trigger can be skipped even when
the compiler successfully generated files.

- **`hook`** installs or updates a managed shell block in the local Git
  pre-push hook. It appends the block to existing hook text. Confirm Git
  uses that path, the existing hook can execute the block, and the check
  runs from the intended worktree. The block looks for `.wicked/gate.py`.
  A new clone needs its own hook installation.
- **`ci`** writes `.github/workflows/wicked-gate.yml` for GitHub Actions
  on pushes and pull requests. If an unrelated workflow already owns that
  name the generator leaves it alone. Review the detected toolchain and
  add steps for your project’s dependencies and any required services.
  Regeneration can replace a workflow bearing the generator’s marker.
- **`all`** requests both triggers. The generated triggers expect the
  default `.wicked/` path, even if you gave the compiler a custom
  `--out` path.

Review [the trigger implementation](../scripts/compiler/compile.py#L443)
and the [fixture tests](../tests/compiler/test_compile.py#L286). The local
hook checks the working tree where it runs. A push check alone cannot
require a review or prevent a merge on the server. Configure the required
CI job in repository settings and confirm that an intentionally failing
test blocks a sample change before making the job a team standard.

[What’s tested, and the limits](whats-tested.md#proof-and-repository-checks) ·
[Required tools](required-peers.md)
