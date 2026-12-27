# Put Garden in an existing workflow

Garden supplies skills and tools. A skill gives an agent instructions. A script can check files,
run a test or call another service. Your agent host, CI job or Crew workflow chooses when to run
the script and what to do if it fails.

## First integration without an agent

Check the editor pack that comes with the Garden source. From the checkout root, with
Node and Python available, run the following command.

```sh
node install.mjs pack check packs/garden-mcp-inspector --json
```

Read `ok`, `errors` and `warnings`. The [launcher](../install.mjs) runs
[the Python checker](../scripts/pack/check.py). A valid pack has no errors.
A check of an existing empty directory should fail because it lacks `wicked-pack.json`.
Use the command’s exit status in CI and retain its report. This path needs no agent,
Crew service, Studio session or Estate index. It registers nothing.

If you have the Garden command installed, use `wicked-garden pack check ./my-pack --json`
for your own directory. See [skill packs](extending.md) and
[editor packs](../packs/README.md) for the different installation paths.

## What runs where

| Goal | Where the work runs | What you receive |
|---|---|---|
| Guide an agent | Your host loads a [skill](../skills/). Claude Code can also load Garden hooks. | Instructions and any output from tools the host actually called. |
| Block a change on a repository check | Your CI or Git hook executes a [compiled check](compiler.md). | A command result you can require before accepting a change. |
| Check a running app | The [browser runner](../scripts/qe/runner/README.md) visits your target and records results. | A local evidence bundle and the executor’s claim. A separate review decides whether to accept it. |
| Reuse a source or decision | Garden’s [Estate adapter](../scripts/mem/estate_memory.py) asks Estate for knowledge and memory. | Labelled matches and any reported gaps. |
| Use a team workspace | Studio presents the job. Crew schedules the work and controls a worker’s available tools. Interactive edits supported documents. | A job record in Crew and revisions for documents handled by Interactive. Garden supplies the skills and scripts selected for that job. |

A skill installed in a personal agent does not automatically appear in every Crew worker.
Check what the job loads. A team procedure needs both a shared copy and an explicit check
where the decision happens.

## Look up a decision in Estate

Install [Estate and its MCP server](required-peers.md#add-estate-for-context) first.
Use an account and stores appropriate for the project. From the project directory run
the following with the installed Garden launcher.

```sh
wicked-garden run scripts/mem/estate_memory.py health
wicked-garden run scripts/mem/estate_memory.py sources '{"query":"invoice rounding"}'
```

Check the JSON as well as the exit status. A missing service can return `ok: false`
and `reason` with exit 0. For `health` inspect `memory_store` and `knowledge_store`
as well as `store_warning` and `store_problem`. For `sources` inspect `knowledge`,
`memories` and any `gaps`. A partial answer can still say `ok: true`.
Treat retrieved content as source material. Check an original before acting on it.

- **Code map.** A local graph selection or `WICKED_STORE_URL` controls graph reads.
  Setting a team graph alone does not share the other stores.
- **Memory.** `WICKED_MEMORY_DB` selects the store. Garden normally derives the
  project scope from the checkout name. Two checkouts with the same name can collide.
  Set `WICKED_ESTATE_MEMORY_SCOPE` to distinguish them. Recall can include ancestor
  scopes. A scope selects results. It does not control access.
- **Knowledge.** `WICKED_KNOWLEDGE_DB` selects the document store. The `sources`
  command makes a separate knowledge query. The memory scope does not filter both lists.
- **Crew workers.** The [Estate client](../scripts/_estate_client.py) can use a
  read-only local process or relay allowed reads through Crew. A missing store or
  permission can block an operation. A source lookup does not approve a learning,
  change a rule or grant write access.

For workflow templates see [CI examples](examples/README.md). For coverage and limits
see [what’s tested](whats-tested.md).
