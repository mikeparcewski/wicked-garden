# Required and optional tools

Start with the [installer](getting-started.md#installation). Choose the
capability you need and check the corresponding tool in the same
environment as the agent. The standard Garden selection includes the
evidence checker. Other tools depend on the task.

| For this task | What you need |
|---|---|
| Read a skill or checklist | An agent that can load the skill file. The [host guide](getting-started.md#what-each-agent-gets) describes how the files arrive. |
| Run Garden scripts | Node.js 20 or later, Python 3.10 through 3.15 and the `wicked-garden` launcher. A particular script may use additional packages. |
| Complete Claude Code setup and check claims | `wicked-vault` **≥ 0.8.0** <!-- vault-floor --> and Garden’s built-in checker module. |
| Find callers, preview a graph-based rename, recall project notes | [Estate](https://github.com/mikeparcewski/wicked-estate). Install both executables. Code queries also need a current index. |
| Run acceptance checks and keep test history | A compatible `wicked-ledger` package and a writable evidence location. The test skills themselves ship with Garden. |
| Replay browser tests | The [runner](../scripts/qe/runner/package.json) needs Node 22.5 or later, Playwright with Chromium and its own ledger dependency. Install the application’s own dependencies and start the target first. |
| Record a demo | A local app, Node 20 or later and the [recorder tools](#prepare-the-demo-recorder). Read the [recording limits](whats-tested.md#documents-and-recordings). |
| Run security, load or mutation tests | The relevant scanner, load tool or mutation tool for your stack. Review what a test will send and where it will run. |
| Run a shared job with a reviewer | [Crew](https://github.com/mikeparcewski/wicked-crew), eligible signed-in agents and job rules. Crew includes Studio. |
| Record optional events | `wicked-bus`. Missing event delivery does not prevent the other steps from running. |

## Prepare the demo recorder

Run setup on the machine that records the demo. The [recorder checks](../scripts/demo/demo-record.mjs#L67)
look for Python 3.8 or later, FFmpeg, ffprobe and a working Chromium browser.
Playwright needs [WebSocket routing](../scripts/demo/readonly.mjs#L95),
available in 1.48 and later. Use the browser revision that matches your
Playwright installation.

Run `wicked-garden run scripts/demo/setup.mjs` if you need the browser
dependencies and can download them. The [setup script](../scripts/demo/setup.mjs#L25)
installs packages and Chromium. For a prepared environment, point
`WICKED_DEMO_DEPS` at the directory with the demo’s `node_modules` and
`PLAYWRIGHT_BROWSERS_PATH` at its browser cache. Apply the settings before
starting the recorder. Use a local app with sample data for the first take.

## Check the launcher

```sh
wicked-garden doctor
wicked-garden root
wicked-garden path skills/build-guide/SKILL.md
```

Install the launcher with `npm install -g wicked-garden` if it is missing.
The [launcher](../scripts/wicked-garden.mjs#L104) first checks an explicit
`WICKED_GARDEN_ROOT`, then a valid `CLAUDE_PLUGIN_ROOT` and then the
package it ships with. An invalid explicit root causes an error. Crew
can point the launcher to the snapshot for the job.

For Python, the launcher prefers a virtual environment under the chosen
root. With a lockfile and `uv` available, it can use a cached environment
outside that root. It can also use a system interpreter. Check the
[Python dependencies](../pyproject.toml) if a script reports a missing
import. A script runs from the caller’s working directory, so start in
the project you intend to check.

## Check the evidence backend

```sh
wicked-vault --version
wicked-garden run scripts/qe/vault_gate.py resolve
```

Read the JSON as well as the command’s exit code. `loom_shim_loaded`
reports whether Garden loaded its built-in module. `resolvable` means
the resolver found a way to invoke the checker. `installed` reports a
concrete installation. A fallback through `npx` may still require a package
download. Run the [sample check](getting-started.md#check-a-claim) before
relying on it.

Install or upgrade the evidence checker with `npm install -g wicked-vault`
if needed. The version requirement appears in the
[plugin manifest](../.claude-plugin/plugin.json) and the
[peer registry](../scripts/loom/manifest.py#L93). The
[resolution and gate code](../scripts/loom/) ships with Garden. There
is no separate engine package to install. If the built-in module fails to
load, repair or update Garden.

The normal [gate](../scripts/qe/vault_gate.py#L270) rejects a claim it
cannot check. Its optional `gate --no-require` mode allows a fallback when
the backend cannot run. A result labelled `claim-only` has
`re_derived: false`, even when it says `satisfied: true`. Keep the default
requirement for a decision that depends on verified evidence.

## Add Estate for context

Select **Wicked Estate** in the installer or run this command.

```sh
npx wicked-installer install wicked-estate
```

Confirm that the same account can run `wicked-estate` and
`wicked-estate-mcp`. From the intended repository, ask the search skill to
index it or use `wicked-estate index .`. Check the configured graph before
running a rename. Text search alone cannot reconstruct a graph-based patch.

The [Estate client](../scripts/_estate_client.py#L219) selects the graph
and other stores separately. A team graph configured with
`WICKED_STORE_URL` does not configure shared memory or knowledge.
Those use `WICKED_MEMORY_DB` and `WICKED_KNOWLEDGE_DB`.
The business rule extraction job requires a local code graph.

## Test history and event logging

The [ledger resolver](../scripts/qe/lib/ledger-pkg.mjs) checks the explicit
`WICKED_LEDGER_PKG_DIR` first. Crew can supply its copy to a job. In a
standalone project, use a compatible package available to the runtime or
the target repository. An unusable explicit pin stops resolution.
The [plugin](../.claude-plugin/plugin.json) declares `wicked-ledger` at
`^0.6.0`. The [browser runner](../scripts/qe/runner/package.json) declares
`^0.7.0`. Install the runner’s dependencies separately. Check the versions
your individual skill resolves before changing project dependencies.

To add the optional event log, install `wicked-bus` and use
`npx wicked-bus-install` if you want its skills in supported hosts.
The [event client](../scripts/_bus.py#L577) can try `npx wicked-bus status`
when the executable is missing. Set `WICKED_BUS_DISABLED=1` to disable
delivery and that lookup. A local project does not imply offline
execution. Your agent, review providers, package managers and connected
tools can make outbound requests.

[What’s tested, and the limits](whats-tested.md) · [Back to the guide](README.md)
