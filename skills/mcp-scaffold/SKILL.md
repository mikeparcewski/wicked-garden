---
name: wicked-garden-mcp-scaffold
description: |
  Build a new MCP server that wicked-crew's broker can register and govern:
  scaffold a TypeScript server (fastmcp, OpenTelemetry, loglayer; the
  default) or a zero-dependency one-file stdio server (Node or Python), add
  tools with honest annotations, keep the one secret in the environment the
  broker injects, then probe it — initialize + tools/list, with each tool's
  class (read / write / destructive) derived exactly as the broker derives it.

  Use when: "build an MCP server", "scaffold an MCP server", "make an MCP
  server for this API", "from this OpenAPI document", "wrap this service as
  MCP tools", "new MCP tool server", "check my MCP server answers", "probe
  an MCP server", "install this MCP server for running", "update the
  installed MCP server", the studio MCP tools "Build a server" run, or a
  phase of the `mcp-server` workflow. NOT for approving a server's tools
  (studio MCP tools does that) or for wrapping a plain REST API with no
  server of its own (studio MCP tools, Wrap an API).
metadata:
  role: router
  phases: "*"
  archetypes: "build"
---

# MCP scaffold

Scaffold → generate tools from an OpenAPI document (or write them) → probe → install for
running (or hand over for registration). The server you build is an
**upstream** of the wicked-crew broker: the broker holds its connection and its secrets,
judges every call through steering policy, and records every call. Your server only has
to speak MCP over stdio and describe its tools honestly.

## Runtime
Script-backed steps use the `wicked-garden` launcher: `wicked-garden run <plugin-root-relative path, e.g. scripts/…> [args]`. It is on PATH after `npm i -g wicked-garden`; otherwise use `npx wicked-garden run …`; inside a wicked-crew run it is `"$WICKED_GARDEN_ROOT/scripts/wicked-garden"`.
If none of these is available, or Python 3 is missing, skip the script-backed step, say so, and follow the manual alternative where one is given next to it — never invent the script's output.
Relative paths in this skill are relative to the directory that contains this SKILL.md.

## 1. Scaffold

```
wicked-garden run scripts/mcp/scaffold.py --name <server-name> [--lang typescript|node|python] [--rest] --out <dir>
```

- `--name` becomes the registry key and the `mcp:<server>/<tool>` subject segment:
  lowercase letters, digits and `-`, starting with a letter, at most 64 characters. Its
  upper-cased form (`-` → `_`) prefixes the server's environment variables:
  `acme-notes` → `ACME_NOTES_TOKEN`.
- **`--lang typescript` is the default**: a whole project from `assets/typescript/` — fastmcp
  on Node >= 22, loglayer, OpenTelemetry, `mcp-server.config.json`, `tools.json`, a stdio
  conformance smoke and a contract-test shape under `npm test`. `--out` may already exist
  (a repo root or a subdirectory of one), but every file the scaffold would write must be
  absent: it refuses naming the first collision and writes nothing. Then
  `npm install && npm run build`.
  In a governed run, read the phase and dependency rules below before running commands.
  The scaffold phase stops after writing and inspecting files. An offline build uses
  dependencies supplied by the engine.
- `--lang node|python` writes one dependency-free file (`<dir>/server.mjs` or
  `<dir>/server.py`) — for a one-file server with no build step. Same no-overwrite rule. It
  has no `mcp-server.config.json`, so `install` (step 5) does not install it: scaffold
  `--lang typescript` for a server you install; the report's `install` field says so.
- It prints JSON with the written path, the run command, the probe command and (TypeScript)
  the secret variable's NAME.
- **`--rest`** (TypeScript only; off by default, MCP-only stays the default): also serves every
  tool as `POST /api/tools/<name>` plus an OpenAPI 3.1 document at `GET /api/openapi.json`,
  from the same tool definitions, behind the same `MCP_SERVER_BEARER`. It sets `rest.enabled`
  and keeps the stdio transport, so the server still installs for MCP clients; REST is served
  under `MCP_TRANSPORT=httpStream`. The report's `rest` block holds that run command and a
  fresh-scaffold smoke (the document, then `echo`). Once your own tools replace `echo`, smoke one
  of them: POST its arguments to `/api/tools/<name>` and check the answer is the one an MCP
  `tools/call` with the same arguments gives.
