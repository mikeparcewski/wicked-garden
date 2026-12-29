# Getting started with Wicked Garden

For a first session, use a project you know well. Ask your agent for one
thing you can check yourself, such as a command to run the tests. Then use
the example below to see a passing and a failing check.

[Install](#installation) · [Choose a host](#what-each-agent-gets) ·
[First session](#your-first-session) · [Check a claim](#check-a-claim) ·
[Troubleshooting](#troubleshooting)

## Installation

Have **Node.js 20 or later**, npm with `npx`, **Python 3.10 through 3.15**
and a signed-in coding agent. Check the versions in the same terminal
your agent uses. Windows users can use `py -3 --version` for Python.

```sh
node --version
npm --version
python3 --version
npx wicked-installer
```

1. Choose **Custom selection**. Use Space to select **Wicked Garden** and
   Enter to confirm. The installer includes `wicked-vault` for checking claims.
2. Confirm the products. Review the agents the installer detected and
   preselected. A config folder can count as detection. Leave only the
   agents you want selected and press Enter.
3. Read any **pending** items, even after a successful installation. They
   identify capabilities that still need work. For example, if the launcher
   is missing, run `npm install -g wicked-garden`. Open a fresh agent session.

For each additional person, repeat the setup in their own account.
Select **Wicked Estate** too if you want memory or an indexed code map.
For shared jobs select **Wicked Crew** and follow its
[setup guide](https://github.com/mikeparcewski/wicked-crew).
The installer brings Garden and Estate with Crew.

### What each agent gets

| Host | What to do after installation |
|---|---|
| Claude Code | Start at the project root. In chat say `wicked-garden setup`. The plugin has hooks. See [setup choices](#setup-choices-in-claude-code). |
| Codex with plugin support | Look for the Garden plugin and its skills. For example, the build guide appears as `wicked-garden:wicked-garden-build-guide`. The plugin declares the Estate server and opts out of hooks. |
| Codex without plugin support | Look for copied skills by name. The installer can take this path if `codex plugin` is unavailable. |
| OpenCode, Pi and Antigravity | Look for the copied `wicked-garden-build-guide` skill. The copy contains skill text and references. Scripts use the Garden launcher. |

Only the Claude Code plugin registers [Garden hooks](whats-tested.md#claude-code-hooks).
On other hosts ask for the skill, look at its actions and check that a requested
tool ran. A successful install says nothing about signing in to the model
provider or about the availability of a second, independent worker.

Garden offers direct installation into these five agents. Detection of
another CLI, such as GitHub Copilot, Cursor or Kiro, does not mean the
installer can add Garden skills to it. Crew can supply skills to a supported
worker, including a GitHub Copilot worker, as part of a job. That leaves
the worker’s standalone installation unchanged.

### Manual installation for Claude Code

You can register the released plugin directly. The
[release catalog](../.claude-plugin/release-marketplace.json) points to a Git
tag. The [local catalog](../.claude-plugin/marketplace.json) points to a
checkout.

```sh
npm install -g wicked-garden wicked-vault
claude plugins marketplace add https://raw.githubusercontent.com/mikeparcewski/wicked-garden/main/.claude-plugin/release-marketplace.json
claude plugins install wicked-garden@wicked-garden
```

Open a new Claude Code session and follow the setup steps below. For a local
checkout, give `claude plugins marketplace add` its directory instead of the
release URL. To update the registered release, run
`claude plugins update wicked-garden@wicked-garden`. Update the npm launcher
separately if you installed it globally.

`npx wicked-garden install` copies a plugin to
`<config-dir>/plugins/wicked-garden`. It does **not** register a marketplace
or activate the plugin in Claude Code. Use the installer or the manual
registration above. `npx wicked-garden status` reports that copy, including
temporary directories left by an interrupted swap. For registration across
hosts use `npx wicked-installer status`.

### Manual installation for Codex

On a CLI that provides `codex plugin`, a global npm installation can act as
the local marketplace. In a POSIX shell run these commands.

```sh
npm install -g wicked-garden wicked-vault
codex plugin marketplace add "$(npm root -g)/wicked-garden"
codex plugin add wicked-garden@wicked-garden
```

Keep the marketplace directory in place. If you use Estate,
[the server definition](../.codex-plugin/mcp.json) runs
`wicked-garden run scripts/estate_mcp.mjs`. Check the launcher and the
`wicked-estate-mcp` executable. A separately configured Estate server can
also affect which connection you see.

## Setup choices in Claude Code

Start with `wicked-garden setup` in chat. The
[setup hook](../hooks/scripts/prompt_submit.py#L602) can hold an ordinary
first request until setup starts. Setup and help requests can pass through,
as can replies during the wizard. An unattended session can skip this
interaction, depending on the session information Claude Code supplies.

- **Full onboarding** can index the repository, read its files, run tests,
  write a build guide and save discoveries. Review the project and test
  commands before selecting it.
- **Quick scout** asks the agent for a first look without a full index.
- **Skip for now** lets you defer the project walkthrough. Even a skipped
  walkthrough can add a Garden hint to `.claude/CLAUDE.md` and an import for
  an existing `AGENTS.md`. Inspect the diff afterwards.

The [setup instructions](../skills/core/refs/setup.md) check for the
evidence backend. A missing `wicked-vault` must be resolved to finish that
step. Estate and the optional event log can be added later. A missing
built-in gate module calls for repairing the Garden installation.

For a folder containing multiple repositories, preview discovery before
choosing full onboarding.

```sh
wicked-garden run scripts/setup/workspace.py discover
```

The default search goes two levels deep. Full workspace onboarding needs
Crew. It can register repositories and ingest Markdown and text notes from
outside them. Inspect the list first. Filename exclusions cannot recognize
sensitive text inside an ordinary note. The default count limit is 1,000
files and files larger than 256 KiB are skipped.
[Workspace implementation](../scripts/setup/workspace.py#L46)

## Your first session

Ask in the agent’s chat window.

> Use the build guide skill. Read this repository’s CI and tell me the
> smallest command I can run to check a change. Show me where you found it.
> Wait before running it or editing any files.

Open the referenced workflow and compare the command, working directory,
runtime and setup steps. Run it yourself or ask the agent to run it in the
intended working copy. A draft build guide still needs a trial run.
Crew can run a separate build probe.

For another example, ask the agent to look at one test and describe a bug it
would miss. For a document, ask it to identify answers with no source.
See [skills by task](domains.md) and the [interactive field guide](https://wg.wickedagile.com/).

## Check a claim

This optional terminal exercise uses a disposable folder. It writes a
one-line program and records evidence in that folder. It uses Node, Python,
the Garden launcher and `wicked-vault`. In a POSIX shell run each check
separately. Use a new directory and stop if its creation fails. The second
check should return a nonzero exit code.

```sh
mkdir garden-example && cd garden-example &&
  printf "%s\n" "console.log('accepted')" > test.mjs &&
  wicked-garden run scripts/qe/prove.py invite-check --by "node test.mjs" --verifier "regex_match:^accepted"
```

The program prints `accepted`. The verifier checks for that word at the
start of the output. Expect `overall: PASS`, `satisfied: true` and exit 0.
Now ask the same program to support the opposite claim.

```sh
wicked-garden run scripts/qe/prove.py invite-check --by "node test.mjs" --verifier "regex_match:^refused"
```

Expect `overall: REJECT`, `satisfied: false` and exit 1. The program itself
exits successfully both times. Without `--verifier` the default checks only
for exit 0. This example tests the program’s output. An actual invitation
policy needs a test that makes a request and checks the application response.

The [proof script](../scripts/qe/prove.py#L182) exits 3 if the evidence
backend is unavailable. Check the JSON for the reason. A proof result affects
a push or merge only if something enforces it. See
[compile a repository check](compiler.md).

## Troubleshooting

| Symptom | First check |
|---|---|
| The agent cannot find Garden | Open a new session. Run `npx wicked-installer status` and check the entry for that host. Verify that the plugin is enabled or that the installer copied skills to the host you use. |
| A skill opens but its command fails | Run `wicked-garden doctor` from the same environment. Check the reported root, Node, Python and `uv`. Confirm the extra tools for that skill are installed. |
| A proof cannot run | Run `wicked-garden run scripts/qe/vault_gate.py resolve`. Check `loom_shim_loaded` and `resolvable`. If `installed` is false, resolution might depend on an npm download. Install `wicked-vault` locally on the machine if needed. |
| No callers or project notes appear | Confirm Estate is installed, the correct project is selected and the repository was indexed. Graph, memory and document storage can point at different databases. |
| A review shows only one model | Look at the actual participants. A panel needs eligible, signed-in tools. A Crew worker does not discover other vendor CLIs for a panel. |

The status command can run local version checks and query the npm registry.
`npx wicked-installer status --offline` skips the installer’s network
readiness lookup. The initial `npx` invocation may still need the package.
Before using private files, review what your model provider, any panel
members and any connected tools can receive.

[Required and optional tools](required-peers.md) · [What’s tested, and the limits](whats-tested.md) · [Back to the overview](../README.md)
