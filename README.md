```
           _      _            _                           _            
 __      _(_) ___| | _____  __| |       __ _  __ _ _ __ __| | ___ _ __  
 \ \ /\ / / |/ __| |/ / _ \/ _` |_____ / _` |/ _` | '__/ _` |/ _ \ '_ \ 
  \ V  V /| | (__|   <  __/ (_| |_____| (_| | (_| | | | (_| |  __/ | | |
   \_/\_/ |_|\___|_|\_\___|\__,_|      \__, |\__,_|_|  \__,_|\___|_| |_|
                                       |___/                             
```

# wicked-garden

**Give your agents a repeatable way to check their work.**

You need to rename a field. Which reports read it? Who should review the patch?
What would catch a broken export? Garden gives a coding agent skills and tools
for those questions, and for other work such as writing a proposal or responding
to an incident.

[Install](#install) · [Try a skill](#try-it) · [What blocks, what advises](#what-blocks-what-advises) · [What’s tested, and the limits](docs/whats-tested.md)

If you’re reading the unregistered copy made by `npx wicked-garden install`,
open the [full Garden README](https://github.com/mikeparcewski/wicked-garden/blob/main/README.md)
for the guides and other files left out of that copy.

## One task or a team practice

- **On your own**, ask for a review of the tests around a change. Pick one weak
  test, strengthen it and run it against the original code and the patch.
- **On a team**, put your own procedure in a [skill pack](docs/extending.md).
  For example, a migration plan might require a signoff from each report owner
  before a column disappears. Add that rule to a
  [Crew](https://github.com/mikeparcewski/wicked-crew) job so the reviewer can
  check it against the change. Require the repository’s own tests in CI.
- **With [Estate](https://github.com/mikeparcewski/wicked-estate)**, trace
  callers on an indexed code map, find a previous decision and bring the source
  documents into a review.

The [field guide](https://wg.wickedagile.com/) has questions to try. The
[skill catalog](skills/) contains the instructions an agent receives. Some
skills also call [scripts](scripts/). A written instruction depends on the
agent following it. A required check needs a workflow or repository rule that
acts on the result.

## Use a check in your own build

For a pack you maintain, run `wicked-garden pack check ./my-pack --json` with the
Garden launcher and Python installed. Inspect `errors` and `warnings` and require
a successful exit in CI. This check can run without an agent or a Crew job.

[Try the bundled pack](docs/architecture.md#first-integration-without-an-agent)
or [repeat a browser check](scripts/qe/runner/README.md). The
[architecture guide](docs/architecture.md) explains which parts run in your
agent, in Crew and in Estate.

## Install

Use Node.js 20 or later with npm, Python 3.10 through 3.15 and a supported
agent. From a terminal, run the [installer](https://github.com/mikeparcewski/wicked-installer).

```sh
npx wicked-installer
```

Choose **Custom selection**, select **Wicked Garden** and confirm the products.
The installer includes `wicked-vault`, the evidence checker. Review the
preselected agents, use Space to toggle them and press Enter. Start a new
session in your chosen agent.

| Direct installation | What the agent receives |
|---|---|
| Claude Code | A registered plugin with skills and hooks. Say `wicked-garden setup` in chat first. Finish the setup prompts before continuing. |
| Codex with `codex plugin` | A plugin with skills and an Estate tool server definition. Its Garden hook list is empty. Estate needs its own installation. |
| OpenCode, Pi, Antigravity and Codex without `codex plugin` | Copies of the skill files. Ask for a skill by name. Garden installs no hooks for these hosts. |

For a script, check that `wicked-garden doctor` finds the runtime. If the
launcher is missing, install it with `npm install -g wicked-garden`.
The [first session guide](docs/getting-started.md) covers the five hosts,
setup choices, tool access and troubleshooting. Installing a skill and
signing an agent into a Crew job are separate steps.

### Manual installation for Claude Code

The release catalog points at a version tag. Run these commands if you want to
register the plugin yourself.

```sh
npm install -g wicked-garden wicked-vault
claude plugins marketplace add https://raw.githubusercontent.com/mikeparcewski/wicked-garden/main/.claude-plugin/release-marketplace.json
claude plugins install wicked-garden@wicked-garden
```

Start a new Claude Code session and say `wicked-garden setup`. For updates,
use `claude plugins update wicked-garden@wicked-garden` and keep the launcher
current. The separate `npx wicked-garden install` command makes an unregistered
copy. Claude Code loads plugins through its marketplace registry.

## Try it

Open a repository you can experiment with and ask your agent one of these
questions. If discovery fails, use the skill name from its file.

| Ask your agent | Skill |
|---|---|
| “Read our CI first. Write down how to build and test this repository.” | [Build guide](skills/build-guide/SKILL.md) |
| “Which tests would still pass if the function did nothing?” | [Test quality](skills/engineering/unit-test-quality/SKILL.md) |
| “What would stop the outage? How will we know it stopped?” | [Incident plan](skills/archetype/refs/incident.md) |
| “Answer each question from these files. Which answers still need a source?” | [Proposal response](skills/draft/refs/respond.md) |

For the rename, add Estate, index a repository and ask for the callers first.
Use the [patch skill](skills/engineering/patch/SKILL.md) to preview the
change. Review unresolved references, inspect the diff and run the tests before
you accept it.

## What blocks, what advises

| Where you ask | What happens |
|---|---|
| In a skill | The agent follows a method. A skill can request a second worker, a command or an approval. Check whether the host actually provided it. |
| In Claude Code with hooks enabled | The setup hook can hold an initial request. The tool hook can refuse particular actions, including native plan mode and direct edits to automatic memory. Your host controls permission prompts. Plan suggestions and end of session reminders are advisory. [Hook behavior](docs/whats-tested.md#claude-code-hooks) |
| In the [proof script](scripts/qe/prove.py) | Garden runs a command and checks its recorded result against a verifier. By default a missing checker prevents a pass. A passing result covers the command and criterion you chose. [Try a check](docs/getting-started.md#check-a-claim) |
| In a repository | A [compiled check](docs/compiler.md) can fail a local pre-push hook or a GitHub Actions job. To require it before merging, configure the repository to require that job. |
| In a Crew job | Crew supplies Garden’s role instructions by default. Review of a code change goes to a different agent by default, subject to the workflow and available agents. Check the job record for the reviewer, rules and checks that actually ran. [Crew setup](https://github.com/mikeparcewski/wicked-crew) |

## Build on it

A small pack has a `wicked-pack.json` manifest and a `SKILL.md` file.
[Write a pack](docs/extending.md) or start with the
[two-file sample](https://wg.wickedagile.com/#own).
Review the files before installing. Skills can include shell commands.

```sh
npx wicked-garden pack check ./acme-db-pack
npx wicked-installer pack add ./acme-db-pack
npx wicked-garden pack list
```

The standard pack installer copies ordinary pack skills into Claude Code.
Registration makes a pack discoverable to Garden. Other agents need their
own loading path.

## Requirements

The [Node version](package.json) and [Python range](pyproject.toml)
apply to the runtime. Each skill can need additional tools or services.
See [required and optional tools](docs/required-peers.md) for the evidence
checker, code maps, test history, browsers and scanners. Your agent’s model
provider, connected tools and any review panel you request can receive data.

## More

[Documentation](docs/README.md) · [Skills by task](docs/domains.md) ·
[Cross-CLI skill format](docs/cross-cli-skill-format.md) ·
[Project principles](ETHOS.md) · [Contributor guidance](AGENTS.md)

## License

[MIT](LICENSE)