- **Manual alternative:** copy `assets/typescript/` (renaming `gitignore` → `.gitignore` and
  `env.example` → `.env.example`), `assets/node/server.mjs` or `assets/python/server.py` into
  `<dir>`, replacing every `__SERVER_NAME__` with the server name, `__SERVER_ENV__` with its
  upper-cased form and `__YEAR__` with the year.

The one-file templates answer `initialize` (negotiating the protocol version), `ping`,
`tools/list` and `tools/call`, ignore notifications, and ship two example tools: `echo`
(read) and `counter_increment` (write). The TypeScript template registers what `tools.json`
holds, and its example `echo` (read) only while `tools.json` is empty. Replace the examples
with your own.

## 2. Generate tools from an OpenAPI document (`openapi`)

```
wicked-garden run scripts/mcp/openapi.py --name <key> --base-url <url> (--spec <file> | --spec-url <url>) [--operations a,b] --out <dir> [--crew-url <origin>]
```

The conversion service is wicked-crew's (`POST /api/v1/mcp/servers/preview`, kind `rest`) —
the same one studio's *Wrap an API* uses, so there is one OpenAPI reading in the platform.
The daemon origin is `--crew-url`, else `$WICKED_CREW_URL` (crew sets it to its own URL in
every governed unit). There is no port default: never type a port — a guessed one can
be another daemon's registry. With neither set the scripts exit 2 naming the remedy. One tool per operation; the class comes from the method
(GET/HEAD/OPTIONS read, POST write, PUT/PATCH/DELETE destructive); 1 MB and 10 s bounds;
external `$ref`s are not followed.

- It writes `<dir>/tools.json` as `{"source": {specUrl | specFile, baseUrl, convertedAt},
  "tools": [{name, description, inputSchema, annotations, class, rest}], "skipped": [...]}`
  and sets `baseUrl` in `<dir>/mcp-server.config.json`. It refuses to overwrite a
  `tools.json` that is not the empty template.
- A local `--spec` is sent as JSON (YAML only when PyYAML is installed; otherwise it exits 2
  telling you to pass `--spec-url`).
- It never reads or sends a secret, and prints one JSON summary: tool count, classes,
  skipped operations. Report the `skipped` list; each is an operation with no tool.
- **No daemon answering → exit 2**: the conversion service is the wicked-crew daemon; write
  the tools by hand (branch B). Never invent tools.

## 3. Add tools

Read the [tool contract](refs/tool-contract.md) before adding or changing tools.
It covers the generated and hand-written paths, configuration, request limits,
authentication, telemetry, schemas and the broker's classification table.

- For TypeScript use `defineTool`, the generated adapter or the hand-written example,
  and one contract test per tool. Keep the one-file Node and Python servers on their
  `TOOLS` table.
- Describe effects accurately. Claim read-only only for tools that change nothing.
  A changed schema requires a new operator preview and approval. A rename creates
  a new tool.
- Keep secrets in the injected environment. Never accept one as a tool argument or
  put one in logs, results, configuration or the repository. TypeScript takes one
  `<SERVER>_TOKEN` for the upstream. Reserve stdout for protocol frames and log to stderr.

## 4. Probe

```
wicked-garden run scripts/mcp/probe.py --timeout 30 --env <SERVER>_TOKEN -- node <dir>/dist/server.js
wicked-garden run scripts/mcp/probe.py -- node <dir>/server.mjs
wicked-garden run scripts/mcp/probe.py -- python3 <dir>/server.py
```

The probe starts the server with a minimal environment (PATH, HOME and the OS system and
temp variables only, so no ambient tokens) plus exactly the variables named with `--env`
(the TypeScript server refuses to start without its secret; a dummy value is enough to
probe), runs `initialize` then `tools/list` (following
`nextCursor`), and prints JSON: `ok`, `protocolVersion`, `serverInfo`, every tool with its
derived `class`, and `warnings` (an unannotated tool, a schema that is not an object, a `/`
in a name). It exits 1 with an `error` when the server fails to answer; the server's stderr
is never echoed — with `--env`, a failure lists only which of those NAMES the stderr
mentioned (`stderrNames`). `--timeout <s>` (default 10) bounds the whole probe; give the
TypeScript server 30 on a loaded host (loading its dependencies takes a few seconds).

Do not stop at `ok: true`: check every tool's `class` is the one you meant, and clear
every warning.

**Manual alternative:** run the server command, paste these two lines on its stdin and
check that two replies come back, with `tools` in the second:

```
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"manual","version":"1"}}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

Then derive each tool's class by hand from the table in step 3.

## 5. Install for running (`install`)

```
wicked-garden run scripts/mcp/install.py (--from-run | --dir <server dir>) [--key <key>] [--from-npm <pkg>@<version>] [--target worker|operator] [--dry-run] [--cli all|claude,codex,opencode,antigravity,pi|none] [--crew-url <origin>] [--install-root <dir>] [--json]
wicked-garden run scripts/mcp/install.py --uninstall <key> [--target worker|operator]
```

Installs the built TypeScript server — or updates the installed copy — idempotent by the
config's `key`:

1. **Locate**: `--from-run` finds the one `mcp-server.config.json` in the run's worktree (the
   cwd; `$WICKED_TREE` is the worktree's tree id, used only when it names a directory), outside `node_modules`/`dist`. A tree
   holding several picks the one the run's diff added or changed (committed, staged, unstaged or untracked) against
   the base the engine recorded for the run (`$WICKED_RUN_BASE`, the commit its worktree was minted from);
   a config counts by its own path, never a symlink's target; none, several, no usable recorded base or a failed git
   call exits 2 naming the candidates and the reason. `--dir` names it. The version is
   the config's `version`.
2. **Stage**: `npm ci --ignore-scripts && npm run build` in the server dir, then `dist/`,
   `package.json`, `package-lock.json`, `tools.json` and `mcp-server.config.json` are copied
   to `<root>/<key>/next/` and `npm ci --omit=dev --ignore-scripts` runs there. The root is
   `--install-root`, else `$WICKED_MCP_INSTALL_ROOT`, else `$WICKED_HOME/mcp-servers`, else
   `~/.wicked/mcp-servers`.
   `--from-npm` installs a published package there instead.
3. **Smoke**: the probe, passing `<SERVER>_TOKEN` through. A failure naming that variable is
   `smoke: "pending_credential"` (disclosed, not failed); any other failure exits 1 with
   `next/` removed and nothing else touched.
4. **Swap**: `current/` → `previous/`, `next/` → `current/`. The command
   `node <root>/<key>/current/dist/server.js` never changes across updates.
5. **Register** in crew's MCP registry with `auth: {ref: "env:<SERVER>_TOKEN"}` — a reference
   the daemon resolves from its own environment, never a value. A daemon missing the
   variable answers `secret_missing`: the record says `registered: false`, `missing`, and two
   remedies (export it in the daemon's environment and re-run; or studio **MCP tools → Add
   existing** with the secret, stored in the OS keychain). No daemon: `registered: false`
   with the reason. Re-registering the same key is the update (`registered: "updated"`) —
   of THIS install only: before anything is staged, a registry entry under the key that is a
   different server (another `kind`, command or args — say a REST server with the same name)
   exits 1 naming it, with nothing written. Pick another key, or remove that server first.
6. **CLI configs** through `wicked-installer mcp upsert` (never written by this script), run
   from PATH only — never downloaded, so the install writes what the plan listed. No installer
   on PATH, or one without the verb, is reported as `clis: "skipped: …"` with the remedy
   (`npm install -g wicked-installer`), not failed. **`--target
   worker`** (the default) registers the server only in the worker seats' CLI configs under
   the worker home (`$WICKED_WORKER_HOME`, else `~/.wicked-worker`: `claude/.claude.json`,
   `codex/config.toml`, `opencode/config/opencode/`); **`--target operator`** also writes the
   operator's own CLI configs (`~/.claude.json`, `~/.codex/config.toml`, the opencode
   config), reported as `operatorClis`. Only the operator chooses `operator`, at the install
   gate.

**`--dry-run`** writes nothing (it only reads the registry for the key check) and prints ONE
JSON line, the plan the install gate shows: `{"dry_run": true, "key", "choices": [{"id":
"worker" | "operator", "label", "default"?, "writes": [{"path", "what", "cli"?,
"operator_owned"}]}], "skipped": [{"cli", "why"}]}` — every path absolute, each choice listing
everything it would write, the CLI rows from `wicked-installer mcp upsert --dry-run`. With no usable installer every
requested CLI is a `skipped` row carrying the remedy, the plan still exits 0, and the choice
ids carry `_no-cli` (`worker_no-cli`): an install approved from that card writes no CLI config,
even if an installer appeared meanwhile. It exits
non-zero (the reason on stderr) when it cannot plan.
7. **Record** `<root>/<key>/installed.json` `{key, version, source, command, args,
   envNames, installedAt, registered, smoke}` and print it with `probe`, `registry` and `clis`.

Exit 0 when staged (even with a pending credential or no daemon — both are disclosed), 1 on
a staging, smoke or registry failure, 2 on bad arguments. The first use of a newly
registered server still waits for the operator's approval (step 6).

## 6. Hand over for registration (when you do not install)

The operator registers it in studio **MCP tools**, **Add existing**: paste the run command
and the secret. The preview lists every tool with its
class and what each phase role and seat would be allowed, asked or denied. Tell the
operator the command, the tool list with classes, and the name of the environment variable
that holds the secret (never its value).

What happens after registration is policy, not your server's code:

- **The first time any run uses the server, and again when a tool's schema changes, the
  call waits for the operator's approval**, in every run mode. An approval is an audited
  policy edit that adds the server or tool to the approved set.
- After approval the run mode decides: *Gate every step* asks on every write call; *Gate
  by risk* runs reads and asks on writes; *Auto* runs reads and writes.
- In every mode: evaluator phases never call write or destructive tools; an unannotated
  tool counts as write; secrets stay in the broker; unregistered servers and tools are
  denied; every call is recorded, or refused if it cannot be.
- A denied call is blocked and disclosed to the worker; the unit continues.

## In a governed run

You are in one when a wicked-crew phase directive or the `wicked-garden-governed-worker`
skill was handed to you (`WICKED_RUN_ID` is set). This is the studio **Build a server**
run. Follow `wicked-garden-governed-worker`, and:

- Write the server into the run's deliverable directory with step 1 (in the **scaffold**
  phase when the workflow has one). Implement the tools the intent names, annotated per
  step 3.
- **Dependencies.** When the engine provisioned dependencies for your phase, use them as
  mounted and never reinstall over them. In an **offline or isolated seat** (your phase
  directive or brief says the seat is offline, isolated or without network access; "use
  mounted dependencies when provided" alone does not say that) never fetch anything: no
  `npm install`, `npm ci`, `npx` download,
  `pip install` or other download. That includes the `npm install` in step 1 and in the
  scaffold report's run command. When something the phase needs is missing there, stop and
  report the blocker by name. Do not work around it. In such a seat nothing is installed
  without the operator's consent: dependencies arrive only through the engine's provisioning,
  and the server is installed only by the `install` phase after its consent gate (step 5).
  That phase's own staging (`npm ci`) is a Tool step, not yours. Without an explicit offline or isolated seat, and with nothing
  provisioned (a studio **Build a server** run on a host that has network access), step 1
  stands: install in the worktree (`wicked-garden-governed-worker`, C4).
- Offline builds still require all checks. Run `npm run typecheck`,
  `npm run lint`, `npm test`, `npm run build` and the probe.
- A REST API with an OpenAPI document is `--rest` (step 1), not a layer to hand-build.
  Before you add a layer the template does not have (auth, sessions), check what the chosen stack already provides at the
  version the project pins: fastmcp for the TypeScript template, the Node or Python
  standard library for a one-file server. Use what it provides, and do not bring in
  another framework the run did not choose. Record the check in your output: the version,
  what you read, what it offers. Hand-written code that duplicates a built-in needs a
  stated reason, and the review phase flags it (`wicked-garden-governed-worker`, C8 and E5).
- Probe it (step 4) in the phase that builds (**build**; a **scaffold** phase has nothing
  built to probe) and put the probe's JSON in your output as the evidence that it answers.
  A probe failure is a finding to fix, not to report as done. A missing probe is not done.
- Do not register the server, add it to any CLI's MCP configuration, or start it outside
  the probe — outside the `mcp-server` workflow's `install` phase. Do not put a secret
  anywhere: name the environment variable instead.

**The `mcp-server` workflow, phase by phase:**

- **scope** — settle what to expose, the auth scheme, the transport (stdio unless a remote
  client needs httpStream), whether the intent asks for a REST API or OpenAPI document
  (then build passes `--rest`; studio's REST switch appends exactly the line "Also expose the tools as a REST API (mcp-scaffold --rest): HTTP routes and an OpenAPI description built from the same tools.") and the **target directory**: the root of a near-empty repo, or a
  subdirectory of an existing one. A repository that is not registered must be created and
  registered by the operator first — say so, do not create it. **List the registry's keys**
  (`GET $WICKED_CREW_URL/api/v1/mcp/servers` — the daemon this run belongs to, never a typed
  port; or studio MCP tools) and pick a key no other
  server holds: install refuses a key held by a different server. Record whether an OpenAPI
  document was given and whether to install when complete (the operator still decides at
  the install gate).
- **source-discovery** — with an OpenAPI document, run the `openapi` action (step 2) and
  report the tool count, the classes and every `skipped` operation. Use a fresh temporary
  preview directory outside the scaffold target for `--out`. A preview in the target
  would create `tools.json` too early and block scaffolding. Record the source and selected
  operations for build. Without a document, inventory the integration surface the tools will wrap.
- **design** — the tool table (name, schema, annotations, class), the auth plan (scheme and
  the one `<SERVER>_TOKEN`, every non-secret parameter in `mcp-server.config.json`) and the
  observability plan, each checked against the MCPS rules below.
- **scaffold** (when the workflow has this phase) — step 1 only: the stock skeleton in the
  approved target, `--lang typescript`, with `--rest` when scope recorded a REST API. When
  this phase exists, scope's "build passes `--rest`" means this phase. Stop on any collision,
  and never copy the templates by hand over existing files. Check the generated package
  name, scripts, configuration and tests by reading them in place, and keep the generated
  manifest, `.gitignore` and tests intact. Do not install, build, test or probe here, and
  skip the report's run command: no dependencies are provisioned yet. The engine's creator floor runs
  the repository's checks at the end of this phase and stands in for your own checks here
  (`wicked-garden-governed-worker`, C1). A red floor is a finding to fix, never a waiver.
  Report the command, the scaffold JSON, the relative target, the server name and every
  approved amendment for build. Claim no check you did not run.
- **build** — after a **scaffold** phase: continue in its target. Do not run step 1 again (it
  refuses existing files), do not copy templates by hand, and do not regenerate a
  `tools.json` that already holds tools. Apply the approved amendments and configuration by
  editing the files in place: change only what the design names (in
  `mcp-server.config.json`, only the keys it names) and keep every approved edit. With no
  **scaffold** phase (a workflow with one build phase), first scaffold (step 1; with
  `--rest` when scope recorded a REST API). Either way, in this order: get the dependencies
  as "Dependencies" above says. For branch A, run step 2 with the approved source and
  operations in the generated project only when `tools.json` is the empty template.
  Apply the approved edits to the generated tools. For branch B, write tools through
  `defineTool`. Add a contract test per tool. Run
  `npm run typecheck`, `npm run lint`, `npm test` green and `npm run build`; then probe it
  (step 4) against `dist/server.js`. Paste each command, its exit code and the probe JSON.
- **install-plan / install** — a Tool phase runs `install.py --from-run --dry-run --json`
  (the plan), then the operator's consent gate offers its choices with their files, then a
  Tool phase runs `install.py --from-run --target <the approved choice>` (step 5). Read its record: `smoke` (`ok` or `pending_credential`; `restSmoke` too for a `--rest` server), `registered`
  (`true`, `"updated"`, or `false` with `missing`/`remedy` or `reason`) and `clis` (per-CLI
  results, or why they were skipped). Exit 0 means staged; a disclosed pending credential is
  not a failure.

## Steering this server follows

The pack `governance/packs/mcp-server` in wicked-core is the source of truth; when an estate
store is present, recall the rules with `rules.recall {scope: "wiki:governance",
steering_type: ...}` instead of re-deciding them. The TypeScript template satisfies each:

- **MCPS-1001** — TypeScript on Node >= 22 with fastmcp.
- **MCPS-1002** — OpenTelemetry spans and metrics via `@opentelemetry/sdk-node`; exporters
  only by `OTEL_*` env.
- **MCPS-1003** — loglayer with the OpenTelemetry plugin, a request-scoped child logger,
  stderr never stdout.
- **MCPS-1004** — authentication on every tool and resource; one secret variable from env;
  non-secret parameters in `mcp-server.config.json`.
- **MCPS-1005** — input validated before the handler, egress pinned to the base URL,
  allowlisted arguments, a rate limit.
- **MCPS-1006** — a contract test per tool plus the stdio conformance smoke under `npm test`.
- **MCPS-1007** — SPDX headers; no telemetry leaves the process without an operator-set
  endpoint.
