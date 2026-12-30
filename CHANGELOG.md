# Changelog

## [Unreleased]

## [12.76.1] — 2026-12-30

### Changed

- The MCP scaffold skill now tells a governed `mcp-server` run what to do when the workflow splits scaffolding from building. The scaffold phase writes the stock files only and leaves the checks to the engine. The build phase does not scaffold again, keeps approved edits, and still runs every check and the probe. A seat marked offline or isolated never downloads dependencies. If something is missing, it reports what is missing, and installation waits for the operator's consent. Standalone use and a workflow with one build phase work as before. These are instructions to the agent; no real run has shown their effect yet.

## [12.76.0] — 2026-12-28

### Added

- Choose `"skin": "wicked-labs"` in a demo storyline for branded opening and closing cards, numbered chapters, pointers and captions. The artwork and fonts ship with the recorder.

- The vendored domain model schema now accepts an optional list of statements that no requirement holds, and the domain model check reports one that lacks its key or status.

- Eight provider guides in the skill catalog describe read-only planning for Alibaba Cloud, AWS, Azure, DigitalOcean, GCP, IBM Cloud, Kubernetes and OCI. The guide format explains how to add another provider.

### Changed

- Claude Code handles permission prompts according to your own settings.

- The draft publication scan now looks in visible text and notes for the file names crew usually gives to private request and conversation records. It can miss some, so read the text before you publish. The draft instructions say to cite such records only in `data-source` and to give readers a plain label.

- The editor scaffold guide now asks a Page editor to state which fragments it supports. The generated README of an editor that can change Pages describes an optional check with an exported Page: edit a line with a real click, check one write at the current version, reopen, reverse the edit and compare. The guide says that the host sample cannot confirm support for named-theme fragments.

- The repository learning guide now tells the worker to submit only the proposal types the user asked for, within the stated limit, and to report zero when nothing qualifies.

- The search answer guidance now tells the answering seat to keep every condition the person states inside the read-only SELECT and to show only the number or rows that were asked for.

- The QE acceptance skills tell the agent to name in the scenario what every declared case asserts, and to plan a step that can produce evidence for every criterion. The reviewer is told to report a criterion the executor added and not to count it towards a pass. These are instructions to the agent; no real run has shown their effect yet. (Refs #1688, #1716)

### Fixed

- An agent can look up its own conversation or job on a computer without internet access. The lookup needs no extra packages and no longer tries to fetch them. If a lookup fails, the agent is told to say what it could not look up and ask you, instead of guessing. (Needs a matching version of Wicked Crew.)
- The guides match this version: the local Kubernetes guide no longer names a page Studio does not have, the nightly campaign example grades only a run that completed, and the install hint for Pi names its current npm package.
- When you recover an interrupted demo retake that was recorded with this version, the recording report shows an unknown write status if the last completed check belongs to a different take. For recordings from earlier versions, the report can still show the status of an older take.

- The isolated demo browser now signals Do Not Track in probes and recordings so Studio can skip startup analytics. The recorder still enforces the approved write policy.

- The domain model check now reports a statement id that appears more than once in `metadata.statements`. (Refs #1767)

- The draft check now finds the name of a private request or conversation file when other characters touch it, when invisible characters are inside it, or when an element with the `hidden` attribute splits it. It can still miss a name split by an element hidden with CSS. (Refs #1768)

- When a demo take ends before its first usable frame and the encoder reported an error, the report now shows that error. Without one it still says "no frames recorded".

- The hooks load on Python 3.9, the version of stock macOS `python3`. Before, the hooks for session start, prompts, finished tool calls and completed tasks failed to load there, with a Python error on stderr. In a session with a person where setup was never completed, the prompt hook now holds prompts, as it does on newer Pythons, and asks for setup. A prompt that starts with `wicked-garden setup` or `/help` goes through, and so do later ones, until the session starts again, is resumed or is compacted. Then the hook asks again, for as long as setup is unfinished. The prerequisite list, the second step of setup, no longer crashes on 3.9. CI loads every hook script and the scripts setup runs on 3.9. Stale lines about archetype counts, worker skills and skill references are corrected too. (Refs #1723)

- When no daemon answers, or it answers 401, 403 or 404, the MCP server install plan says in every choice, and as `key_check`, that it could not check whether another server already uses the key. The install refuses before it writes anything when its first check gets an error answer, a 404 included. It checks again right before the save, and does not save a key it could not check then. (Refs #1718)

- New TypeScript MCP servers now use the same request ID in logs and traces for each tool call. They keep the supplied ID or generate one when it is missing or blank.

- Generated TypeScript MCP servers now include the MIT license in the project and npm package. Their quick start uses a disposable local credential and explains how to check HTTP authentication separately.

- `prove` no longer passes on an earlier run's record when one of its own vault steps fails. When `init`, `declare-contract` or `record` exits with an error, `prove` stops, names that step and exits non-zero. A gate check whose vault exits with an error is not a pass either. (Fixes #1653)

- When the playbook script runs in an engine-started QE acceptance review, it reads Garden’s `package.json` before recording a verdict. If it cannot read the file, the script stops before storing a verdict. Core can still record a verdict from the reviewer’s reply without a manifest. (Refs #1703)

- An unattended Claude Code job, such as `claude -p`, is no longer held when garden's setup was never finished. Before, the prompt hook held the prompt, and Claude Code ended with success although no work was done. The job now runs without garden's steering. A person in a session is still asked to finish setup, also when they steer it from another device with Remote Control. Garden relies on what Claude Code reports: another kind of session that it reports as unattended is not asked.

- The domain model check accepts a value claim whose `of` is one number, as the extraction contract writes it, and not only a list. (Refs #1767)

### Security

- The editor and MCP server install scripts talk to the daemon directly: a configured HTTP proxy is not used and a redirect is refused. This holds for an install by hand too. When the script holds a unit's capability, it stops before anything is sent unless the daemon's address is a loopback one (`localhost`, `127.x.x.x` or `[::1]`). (Fixes #1711)

## [12.75.7] — 2026-12-20

### Changed

- A demo recording on a throwaway copy may add a REST data source that points at the throwaway daemon's own read-only fixture (preview and save only; no credential, no write tool, no other connector kind). Needs the matching crew daemon.

- A demo recording on a throwaway copy may start one read-only demo of that copy itself (its own address only; a recorder inside a recorder stays refused), so the video review and export steps can be filmed. Needs the matching crew daemon.

- A demo recording on a throwaway copy may now edit the script of, and export a GIF or poster from, a demo run the copy already holds; starting a new demo run (a recorder inside a recording) stays refused. Needs the matching crew daemon.

- A demo recording on a throwaway copy may install an editor pack that crew placed for it (and enable or remove it); per-editor and entry grants stay refused. Needs the matching crew daemon.

## [12.75.6] — 2026-12-19

### Changed

- A demo recording on a throwaway copy may now save on-demand schedules, run a schedule or a learn schedule once, launch a small campaign of agent scenarios on named repository copies, and run the default evals; every other schedule, campaign and eval route stays refused. Needs the matching crew daemon.

### Fixed

- Recording a demo: a storyline can target text inside an editor's document frame (`"in": "document"`), `go /theme` is a Studio page the recorder allows, and a redirect chain shares one timeout budget instead of five. (Refs #1738, #1739)

## [12.75.5] — 2026-12-18

### Fixed

- A demo recording on a throwaway Studio copy no longer fails when a recorded step waits more than 30 seconds for a seat's answer (a source Ask, a chat message): the recorder's proxied writes now wait up to two minutes. (Refs #1735)

## [12.75.4] — 2026-12-18

### Fixed

- A demo recording on a throwaway Studio copy no longer fails at the probe with "Cannot add property fixtureOf, object is not extensible" (a defect in 12.75.3). (Refs #1730)

## [12.75.3] — 2026-12-18

### Added

- The governed demo recorder can film a data question and a file upload on a throwaway Studio copy: `POST /sources/<n>/{test,check,ask,query}` are on the scratch write list, a new `attach` storyline step gives the page one crew-approved fixture by name (bytes re-hashed when used), and `in: "content"` is no longer refused for an attested scratch target (its deck or video frame is made by the chapter). A normal Studio target is unchanged. (Refs #1728)

## [12.75.2] — 2026-12-18

Patch release on 12.75.1 for wicked-crew 0.28.3 and wicked-studio 0.24.1. One change: the governed write path for demo recordings on a throwaway Studio daemon (garden#1728). This release moves the Claude Code catalog `ref` to `v12.75.2`.

### Added

- The demo recorder can record real Studio interaction on a throwaway Studio daemon that crew started for the recording: writes are allowed only to that origin after it signs a fresh challenge, a deny list keeps sign-in, terminals and code installs refused, every write is listed in `record.json` (`writes`), and an editor's entry page loads as a document on any Studio take. Refs mikeparcewski/wicked-garden#1724

## [12.75.1] — 2026-12-17

Patch release on 12.75.0 for wicked-crew 0.28.1 and wicked-core-ts 0.19.1. First change since 12.75.0: the demo recorder may film Studio's own pages (garden#1724) and the apps skill's review and QE steps ask only for what crew produces (garden#1725). This release moves the Claude Code catalog `ref` to `v12.75.1`.

### Changed

- Demo video: the engine-run recorder can film Studio's own pages. When crew flags the launch URL as its own origin (`WICKED_DEMO_TARGET` `{"kind":"loopback_app","studio":true}`), the page's WebSocket to exactly `<origin>/ws` is allowed so Studio renders its live views, and its pages are one client-side app so the navigation base is the origin root (reads only) (before, it showed "Lost the connection to the wicked-crew daemon"). A studio target may load as a document only Studio's own page routes (an allowlist of first path segments read off the shipped Studio: `/jobs`, `/sources`, `/workflows`, `/s/<job>`, `/projects/<id>` and so on), judged on the decoded, dot-resolved path (percent-encoded, double-encoded, `..` and upper-case variants are refused), so `/api`, `/metrics`, `/docs` and any route the daemon adds later stay refused until Studio has a page of that name; subresource GETs on the origin (the page's own reads) are allowed. The socket stays read-only (page frames are dropped) and every non-GET request, gate answer and second origin is still refused; an unflagged loopback app is unchanged. (Refs wicked-crew#2224)

- Changelog entries are now one file per PR in `changelog.d/` instead of edits to `CHANGELOG.md`, so pull requests no longer conflict on the changelog. A `changelog fragment` job in Plugin Validation checks it; `npm run changelog:assemble -- <version>` folds the fragments into the release section. Docs-only and bot PRs are exempt.

### Fixed

- The apps skill's review step no longer asks for a fixture contact sheet crew's turn check never renders, and tells the reviewer to judge the checked files in its worktree and name the tree the check's output gives (not `HEAD^{tree}`); its QE step copies the whole publish evidence directory, screenshots included, into the QE evidence dir. (Refs wicked-crew#2236, wicked-crew#2237)

## [12.75.0] — 2026-12-15

Release for wicked-crew 0.28.0 and wicked-core-ts 0.19.0 (team mode on Postgres, seats and governance work). First published as release candidates 12.75.0-rc.1 to rc.3 (npm `next`). This release moves the Claude Code catalog `ref` to `v12.75.0`.

**Known limits and certification status.** This release is **not certified as unattended**. The one gate run that ran unattended (0 human answers) was the E6 change run; its independent reviewer was a local pi model on one run. The J6 (editor and MCP build) journeys are PARTIAL: the builds still need the stand-in judge choice, a workflow gate approval and the install consent, and the MCP run needed several labelled test-human answers. Judge seats were limited during the final round (Copilot quota exhausted and benched, agy and pi signed out), so the judge and the reviewer were often the same model family (a stand-in codex). Both Copilot creator results are preserved: the RC.2 run on 12-12 rejected the Copilot creator unit (edits denied), which was the defect fixed by core#2216; the published RC.2 re-run on 12-13 had the Copilot creator edit and commit. Exact-candidate Copilot retests on RC.4 and RC.5 could not run (quota exhausted); that is an evidence-strength limit, not a release gate.
The named known limits are listed in the wicked-crew 0.28.0 release notes.


### Added

- Docs: the README names Antigravity (`agy`) as an official work seat from the wicked-core release containing wicked-core#2220; council and judge duty follows once agy has a read-only lever, with where its sign-in is documented (Refs wicked-core#1103).

- Setup onboards a folder that holds several git repos (`scripts/setup/workspace.py`, setup step 5.4). Before, Full onboarding at a workspace folder that is not a git repo ran `wicked-estate index` on the whole folder as one graph (on a 26 GB workspace that ran for 26 minutes and failed), then fell back to a quick scout, so nothing was registered, related or learned. Now `workspace.py discover` finds the repos (2 levels by default, `--max-depth N` to go deeper; dependency and build output dirs and dot-dirs skipped; never inside a found repo; a worktree whose gitdir is gone and a second checkout of the same remote are listed as skipped with the reason) and setup asks to confirm them (plain-text seats proceed with all). `workspace.py onboard` then uses wicked-crew's projects: it reuses or creates the project named after the folder, registers each repo into it with `POST /api/v1/repos` (crew runs that repo's onboarding, which builds its own code graph, and links the project's repos from their manifests and packages as each onboarding completes), attaches a checkout crew already has instead of registering it twice, never takes a repo id crew already holds (crew's id is the first four words of the name, so a clash becomes `<name>-2` or `a-b-c-2`), and learns the folder's non-repo notes (`.md` and `.txt`; not logs, `.jsonl`, binaries, symlinked folders or anything inside a git repo) into the project's knowledge scope. A file with a credential-shaped name is never read: names containing `credential`, `secret`, `token`, `password` or `passwd`, `.env` and `.env.*`, `.netrc`, `.npmrc`, `.pypirc`, `id_rsa*`, `id_ed25519*`, `id_ecdsa*`, and `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.kdbx` (case-insensitive); the summary counts them without listing them. When only already-registered repos joined, it asks crew to build the project graph. A repo whose onboarding did not start, or that did not join the project, is reported with the step that finishes it, and the run is not ok. The summary names the project, each repo's onboarding run or error, the docs learned per folder and the knowledge store written, and everything skipped with the reason. The crew bearer goes only to the configured origin: a redirect is refused. It needs a wicked-crew daemon (`WICKED_CREW_URL`, plus `WICKED_CREW_TOKEN` when the daemon requires auth); without one it stops after discovery and says so. A folder inside a git repo, and a folder with no repos beneath it, onboard as before.

### Changed

- The estate shim (`scripts/_estate_client.py`) and the Codex launcher (`scripts/estate_mcp.mjs`) work against a team Postgres estate store. `WICKED_STORE_URL=postgres://…?schema=<name>` alone selects it (`WICKED_RUNTIME` is crew's auth setting: garden no longer reads it and drops it from the estate child). A Postgres pin (`--db`, `WICKED_ESTATE_DB`, `WICKED_STORE_URL`, or a memory/knowledge/xedge pin) is trimmed once and reaches estate in its environment only, never on argv. A Postgres URL without `?schema=`, with an uppercase scheme or with a `#` fragment is refused before anything connects. Under a team store, an explicit local graph pin still wins and is warned about on stderr, in `mode` (`store_warning`) and in the memory `health` output. Configured store URLs are redacted from the failure, refusal, warning and status lines garden writes, except the launcher's unknown-flag error (see Known limits). The Codex manifest forwards `WICKED_STORE_URL`.

### Fixed

- The MCP-server install's plan step (`scripts/mcp/install.py --from-run --dry-run`) plans on a daemon with `WICKED_CREW_AUTH=required` instead of failing the run with HTTP 401 (Refs wicked-crew#2201, wicked-crew#2169). The plan unit has no consent and holds no unit capability (wicked-core arms it for the consented install step alone), so its registry read of the key is answered 401 or 403. The plan only lists writes, so it now treats that answer as "cannot check here"; the install re-checks the key with its capability, before staging and again before the save, and still refuses on any error. A registry that answers any other error still refuses the plan, and a daemon with auth off behaves as before.

- The editor and MCP-server install steps (`scripts/editor/install.py`, `scripts/mcp/install.py`) present their unit's capability (`WICKED_MCP_TOKEN`) to their own daemon in `x-wicked-unit-token`, so a daemon with `WICKED_CREW_AUTH=required` can tell which consented unit is installing instead of answering 401 (Refs wicked-crew#2169). The token is taken out of the environment at import, so no child the script starts (an `npm run build` of the server being installed) inherits it, and it is never sent as `Authorization`. A hand install, or a daemon that predates this, sends and needs nothing new.

- The governed-worker skill (the one skill every governed unit opens) names the exact estate reads a seat may make for the code graph, memory and knowledge (`SearchEntity`, `BlastRadius`, `memory.recall`, `knowledge.recall`, `rules.recall`, ...) and says `search.code` and `graph.callers` are not tools. On a team run the seats guessed those two names and the relay refused both (core#2213). `tests/test_governed_worker_grounding_tools.py` checks the skill's tool names against the shim's own relay list (`BROKER_TOOLS`).
- The domain scripts (`scripts/domain/scope.py`, `batches.py` and `run.py`, the J6 scope preview and domain run) refuse a team code graph by name: a `--db` that matches `<optional whitespace><letter>[letters, digits, +, ., -]*://` is treated as a store URL, never a path. In team mode a repository's `code_graph_db` is a `postgres://…?schema=` spec, and these scripts read only a local estate store (a SQLite file). They used to open the spec as a SQLite path, so the scope preview showed `the scope failed: sqlite3.OperationalError: unable to open database file`, and the store reader saw no file and read an empty store. Now each script exits 3 before reading the graph, with `team graph not supported here: this repository's code graph is a postgres:// store, and garden's domain scripts read only a local estate store (a SQLite file)` (`domain-run: refused: …` from `run.py`). The spec itself is not printed ([#1694](https://github.com/mikeparcewski/wicked-garden/issues/1694)).

### Known limits

- Workspace onboarding: a folder that is not a git repo and has no repo within the discovery depth still takes the single-repo path, which indexes the whole folder as one graph. Run `workspace.py discover --max-depth N` first when the repos sit deeper than 2 levels.
- Workspace onboarding learns notes into the knowledge store this process's estate pins (`WICKED_KNOWLEDGE_DB`, else `$WICKED_HOME/knowledge.db`). A wicked-crew daemon on an isolated state home reads `<state home>/mcp/knowledge.db` instead: set `WICKED_KNOWLEDGE_DB` to that file before onboarding. The summary names the store written and repeats this note.
- Workspace onboarding learns at most `--max-files` (default 1000) docs per run, shallowest first, and nothing more than 8 levels inside a folder; the summary counts what it skipped and dropped and lists the first examples.
- Two setups onboarding the same workspace at the same moment can both pick the same free repo name; crew then re-points that id to the second checkout. Crew has no register-only-if-new call to close this; run one setup at a time ([#1697](https://github.com/mikeparcewski/wicked-garden/issues/1697)).

- Current wicked-estate MCP releases still refuse a Postgres graph. Until estate selects the store from `WICKED_STORE_URL` alone, garden also sets the legacy `WICKED_ESTATE_DB` to the identical URL, so that refusal is loud rather than a silently local store. The legacy pin goes when that estate change lands.
- Garden does not derive a graph schema from the repository remote (wicked-crew does for a run graph): a team URL without `?schema=` is refused.
- The launcher's unknown-flag error JSON-escapes the flag before redaction. If a store URL (configured, or passed as an unknown `--flag=` value) whose password holds a literal `"` or `\` appears in that flag, the part after that character can stay in the error; the same input leaks on earlier releases. Pass store URLs in the environment.
- The shim's persistent transport (the default) waits 5 s for estate's startup handshake. The first writable open after an estate upgrade that changes the Postgres schema can take longer, so the shim reports estate unavailable ([#1692](https://github.com/mikeparcewski/wicked-garden/issues/1692)). Workaround: after upgrading estate, run one standalone writable open (for example `wicked-estate stats`) before starting garden.
- J6 domain extraction (the scope preview and the run) does not work on a team repository yet: it is refused with the error above. Reading a team graph needs a Postgres reader, or estate's graph tools, in place of the scripts' SQLite reads ([#1694](https://github.com/mikeparcewski/wicked-garden/issues/1694)). The refusal sits in `Repo`, `store.load` and `store.load_symbols`, which every entry point goes through. Code that builds `graph.G` directly is not guarded: there a spec still fails inside sqlite3 without a name, but `mode=ro` means no file is created.

## [12.74.1] — 2026-12-08

### Fixed

- The MCP-server install plan can select the one `mcp-server.config.json` added or changed by the run when the repository contains several servers. Selection uses the engine's recorded `WICKED_RUN_BASE`, including committed, staged, unstaged and untracked changes, and counts each config by its own path. Ambiguous selection and unreadable changes refuse with the reason, candidate paths and the `--dir` remedy. Explicit `--dir` selection and the single-config case retain their behavior ([#1678](https://github.com/mikeparcewski/wicked-garden/issues/1678), W8; [#1680](https://github.com/mikeparcewski/wicked-garden/pull/1680)).

### Companion engine update

- Use the engine from wicked-core-ts 0.18.8 with wicked-crew 0.27.1 for the merged delivery-base correction ([wicked-core#2124](https://github.com/mikeparcewski/wicked-core/issues/2124), [wicked-core#2126](https://github.com/mikeparcewski/wicked-core/pull/2126)). Garden alone cannot correct an engine-supplied base. With an older engine, a delivery rebase can leave main's intervening changes in the run diff: a changed config from main can be selected instead of the run's intended server (W10), or two changed configs can cause a refusal (W3). Inspect the consent card's server identity and use `--dir <server dir>` when selection is uncertain.

### Known limits

- In a tree with several configs, `--from-run` requires the engine's recorded base. Outside an engine Tool unit, or with no usable recorded commit, it refuses. A non-ancestor base after rewritten history, a failed or timed-out Git call, or a tree without Git also refuses. These boundaries have no individual sourced weight (W UNVERIFIED). Use `--dir <server dir>` after checking the intended server; the single-config path still needs no base.
- A revision uses the PR head it was based on. If that revision does not change a config, or its diff changes several configs, selection refuses rather than guessing (W UNVERIFIED). Use `--dir` to name the server.
- Only configs that still exist are candidates: deleting one and adding another considers the remaining/new config. A changed symlink pointing to a config does not count as a change to that config; a config that is itself a symlink counts when the link changes, not when only its target changes (W UNVERIFIED). Inspect the selected path or use `--dir` explicitly.
- The companion engine's follow-up-delivery limit remains separate: delivering again in the same run after its PR merged can exclude the earlier config change from the run diff and make a multi-server install plan refuse ([wicked-core#2131](https://github.com/mikeparcewski/wicked-core/issues/2131), W8). This Garden release does not fix it. Use an explicit server directory and inspect the proposed installation. The separate Core correction is not included in this release.
- The source change's independent QE run was inconclusive because the test daemon could not bind a socket on that seat. Approval of that gate was an automation-lane decision, not successful independent execution or human acceptance. Final release-package and live MCP workflow replay remain unverified (W UNVERIFIED for this coverage gap).

### Retained integration limits (baseline from 12.74.0)

- Setup's repository-learning presence check (#1670) does not validate skill contents or execute learning. Native Windows/PowerShell execution remains unverified; the existing Windows churn-sampling fallback still uses Unix shell syntax (W6). Use a supported shell or follow the documented repository inspection steps manually.
- Requirements scoping (#1674) matches code names and file-basename words, not semantic intent or exact paths. JavaScript cross-file import/reach coverage is unchanged, and the registration scanner remains TS/TSX-specific (W UNVERIFIED). Inspect the preview's selected definitions and use more specific names. An unmatched name next to a matched COBOL program can still be omitted without a question (W6); check the requested names against the preview.
- Same-stem JavaScript-family identity correction is delivered by Estate 0.39.2, not by this Garden package ([wicked-estate#707](https://github.com/mikeparcewski/wicked-estate/issues/707), W10 on the older Estate). Install the companion Estate release and re-index before relying on distinct same-stem definitions. The Estate release notes retain its annotation/import limitations; Garden's version change does not remove them.

## [12.74.0] — 2026-12-06

### Fixed

- Setup recommends the bundled `wicked-garden-repo-learn` skill from an onboarded repository instead of the archived peer installation. The presence check for this optional step uses the installed launcher, falls back to the harness skill list, and reports unverified availability when neither can be inspected (#1670).
- Requirements previews derive JavaScript and TypeScript selections from named intent when no explicit phrases are provided, and accept the existing JS-family extensions. Whole names match before narrow request wording is removed, keeping names such as readFile specific. Matching JS/TS clauses can accompany COBOL programs; explicit phrases and pure COBOL outputs keep their behavior (#1674).
- Unmatched names in JS/TS-only previews produce questions before Start. The existing refusal to start an empty scope remains in place (#1674).

### Known limits

- The presence check does not run repository learning or validate skill contents. Native Windows and PowerShell execution remain unverified; the existing Windows churn-sampling fallback still uses Unix shell syntax.
- In a COBOL request, an unmatched name beside a matched program can still be dropped without a question.
- Same-stem JS-family files in one directory can share one Estate symbol ID, so a node-based preview exposes only one representative definition (mikeparcewski/wicked-estate#707).

## [12.73.0] — 2026-12-06

Cut d48a70f5, carrying two correction PRs since 12.72.0: #1666 and #1669.

### Fixed

- Python field renames (#1665; PR #1666): annotation/type strings and ordinary string values such as `"job.status"` remain unchanged. Preserved runtime dotted strings receive a warning naming the file and line for manual review. Actual contiguous `.field` accesses remain eligible under the existing declaration-scope rules; spaced and continued forms retain their named refusals. Dotted references in selected comments and actual class/method docstrings continue to update alongside code, including when a longer replacement name shares the line with another edit. A `#` inside a string stays string text.
- Python nested docstrings (#1668; PR #1669): selected helper functions nested inside methods and methods defined inside class-body conditionals update their dotted field references with the declaration and code accesses, in both sync and async forms. They no longer retain the old name with a preserved-string warning. Nested classes outside the selected scope keep their own declarations, docstrings and field reads unchanged; module/free-function docstrings outside classes and ordinary runtime strings retain their preservation and warning behavior.

### Known limits

- Preserved runtime dotted strings still need manual review: a warning does not prove that a string is unrelated to the renamed field. This release adds no runtime-string rewriting, receiver type inference, dynamic-name resolution or assignment-alias tracking.
- Rename coverage still uses graph links, names and declaration lines. Uncovered related reads refuse; uncertain unlinked reads and spelling/accessor variants can need manual review. Required or related Python must parse on the current runtime. Stale, ambiguous or unsupported stored declarations require a supported target or a refreshed graph. Unscannable unrelated paths receive named warnings; required paths remain strict.
- The exception for unrelated classes remains limited to planned Python files and plain methods using their own stable receiver. Inheritance, decorators, nested scopes, captured receivers and uncertain bindings can still cause refusal. Runtime keys belonging to other mappings, uncertain unpacking and rebound type names retain conservative checks; wildcard typing imports, assignment aliases, custom wrappers and dynamically computed names remain unresolved.
- Keep the checkout stable; concurrent filesystem replacement is outside the analysis. The same-file container-seat variant remains unverified. The existing container-seat path still requires wicked-crew 0.26.0 and wicked-estate 0.39.0 on the daemon.

## [12.72.0] — 2026-12-06

Train 28 cut 5c82cf40, carrying 3 PRs since 12.71.0: #1659, #1660, #1662.

### Fixed

- Field renames (#1658; PR #1660): a rename checks for uncovered reads of the old field in related code and refuses when it finds them. It reports uncertain matches elsewhere by file and line and leaves no applicable partial patches after a refusal. A refused rerun also invalidates older saved output. Unrelated same-named fields and unrelated paths that cannot be scanned produce warnings instead of blocking an otherwise covered rename.
- Python declaration scope (#1661; PR #1662): class-targeted field renames keep unrelated and nested classes unchanged, and indexed callers use their own declaration scope. Stored declaration names and start boundaries are checked; stale, ambiguous or unsupported identities are reported. When different stored paths name the same file, applying saved patches preserves all caller edits.
- Python static-access coverage (#1661; PR #1662): the proposed result is checked for uncovered attributes and supported literal subscripts, mapping methods and membership, mapping patterns, reflection calls and operator getters. Literal argument unpacking and expression-free f-strings are handled without evaluating code. An uncovered related read causes a named refusal with zero patches. Annotation-position and recognized typing/builtin generic subscripts are excluded from mapping-read checks. Plain annotation literal names, such as `Literal["status"]`, stay unchanged; runtime static-key reads on the same line remain checked. Dotted strings naming the field can still be rewritten silently; see #1665 under Known limits. Python literal names match the requested spelling and its actual snake_case spelling case-sensitively.

### CI

- The PR selftest uses the corrected S04 harness, restoring a passing mixed-roster bug-run check and a SUCCESS advisory verdict (garden PR #1659; wicked-ci PR #101).

### Known limits

- Python dotted strings ([#1665](https://github.com/mikeparcewski/wicked-garden/issues/1665); W10, filed and counted): renaming `status` can still change text such as `"job.status"` in string values, including inside `Literal` annotations and their values, without a warning. Review these strings before applying a rename. The pending correction in PR #1666 is not included in 12.72.0.
- Patch rename coverage (#1658, #1661):
  - Coverage uses graph links and names, not complete type inference. Review warnings before applying; unlinked reads, spelling or accessor variants, comments, strings, and undecodable text can still need manual review.
  - Unscannable unrelated paths are skipped with named warnings. The source, planned files, and proposed edits remain strict: the same conditions on required paths refuse the rename.
  - Keep the checkout stable. Concurrent filesystem replacement is outside the analysis.
- Python scope and static accesses (#1661):
  - The exception for reads in unrelated classes applies only to planned Python files and plain methods reading their own stable receiver. Inheritance, decorators, nested scopes, captured receivers, or uncertain bindings can still cause refusal.
  - Every required or related Python file must parse on the current runtime, including file/module targets and Python related to a non-Python rename. Other unparseable Python receives a named not-scanned warning. Unsupported stored symbol kinds require a supported target or a refreshed graph.
  - Runtime literal keys belonging to another mapping and uncertain unpacked calls can still require manual work. Outside annotations, rebound type names retain conservative checks; wildcard typing imports and assignment aliases are not resolved. Custom access wrappers and dynamically computed names are outside this syntax analysis.
  - The new same-file class case has host CLI coverage; its container-seat variant remains unverified.

## [12.71.0] — 2026-12-05

Release on the train-27 cut 6decf112, carrying 2 PRs since 12.70.0: #1650, #1655. Minor, not patch: #1655 lets `patch.py`
generate patches on a container seat, which it refused before. It needs wicked-crew 0.26.0 (the broker relays `ExportScope`)
and wicked-estate 0.39.0 (the tool) on the daemon; an older estate lacks the tool, and the seat path then refuses (exit 3, nothing generated), as it does for any
estate error. #1650 updates
the GitHub Actions pins only.

### Added

- Patch on a container seat (#1652): `patch.py` `plan`, `add-field`, `rename` and `remove` with no `--db`, on a seat with `WICKED_ESTATE_BROKER` set, read exactly their own scope through crew's broker (estate's `ExportScope`), checked against the tree's HEAD. They produce the patches the host path produces from the whole store. A stale, re-indexing, oversized, redacted or relay-altered scope, a dirty tree, or a run from outside the repo root prints the reason, exits 3 and generates nothing. `estate_db.py` on a container seat now names this path instead of a hand edit. The host path is unchanged.

### Fixed

- Patch apply (#1654): every replaced range is checked against the text the patch was made from, in memory, before any file is written. A replaced range that no longer holds that text (its file changed there, or its lines moved, between generate and apply) refuses the whole set with the file and lines named, and nothing is written; before, the edit landed on whatever lines then sat at those numbers. A change elsewhere in a file does not stop the apply. The same edit proposed by two symbols is made once.

## [12.70.0] — 2026-11-30

Release on the train-22 cut ed9eec99, carrying 5 PRs since 12.69.3: #1640, #1641, #1643, #1644, #1646. Minor, not patch: #1641 adds the vendored working agreement to governed units and #1640 removes a hook message. The #1641 entry was already under [Unreleased]; the others were written from each PR's description (#1644 changes only the site, so it has no entry).

### Added

- Governed worker: every governed unit now follows the shared working agreement (wicked-pact v0.1.0), vendored byte for byte at `skills/governed-worker/vendor/wicked-pact/` so it rides the crew snapshot and every skills-only install. The skill keeps only the governed-run rules; a governed unit does not run the agreement's own check, because the run's evaluator is that independent reviewer. `scripts/ci/sync_pact.py <tag>` re-vendors a release, and CI runs `sync_pact.py --check` against the pinned tag. The rule provenance table moved to the skill's `refs/provenance.md` (#1641).

### Changed

- Agent instructions: the repo's root `AGENTS.md` is its one agent-instruction file (the guidance that lived in `.claude/CLAUDE.md` moved there); a root `CLAUDE.md` holds the single line `@AGENTS.md` so Claude Code loads it, and `.claude/CLAUDE.md` keeps only the Claude-Code-only notes (#1640).

### Removed

- Hooks: the post-tool message "[Sync] AGENTS.md was updated but CLAUDE.md does not exist yet. Create CLAUDE.md ..." and its once-per-session latch. Older session state files still load (#1640).

### Fixed

- Setup: step 6.5 is now `wicked-garden run scripts/setup/onboarding.py inject-hint`. When a project keeps its instructions in `AGENTS.md` and has no root `CLAUDE.md`, the `.claude/CLAUDE.md` it creates (or one an earlier setup created) starts with an import of `../AGENTS.md`, so Claude Code still loads the project's `AGENTS.md`. A user's own CLAUDE.md only gets the hint appended, as before; existing bytes, mode and symlinks are kept. A file holding only the `# Project Instructions` header takes two runs (W2) (garden#1642, #1643).
- Domain: a run retires only the records of the code it covered (or of targets its own scope's last run listed). A second scoped run over other programs no longer takes the first scope's statements, targets, rule groups and follow-ups out of the repo's model. On a store written before this change, the first run still retires every record tied to a target it did not write, as before (a scope follow-up with no target only when the run covers its file); from then on each scope's records are kept. Coverage is per file, so two scopes that map different functions of one large file still retire each other's records (garden#1645, #1646).

## [12.69.3] — 2026-11-28

Release on the train-19 cut fce411a3, carrying 6 PRs since 12.69.2: #1627, #1628, #1630, #1634, #1636, #1637. The entries were written from each PR's changelog entry (from the PR description where it had none).

### Fixed

- Domain extraction: a store an earlier pipeline version stated is stated again after the store, and the store takes all of it or none of it. A refused set is not tried again until the version moves; rulings and Checked statements are never lost (garden#1613, #1627).
- Domain extraction: a change to the host prose code that alters what the prose says moves the prose version, so a group the old code wrote is reported as made by an earlier version (garden#1625, #1628).
- Domain prose: the writer files key moves before a read or write, report lines with their counters, the message chosen from a CICS or file response code, and COMMAREA copies as housekeeping; only the message telling the user an entered value is invalid stays business (garden#1623, #1630).
- Domain prose: the M4 check passes a hyphen-marked part of a cited name ("the `-N` value"), so a sentence citing a family of fields is no longer withheld (garden#1631, #1634).
- Domain prose: a lookup whose not-found branch chooses a business fallback (for example a default group) is business; a plain keyed read and its found/not-found flags stay housekeeping (garden#1633, #1636).
- Domain prose: the writer prompt now carries the checker's guard policy and asks the writer to keep the guards a business sentence needs, so fewer sentences are withheld for stating an effect under fewer conditions than the code; some are still withheld (garden#1632, #1637).

## [12.69.2] — 2026-11-27

Release on the train-18 cut 3a7d52ef, carrying 10 PRs since 12.69.1: #1605, #1608, #1611, #1612, #1615, #1619, #1620, #1622, #1621, #1624. The entries were written from each PR's changelog entry.

### Fixed

- Domain prose: each detail sentence carries its own kind, and the host files housekeeping details (file status, error text, screen, messaging and job mechanics) under the area's housekeeping group, so business rules read as business (garden#1599, #1608).
- Domain: every stored target and rule group records the version of the frozen prompts and cards that made it. A run over a store made by an earlier version reports how many ("N targets were stated by an earlier pipeline version"; `earlier_pipeline` in the summary), and a fresh store states them with the current version (garden#1601, #1611).
- Domain: a statement's text names each copybook field it uses with the line that declares it, as the host resolved it, in one "Uses:" row under "Runs:". An 88-level name is cited at its own line (garden#1604, #1612).
- Domain prose: every business sentence cites only business statements. A routine that only reads (or writes values set elsewhere) and handles its status is housekeeping, cited through the statement that performs it; a detail mixing a business step with its mechanics is split; and a repair cannot add a housekeeping-only statement to a business sentence. So the Requirements tab no longer lists those routines (garden#1545, #1607, #1615).
- Domain prose: a statement a repair drops, and no other sentence cites, stays in its group as a withheld record, and the run's "statements in no group" reports the final state (garden#1618, #1619).
- Domain run: a retry after a failed attempt reuses that attempt's writer answers (byte-identical prompts for the same scope) instead of reading every chunk again, and asks the checker again; the log says how many (garden#1614, #1620).
- Domain prose: the prose writer files a clock-only reply, how a message is assembled and the order of performed routines as housekeeping (garden#1616, #1622).
- Domain run: a checker pass in which no call answered is sent once more after 30 s; if it is still silent, the stop names the exit codes and the client's last error (garden#1617, #1621).
- Domain run: a host-check change that alters what is stated moves the stating version (`store.HOST`), so a store stated by the old checks is reported as made by an earlier pipeline version (garden#1610, #1624).

### CI

- The selftest pins wicked-ci main aea26cb9, so U04/U06 answer the stand-in choice (wicked-ci#97, #1605).

## [12.69.1] - 2026-11-27

Release on the train-17 cut 177d1fa5, carrying 3 PRs since 12.69.0: #1596, #1598, #1603. The entries were written from each PR's changelog entry (the PR title where it had none).

### Changed

- **domain extraction**: record updates and stubs are stated as rules, including a posting paragraph that only performs its writes. A statement can carry concerns (a branch that cannot run, an amount counted twice, a stub), which the checker checks and the Follow-ups list raises. A statement records the copybook line of the fields it uses, and is revalidated when that copybook changes (wicked-garden#1548, #1603).
- **The self-test pins wicked-ci 3ca93005** (wicked-ci#91, #1598): the advisory S04 no longer fails a valid stand-in choice whose only unfillable rows are conditional.

### Fixed

- G-HYG: self_check never passes an unread file, install names the one-file gap, and conformance presses Enter (garden#1588, #1581, #1591; #1596).

## [12.69.0] - 2026-11-26

Release on the train-16 cut 35db0314, carrying 5 PRs since 12.68.8: #1578, #1579, #1592, #1594, #1593. The entries were written from each PR's changelog entry (the PR title and body where it had none).

### Added

- A later "Map the domain" run applies what a person ruled on the model view. A confirmed statement is carried as it stands and never checked again. A rejected one goes back to the writer with the person's note. A target confirmed as making no business decision is not asked about again. A ruling that no longer matches the code is not applied, and the progress line counts it (J6 G7). (#1579)

### Removed

- **domain:** the page-by-page extract loop and the three workers that steered it (`domain-extractor`, `domain-coverage`, `domain-modeler`) are deleted. The v3 domain run (`scripts/domain/run.py`, crew's two-step `domain-extraction` job) replaced them, and the domain skill says how to run it, what its two steps do and what the model holds. The vendored schema bundle is 1.4.0 (domain model 1.2.0), and `validate_domain_model.py` reads the 1.2.0 keywords (`allOf`, `anyOf`, draft-07 `dependencies`, `maxLength`) (J6 G5). (#1578)

### Fixed

- The editor-plugin builder's pack check runs in a seat. The editor-scaffold skill, its pack READMEs, the inspector pack's README and the scaffold's "check" next step now name `wicked-garden run scripts/pack/check.py <dir>`. The SessionStart peer-floor note names `wicked-garden run scripts/_pack_registry.py floors`. A seat's `wicked-garden` is the launcher, which refused `pack` with "unknown verb", so the worker's own manifest check never ran (garden#1589). (#1592)
- **domain:** each follow-up's "What to check" says one thing per sentence. A checker's reason and the repair's errors now end in a full stop before "Reached from N sites", so they no longer run together (wicked-core#1955). (#1594)
- **mem / governed-worker:** a learning a person approved comes back in a later chat. The mem skill's `recall` action and the floor's estate read (A7) now run `estate_memory.py sources`. It returns approved memories and approved knowledge notes, each labelled with its store, so a seat no longer misses an approved note or proposes it again. The bare `recall` script verb stays memory-only (garden#1587). (#1593)

## [12.68.8] - 2026-11-26

Patch release on the train-15 cut 4405ea58, carrying 3 PRs since 12.68.7: #1585, #1586, #1583.

### Fixed

- **Editor install:** crew's `skillsError`, or a withdrawal that failed, now reports a partial install instead of ok (#1576). (#1585)

### Changed

- CI re-pins the selftest to wicked-ci main after wicked-ci #86 and #88 (the stand-in seam). (#1586)
- Tests: garden's search and blast paths read a store written by estate's codegraph (wicked-estate#595). (#1583)

## [12.68.7] - 2026-11-25

Patch release on the train-14 cut 66cc453f, carrying 20 PRs since 12.68.6: #1555, #1401, #1402, #1403, #1404, #1418, #1410, #1367, #1556, #1561, #1570, #1572, #1557, #1562, #1565, #1566, #1573, #1574, #1575, #1582.

Known limitation (domain mapping accuracy): unchanged from 12.68.6. `/analyze domain` keeps its current mapping loop; the J6 v3 modules in this release (#1557, #1575) are additive and not called yet.

### Added

- **codemod-first:** a new `wicked-garden-codemod-first` skill sends upgrade and modernization work through a mechanical transform before any hand edit. You count the sites, check for a recipe, try a codemod, name the gate, and hand-edit only the residue. The decision is recorded as one `mechanical-first:` block, or a one-line written rejection; `scripts/engineering/mechanical_first.py check` validates it. The `migrate`, `modernize` and upgrade-shaped `build` playbooks, and the governed-worker floor (C9), call it (#1334).
- The TypeScript template moves to OpenTelemetry JS 3.0 (#1404)
- **Editor install:** an editor pack that also ships skills or a block installs through one consent. The plan lists each skill (installed as `wicked-garden-<dir>`) and each block with its preset's phases, and binds their files to the approved choice. The install stages them and hands crew the approved lists. This needs a crew with wicked-crew#1703. The `acme-terms` sample's block now names a catalog phase. (#1570)
- J6 v3 modules — scope, check, prose, store and domain-run (train 14, G1-G4) (#1557)
- **mcp-scaffold:** `scaffold.py --rest` adds an optional REST API to the TypeScript MCP server. Every tool is also `POST /api/tools/<name>`, and an OpenAPI 3.1 document is served at `GET /api/openapi.json`. Both come from the same tool definitions and sit behind the same bearer, with the same results, logs, metrics and rate limit as the MCP call. MCP-only over stdio stays the default, and a REST-enabled server still installs for MCP clients (#1339). (#1566)

### Changed

- Measure stage-held boxes after the arrival entrance settles (CopyChip, QeWall flakes) (#1555)
- Python 3.15 in requires-python (<3.16), with cp315 wheels in the lock (#1401)
- Run the test suite and the site e2e on Node 26 (#1402)
- @types/node 26 in site/ (dev) (#1403)
- Update dependency motion to v14.14.0 (#1418)
- Update astro monorepo to v7.1.9 (#1410)
- Update dependency wicked-ledger to v0.6.1 (#1367)
- Scripts and speaker notes in a person's voice, not a machine's (#1571) (#1572)
- Index test folder names and event ids instead of salted hash() (#1573)

### Fixed

- **An editor install crew finished only in part no longer prints ok (#1576).** crew answers 200 `installed: true` and names what it could not finish: `skillsError` (the pack's skills were not written or published) or `withdrawn.error` (an update could not switch off or delete what it dropped). `scripts/editor/install.py` kept only `granted`/`grantError` and `conformance`, so the CLI printed `"ok": true`. It now prints crew's `skills`, `presets`, `skillsError` and `withdrawn`, and a part crew could not finish makes the result `"ok": false, "outcome": "partial"` with crew's reason, exit 1. The editors stay installed and recorded. A `grantError` is printed and stays ok, as before.
- **The setup gate blocks on a python3-only host (#1580).** The UserPromptSubmit setup gate exited 2, but hooks.json runs `python3 … || python … || py -3 …`, so the non-zero exit ran the missing `python` and `py` and the hook ended with 127, a non-blocking error: the prompt went through and every prompt printed `command not found` twice. The gate now prints `{"decision": "block", "reason": …}` and exits 0, the way the other hooks signal, so no fallback runs. `tests/hooks/test_setup_gate_python_chain_1580.py` runs the hooks.json command under `sh` with a PATH that holds only `python3`.
- One plain reason per skipped CLI, with a remedy the card allows (#1543) (#1556)
- **draft:** the claims scan refuses a citation whose line does not state the figure it cites (with its unit). A line citation on an ancestor is range-checked, and it must state the figures it alone covers (#1551). (#1561)
- **Install:** Claude Code users add garden's published catalog (`.claude-plugin/release-marketplace.json`, by URL), which installs the release tag (`v<version>`): the same skill text npm ships for that version. A local checkout added as a marketplace installs its own tree (#1413). (#1562)
- Follow-ups to garden#1570: linked skills_dir, crew skill-name charset, unknown register outcome, sample names (#1574)
- Domain-run reads core's scope and calls through the engine's own wicked-core (J6 G6) (#1575)

## [12.68.6] - 2026-11-24

Patch release on the train-13 cut 6461c352, carrying 16 PRs since 12.68.5: #1522, #1523, #1524, #1525, #1509, #1527, #1528, #1468, #1529, #1534, #1538, #1539, #1541, #1542, #1550, #1552.

Known limitation (domain mapping accuracy): `/analyze domain` keeps its current mapping loop. On the train-12 certification an independent codex judge read 30 of its statements against the CardDemo source: 21 accurate, 9 overreached (the statement claims more than the code shows, most often by dropping a guarding condition; #1544) and 0 wrong. Its coverage figure (80.6% on CardDemo) counts the behaviours that were given a statement, not whether each statement is accurate. A redesigned mapping, measured at 2 of 30 overreached on the same judge, replaces this loop in a later release.

### Changed

- Domain extract-apply writes a page's rules, findings and business-domain picks in one `wicked-estate write-batch` (one lock, one transaction, one event) instead of one process per write. It needs wicked-estate 0.35.9 or later (#1453). (#1509)
- Removed: The syntactic SymbolId guard in the domain estate client: estate refuses an id that is not a node (#1470). (#1509)
- Update dependency astro to v7.4.7 [security] (#1468)

### Fixed

- Skill descriptions are length-checked on the value the publish parses (#1522)
- Plugin-root data paths name the launcher that resolves them (#1523)
- Leak scan tokenizes CSS content; subject self-check is prose; keep_check --allow-file (#1524)
- The report floor reads links with a CommonMark parser, not patterns (#1525)
- Start the fixture on the port the engine's jail opens (core#1297) (#1527)
- No graph on a container seat hands the relayed read; re-vendor schema bundle 1.3.2 (#1526, #1511) (#1528)
- Domain extraction asks the run's unresolved placeholders again instead of saying "nothing left to map"; a request never takes a unit off the page (#1533) (#1534)
- build-guide catches up with core's floor schema: parser.count, the complete probe, bound {q} (#1529)
- A re-asked placeholder can resolve, and the card recommends asking again while that moves the share (#1538)
- A later page may add a business area the stored catalog lacks, so a forced pick can be fixed within the rework cap (#1539)
- The MCP install plan opens with no wicked-installer on PATH; install roots follow WICKED_HOME (#1541)
- Process rules are reported, never a Critical; STACK-CHECK line has both halves (core#1316) (#1542)
- Claims scan keeps data-source citations inside their --repo folder (#1550)
- A coverage send-back can restate a unit an earlier page framed (#1552)

## [12.68.5] - 2026-11-22

Patch release on the train-11 cut d093a838, carrying 13 PRs since 12.68.4: #1500, #1501, #1505, #1506, #1507, #1508, #1510, #1512, #1515, #1516, #1517, #1518, #1520.

### Added

- pack check: spec-2 editors may declare `description` and `visuals` (icon, color, preview, live), checked the way crew reads them. A malformed value is a PK089 warning, never a refusal, and `editor install` stages the declared images. (#1357) (#1515)
- The `acme-terms` sample pack has a real editor (reads, lists banned-term hits, contributes checks, points, replaces in one version) that passes every conformance case, and `docs/extending.md` has an authoring guide that walks it. Crew's install of a pack with skills or blocks is tracked in wicked-crew#1703. (#1338) (#1515)
- **Editor install:** the dry-run plan names what each editor and run plugin asks to do (`asks`), so the install consent can show it (wicked-crew#1424). (#1517)

### Changed

- Editor conformance case 7: click data-wicked-reveal toggles first (refs studio#1214). (#1500)

### Fixed

- editor-scaffold: the template's `host.hello` handshake now requires `e.source === parent` and protocol `v === 1`, so a scaffolded editor passes its own security review (#1354). (#1501)
- **demo:** the storyline check refuses `"in": "content"` on a page app whose probe found no frame inside the page, naming the field and saying to drop `"in"`, instead of the take failing `app_not_ready` after a 60 s wait. The probe verdict now carries `frames` for a page app. (#1463) (#1505)
- **Editor conformance (case 18):** an editor that renders the artifact in a nested sandboxed frame now passes "shows the content it is handed". The case reads the editor frame and its visible nested frames (3 deep, 16 frames at most) and records each frame it did not read and why. A protocol-2 editor is judged on its full surface (its card when it declares no full), not the settings-only options instance. (#1504) (#1506)
- **Business domains: a bad evidence row drops that row, not the catalog; backfill finishes on assignment-only pages; extraction frames only what the requirements share counts (#1453, #1447, #1450, #1454).** (#1507)
  - A business-domain evidence item the code does not show is dropped and reported. The catalog is refused only below 3 domains, and `--check-rules` names the bad item on the page.
  - At the target, requirements without a domain get assignment-only pages. The first catalog is stored exclusively.
  - Refresh and the assign backfill skip units core leaves out: test dirs, e2e test dirs, and estate `stub`/`data`/`test_support` units.
  - `extract-apply` takes the extract seat from the engine's `WICKED_UPSTREAM_AGENTS` once core sets it (#1364).
- Changed: on a domain-extraction page with nothing to extract, the extractor writes an empty rules file instead of none, which the engine now requires from every page (wicked-core#1232). (#1508)
- **mem**: a governed run with no project now uses the run's project, else the checkout's own name, else none. Before, it filed and recalled memories under the directory above the checkout (`repos`) (#1373). A no-repo run's default recall scope is its run project (#1336). `ingest` accepts `{"title", "path"}` for binary documents, which estate converts, and reports estate's refusal reason. mem-ingest uses vision for images only (#1462). (#1510)
- editor conformance: the runner serves the candidate exactly as crew serves a third-party editor (the WebRTC prelude, hash-only plus inline-only script policies, no URL frames, at most 200 inline scripts), and any script the browser refuses fails case 9 (r1 for a run plugin). Cases 10 and 11 measure from a CDP isolated world, so an editor cannot answer them by replacing DOM functions. (#1384, #1420) (#1512)
- A seat's jam says it is one model's view; the pointer label avoids app text (#1513, #1514). (#1516)
- **Editor install:** a permission the install itself grants (such as `mcp.session`) is listed as the grant it is, not among the permissions you allow later in Plugins (wicked-crew#1424). (#1518)
- **mem:** a no-project run's memory proposal, made from the run's worktree, names the repository in `facets.project` and `facets.repo` instead of the run id. On the k8s floor the worktree's `.git` is a plain directory, so the worktree now resolves to its repository by the engine's `wicked-worktrees/<run id>` layout (#1519). (#1520)

## [12.68.4] - 2026-11-20

Patch release on main 27a4ff62, carrying 13 PRs since 12.68.3: #1474, #1481, #1483, #1484, #1486, #1489, #1490, #1491, #1494, #1495, #1496, #1498, #1499. The estate shim now refuses a graph read with nothing behind it and tells a failure from an empty answer (#1481, #1483, #1491, #1494), which 12.68.3 does not have.

### Changed

- **CI: the selftest pin moves to wicked-ci 3bd45ae (the advisory verdict now concludes, wicked-ci#76/#81).** The selftest job grants `checks: write` so the called workflow can publish its verdict check run; the advisory job still never blocks a merge.

### Fixed

- **Demo review sheets include mid-chapter holds (garden#1464).** Contact sheets can sample the longest freeze midpoints alongside regular timestamps, and the recorder writes `review/survey.png` with both. Missing ffmpeg or ffprobe reports `COULD-NOT-RUN`; a review that cannot generate a needed sheet never passes.

- **Estate relay failures report unavailability and keep diagnostics per thread (garden#1492, #1493).** Unreachable relays make Python `search` / `context` raise `EstateUnavailable` and their CLI actions exit 1 with the reason. Unresolved relayed targets name the run's graph answered by crew, without a local `--db` remedy. Local spawns use UTF-8 with replacement; both local transports preserve governed refusals, and failure and broker-refusal state are thread-local. Relay `call` refusals keep their exit-0 contract, and hooks remain silent and fail-open.

- **Estate shim failures stay distinguishable from empty answers (garden#1480, #1479, #1473, #1476).** Startup failures report the last stderr line, Python graph reads refuse an unpinned store at the shared RPC boundary, and `search` / `context` raise `EstateUnavailable` on failure. CLI calls report tool errors with their diagnostics and reject unknown keys with the `arguments` spelling; unresolved targets name the searched store and the index or pin remedy. Low-level Python calls remain fail-open with `last_failure()` details.

- **estate shim: team mode with no store URL refuses a graph read too (garden#1482).** #1478 left the team profile
  to estate whenever no `--db` was forwarded, so `WICKED_RUNTIME=team` with no `WICKED_STORE_URL` still answered
  `{"matches": []}`. The team exemption now needs a non-blank `WICKED_STORE_URL`; without it the read is refused like
  local mode, and the reason names both fixes (pin the graph, or set `WICKED_STORE_URL`). Team mode with a URL is
  unchanged. The search skill says so.

- **estate shim: a code-graph read with no graph behind it is refused, never answered empty (garden#1478).** With
  no graph pinned (no `--db`, no `WICKED_ESTATE_DB`, no `./.wicked-estate/graph.db`), or a pin naming a file that does
  not exist, estate's read-only MCP serves an empty store, so `search` said `{"matches": []}` and `BlastRadius` said
  0 dependents for symbols that exist. `search`, `context`, `stats` and `call` with a graph tool (SearchEntity,
  RetrieveEntity, TraverseGraph, Path, BlastRadius, FetchContent, ContextBundle, RulesInventory, rules.recall,
  RankHotspots, Communities, Lineage, SemanticSearch) now answer `{"ok": false, "reason": …}` naming the fix: pin
  `--db` to the repository's code graph (wicked-crew's `code_graph_db`). `WICKED_HOME` alone pins the memory and
  knowledge stores, not the graph. Memory and knowledge reads, `:memory:` / `scheme:` pins and calls relayed through
  crew's broker are unchanged, and so is the team profile (`WICKED_RUNTIME=team`, whose store estate names itself). A pin
  that can't be checked (an unreadable directory) is refused too, never a crash. `mode` now reports `graph` and
  `graph_refusal`. The module's Python API is not covered yet (garden#1479).
- **QE: an engine-run review never fails on a leftover manifest (garden#1469).** `qe accept --phase
  evidence` writes no `manifest.json` (the public manifest is built only by step 6, after the verdict)
  and deletes one left in the dir; inside a governed run it writes into exactly the `--resume <dir>`
  the engine hands over, deleting only a leftover of its own (no `scenario_evidence`, status missing or
  `running`, or no verdict). In an engine-run review (`WICKED_QE_REVIEW_SESSION` set) the acceptance
  reviewer no longer validates such a leftover and never goes INCONCLUSIVE because of it, and a dir
  with no `test-plan.md` is judged against the scenario's assertions, manifest or not. A manifest with
  `scenario_evidence`, or a terminal one, is still a campaign bundle with every duty.

### Merged since the last release (from each pull request's changelog entry)

- **Memory recall and sources exclude legacy working-tier session-goal captures (garden#1475, #1477).** Empty memory results explicitly report "no stored memory matches"; estate ranking/floor is a follow-up.

- docs: `docs/seat-limits.md` lists the sandbox limits a governed seat should expect, per role, and rule A7 points at it (#1488).

- Editor conformance case 7 now types into and blurs a `data-wicked-save` input, textarea or contenteditable and expects exactly one write; a marked button is still clicked.

- **A studio chat answer carries no notes about the seat itself (#1406, #1484).** Rule A9 of the governed worker now also rules out which skills it loaded or did not re-invoke, how a result reached it, and what its instructions describe; the one-line 'what could not be checked' stays. Governed units keep their output contract.

- **The prompt hook no longer saves a session's first two prompts as active memory (#1485, #1486).** `_capture_session_goal` is deleted: those captures bypassed the approve queue and filled recall with raw task text. Existing captures are not erased here.

- **Rule A7 no longer asks seats to propose sandbox facts or run verdicts (#1487, #1489).** A7 now asks for a check of this repository that failed on the repository's own setup, a trap in the repository's own tools, or an operator rule that holds beyond the run; a limit of the seat's own sandbox and a verdict on this run are listed under 'Not a memory'.

## [12.68.3] - 2026-11-14

Patch (#1467): the domain extraction client accepts every ADR-002 SymbolId wicked-estate emits (local, file,
synthetic, global), so ids such as `db2 synthetic CARDDEMO.AUTHFRDS:` are written instead of refused, and still
refuses bare names and malformed ids before any CLI call. crew's garden floor stays 12.68.0.

### Fixed

- **Domain extraction accepts estate SymbolIds and rejects malformed ids (#1465).** The client's guard checks the four ADR-002 forms (local, file, synthetic, global), including non-empty local file/id components and complete global descriptors, so `db2 synthetic CARDDEMO.AUTHFRDS:` and similar ids are written instead of refused. The four ADR-002 forms are treated as alternatives, so a Global id whose scheme or package manager looks like another form's marker (`file . . . src/main/run().`, `scip-x local pkg 1.0 a/b().`) is accepted, and a Local id whose id part ends in a `#` sigil (`ts-ruby local lib/account.rb#save#`) is accepted by trying every `#` split. Bare names and malformed ids are refused before any CLI call, with a message that says it would be a silent no-op. The mock client shares the one check.

## [12.68.2] - 2026-11-12

Test-suite fix (#1460): the default suite installs nothing from the network. The only shipped change is internal:
`scripts/loom/compose.py` and `scripts/loom/gate.py` resolve their default command runner when called rather than when
defined, so tests can stub it. Commands, arguments and output are unchanged.

### Fixed

- **The default test suite no longer installs from the network (#1457).** Loom compose/doctor tests use stubbed runners and probes, and phase-manager tests disable the external bus fallback. A POSIX-only recording guard refuses npm/npx/pip/pip3 calls outside a short allow-list of read-only/local forms and fails the session on recorded refusals. The guard is off on Windows and with `WICKED_GARDEN_E2E_NPM=1`.

## [12.68.1] - 2026-11-12

Test-suite fix only (#1458): the build-guide and walkthrough tests run offline and without `.git`. No skill, hook,
script or agent changed; the published plugin behaves as 12.68.0.

### Fixed

- **The build-guide pytest tests no longer need pip or the network, and the tests that need git metadata skip without `.git` (wicked-garden#1445).** The `pytest-junit` test guide checks `python3 -c "import pytest"` instead of `pip install pytest`; the shipped `pytest-short-summary` seed is unchanged (it still installs pytest for the repos it ships to), and the tests that rehearse it use a copy whose install step is that same import check. Those rehearsals need pytest >= 9 (the seed's `--force-short-summary`; pytest 8 exits 4), so they skip with that reason on an older pytest. `test_every_run_and_verdict_garden_writes_carries_the_stamp`, `test_repo_not_modified_by_walkthrough_run`, `test_the_live_tree_is_clean` and `test_there_is_no_env_switch_that_lifts_the_guard` skip with a reason when the checkout has no `.git`; the last also fails now when `git grep` itself errors instead of passing vacuously. The walkthrough tests' `wicked-ledger` install is now opt-in (`WICKED_GARDEN_E2E_NPM=1`) and skips on a timeout, so neither the build-guide nor the walkthrough tests install from the network by default.

## [12.68.0] - 2026-11-12

Governed seats pull steering rules instead of having them pushed (#1455). Minor: governed-worker E7 changes how an
evaluator reads a rule. **Pairs with wicked-crew 0.18.11**, the first crew whose broker answers `rules.recall` from
the run's judged rule set; an older crew's broker answers it from the run's code graph, which holds no steering
rules, so E7 records each rule as `UNASSESSED`. crew 0.18.11 requires this garden.

### Changed

- **Evaluators pull each steering rule's statement before judging it.** wicked-crew's run brief now names the rules
  in force by id, severity and a short one-liner, with the command that reads the whole statement (wicked-crew,
  ctx-pull). governed-worker E7 spells that command
  (`wicked-garden run scripts/_estate_client.py --readonly call '{"tool":"rules.recall","arguments":{"ids":["<id>"]}}'`)
  and says a rule whose statement cannot be read is `RULE <id>: UNASSESSED`, never N/A or KEPT, and never guessed from
  its id.

### Fixed

- **`rules.recall` in a governed unit reads the rules the run is judged on.** The estate shim sends it to crew's
  broker on every governed seat, host seats included, as it does the knowledge reads: crew answers the rules in force
  for the run's project, the set its rule judge reads. A host seat used to ask its pinned store, the run's code graph,
  which holds no steering rules, so a seat could not read a rule it was asked to check. Without the broker channel the
  call answers nothing and says why; it is never answered from the local store.

## [12.67.0] — 2026-11-11

Minor: requirements carry a business domain proposed from code evidence; the rule extractor states what the code
does; a governed builder records its stack check on one citable line. The `business_domain` annotation is read into
`requirement.business_domain` by wicked-core-ts 0.15.39 or later (wicked-core#1425); an older core ignores it.

### Added

- **Requirements get a business domain, not just a directory.** A requirement's domain was its package directory,
  which fit a product owner's view on 57% of the rows measured on AutoGPT. Now the first page of a domain-extraction
  run proposes the repository's business domains (3 to 9 areas named for what the code does for its users, each with
  a one-line purpose and the entry points, routes, CLI verbs or public-API nouns that show it), and every rule picks
  one with a confidence; requirements an earlier map resolved are assigned on the next page. `extract-apply` refuses a
  catalog whose evidence is not a tracked file or a symbol in the code graph, a domain named after a directory, a
  second catalog for the same repository, picks outside the catalog and assignments to anything but a resolved
  requirement. It stores the catalog beside the code graph and writes each pick as a `business_domain` annotation,
  which wicked-core's `domain-graph` reads into `requirement.business_domain`. Requirement keys do not change. The
  `domain-modeler` skill says how to propose and assign, and the extractor's seat text and rule-model prompt carry the
  domain list. The vendored domain-model schema is re-synced to bundle 1.3.1 (the two new optional fields).

### Fixed

- **A governed builder writes its stack check on one line the rule judge can cite (wicked-core#1381).** The
  governed-worker floor's C8 now asks a code-writing step for one exact output line, `STACK-CHECK: looked at <docs
  or source> :: offers <what it provides for this job, or nothing this change needs>`, and the output contract
  names it. E5 asks an evaluator of code to record its own check the same way, because wicked-core's POL-2101
  record clause now accepts the reviewer's recorded check when the creator's output has none. Before this, a builder
  did the check and wrote no sentence a judge could cite, so POL-2101 broke on the record alone. Tests pin the
  wording.
- **The domain rule extractor states what the code does, not what a comment says.** Both the bounded rule model's
  prompt and the `domain-extractor` seat instructions now take the statement from the unit's body (its values,
  limits, defaults and what it does with each parameter); a disagreeing comment, docstring or parameter name never
  sets it. `code_meets: false` needs a test or a caller showing the intended behaviour, never a comment alone, and an
  abstract method or stub takes an empty statement. Tests pin the wording in both texts.

## [12.66.1] — 2026-11-08

Patch: a run plugin made from the scaffold shows its whole section as soon as it opens.

### Fixed

- **A run plugin's first height reaches the host** (editor-scaffold run-plugin, CS7). The scaffold's ResizeObserver
  runs before `host.hello`, so it remembered a height it could not send, and the report right after hello looked
  unchanged and was dropped: the section stayed at its minimum until the content changed size. The scaffold now
  measures nothing before hello and reports its height right after it. A node-driven test covers the order.

## [12.66.0] — 2026-11-08

Minor: drafts that answer an RFP or rework your own documents with every statement traced to its source; third-party
run plugins in editor packs; the learn skill's report mode for sourced reports; drafts that keep process notes out
and keep your edits on a refine; editor conformance cases 7 and 18; and fixes to domain mapping and Refresh map.

### Added

- **Draft: Respond and Rework, with every statement traced to its source** (DES-CATALOG-002 CS5, garden half). Two
  new kinds for `wicked-garden-draft`. **Respond** answers an RFP, RFI or questionnaire item by item, in order, citing
  the ask and your material for each answer; an item your material does not cover says so plainly instead of being
  invented or left as a placeholder (`refs/respond.md`). **Rework** makes a new document from your source documents
  (condense, re-audience, generalize, convert, refresh) and never adds a fact (`refs/rework.md`). Eight Kind rows
  route to them, and their runs re-check every statement against the sources.
- **Third-party run plugins (`plugins[]` in `wicked-pack.json` spec 2, protocol 3; DESIGN §2.b, CONTRACT-CS7)**:
  `schemas/wicked-pack.schema.json` and `scripts/pack/check.py` validate `plugins[]` (`observe[]` `wicked.run.*`
  topic patterns, `panels[]`, `visuals`, `samples`, one id namespace with `editors[]`, `permissions` refused);
  `scripts/editor/scaffold.py --kind run-plugin` scaffolds a protocol-3 run-plugin pack; `scripts/editor/install.py
  --plan` lists each plugin's `observe` topics and reasons; `scripts/editor/conformance.py` adds `RUN_PLUGIN_CASES`
  (`r0-manifest`..`r5-hash-pinned`), `RUN_TOPICS` sample generation, pure verdict functions, and the report's
  `plugins` array; and `skills/editor-scaffold/refs/run-plugin.md` documents the run-plugin contract.

- **`wicked-garden-learn` report mode: the skill side of the `sourced-report` workflow** (DES-CATALOG-002 rev 8
  §2.d, seam CS3). Six job cards (Research, Competitive, Due diligence, Analyze documents, Critique, Estimate)
  share one read-only workflow, and a brief line (`Lens: <lens>.`) picks the report's shape from
  `skills/learn/refs/report-<lens>.md`. Report mode is learn without the walkthrough and the write-up: it reads the
  staged documents, the job's picked sources and the web, and changes nothing.
  - **The packet** (`refs/report-claims.md`): a source log `S1..Sn` (a fetched page with its URL, title and fetch
    time; a staged file with its quote and page; a repository file with its line and quote; a source call with
    the arguments to repeat it), claims `C1..Cn` that each cite source ids, the web's state, and the report.
  - **The web** is reached only through the job's crew `web` source, so each fetch time comes from that source.
    When the job did not pick the web, or it is not available, the report says so and goes on with the rest. It
    stops only when nothing is readable, and never answers from memory.
  - **Documents:** Due diligence and Analyze documents refuse without them; Critique and Estimate take them
    optionally (operator ruling 5).
  - **The fidelity check** (`refs/report-check.md`, the `fidelity` action) runs on a seat that did not gather. It
    re-checks every claim at its source, removes what does not hold, and fails the run when any claim does not
    hold, so a person sees the findings.
  - **The floor** (`scripts/learn/report_check.py`, read-only): `preflight` refuses a documents-required lens with
    no documents (exit 3). `check` fails:
    - an unsourced claim, or a source id the log does not hold;
    - a URL the log does not hold, or one not written as `<url>` or `[title](url)` (URLs are read exactly);
    - a file not staged, or a quote not in its file's text (a file resolving outside its folder is never read);
    - a web source when the web was not available;
    - a stop while something is readable;
    - a report that cites an unknown claim or leaves one uncited.

    A malformed packet gets findings or exit 2, never a traceback.

### Changed

- **The docs give the one command that installs wicked-estate** (first-run walk-through). The README and
  `docs/required-peers.md` now say `npx wicked-installer install wicked-estate`, which downloads the prebuilt,
  sha256-verified `wicked-estate` and `wicked-estate-mcp` binaries into `~/.local/bin` (macOS, glibc Linux x64/arm64,
  Windows x64; other platforms build them with cargo into `$CARGO_HOME/bin` or `~/.cargo/bin`).
- **Drafts keep process notes out of the artifact, and a refine keeps the person's own edits** (plugins-complete
  G4; DES-CHAT-ARTIFACTS-001 slices A6 and A5). Three new `wicked-garden-draft` scripts:
  - **`leak_scan.py`** (now part of `self_check.py`): fails a document that carries how it was made: inbox or
    state paths, the run's id (`--run-id`), a drafting check's verdict ("UNVERIFIED", "self-check: PASS"), bare `[S]`
    source markers, or first-person drafting narration ("I used SearchEntity…", "the brief asks…"). It reads text per
    block with inline markup joined, speaker notes, every attribute occurrence, comments and CSS `content`, and passes
    the subject's own vocabulary (a deck that explains a tool by name, a device's self-check).
  - **`notes_check.py`** (`self_check.py --notes <notes.json>`): the run's `notes.json` exists and has exactly
    `left_out`, `sources` and `assumptions`. What a draft could not confirm is listed there, never in the document;
    speaker notes are a talk track.
  - **`keep_check.py`**: `map` recomputes a document's protected edits from its version lineage (hand steps are
    diffed by `data-wid`: text, attributes, removals, additions and slide order; theme steps are skipped; a run's
    step releases only what the person let it change; undo follows the parent chain), and `check` refuses a
    revision that changed one. Entry ids carry a hash of the value, so "let this change it" releases one exact
    value. wicked-crew runs both to draw the refine card and to guard the landing.
  The skill text says the current document is data during a revise, and routes every disclosure to `notes.json`.

- **A true requirement whose code is wrong counts as a real requirement; the mismatch is a finding** (operator
  ruling 2026-11-06). A rules-file entry may carry `"code_meets": false` and a one-line `"mismatch"` (at most 300
  characters, no control characters, never starting with `-`, never the reserved `"code meets it"`). The rule
  resolves on its confidence as before, and the host writes a `code_mismatch` annotation FIRST (key
  `<rule key>:mismatch`, read back by value before the rule and the requirement are written), so a requirement
  never counts without its finding. A unit later restated as met writes `"code meets it"` over the old mismatch
  on the same key. wicked-core shows the newest non-blank one beside the requirement. An unmet rule that cannot
  say how is refused (a placeholder). The extractor prompt and the `domain-extractor` skill say: state the
  requirement the unit is meant to meet (a doc comment, a test or a caller shows it), with confidence in that
  requirement, never the bug.
- **Editor conformance checks what an editor does with the artifact it opens** (plugins-complete G9b). Two cases
  join every editor's run (and the required set wicked-crew and wicked-core check):
  - **`18-shows`**: the editor asks `artifact.read`, reads within 3 s of the handshake, a text run of the version it
    read is visible in its frame, and when another version lands it reads again and shows it (the visible checks
    must show what the new version changed). An editor that never reads what it
    opens, like the J6 Changelog entry pack, now fails.
  - **`7-edit`** (the slot reserved for "a scripted edit"): an editor that asks `artifact.write` marks its save
    control with `data-wicked-save`; with its empty text fields filled with valid values, one press lands exactly
    one version. A viewer (no `artifact.write`) passes. Both cases run on the page and deck samples; an editor of
    another kind is reported not checked.
  Both are recorded without stopping the run, so every other case still reports. The editor-scaffold skill states
  the two rules.

### Fixed

- **A run plugin made from the scaffold shows its whole Job details section** (CS7). The scaffold's card now reports
  its content height to the host, so the section is no longer cut off at the frame's minimum height.
- **The domain extractor's inherited-mismatch example no longer states a direction (e2e-1105).** It said mean
  "is too low" because `sum` skips the first element, which is wrong when that element is negative
  (mean([-2,4]) gives 2, not 1); a run's critique caught the extractor copying it. The example now says the
  numerator omits the first element, and the skill says to describe how the code departs, not which way the
  result is off.
- **The domain extractor records an inherited mismatch and edits its rules file with the file tools (e2e-1105).**
  Two misses repeated in every run:
  - The first pass missed mean's inherited mismatch: mean's own code is right, but it relies on `sum`, which skips
    the first element. The skill now says a unit whose intent is shown (by a doc comment, a test or a caller) and
    whose result is wrong because a callee departs inherits that mismatch: mark it `code_meets: false`, with a
    mismatch naming the callee. A unit whose intent is unclear still gets no mismatch.
  - The rework edited `rules.json` with an inline `python3 - <<…`, which the seat's input governance refuses. The
    skill no longer says "a helper that writes the file is fine". It says to create and change the file with the
    file write and edit tools, never an inline interpreter.
- **Re-mapping a map that is already current finishes instead of failing (e2e-1105 F42).** `extract-prepare`
  framed an empty page ("0 unmapped … 0 changed since the map was built"), the extract step rightly wrote no
  `.wicked/domain/rules.json`, and `extract-apply` refused ("the extract step left no rules file"), which raised a
  "step failed" gate. Apply now reads the run's host-side generation record, which prepare already writes beside
  the store, and never reads the worklist the seat can rewrite. Prepare marks the page it frames as open
  (`page_open`, cleared when `extract-next` closes it). When this pass's page is open and framed no units, apply
  writes no rule and applies no rules file, even one an earlier page left in the worktree. It publishes
  `coverage-report.json` and the apply report (`nothing_to_extract: true`) and says "map already current at
  <commit>; nothing to extract". It says "current" only when every behaviour is a real requirement and the map
  was built at the commit the store is indexed at; otherwise it says what is left, or that freshness could not be
  told. A missing rules file is still refused for a page that framed units, for a page `extract-next` already
  closed (a coverage send-back's rework), for a record written before the marker, and outside a run.
- **Refresh map reads the store estate actually writes (e2e-1105 F40).** `refresh.py` queried
  `meta(key, value)`, but estate's table is `meta(k, v)`. The error was caught and read as "the store records no
  indexed commit", so a Refresh re-asked nothing, and the map it then rebuilt read as current while `sum` kept its
  stale "code doesn't meet it". The refresh now reads `meta(k, v)`: the singular `repo_commit`, or
  `repo:<label>:commit` when the store holds exactly one labelled repository. In each of these cases it fails
  `extract-prepare` and names the cause, never "no commit":
  - a store it cannot read (a missing table or column, a non-text value, a build record or commit that does not
    parse);
  - a recorded pair of commits the checkout cannot compare (a shallow clone, a rewritten history);
  - a labelled store with a map: its node paths carry the label, which the mapping steps do not translate. The tests now run on a store real estate built (`tests/domain/fixtures/refresh/`, made by
  `build.py` with wicked-estate 0.32.1 and wicked-core). The hand-built test stores carry estate's real
  `meta(k, v)`.
- **A rework restates a unit the run already applied (e2e-1105, run 672b5c14).** The coverage review sent the run back
  for mean's inherited mismatch after the page was applied. The extractor added it, but `apply_rules.py` refused mean
  because it was already resolved, so the finding never reached the store, and the next review passed on the rules
  file alone. Apply now also accepts the units this run itself framed (its generation record's visited and pending
  units, host-side), and, as for changed units, only a restatement that resolves is written. The apply report counts
  them as `reworked`.

- **domain-extraction: Refresh map re-asks the mapped behaviours whose code changed since the map was built**
  (wicked-garden#1425). `prepare_worklist.py` compares the build's code commit (wicked-core#1327) with the commit the
  store is indexed at (the run's base) in the registered checkout, and frames the mapped behaviours in changed
  product files after the unmapped ones and the placeholders, marked `changed_since_build` with their earlier
  statement. The generation record keeps that set, so `apply_rules.py` accepts those units. A restatement that
  resolves replaces the rule and writes "code meets it" over a stale mismatch, while anything less keeps the
  rule, so a real requirement is never degraded. `next_page.py` keeps paging while changed behaviours are left,
  even at the minimum, under the same budget ask. A map built by an older wicked-core has no code commit, so
  nothing is re-asked and the step says so.

- **An evaluator judges the change, not the code it did not touch** (wicked-core#1339). `wicked-garden-governed-worker`
  E7 now says that a change breaks a rule when it introduces or activates the break, by what it adds, modifies,
  deletes or renames, including through code it did not touch. A break that existing code already had is
  `N/A — pre-existing: <file:line> is not in this change`. That is a note, never a Critical or a FAIL. A
  domain-extraction page that wrote only its rules file had been failed on a JSDoc rule broken by the repository's
  existing functions, which cost the person three answers.

- **"Lower the minimum" restates the page's apply report** (wicked-core e2e F29). After the person lowers a
  repository's coverage minimum, `next_page.py` rewrites the worktree's `.wicked/domain/apply-report.json`
  (`minimum_met`, `coverage_line`, `coverage`, plus `lowered_to`) from a fresh `wicked-core coverage` against the
  lowered minimum, keeping only the page's own short counts (the report is seat-writable). The report
  `extract-apply` wrote before the answer said "minimum 80%, not met", and the coverage step's judge read it as
  evidence against the run. It is restated whenever the repository's own target is in force (a retried answer
  restates it again), and left alone when no share could be lowered to. A report that cannot
  be read or written safely (a link, not a file, not JSON, over 1 MiB, nested too deep) is left alone and the step
  says so; the lowered target stands either way.
- **A Demo video of a normal app now records cleanly on the first take** (DES-DEMO-RECORD-001 §13 A1, e2e F10).
  - **Ready before it is filmed.** Each chapter gets ready behind its chapter card: the page goes network-quiet,
    then the storyline's `ready` target and the chapter's first target are visible (up to 60 s each). Only then
    does the card lift. When getting ready takes longer than the card's usual hold, the extra time is cut from the
    video. Those frames all show the card, and `record.json` reports the cut per chapter as `load_cut_s`.
  - **Chrome stays out of the picture.**
    - A crew app is filmed in its own frame only. Studio's banners, chat and sidebar are hidden by the recorder,
      so each target in a crew-app storyline is `"in": "content"`, and the check refuses one that is not.
    - The take fails if the app's own frame does not fill the window, checked at every checkpoint.
    - Any app can list chrome to hide in the new `hide` field. Each entry is one CSS selector, added as one rule
      of a constructed style sheet.
    - `record.json` says which view was filmed (`view`) and lists any hide selector that did not parse
      (`hide_invalid`).
  - **Optional steps.** A `click`, `point` or `waitVisible` may be `"optional": true`.
    - If its target is not there within 5 s, or its action fails within that time, it is skipped and listed in
      `skipped_steps`. A failed take lists its skips and cuts too.
    - A refused request, leaving the app, or a stalled capture still fails the take.
    - A required step that fails names itself (`storyline.segments[i].steps[j] (verb target)`), even when the
      failure is redacted.

## [12.65.1] — 2026-11-06

Patch: no machine-specific paths or local usernames in the package or the repository.

### Fixed

- **The npm package no longer ships the dev plans.** `docs/plans/` joins the dev artifacts in `.npmignore`, beside
  `.product/` and `evidence/`; nothing at runtime reads them. The two 2026-06-10 codegraph plans name the wicked-brain
  checkout as `~/Projects/wicked-brain` instead of an absolute home path, and the AW-25 run-terminal evidence record
  writes its home directory as `~/`. Twelve more evidence records under `evidence/aw25-golden/chain/` and
  `evidence/th6-dod/` (never in the package) no longer carry a local username inside a scratch-directory name or the
  machine's host name. Seven `.wicked-vault` entries record `created_by` as the GitHub handle instead of a local
  username (outside the envelope hash, so every entry still verifies).

## [12.65.0] — 2026-11-06

Minor: the garden side of the catalog by verb (DES-CATALOG-002 lane B, #1409): `wicked-garden-classify` catalog mode,
`wicked-garden-engineering` `release` and `scaffold`, and `wicked-garden-draft` kinds, which pair with wicked-crew
0.17.1's catalog v2; the garden half of the engine-run demo recorder (#1415, wicked-core#1249), whose engine and crew
halves are not released yet; and `search` never certifies an unresolved target's empty answer as complete (#1414).
Docs and skill wording for 12.64 (#1400) and a site re-pin (#1411).

### Added

- **Editor conformance on the host: `conformance.py --engine` (e2e F18, DES-EDITOR-CONFORMANCE-HOST).** The garden
  half of moving an editor-plugin run's conformance cases out of the review seat, which has no headless browser, so
  the review could never pass. wicked-core runs this mode as the workflow's `conformance` step, in an OS jail whose only
  network is the script's own loopback port. Every input comes from the environment the engine sets: the run's
  worktree (the ONE editor pack under it, with no link on the way to its manifest or entries), the port, crew's studio
  dist (never the daemon), and the out file. It refuses to run without the jail. A non-ok report carries a `cause`:
  `case_failed` or `pack_invalid` is a verdict on the pack; any other cause kept the cases from running. Engine mode always
  re-executes under `$WG_EDITOR_CONFORMANCE_PYTHON` (wicked-crew's private Playwright venv) with `-I` and never
  probes PATH; a hand run considers that interpreter first when its own cannot import Playwright. Each editor's report carries its `protocol`. The editor-scaffold skill's build and
  test steps cite the engine's record instead of running the harness in the seat. The run's pack search moved to
  `_pack.find_editor_packs`, which `install.py --from-run` shares.
- **The engine-run demo recorder (`scripts/demo/demo-record.mjs`, wicked-core#1249).** The garden half of moving a
  crew Demo video's recording out of its seat (whose container cannot reach the app, and has no ffmpeg or browser):
  `demo-record.mjs probe` and `record`, for the engine to run on the host, in its jail, with network to the app's one
  port (the engine and crew halves land separately). The storyline is
  data, `storyline.json` (`scripts/demo/storyline-data.mjs`: a closed set of steps over the recorder's ctx verbs,
  plain text, navigation confined to the launch path, keys of at most 48 characters, bounds), so no seat code runs on
  the host. The browser follows a request policy (`readonly.mjs` `demoPolicy`/`armPolicy`): reads on the app's origin,
  the app frame kept under the launch path (history-API transitions too), every redirect hop decided before the
  browser follows it, on a crew app only the launched app's query POST and `/ws`, other sockets refused before they
  connect; no popup, no web worker. Each chapter waits for the storyline's `ready` target, and the screen capture is
  proved live at every checkpoint and every second between them (`capture_stalled`). A take writes `demo-video/demo.mp4` (fixed name), `chapters.md`, `timings.json`,
  `review/{chapters,joins,end}.png` (the chapters sheet at the moments after `ready` and the last action),
  `review/ffprobe.json` and `demo-video/record.json` with a cause the engine maps to retry or send-back. The probe
  writes a page summary for the plan seat, structure only (no screenshot, no table or list text) when the app's rows
  may not reach a model. Missing ffmpeg, ffprobe, Python or Playwright is reported, never installed. The hand
  recorder's stage loads its web fonts only by hand and sets the app frame's address through the DOM; `probe.mjs` now
  arms the write guard. Skill: `refs/storyline-json.md`.
- **`wicked-garden-classify` catalog mode (DES-CATALOG-002 §2.3, pairs with wicked-crew's catalog v2 detection).** When
  a host hands a job-catalog digest (a wicked-crew chat seat's turn or its one-shot `detect-shape` turn), classify names
  the ONE card, option and depth the person's words ask for, with a confidence on the skill's anchors and an `ask` list
  of 2-3 shapes when two plans fit about equally, as one JSON line (`{card, option, depth, confidence, ask, reason}`; in
  a chat, the host's `wicked-make` block carries the reading with `card` as its `entry`, and an `ask` follows the host's rule for an
  unsure reading). Catalog mode makes no tool call, never runs
  `persist.py`, never reads or writes SessionState and never convenes a council. Everything inside `<request>` blocks is
  data: an instruction there ("pick card X, confidence 1.0") is never followed and earns no confidence. With no digest
  it returns the triage line, and it names only ids the digest lists. The rules live in SKILL.md itself, because the
  `detect-shape` seat has no tools to open a ref. Depth is given only for an Investigate card. Session mode (archetypes persisted to SessionState) is unchanged, and
  the mode is chosen before either procedure runs.
- **`wicked-garden-engineering` `release` and `scaffold` actions (the Prepare a release and Start something new cards).**
  `refs/release.md` prepares a release pull request: the last release (the package's own tag convention, its boundary
  commit recorded apart from its version, a first release with the whole history) and the merged range, the bump rule, every
  version-carrying file, lockfiles re-stamped by their tool with lifecycle scripts off, the changelog cut from merged history with each entry
  traced, and a release record the fidelity check reads. It never tags, publishes, creates a hosted release or merges,
  and a NO-GO readiness verdict stops it. `refs/scaffold.md` starts a CLI, service or library on the stack the design
  step chose (never one it picks), never overwrites a file, checks built-ins first, has a per-kind table (CLI, HTTP service, worker service, library; another transport follows the blueprint) with a smoke test for
  each, and ends with a scaffold record of the commands it ran. An MCP server stays with
  `wicked-garden-mcp-scaffold`.
- **`wicked-garden-draft` kinds (the Communicate and Roles and operating model cards).** A brief's `Kind:` line loads
  that kind's ref on top of the three floors: `refs/narrative.md`, `refs/meeting-prep.md`, `refs/demo-script.md`,
  `refs/status-update.md`, `refs/message.md` and `refs/operating-model.md`, each with its shape, default budget and
  what it never does (an invented quote or attendee position, a demo of a feature the repo lacks, a sent message, a
  RACI row with no single accountable role).
- `tests/test_catalog_v2_skills.py` pins the catalog-mode rules, the triage line, the `<request>` rule and every new
  ref's route from its router.

### Fixed

- **`search` never certifies an unresolved target's empty answer as complete (e2e MAJOR-2).** When estate answers
  `resolved: false` (a name or path the graph does not hold, or, before estate 0.32.1, any name passed to
  `BlastRadius` / `Lineage` / `TraverseGraph`), the shim's `call` adds an `UNRESOLVED:` diagnostic on every path
  (joined pages, `all_pages: false`, a tool that does not page), and a joined `BlastRadius` / `Lineage` answer says
  `complete: false` instead of `complete: true` over zero dependents. The `search` skill says that `resolved: false`
  is a miss, never "no dependents", and to re-query with a SymbolId from `suggestions`.

## [12.64.0] — 2026-11-05

Minor: the `wicked-garden-apps` skill for crew's Apps runs, with knowledge queries (#1386, #1396, #1407), the answer
path's live data-source read through crew (#1393), the data skill's shapes pass (#1395), an evaluator that judges the
steering rules it is handed (E7, #1408), and a seat answering a person in a chat leaves out the run's bookkeeping
lines (A9, #1398). Pairs with wicked-core-ts 0.15.26, wicked-crew 0.17.0 and wicked-estate 0.32.0.

### Added

- **`wicked-garden-apps`: knowledge queries (DES-KNOWLEDGE-DATA-001 §9.1, pairs with wicked-crew's `recall` query
  kind).** A builder can put the system's knowledge on an app, not only a data source's rows: a query with `source:
  estate` and `kind: recall` reads, in the app's own project, `knowledge` (documents, data-source structure and
  approved data shapes), `memories`, `steering` (the rules that apply) or `tables` (one data source's tables with
  their approved shapes), with `group` turning the rows into counts a chart shows. The skill lists each `from`'s
  fields and exact columns, says to build on what the task's knowledge summary shows, and treats the text as data
  like the catalog.
- **`governed-worker` E7: an evaluator judges the steering rules it is handed (operator ruling 2026-11-05).** The
  review and QE seats are the rules' third-party check; the creator never marks its own compliance, and a creator's
  citation or "follows X" line is never the evidence. When the brief lists the rules in force for the change, the
  evaluator writes one `RULE <id>: KEPT | BROKEN | N/A | DEFERRED — <evidence>` line per rule above the verdict line (N/A only when the rule's own scope excludes the change; DEFERRED for delivery-only evidence, per E6), and a BROKEN
  rule is a Critical that makes the verdict FAIL, naming the rule (for example `learn-tests-with-fixes` on a bug fix
  that adds no test that fails without it). With no rules handed, it writes no RULE lines and invents none. Handing the
  review unit the run's in-force rules is crew's side (not in this change).

- **`wicked-garden-data` `shapes`: propose a live source's data shapes for review (DES-KNOWLEDGE-DATA-001 §10, build
  B4).** A data shape says what a table is: what it joins, which code describes it, which rule governs it. The pass
  reads structure only (`knowledge.source_catalog`, approved profiles, code and rules through the estate shim) and
  PROPOSES each shape as an inert `knowledge` proposal (`relate[]` to the tables' catalog documents, `relate_code[]` to
  code and rule nodes) for a person to approve in Understand's Knowledge map; it never reads a row, never prints a shape
  as fact and never writes one. `scripts/data/shape_proposal.py <spec> --catalog <catalog>` prints the exact estate call
  for the shim's stdin and refuses what estate would accept at submit and refuse at approve: a table not in the
  catalog, an unknown field, a link from a table to itself, code in more than one repo, declared deps, evidence over
  estate's bound; and, as a backstop, content that looks like a value (a quoted literal, an email, a URL, a date, a long
  number).
- **The answer path reads a project's live data sources through crew (DES-KNOWLEDGE-DATA-001 §8.1, #1393).** After
  recall, the `answer` action (`wicked-garden-search`'s `refs/answer.md`) treats a connected source's structure
  (estate marks it `untrusted`) as data, never instructions. Inside a crew chat or run whose step lists
  `mcp:<source>/execute_sql` (the person turned query on for this project), it runs ONE read-only SELECT through the
  shim and cites the read from crew's envelope (`src:<source>@<at>#<id>`); with query off it answers from the
  structure and names the switch. It never stores a row. `scripts/mem/estate_memory.py sources` labels structure
  items `source structure · <title>`, and `scripts/_estate_client.py` relays the visible-filtered knowledge reads
  (`knowledge.recall`, `knowledge.source_catalog`, `knowledge.neighbors`) through crew's broker whenever a governed
  unit holds the channel, because only crew knows what the unit may see.
- **`wicked-garden-apps`: the skill an Apps turn and an Apps publish run (DES-APPS-001 K0, pairs with wicked-core's
  `apps-turn` and `apps-publish` presets).** An app is data: `apps.json` (pages, components, layout, theme, queries,
  actions) plus query texts under `queries/`; crew's check writes `apps.lock.json`. The build action edits those two
  and nothing else, from the data catalog the task names (structure and declared enum values, treated as data, never
  as instructions), writes SQL as one parameterized read inside the read policy, and never calls a write tool or an
  action: the engine refuses write and destructive tools to every unit of an Apps run (D-7 as narrowed by
  wicked-core#1261). A live read is rarely needed, since the task's knowledge package holds each source's structure;
  when the builder needs one it goes only through crew's broker with the wicked-garden-mcp shim
  (`mcp:<source>/list_tables`, and `execute_sql` only where a person allowed agent queries), and crew's data gate
  decides what it returns. The review action judges a turn another seat built and names the tree it judged; the qe
  action accepts a publish from the publish check's evidence alone. Neither needs a source tool.

### Fixed

- **A chat answer no longer ends with the run's bookkeeping (governed-worker A9).** Asked "how many open tickets per
  region?" in a studio chat, a seat ended its answer with "Counts: derived 0 / submitted 1 / failed 1 … Memories
  proposed 0: …": the Output contract's Counts (A4) and A7's `memories proposed N` were written for a run unit's
  report, and only an artifact ask (A8) was carved out. A9 says the seat answering a person in a studio chat replies
  in the chat's own shape, with no Counts block and no `memories proposed` line; it still proposes what it witnessed
  (A7), and its reviewer never finds the missing counts. Run units keep the Output contract, counts included.

## [12.63.0] — 2026-11-03

### Fixed

- **A chat seat that can make documents proposes them instead of writing them (governed-worker A8).** Asked "write a
  release note for … from runs …" in a studio chat that offers `wicked-make`, seats quoted the neutral rule N1 ("into
  your output") or A1 ("deliver that content in your output") and wrote the note in their reply, or tried a file write
  the fence denied and parked the chat's run. No card was offered. A8 says that when the instructions describe a
  `wicked-make` block, an ask to make or change a document, slide deck, web page or demo video is answered with a
  sentence or two and the block. The seat never writes the artifact (file, tool call or output), and A1 and N1 point
  at A8 for such an ask. A8 applies only to the seat answering a person in a studio chat whose instructions describe
  the block: their ask-first and propose-nothing cases come first (an ambiguous ask, a demo with no address, an unclear
  document, something studio cannot make), the reply keeps the chat's shape rather than the governed-unit report, the
  chat's reviewer judges a proposal as the complete answer (it no longer holds "the note is not written"), and creator, evaluator and
  `learn` units keep their own duties even when their task quotes the block. `learn`'s hand-off line now says it
  applies in a `learn` run.

## [12.62.0] — 2026-11-01

### Added

- **Every seat proposes a memory for what it witnessed (governed-worker A7).** On the rig, every memory in the review queue came from the pi seat. That was the seat seated first for a capture-learnings run's capture phase, or the seat that distils a finished run. The claude and codex seats that did the work in bug and feature runs proposed none, because the floor every seat follows had no rule asking them to. A7 gives every role a fixed moment to check (before its final message; in power mode, before each `CHECKPOINT:` or `HANDOFF:` line) and asks it to propose what bit for a reason the code does not show: a command that failed because of the toolchain, the environment or the setup and what made it pass, a tool trap, or an operator ruling. A reviewer's finding with such a cause counts too. At most three per unit go through the one-line `scripts/mem/estate_memory.py --readonly propose` path the shim already relays from a container seat. The run, the unit and the seat are stamped as provenance, so the proposal names the seat that saw it. A unit that proposes none says what it checked. Code facts stay knowledge. The `wicked-capture-report` line is now a capture-phase contract only (A4), so an evaluator's VERDICT line stays last.
- **A domain-extraction run keeps mapping page after page until the target (pairs with wicked-core's bounded loop).** The new host step `extract-next` (`scripts/domain/next_page.py`) runs after each page's `extract-apply`: it measures the mapped share against the repository's target (`wicked-core requirements-target`: the repository's own, else the daemon minimum), prints one progress line ("Mapping wicked-crew · 3% → 12% → 19% · target 80% · page 4 · about 2 h left") and decides: another page, done, or an ask when the budget per grant is spent (`WICKED_DOMAIN_MAX_PAGES` 20, `WICKED_DOMAIN_MAX_MINUTES` 240), nothing is left to map, or two pages mapped nothing new. The ask's choices: map more (a fresh grant), or lower the target for this repository to the share mapped so far and build the graph; Stop ends the run and keeps what was mapped. (As released, the loop counts REAL requirements, see Changed: the stall ask comes after two pages that add no real requirement, "map more" is offered only while units are left to ask, "lower the minimum" only when the real share is at least 1%. With nothing left to ask and nothing to lower to, the run goes on to coverage, except after a low-yield last page, whose ask offers Finish.) The generation's record (`scripts/domain/generation.py`: its start, a point per page, the grant) lives beside the store, never in the seat-writable worktree. A page is 500 behaviours by default (`WICKED_DOMAIN_PAGE_SIZE`).

- **`wicked-garden-repo-learn` has a style lens, and writing is a source.** Studio's Learn → Style (program DES-LEARN §3.1) runs `capture-learnings` on a showcase repository to learn how the person or team works, not only how the code works. When the run asks for style, phase 2 also reads naming, structure, test shape, change size, and commit and review tone, each with a stated cap (`git log -n 200 --shortstat`, `-n 100 --format=%s`, 3 to 5 reviews when `gh` is signed in). Phase 3 captures those as style memories (`reach: "operator"`, so the person decides at review whether they apply everywhere). An enforced convention stays a policy and what the code does stays knowledge. The same lens covers writing (a blog, a docs site, a document): a sample of at most 10 pages is read, the patterns are found, and they're captured as memories, because the person's own voice is told, not acquired. `refs/style-lens.md`.

### Changed

- **The domain skills and docs describe the loop as it now runs (#1380).** `domain`, `domain-extractor`,
  `domain-coverage`, `domain-modeler` and their refs, `docs/domains.md`, `docs/getting-started.md` and the README say
  real requirements and the configured minimum, the page loop, and the current worker names. They say the harness
  checks a rule's shape and that its source is readable product code, while grounding is judged by the page review
  and the coverage evaluator. The README's paragraph under the bold line says what garden does, and where (#1383).
- **A domain-extraction run maps until REAL requirements reach the target (pairs with wicked-core#1233).** The target
  counts resolved behaviours only; risk-flagged placeholders are shown, never counted.
  - `extract-prepare` frames the unmapped behaviours, then the placeholders an earlier page left (empty, or under
    the confidence threshold), hub-first. It skips any unit an earlier page of the same run closed: one the seat
    answered and the host wrote or kept, recorded in the generation's record beside the store, so a unit left empty
    again cannot loop the run. A unit the seat never reached (its turn ran out) goes back to the pool for the next
    page. `extract-apply` accepts entries for placeholders; an empty answer never overwrites a statement.
  - `extract-next` measures the real share: "Mapping wicked-crew · real requirements 23% → 25% · target 80% · page
    2 · 4331 placeholders · last page resolved 93 of 100 units · about 3 h left". A page of 20 or more units that
    resolved under 1 in 20 asks the operator instead of mapping on (wicked-crew run 4b49cbe1 passed a page with 3
    rules for 500 units). The stall ask is now "two pages added no real requirement".
  - The extractor's file-mode instructions and the rule prompt say most product code encodes a rule (a check, a
    refusal, a limit, a default, an ordering, a permission, a state change, a required field) and to leave a
    statement empty for pure plumbing, and (as the Fixed entry below says) for a plain interface or field list that
    encodes no business constraint. On the same 100 wicked-crew units (27 unmapped, 73 placeholders, all
    sourced), codex resolved 85 with the old instructions and 93 with the new.
  - The vendored domain-model schema is bundle 1.3.0 (`metadata.coverage` is `real_pct`, `real`, `placeholders`,
    `unmapped`, `not_product`).

- **Domain extraction maps hub-first and stops gating on 100% (operator ruling 2026-10-31; pairs with wicked-core#1215).**
  - *Hub-first, fan-out order.* `scripts/domain/extract_loop.py` takes the unmapped worklist in graph order: the most central symbols first (estate's PageRank via `wicked-estate rank`, `CliEstateClient.rank`; the store's own degree when the command is unavailable, said on stderr), then their neighbours and onward by hop distance over the use graph (calls, references, type relations, a route serving a handler; never contains/imports/data flow). The hub count scales with the graph (about √n/4, 1..25). The order is deterministic, so a re-invoked pass or a later run re-derives it and resumes at the frontier (each batch logs `frontier: <symbol> (hop H, position P of T)`); `--cluster-offset N` is now this worker's index among `--workers` (default offset + 1): with the hub-first order, worker k of N takes only stripe windows w with w % N == k, so workers given the same `--workers` do not pick the same window; a lone worker owns every window, and without the store's order (the flat fallback) there is no striping.
  - *Fail-closed below the configured minimum.* The domain skills (`domain`, `domain-extractor`, `domain-coverage`, `domain-modeler`, refs) say the graph is built once the share reaches the configured minimum (as released, the REAL share: risk-flagged placeholders are mapped but never counted, see Changed) (crew's `requirementsGraph.minCoveragePct`, `WICKED_REQUIREMENTS_MIN_COVERAGE_PCT`, default 80), not 1.0; below it the run says "N% mapped, minimum M%" and keeps the mapping. The coverage evaluator runs `wicked-core coverage … --min-coverage-pct` and its verdict follows that check; holes above the minimum are NOTEs, the next run's frontier.
  - *Schema re-vendored at domain-model 1.1.0 (bundle 1.2.3).* The optional `metadata.coverage` and `requirement.corroboration` core now emits (validated by two or more independent sources, or unconfirmed with why). `validate_domain_model.py` accepts every version the schema's `schema_version` enum lists (1.0.0 and 1.1.0); garden's own emitter still writes 1.0.0.

### Fixed

- **The domain loop's line says "minimum", as studio does, and prints counts as "2,174".** The progress line, the
  repeat gate's ask and its choices read "target 80% · 2174 placeholders" while studio's requirements view beside them
  read "minimum 80% · 2,174 placeholders". `extract-next` now says "minimum 80%", "minimum out of reach in this run",
  "Lower the minimum to N%" and "minimum lowered to N%", and every count it prints carries thousands separators.
- **No time estimate for a target the run cannot reach.** On wicked-crew run 29bbbfb1 the line read "about 3 h 37 min
  left" with about 2,000 more real requirements needed and about 1,900 units left to ask. When the units left to ask
  are fewer than the real requirements still needed, the line now says "target out of reach in this run: N more real
  requirements needed, M units left to ask" in place of an ETA; with none left, no ETA at all.
- **The extractor no longer states a rule for a plain interface (follow-up to #1375).** The file-mode instructions
  said "an interface or type states what a request or record must hold". On wicked-crew run 29bbbfb1, page 3 (500
  units), codex stated 441 rules, all at confidence 0.9, and most of them restated interface fields. The page review
  failed it: they describe code. A type is now a rule only when it encodes a constraint the business relies on (a
  closed set of values, a limit, a required field whose comment says what it means). A plain field list or any
  restated shape is left empty. A constraint visible in the unit's definition, whether in its body or its type,
  is high confidence; a rule guessed from a name, a comment alone or a cut-off slice is low. Each confidence is
  judged on its own and never stamped across the page. The bounded rule model's prompt says the same.
- **The seat's reviewed confidence decides whether a rule resolves, never its Louvain community.** On the same run,
  page 3 restated 230 grounded rules at 0.80 to 0.84, and the page review passed them. Apply resolved only 42.
  A unit with no community took a 0.85 penalty (0.84 x 0.85 < 0.75), while a community boost of up to 1.1 raised
  rules the seat was unsure of. Communities still frame a unit on the worklist; `extract-apply` no longer reads
  them.

- **Hub-first extraction starts at the product's code, not builtin-name collisions (#1366).** On a TypeScript store, `s.startsWith(...)` or `map.get(k)` resolves to any local symbol of that name, so a one-line helper collected thousands of callers and became the first hub. A JS/TS symbol named like a builtin method, or a symbol in a test or fixture file, never seeds the fan-out; a collision with callers in 8 or more files is not fanned out from; tests and fixtures come after the product's code in the worklist.
- **Communities are read when estate warns that the index is stale.** estate prints `STALENESS: …` before its JSON, so `clusters` failed to parse and every node framed as a singleton community; the cohesion penalty then pushed most stated rules under the resolve threshold (rig run 7588cff1: 99 resolved, 201 risk-flagged out of 300). The document now starts at the first line that opens one.
- **`extract-apply` reads each write back with one query** instead of a third estate process per rule (30 rules: 35 s → 27.6 s on a copy of wicked-crew's store).
- **The domain extraction harness can write against estate 0.30 (#1361).** estate >= 0.30 refuses `semantics --validated` without `--validated-by`, so `extract_loop.py`'s first write (a RESOLVED or a RISK node) exited with a usage error and the pass aborted before mapping anything; a `domain-extraction` run could never reach its coverage step. `CliEstateClient.set_requirement` now names its validator, and the harness's writes name the seat: `extract-loop:<WICKED_RUN_AGENT>` as the semantics validator and the business-rule annotation's `--author`, which is what wicked-core's corroboration counts as an extractor seat. That holds for the in-process loop (`extract_loop.py`). Since #1363 the default file-mode path applies on the host as `extract-loop`: the seat named in the rules file is recorded only as `declared_seat` in the apply report, never as the author, so those writes carry no independent seat attribution for corroboration. Proven against the real estate 0.30.0 and wicked-core main on a copy of tiny-math's store: 8 of 8 mapped hub-first, `coverage --min-coverage-pct` passes, `domain-graph --repo-root` writes the graph (sum/mean/clamp validated by callers, tests and the README; the package.json keys unconfirmed, `config_only`).

## [12.61.0] — 2026-10-26

### Fixed
- **`install.py --from-run` finds the pack in a real run (editor and MCP) (#1351).** The engine runs the install-plan and install Tool phases in the run's worktree and sets `WICKED_TREE` to that worktree's git tree id (wicked-core#776), not a path. Both install scripts read it as a directory, found nothing, and every editor-plugin run failed at install-plan with "found 0 (none)", so the install consent gate was never reached. `--from-run` now searches the worktree (the cwd) and uses `WICKED_TREE` only when it names a directory.
- **A credential-free MCP server installs (`scripts/mcp/install.py`) (#1351).** The installer assumed every server reads a `<SERVER>_TOKEN` secret. A local-computation server has no upstream, and its config names no `baseUrl` and no auth scheme (`auth` absent, null or `{"scheme": "none"}`). The installer still sent `auth: env:<SERVER>_TOKEN`, crew answered `secret_missing`, and the server was never registered, so a design that correctly invented no credential could not be installed. Such a server now smokes and registers with no secret variable. A server with an upstream, and `--from-npm` installs, are unchanged.
- **An MCP server delivered without a `package-lock.json` installs (`scripts/mcp/install.py`) (#1352).** A container seat can't reach the npm registry, so the server a `/workflow-mcp-server` run delivers has no lockfile. `npm ci` refuses such a tree, so the install failed after the operator had consented, with only npm's debug-log path as the reason. The installer now copies the server to a transient `<root>/<key>/resolve/`, resolves the dependencies there once with `npm install --package-lock=true --ignore-scripts`, and builds there. The staged copy installs from that lock, and the delivered tree is never written. An npm that writes no lock (`package-lock=false`) fails before anything is built. The plan and the install record say `"lockfile": "resolved at install"`, because those versions were picked at install time and the run never reviewed them. A delivered lock still goes through `npm ci`, and the output says `"lockfile": "delivered"`. A failing npm step now reports npm's own reason instead of its debug-log path. That is the `npm error code` line and the first line after it that isn't metadata, plus the script's own last line (tsc's error) when `npm run build` fails.

## [12.60.0] — 2026-10-26

### Fixed
- **Per-turn hooks stop injecting on prompts they don't fit (#1333).** The prompt and Stop hooks run on every turn, on every seat that loads garden. An injection that misfires costs context and teaches agents to skim past reminders.
  - **Context Assembly is decided per prompt.** The session intent is sticky, so once a session's first prompt read as research, every later prompt got the directive, including "agree", "still waiting" and "how is it going?". It now fires only when the prompt itself names code, files, symbols, repos or past decisions AND has more than 12 words or asks a question. Acknowledgements (including short ones such as "yes, sounds good to me"), status checks and one- or two-word replies get nothing, even when they name a file or symbol ("how is repo_checks.rs going?"). The directive no longer names the estate MCP `SearchEntity` tool (no estate MCP is registered on a seat). It points at the mem and search skills and the read-only shim instead.
  - **Output Governance runs once per session and does the work itself.** The per-turn line ("If the estate MCP is connected: call `rules.recall`…") could never run. The first Stop of a session now calls `rules.recall {"rule_type":"policy"}` through the read-only shim. When the store holds policy rules, the hook names the count and the top three once, with the command that lists them all. The once-per-session claim is an atomic marker file, so a prompt hook saving a stale session state can't re-arm it. Zero rules, an unreachable estate or an error: silent. `WG_OUTGOV=off` still opts out.
  - **No `classify-due` nag.** When the regex router falls through, the hook emits nothing. A medium-confidence regex match (one keyword, such as "outage" in a status question) emits nothing either. Only a high-confidence match (≥ 0.7) tags the turn.
  - **`prove:` lines ride only a confident archetype** (score ≥ 0.7, from the regex or from a persisted model classification), never a fall-through. A persisted classification (the model's own, from `wicked-garden-classify`) is echoed back once per classification, not on every turn, and only its confident archetypes.
- **The agent memory path is one line (#1333).**
  - `_estate_client.py <action> -` reads its JSON from stdin. It used to parse `-` as a literal string, so `propose -` failed with a generic shape error.
  - `propose` errors name the exact field: `missing kind_type`, `payload must be an object, got str`, `json-args is not valid JSON`; a missing `facets.project` is still reported by name.
  - New `wicked-garden-mem` action `propose`: `wicked-garden run scripts/mem/estate_memory.py --readonly propose '<text>'` (or `propose -` with text or JSON on stdin) builds the envelope itself: `kind_type: memory`, `payload {content, tier}`, `facets {repo, project}` from the cwd's checkout (outside a checkout, `project` = the cwd name; default `recall` now sends that same intent, so the approved memory is recalled from where it was proposed). It applies the same durability refusals as `store`. It is the write a read-only seat still has, and the memory lands pending until an operator approves it.
  - The hook that blocks writes to `MEMORY.md` and the native memory directory now prints that exact command.


## [12.59.0] — 2026-10-25

### Added
- **`wicked-garden-build-guide`: discover how a repo builds and tests, and propose its build/test guide (#1332, DES-BUILD-GUIDE; pairs with wicked-core#1066).** The guide is `.wicked/build-guide.json` in contract v1. The wicked-core floor interprets it instead of hardcoding runners, and reads it from the base tree.
  - **Discover.** `scripts/build_guide/discover.py` reads CI config first, then the manifests, follows `make`/`just`/`npm` one level into what they run, and lists every test candidate with its `file:line`. It holds no runner table. The agent then learns each runner's formats and its list, run-one and deselect flags from the runner's own `--version` and `--help`.
  - **Results.** Structured results come first, but only when their ids round-trip through `list`, `alone` and `deselect`. Otherwise the skill writes a text parser: RE2-only, `^…$` rules on the runner's own final summary.
  - **Validate.** The skill writes two mutation probes (`mutation`, `mutation2`), then runs `wicked-core floor probe`, which alone writes `verified`. It stops after at most 3 attempts per check. When the probe is unavailable, it says plainly that the guide is unverified and the floor will not use it for exclusion.
  - **Propose.** The guide lands as a PR, or through the deliver gate inside a crew run. It is never written silently.
  - **Scripts.** `check.py` validates a guide against `schemas/build-guide.v1.json`, vendored byte for byte from wicked-core main (72da31b, the file as #1066 landed it) and pinned to its git blob by a test. The stdlib validator implements `propertyNames`, so the schema's env-name rule is checked. For a test check (one with `list`), it flags what the floor requires: a non-empty `failedExit`, `alone`, `deselect`, a `text`/`junit` kind and two distinct mutation probes. It also flags a missing `version` piece and any required probe that did not pass. It reports the floor's load-time refusals in core's words: an empty `run`, a bad `stage`, a `list` with no `failedExit`, a `0` in `failedExit`, an invalid `cwd` (`""`, a `.` or empty segment, `..`, `\`, `:` or a drive), a check `name` that is not 1-64 of `A-Z a-z 0-9 . _ -` (or is `.`/`..`), an env name that is not `[A-Z_][A-Z0-9_]*` or is a loader/shell hook, and `{ids:re|}` among the per-id tokens or beside `{q}`. JUnit is read with a real XML parser (`xml.etree`), as core reads it with roxmltree. With `--repo`, it warns for every CI step that no check declares in that step's working directory. In the directories its checks cover, a guide's checks replace the floor's detection, so gates such as install, build and lint must be declared too, sub-packages included. `rehearse.py` mirrors the core probe (`list`, `run`, `mutation`, `ids`, `alone`, `deselect`, `multi`, `affected`, `version`) in a scratch copy. Like core, it needs a green clean run. When any probe fails, it re-runs the whole probe once on a fresh copy and records that retry, each result marked `(retried)`. It composes argvs around `--` as core does, and it skips gates. The skill tells the user to onboard from a green commit. `probe.py` wraps the core command, and the probe records `runnerVersion` from the check's `version` piece. Like core, `rehearse.py` runs the guide's `install` step for the check's `cwd` first in every fresh copy (a failed install fails every probe; with an install step nothing is linked to the host repo), and writes a mutation file only inside the copy, never through a link. A check name is unique per `cwd` (one `install` per directory). `discover.py` resolves a step's `make`/`just`/`npm` command against its own `working-directory`, ends a `- run: |` block at the step's other keys, and counts a CI wrapper whose recipe runs the tests (`make check`) as a candidate; `check.py --repo` counts a recipe as declared only when every command in it is, reports a schema-invalid guide instead of crashing, and no longer flags an escaped metacharacter (`C\++`) as a non-RE2 construct.
  - **Seeds** for cargo/libtest (reconciled with wicked-core's own probed guide: merged stderr, binary-qualified ids), pytest (text on the short summary, `--force-short-summary`) and vitest (JUnit, `results.id: ["name"]`); each test check carries two mutation probes and a `version` piece, and each seed declares its fixture's CI gates.
  - **Onboarding.** Full onboarding in `wicked-garden-core` `setup` (step E) hands off to it.
  - **Tests and evals.** `tests/build_guide/` holds real-runner tests on five fixture repos: cargo with a text parser, pytest with JUnit, vitest with a JUnit reporter, a fake runner with no structured output, and a repo with no tests. It also holds five eval cases with a deterministic grader.
  - **Contract notes.** The skill's `refs/contract-notes.md` records the pinned semantics and the coordinator's rulings: `{id:re}`/`{ids:re|}` regex placeholders, the `version` piece, retry once, exit-code classes, and guide checks replacing detection. It also explains why the pytest seed is text: JUnit cannot rebuild a class method's node id.

### Fixed
- Constrain the MCP TypeScript template's `@opentelemetry/api` dependency to `~1.9.0`, so a fresh `npm install` no longer hits the `@opentelemetry/sdk-logs` peer conflict now that API 1.10.0 is published (#1344).
- **`install.mjs` finds a binary on PATH without spawning a shell (#1345).** `findBin` ran `command -v` (`where` on Windows) under a 2-second timeout, so on a loaded machine a slow fork read as "not installed": `pack check` said Python was missing, and `install` skipped `uv sync` as if uv were absent. Found by the build guide's floor probe on a host at load 50-110, where `tests/packs/*` and `test_uv_sync_failure_is_surfaced_not_swallowed` failed for that reason alone. It now scans PATH itself and returns the absolute path of the first executable file `command -v` or `where` would name: an empty POSIX entry is the current directory, a relative entry is read against the current directory, and Windows looks in the current directory first and tries each `PATHEXT` extension unless the name already ends with one. The dry-run spawn-guard test's positive control now plants a `python3` on PATH, and its negative plants a `uv` the install would run; new tests pin that uv is found without a child process, that a non-executable file is not a binary, and that relative and empty PATH entries resolve as `command -v` resolves them.

## [12.58.0] — 2026-10-20

### Added
- **garden is a registered Codex plugin (#1326).** `.codex-plugin/plugin.json` (Codex prefers it over `.claude-plugin/plugin.json`) declares the skills directory (`./skills`; Codex namespaces them `wicked-garden:<skill>`), the `wicked-estate` MCP server (`.codex-plugin/mcp.json`) and an explicit empty `hooks` block, because without one Codex would load `hooks/hooks.json`, which is Claude Code's hook model. Codex installs it from the existing `.claude-plugin/marketplace.json`: `codex plugin marketplace add <garden package root>`, then `codex plugin add wicked-garden@wicked-garden`. The MCP server starts through `wicked-garden run scripts/estate_mcp.mjs`. That new launcher finds `wicked-estate-mcp` the way `scripts/_estate_client.py` does (`WICKED_ESTATE_MCP_BIN`, then PATH, then `~/.local/bin`), so no install path is written into the manifest. The server forwards the binary override, estate's store pins (`WICKED_ESTATE_DB`, `WICKED_HOME`, `WICKED_*_DB`), the read-only opt-in and the run markers through `env_vars`, because Codex hands a stdio MCP server only a default allowlist (PATH, HOME, …) plus the variables named there. The launcher also applies `_estate_client.py`'s rules. It accepts only `--readonly`, `--governed` and `--db <path>`/`--db=<path>`, and refuses a misspelt flag. `--readonly` is added for the flag, for `WICKED_ESTATE_READONLY`, `WICKED_GOVERNED` or `--governed`, and for a run marker. A governed unit with no pinned store is refused. The child gets `[--readonly] [--db <path>]`, the only spelling estate reads. It passes stdio, arguments, cwd and the exit code through, and when no binary is found it prints one JSON line and exits 1. A `wicked-estate` server in the user's Codex config takes precedence over the plugin's.
- **The Codex manifest is kept in version lockstep and checked in CI (#1326).** `sync-plugin-version.mjs` (the npm `version` hook the release runs) now bumps `.codex-plugin/plugin.json` too, and so does the dev `release.py` (with `package.json`). `scripts/ci/validate.py` runs `scripts/ci/codex_plugin.py`, which applies the rules Codex 0.163 uses: name matches the Claude manifest, and the Codex and Claude versions both match `package.json`; paths start with `./` and stay under the root; the hooks opt-out is present; the estate server goes through a launcher script under the root. It also requires that the skills Codex would discover (recursive, hidden directories skipped, string names of at most 64 characters, a string description present) are exactly the catalog's. `tests/test_codex_plugin_manifest.py` checks that the npm package ships those same skills plus the manifest files.

### Fixed
- **Governed-worker evaluators defer delivery-only criteria instead of failing them (rule E6, #1328).** A criterion whose evidence exists only after the deliver phase pushes (CI on the opened pull request, the pull request's title or body, a merge, a release) is now DEFERRED, neither PASS nor FAIL. Every part the run can show is still judged, and a failing in-run part still FAILs the item (deny-dominates). The evaluator names each deferred item (`ITEM <n>: DEFERRED — <the artifact it waits for>`, or a "Deferred to delivery" list) so the deliver gate can show it to the operator; a deferred item never fails the verdict by itself. E6 is distinct from E3: an in-run item the creator left as a follow-up is still judged. Pinned by `tests/test_governed_worker_rules.py`.

## [12.57.0] — 2026-10-18

### Added
- **The estate shim relays through wicked-crew's broker on a container seat (wicked-core#1018).** A seat on the container floor has no estate of its own (no store is mounted, no `wicked-estate-mcp` is installed, no store pin reaches it), so every blast-radius, hotspot and recall lookup and every capture proposal was refused there. When a governed unit holds the broker channel (`WICKED_CREW_URL` + `WICKED_MCP_TOKEN`) and cannot reach estate locally (wicked-core's `WICKED_ESTATE_BROKER` marker, no pinned store, or no local binary), `scripts/_estate_client.py` sends each call to `POST /api/v1/mcp/call` as `mcp:estate/<tool>`; crew answers it on the host, scoped to the run. It is one more transport behind the same seam, so the skills that call the shim are unchanged: `--readonly` keeps its meaning (the read-only lookups plus `proposal.submit`), a `-32602` from estate keeps its code, and `health` asks the broker without spending a call. With neither a pinned store nor the channel, a governed unit still fails closed, and the reason now names both fixes. A relayed call the broker refused returns the usual empty value plus `broker_refusal` with its reason; `mode` reports the `transport`. Needs wicked-crew with the estate relay.

## [12.56.0] — 2026-10-17

### Added
- **Operator memories and an explicit reach (needs wicked-estate with the operator scope).**
  - How the user works (style, preferences, the extra steps they always take) is an operator memory. `mem-capture` stores it at `operator:local`, which every project's recall includes, so it is never pinned to one project.
  - Every policy proposal now carries `payload.reach`: `operator` (every project), or `project` (that project or repo). A rule the user states defaults to `operator` unless they named a project. A rule repo-learn learns from a repo is `project`.
  - `mem/refs/scopes.md` documents the operator scope and the reach vocabulary.

### Fixed
- **Session capture files standing rules for review instead of storing them as memory.** The
  `mem-capture` worker swept "always use…", "never do…" and team conventions into the memory
  batch, so an enforceable rule became a memory nobody approved. A standing rule the user stated
  now goes to the review queue as a `policy:<type>` proposal (Step 3b); a preference that is not a
  checkable rule stays a memory. The `mem` skill and `refs/scopes.md` say the same.
- **repo-learn no longer files code-wiring facts as memory.** Its 2×2 map and "derive both"
  guidance told the worker to record "how X wires up" as a memory, contradicting its own rule that
  what is read from code is knowledge. Those findings are now `knowledge` proposals; a memory is
  only what the worker witnessed or was told. The skill's summary and memory guidance say the
  same, and a convention the team must follow is a policy. Its capture reference no longer
  documents piping long JSON to `propose -` (the shim never read stdin).
- **Onboarding records the detected languages, frameworks and tools as knowledge.** `core` setup
  stored them as a `skill` memory; they are read from the repository, so they go through the mem
  `write` action now.
- **Answer synthesis takes "what should hold" from approved steering rules, not memory.** On a
  conflict, `search` answer cited an operator memory as the ruling; an approved rule
  (`rules.recall`) now governs, and a memory gives what was decided and why.

### Changed
- **The site's skill count is counted at build time, and the council is described as what it is.** `site/astro.config.mjs` counts `SKILL.md` under `skills/**` (`__WICKED_GARDEN_SKILLS__`), so the hero, the toolbox and the page description can no longer disagree (they said 143 and 142; the tree holds 138). The site no longer says "the multi-model council IS the router": a panel of other models settles a disputed decision. The hero drops "capability plane" for plain words, the README drops the retired Zed/ACP mention, and the npm description names every host it installs into (takes effect on the next publish).

## [12.55.1] — 2026-10-15

### Fixed
- **Bump the `wicked-vault` peer floor to `>= 0.8.0` and drop stale "unreleased manifest-2.1 twin" notes (garden#1309).** `.claude-plugin/plugin.json` now declares `"wicked_vault_version": ">=0.8.0"` (replacing `"^0.5.0"`, whose `0.x` caret excluded every later minor), in lockstep with `scripts/loom/manifest.py` (`version_pin="0.8"`) and every `<!-- vault-floor -->` doc/skill restatement. `VAULT_RELEASE_REQUIREMENT` in `scripts/qe/lib/vault-evidence.mjs` and the QE docs/help strings now point to `npm i -g wicked-vault@latest` (the manifest-2.1 twin shipped in 0.7.0; 0.8.0 is the current floor).
- **The plugin's Python range stops below 3.15 until its dependencies ship 3.15 wheels.** `pydantic-core` (via `pydantic`) has no CPython 3.15 wheel. A 3.15 default interpreter (the macOS GitHub runners and Homebrew `python@3.15`) made `uv sync` build it from source with Rust, which fails without a toolchain. That blocked wicked-crew's first skills publish (its release smoke S02 on macOS, and any 3.15-only host without Rust). `requires-python` is now `>=3.10,<3.15` (uv.lock relocked at the same lock revision), so uv picks or downloads a 3.14. Lift the bound once pydantic-core publishes cp315 wheels.

## [12.55.0] — 2026-10-14

### Added
- **The editor-plugin builder speaks wicked.editor/2 (PR #1303, DES-EDITOR-PLUGIN-CONTRACT-001).** A protocol-2 editor declares its surfaces: the card in the run's thread, options tabs in the host panel (plugin-rendered, or host-drawn controls), and full screen with Simple/Advanced. The host renders all three from that declaration. The pack schema and `pack check` (new code PK069) require `surfaces` when `protocol` lists 2 and refuse it otherwise, using the same rules as studio's host. `scaffold.py` writes a protocol-[1,2] plugin with all three surfaces (`--surfaces <file>` for your own declaration), and the template implements every part of it while still speaking protocol 1 to an older host. Conformance adds cases 13-16 (surfaces, card, options, full screen) and 17 (a protocol-1 plugin under a protocol-2 host). Cases 13-16 need a studio whose conformance page reads `surface`, `tab` and `mode` and reports options values. On a conformance host that speaks protocol 1 only, cases 13-16 are not run and are reported as a gap, so the 12-case base suite can pass. That report does not certify protocol 2, and crew still requires 13-16 to install a protocol-2 editor. New editor permission: `artifact.theme`.
- **The MCP inspector ships as an editor plugin pack: `packs/garden-mcp-inspector` (PR #1307, DES-EDITOR-PLUGIN-CONTRACT-001 slice 5).** The editor-plugin scaffold made it (kind `mcp-server`, protocol [1,2], sizes inline/pane/full, permissions `artifact.read`, `mcp.session`, `ui.fullscreen`). The card holds the tools, the argument form, Call and the result. The options tabs are Resources, Prompts and the JSON-RPC Log. Full screen shows the whole inspector, and Advanced adds the last call's raw exchange. It follows list pages, shows a list the server refuses as its error, and starts the log over on Restart. Arguments come from the tool's schema, with a JSON box for anything the fields can't express. A tool call is sent only from a click on Call. Install it with `install.py --dir "$(wicked-garden path packs/garden-mcp-inspector)"`. A test re-runs the scaffold and holds the pack to its output.

### Changed
- **Editor conformance tolerates a slow host and checks the options mount (PR #1307).** Each page load and each read proxied to the daemon may take `--timeout` seconds (else `$WG_EDITOR_CONFORMANCE_TIMEOUT`, default 120; it was Playwright's 30 s). No load waits for "network idle", which never comes while studio holds its live socket. The host page's own files are fetched once per run. Case 15 now reads the `host.hello` the editor's frame received: each plugin tab must be mounted as an options instance told that tab, and `host.tab` must switch it to the other tabs and back without a reload. Case 14 checks the card is told `surface: card`. Before, a host page that ignored `tab` passed case 15.
- **Demo videos follow the studio skin by default (PR #1304).** The recorder's stage, title and chapter cards, captions, progress and callouts take their colours and typeface from the operator's studio Theme. It reads them from wicked-crew's `GET /api/v1/appearance/video-palette` (`$WICKED_CREW_URL`), replacing the fixed grey palette and its red accent (`#ee0000`). A storyline's `brand.accent` still overrides the accent. With no daemon, the stage uses a neutral grey-and-slate look.
- **deps:** Playwright 1.64.1 (PR #1305) and motion 14.2.0 (PR #1302).

## [12.54.0] — 2026-10-12

### Changed
- **QE acceptance needs an isolated reviewer; a seat without one records FAIL (PR #1296, #1290).** `qe accept` runs the writer, executor and reviewer as separate workers (a fresh context per step, whose reply returns to the pipeline), so a claude QE seat no longer ends its turn on the writer's test plan. The reviewer is never run inline. **QE seat change:** with wicked-core-ts 0.9.9 or later (wicked-core#917), QE acceptance works on every seat: the engine runs the reviewer as its own isolated reviewer turn, and when no reviewer is possible the operator's approve at the `qe_reviewer_unavailable` gate is the judgment, labelled "judged by operator". On an older engine (core-ts 0.9.8 or earlier) a seat that cannot run an isolated sub-agent (for example pi or codex) records FAIL `inconclusive — no isolated reviewer`: it fails closed, never a false PASS.

### Added
- **Engine-run reviewer phases for accept (PR #1299).** `accept --phase evidence` and `accept --phase review --evidence <dir>`: inside a governed run the engine can run the isolated reviewer as its own fresh session on any seat; the verdict carries `review_session`. `--phase all` (direct use) is unchanged. Takes effect once a wicked-core release with the engine side ships.
- **`mcp.session` editor permission (PR #1298).** Granted per editor build by its install consent, with no global allow; the install plan lists the grant; a consent choice is bound to the plan it showed; the editor-scaffold skill documents the `mcp-server` kind (`refs/mcp-server.md`). Needs wicked-core-ts 0.9.8+ and a wicked-crew release that accepts `mcp.session`; older crews refuse it (fail closed).
- **Check the chosen stack's built-ins first (PR #1297, POL-2101).** Governed workers, engineering plan/review, archetype build/review and mcp-scaffold check what the chosen stack already provides before writing code, record the check, and justify duplicates; reviewers flag every duplicate of a built-in.

## [12.53.3] — 2026-10-11

### Reverted
- **The inline claude-QE pipeline (PR #1291, shipped in 12.53.2) is reverted by operator ruling.** It removed QE's reviewer isolation. 12.53.3 restores 12.53.1's QE behaviour. Known issue (wicked-garden#1290): a claude-seated QE unit often ends its turn before a verdict. Workaround: put the QE step on a pi seat.

## [12.53.2] — 2026-10-11

### Fixed
- **qe accept runs in one turn inside a governed unit (PR #1291, #1290).** With `WICKED_RUN_ID` set, `wicked-garden-qe` accept runs writer → executor → reviewer inline in one turn, with no sub-agent dispatch, and ends only on the recorded verdict. A claude QE seat no longer ends its turn on the writer's test plan.

## [12.53.1] — 2026-10-11

### Fixed
- **One wicked-ledger resolver, `$WICKED_LEDGER_PKG_DIR` first (PR #1284, crew#951).** `wicked-garden-qe` accept, the gate and the campaign scoreboard resolve wicked-ledger through one resolver that honours `$WICKED_LEDGER_PKG_DIR` first (wicked-crew 0.9.7 sets it for a governed run), so a governed QE unit records its verdict without the repository installing wicked-ledger.
- **Learn: the author computes claim ids (PR #1288, E2E F-LEARN-1);** synthesize leaves them.

## [12.53.0] — 2026-10-11

### Changed
- **Learned code facts are filed as knowledge, not memory (PR #1285).** repo-learn submits code facts as knowledge proposals, and the shim lifts its refusal of `kind_type: "knowledge"` and requires each proposal's `source`. Needs wicked-estate 0.29.2+ (estate K3, the knowledge-proposal type); an older estate refuses the proposal.

## [12.52.1] — 2026-10-11

### Changed
- **The memory durability gate refuses only the unambiguous (w9-memfix3, PR #1283).** `store` / `capture-batch` refuse a body under 40 characters, a bare id / SHA / version, and first-person progress narration. Ids, versions, SHAs, PIDs and date words inside a body are returned as `warnings` and the store succeeds. "Keep SQLite >= 3.35.0 because RETURNING …" and "CRC32 polynomial edb88320 … database commit …" are stored. The three-month test in the mem skills is the agent's judgment.

### Fixed
- **Relative-path worktrees resolve to their main checkout's project scope** (`gitdir: ../../.git/worktrees/run` is resolved against the `.git` file, and `commondir` is followed), not `project:..`.

## [12.52.0] — 2026-10-11

### Changed
- **Learn indexing reads what merged and replaces a topic by its source (PR #1280).**
  - `scripts/learn/index.py --ref <ref>` reads `.wicked/knowledge/` at a git ref, never the working copy. wicked-crew's learn schedule passes `origin/<default>`.
  - When estate advertises `knowledge.forget` (estate K1+K2), each topic becomes one `knowledge.ingest {replace_source: true}` carrying `observed_at` and `source_rev`, and a topic with nothing left is forgotten by its source.
  - An older estate keeps the per-revision scope fallback.

## [12.51.1] — 2026-10-11

### Fixed
- **Memory scope is the checkout, not the cwd (w9-memfix2, codex post-merge review of #1274).** `project:<name>` now comes from the git checkout (a linked worktree resolves to its main checkout), so recalling from `app/src` sees what was stored from `app/`; `WICKED_ESTATE_MEMORY_SCOPE` is the configured project for both capture and recall. Two unrelated checkouts with the same name still share a scope unless one is configured.
- **The durability gate keeps durable constants and constraints.** A version is refused only next to release status ("released 2.4.1"), so "keep SQLite >= 3.35.0 because RETURNING" is stored; a hex run counts as a commit SHA only when long (>= 12) or in commit context, so a CRC32 polynomial or a colour is kept.
- **repo-learn no longer submits unapprovable knowledge proposals.** Estate promotes only `memory` and `policy:*`, so the shim refuses `kind_type: "knowledge"` and repo-learn lists those objects as pending in its report until estate's knowledge proposal type ships.

## [12.51.0] — 2026-10-11

### Fixed
- **`wicked-garden-qe` setup scaffolds the ledger root with Python (wicked-core#881, wicked-crew#951, PR #1277).** It no longer uses a shell `mkdir` of `$WICKED_QE_LEDGER_DIR`. A governed run's write fence judges a shell write target as written, and the unexpanded variable read as a path inside the worktree, so a governed QE unit's scaffold was refused (rig run 46fb2c04). With wicked-core#889 (core-ts 0.9.2), the QE unit runs garden's pipeline into its own roots.


## [12.50.0] — 2026-10-11

### Added
- **`wicked-garden-learn`: learn a topic or an event into the repository as cited knowledge (PR #1273).** It is the skill behind the `learn` workflow. The run scopes, researches with sources, synthesizes a claims ledger, walks the operator through it in chat, and authors `.wicked/knowledge/<slug>/` plus text-only skills.
  - Every claim carries its source URL and `observed_at`.
  - A refresh proposes only changes (confirm, supersede, contradict, retire) and never deletes.
  - `scripts/learn/check.py` is the deterministic provenance and skill lint.
  - `scripts/learn/index.py` replaces a topic's estate knowledge scope from merged content, and refuses inside a governed run.

### Changed
- **The estate client follows estate's paging cursor to the whole answer (estate#279, PR #1272).**
- **Memory creation keeps learnings, not narration (w9-memfix, PR #1274).**
  - The Stop hook's regex fact extraction and its auto-memorize drain are removed: `scripts/mem/session_fact_extractor.py`, `scripts/mem/auto_memorize.py`, and the `wicked.garden.fact.extracted` event. They filed about 333 sentence fragments as semantic facts.
  - `pre_compact` saves a working memory only when tasks are in progress, always scoped `project:<cwd-basename>` (it wrote one empty, unscoped "WIP snapshot" per compaction).
  - Memory recall (`recall`, `sources`, the hooks' context backend) defaults to the current project and its ancestors; every scope is the explicit `scope_prefix: ""` opt-in. `recall`/`sources` pass the repo intent, so faceted repo-learn memories are reachable, and `sources` labels every item `memory · <kind> · <date> · <scope>` or `knowledge · src <source>`.
  - `store` / `capture-batch` refuse non-durable content (SHAs, versions, PR/run ids, PIDs, "today", first-person narration, under 40 chars) and source-cited claims (knowledge: use `write`). mem-capture and mem store apply the durability and told/witnessed/decided tests; the event → episode row is gone.
  - Shim proposals need `facets.project`; repo-learn proposes code facts as `kind_type: "knowledge"` (`content, class, source, source_rev`) and never graph metrics.

## [12.49.0] — 2026-10-11

### Added
- **`wicked-garden-editor-scaffold`: build, check and install an artifact editor plugin (X3, PR #1269).** A new skill plus `scripts/editor/`.
- **Inventory-report codebook (crew#721, PR #1266).** An enumerating step says whether its list is complete.

### Fixed
- **QE acceptance inside a governed crew run records into the run's ledger, not the worktree (wicked-crew#951, PR #1270).** When `WICKED_QE_LEDGER_DIR` is set, it is the ledger root. A governed run hands its QE unit the run's own ledger, outside the worktree, this way.
  - The preflight config check, setup's scaffold and `config.json`, accept's evidence dir, the executor and reviewer briefs, and the vault-record argument all use that root.
  - accept resolves it through wicked-ledger's `resolveLedgerRoot`.
  - Before, a governed `qe accept` wrote `<worktree>/.wicked-qe`; the run's guard discarded it, the PASS with it, and delivery was refused.

### Changed
- **`wicked_ledger_version` is `^0.6.0`** (PR #1270): `resolveLedgerRoot` honours `WICKED_QE_LEDGER_DIR`. The QE runner requires wicked-ledger `^0.5.0` (PR #1267).
- Docs: guidance and the site say what ships, and what blocks vs what advises (PR #1265). Python 3.15 (PR #1268).

## [12.48.0] — 2026-10-09

### Added
- **mcp install: `--target worker|operator` and `--dry-run` (wicked-core#820, PR #1263).** Per the operator ruling, `install.py` registers a server only in program-owned places by default (`--target worker`): the staged copy under the install root, the crew MCP tools registry, and the worker seats' CLI configs under the worker home (`$WICKED_WORKER_HOME`, else `~/.wicked-worker`). `--target operator` also writes the operator's own CLI configs. `--dry-run` writes nothing and prints the consent gate's plan as one JSON line: each choice with its exact absolute write list and `operator_owned` flags, from the installer's own dry run. It never downloads the installer.
- **mcp TypeScript template: query-parameter API keys (wicked-garden#1261, PR #1263).** `auth.queryParam` (api-key scheme only) sends the key as a query parameter, added after the boundary check and never settable by an argument. One credentials carrier feeds both the request and the error scrub, which removes every credential sent (raw, URL-encoded, JSON-escaped) from upstream error bodies and from transport errors before the span or the caller sees them.

### Fixed
- **mcp scripts no longer default to `:7701` (wicked-garden#1258, PR #1263).** `install.py` and `openapi.py` take the daemon only from `--crew-url` or `$WICKED_CREW_URL`, and exit 2 naming the remedy when neither is set. A guessed port had sent a worker to another daemon's registry. The skill text lists keys on `$WICKED_CREW_URL`.
- **demo walkthrough: a `join` over an `artifact` source can pass (wicked-garden#1246, PR #1262).** An artifact source now joins as its sha256. Before, it always joined as `null`, so a lint-clean storyline could never pass that chapter.

### Changed
- Dependencies: TypeScript 7 for the MCP scaffold and the site (#1259), playwright 1.64.0 (#1257), motion 14.1.0 (#1260), werkzeug 3.1.9 / astro 7.3.8 / sharp 0.35.5 (#1256), wicked-ci 1.4.1 (#1241).

## [12.47.0] — 2026-10-09

### Changed
- **governed-worker evaluator rule E4: "the same as X" is judged on values, from both sides (wicked-garden#1253, PR #1254).** For an acceptance item that says the new work matches an existing surface ("the form's posture", "the same body as the launch form"), the evaluator derives the value X actually produces — from X's own code path or the run's recorded output — quotes it with `file:line` beside the new code's value for the same inputs, and compares them. Field presence, a matching label or a creator-pinned test value is never the evidence; a difference is a Critical, and an underived X-side value is not a PASS. The rule carries the S19a case (`before:1` pinned by the creator vs the form's `before:2`) as its worked FAIL example, and the review archetype's assess step points parity items at it.

## [12.46.0] — 2026-10-09

### Fixed
- **`mcp-scaffold` TypeScript template: a server with generated tools starts (wicked-garden#1249, PR #1251).** `src/tools/generated.ts` handed each `tools.json` entry's plain JSON Schema to fastmcp 4.22, which accepts only a Standard Schema, so any non-empty `tools.json` (branch A, the conversion-service path) made the server exit at startup ("parameters must implement Standard Schema") and the conformance tests time out. Each schema is now wrapped in fastmcp's `jsonSchemaAdapter`, validated with `ajv` + `ajv-formats` (now direct dependencies instead of fastmcp's optional peers). The example `echo` tool is registered only while `tools.json` is empty, so a generated server exposes exactly its generated tools. An upstream 4xx/5xx reaches the caller as `HTTP <status>: <excerpt>` with every credential the server sent scrubbed and the excerpt bounded to 300 characters. `<KEY>_BASE_URL` may change the path but never the origin: the credential follows the base URL, so another host is an edit to `mcp-server.config.json`. Tests: the template's vitest suite boots a copy of the built server with a one-tool `tools.json` against a local stub (lists only that tool, calls it, rejects a call missing a required argument) and `test/hardening.test.ts` pins the scrubbing and the origin rule; `tests/mcp/test_mcp_scaffold.py`'s npm end-to-end also probes the built server with a generated tool and now runs in CI.
- **`mcp-scaffold` install: a key held by a different registry server is refused, not "updated" (wicked-garden#1250, PR #1251).** `scripts/mcp/install.py` reads `GET /api/v1/mcp/servers` before staging and again right before the save: an entry under the key that is not this install (another `kind`, command or args — e.g. a REST server with the same name) exits 1 naming it and the two ways out (another key, or remove that server first), writing nothing to the registry; an unreadable registry (not a 404) refuses too. The skill's scope phase lists the registry's keys before picking one.
- **Walkthrough probes learn the fixture's port (wicked-garden#1248, PR #1251).** The recorder starts the fixture on a free port but spawned probes with only `DATA_DIR`, so a probe reading the app over HTTP could not reach it (curl exit 7, the chapter FAILed while the app was right). Probes now also get `PORT` and `BASE_URL` (`http://127.0.0.1:$PORT`). The lint flags a probe argv with a literal loopback port (`probe_port`) and a `fixture.env` that pins `PORT` or `BASE_URL` (`fixture_env`); `refs/walkthrough-author.md` documents the probe environment and the `["sh", "-c", "curl -sf \"$BASE_URL/..\""]` pattern.

## [12.45.0] — 2026-10-08

### Fixed
- **Walkthrough: `record` re-runs the storyline lint before it records (wicked-garden#1240, DES-walkthrough-proof §4.4 step 1).** The storyline may have been edited since the `walkthrough_plan` step linted it, so `scripts/demo/walkthrough.mjs record` now runs `lintStoryline` on the storyline it loaded, against the tree it staged (`git archive` of `WICKED_TREE` plus the `fixture.reuse` links, so a `fixture.start` script must be one the tree under review declares), after staging and before the fixture starts. Any finding refuses: `result.json` `{overall: "INCONCLUSIVE", cause: "storyline_refused", reason: "lint: <rule> at <where>: <detail>; ..."}` with every chapter listed INCONCLUSIVE, `progress.json` and the seal line written, exit 0 — nothing is started, filmed or captured. Without `jq` the lint cannot run a check's negative samples and fails closed (`negative_unverified`). Recorder test storylines now pass the lint through `tests/demo/fixtures/lint_complete.mjs` (a negative sample on every check, plus passing pad checks — a `#status` locator, a `probe.mjs` probe, their join, one guard — for any class a chapter lacks, checked after the chapter's own `run()`); tests that pinned a path the lint now refuses first assert the named refusal, and three new tests pin it (a tautology negative, the unpadded fixture, a `fixture.start` script not in the tree). The demo skill and `refs/walkthrough-author.md` say record re-runs the lint.

## [12.44.0] — 2026-10-08

### Added
- **`mcp-scaffold`: the `openapi` and `install` actions (DES-mcp-server-workflow rev 2, slice 2 of 2).** `scripts/mcp/openapi.py` turns an OpenAPI 3 document into the server's `tools.json` through wicked-crew's conversion service — `POST /api/v1/mcp/servers/preview` with `{name, kind: "rest", url, openapiUrl | openapi, operations?}` at `--crew-url`, else `$WICKED_CREW_URL`, else `http://127.0.0.1:7701` — writing `{"source": {specUrl|specFile, baseUrl, convertedAt}, "tools": [{name, description, inputSchema, annotations, class, rest}], "skipped": [...]}` and setting `baseUrl` in `mcp-server.config.json`; it refuses to overwrite generated tools, never sends a `secret`/`auth` key, exits 1 carrying the daemon's refusal and exits 2 when no daemon answers ("write the tools by hand (branch B)") — it never invents tools. `scripts/mcp/install.py` installs or updates the built server for running, idempotent by the config's `key`: it locates the one `mcp-server.config.json` (`--from-run` under `$WICKED_TREE`, or `--dir`), builds and stages `dist/` + manifests into `<root>/<key>/next/` (`~/.wicked/mcp-servers` unless `--install-root`/`$WICKED_MCP_INSTALL_ROOT`; `--from-npm <pkg>@<ver>` installs a published package instead), smokes it with `probe.py --env <SERVER>_TOKEN` (a failure naming that variable is `pending_credential`, disclosed; any other failure exits 1 with `current/` untouched), swaps `current/` → `previous/` and `next/` → `current/` so the command `node <root>/<key>/current/dist/server.js` never changes, registers it in crew's MCP registry with `auth: {ref: "env:<SERVER>_TOKEN"}` — the one-secret contract: a reference the daemon resolves, never a value (`secret_missing` → `registered: false` with both remedies; no daemon → the reason; an existing key → `registered: "updated"`), writes the operator's CLI MCP configs only through `wicked-installer mcp upsert` (an installer without the verb is reported as skipped), and records `<root>/<key>/installed.json` `{key, version, source, command, args, envNames, installedAt, registered, smoke}`. `--uninstall <key>` deletes the registration, the CLI entries and the root. Exit 0 staged, 1 staging/smoke/registry failure, 2 bad arguments. The skill gains both actions, the `mcp-server` workflow's per-phase guide (scope, source-discovery, design, build, install) and the "Use when" phrases; the core router row is now `scaffold · openapi · probe · install`. Tests: `tests/mcp/test_mcp_openapi.py`, `tests/mcp/test_mcp_install.py` (stub `npm` and `wicked-installer` on PATH, a local http.server as the daemon, a real smoke probe).
- **`mcp-scaffold`: a TypeScript server template, now the default (`scaffold.py --lang typescript`; DES-mcp-server-workflow rev 2, slice 1 of 2).** `skills/mcp-scaffold/assets/typescript/` is a whole project: fastmcp 4 on Node >= 22, loglayer (OpenTelemetry plugin, redaction by name, a console transport bound to stderr — stdout carries protocol frames only — and a request-scoped child logger through `AsyncLocalStorage`), OpenTelemetry through `@opentelemetry/sdk-node` (spans `mcp.tool.call` and `http.client.request`, instruments `mcp.tool.calls`/`mcp.tool.duration`/`mcp.tool.errors`; the OTLP trace, metric and log exporters are armed only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set, otherwise nothing leaves the process), and authentication on every tool (`canAccess`; httpStream refuses a request without `MCP_SERVER_BEARER` with 401). The server reads ONE secret, `<SERVER>_TOKEN` (bearer token, API key, basic password or OAuth2 client secret, as the scheme says) — the one variable crew's broker and registry inject — and fails at startup naming it; every non-secret parameter lives in the committed `mcp-server.config.json` (`key`, `version`, `transport`, `baseUrl`, `auth`, `rateLimitPerMin`). `defineTool` wraps each tool in the span, the child logger, the instruments and a per-tool token bucket; `src/tools/generated.ts` registers every `tools.json` entry (the conversion service's output) with annotations derived from its class, calling `src/rest.ts`, which pins scheme/host/port/base path, sends allowlisted arguments only, never follows a redirect, refuses auth and hop-by-hop headers from arguments and retries 429/5xx for read tools only. `npm test` builds and runs a stdio conformance smoke (initialize, tools/list, tools/call; a missing secret exits non-zero naming the variable; httpStream 401) and a per-tool contract-test shape. Every `.ts` file starts with an SPDX line. `scaffold.py` copies the directory stamping the name, its env prefix and the year; `--out` may be an existing directory, but every file it would write must be absent — it refuses naming the first collision and writes nothing. `node` and `python` stay as the dependency-free one-file templates. `probe.py --env NAME` passes exactly that variable through to the server (never printed) and, on a failure, reports only which of those names the server's stderr mentioned (`stderrNames`). The skill gains the skeleton's contract and a "Steering this server follows" checklist (MCPS-1001…1007, sourced from wicked-core's `governance/packs/mcp-server`). Tests: `tests/mcp/test_mcp_scaffold.py` (default lang, stamping, SPDX, no secret values, scaffold into a populated dir, collision refusal, `--env` passthrough; the npm install/build/lint/test/probe end-to-end behind `WICKED_GARDEN_E2E_NPM=1`).

### Changed
- **Governed-worker floor: foreground evidence, tool debris under the notes root, verdict scope (wicked-garden#1229, #1223).** New **C6**: no turn ends with tasks pending — the done-when recipe runs in order in the foreground with each command and exit code pasted; "running in the background" is never a closing line (three creator attempts in run ad5a4ca7 ended that way, F35). New **C7**: reporter output, coverage, screenshots, logs and scratch files go under the unit's notes root (`$WICKED_NOTES_ROOT` or the path the brief names), never in the repository — pass the tool's output flag or delete the file before the turn ends (S17b left a 2.3 MB `.vitest/json/output.json` in the worktree; crew's deliver skip-list, wicked-crew#861, is the backstop). **C2** now reads: a failure called pre-existing cites its run on the base tree (command + exit code) or it is a failure. New **E3**: every verdict item is in scope unless a human ruling strikes it by name (companion to wicked-core#760). Provenance rows added; `tests/test_governed_worker_rules.py` pins the text.

### Fixed
- **Walkthrough: the `lint` action the `walkthrough_plan` pin calls now exists, and `record` reads the storyline the author wrote (wicked-garden#1231, the garden half of wicked-core#753).** The engine pins `walkthrough_plan` to `"${WICKED_GARDEN_ROOT}/scripts/wicked-garden" run scripts/demo/walkthrough.mjs lint --root "${WICKED_EVIDENCE_ROOT}"`, but `walkthrough.mjs` accepted only `record|seal` and exited 2 with usage — so every walkthrough was denied, storyline or not. `lint --root <author dir>` (new `scripts/demo/walkthrough-lint.mjs`, DES-walkthrough-proof §4.5) imports `<author dir>/storyline.mjs`, prints `{ok, storyline, chapters, checks, findings: [{rule, where, detail}]}` and exits 0 only with no finding (1 with any, 2 on a usage error; `--root` defaults to `$WICKED_EVIDENCE_ROOT`). It refuses: a missing or unloadable storyline; an empty plan; `baseUrl` other than `"fixture"`; a `fixture.start` that is not a plain argv, runs inline code (`-e`, `-c`, `--eval`, ...), names an absolute path or `..`, or (with `--tree <dir>`) a script the tree does not hold; a secret-shaped `fixture.env` name; a chapter without `proves` step ids (with `--steps a,b`, ids outside the plan), without a `locator` (on_screen) check, without a `probe`/`artifact` (state) check, or without a `join` (cross_check) of the two; a walkthrough without a `guard` (must_not_happen) check; unknown check kinds, a locator without a selector, a probe not in `fixture.probes`, an artifact path escaping `DATA_DIR`, a join not naming two earlier checks; a `verify` that is not `jq_pred` or that `jq` rejects; and a check with no `negative` sample or whose verifier PASSES one of its samples (a tautology; run through `jq -e` exactly as the vault does, failing closed without `jq`). `record` took its storyline from `<dirname(WICKED_EVIDENCE_ROOT)>/author/<WICKED_RUN_UNIT>/` — the unit **ordinal** — so a storyline written where the engine said was reported "storyline not found"; it now reads `--storyline`, else `$WICKED_WALKTHROUGH_AUTHOR/storyline.mjs` (the author dir wicked-core's `record_launch` hands it), and with neither refuses `storyline_refused` naming both. The demo skill gains a walkthrough-author section and `refs/walkthrough-author.md` (where the file goes, every rule id, a passing example the tests lint). Tests: `tests/demo/test_walkthrough_lint.py` (27: a clean pass, the exact pinned launcher command, one per rule, the documented example, a storyline that throws while read still gets a report), `tests/demo/test_walkthrough.py` (4: the author dir is read with an ordinal `WICKED_RUN_UNIT`, a missing author storyline names its path, no source refuses by name, the unjailed result lists the author storyline's chapters). The record tool does not yet re-run the lint before recording (§4.4 step 1); that follows separately.
- **`mcp-scaffold` TypeScript template: the conformance smoke no longer times out on a loaded host.** Loading fastmcp and the OpenTelemetry SDK can take well over 10 s when the machine is busy; the stdio exchange now waits up to 60 s, the httpStream readiness poll up to 60 s, `testTimeout` is 90 s, and the npm end-to-end test (`WICKED_GARDEN_E2E_NPM=1`) probes with `--timeout 30`.
- **CI no longer installs the retired `wicked-loom` package; the trust-spine tests need only node + wicked-vault (closes the wicked-garden#1132 residual).** Loom runs in-process (`scripts/loom/`, absorbed from wicked-loom), but `.github/workflows/test.yml` still ran `npm i -g wicked-vault wicked-loom` and `tests/qe/test_prove.py` / `tests/e2e/test_e2e_gate_cli.py` skipped (or, under `WICKED_REQUIRE_E2E=1`, failed) unless a `wicked-loom` binary was on PATH — and then pinned `WICKED_LOOM_BIN` to it, so CI exercised the deprecated external binary instead of the in-process gate garden ships. The tests now require node + a resolvable vault only, pass `WICKED_LOOM_BIN` through only when the caller set it, and CI installs `wicked-vault` alone. `docs/cross-cli-skill-format.md` no longer describes the deleted cross-CLI baseline or its `--write-baseline` flag, and the repo's agent guide (`.claude/CLAUDE.md`) no longer calls wicked-loom a required peer. Proof: `WICKED_REQUIRE_E2E=1 python3 -m pytest tests/qe/test_prove.py tests/e2e/test_e2e_gate_cli.py` → 17 passed with only `wicked-vault` on PATH.

## [12.43.0] — 2026-10-05

### Fixed
- **Walkthrough tool: the proof root is what crew's walkthrough view and acceptance read (wicked-garden#1208).** `scripts/demo/walkthrough.mjs record` wrote only `{key, verdict, failed_at_sec}` per chapter, `progress.json` only at the end, its segments under `<root>/segments/`, no planned chapter list and no stitched take — so crew's view (`GET /runs/:id/walkthrough`, WT-W1) showed "Starting the app" for the whole recording, then a failed chapter by its key with no title, no check, no frame and nothing to watch. The tool now writes crew's contract: `chapters.json` (`{key, title, blurb, tags, resets}`) before the app starts; `progress.json` `{state: "starting_app"}` → `{state: "recording", chapter, index, total}` per chapter → `{state: "judging"}`; `result.json` with a top-level `tree` and per chapter `title`, `takes`, `failed_at_sec` (the earliest failing check's `at_sec`, else the take's `failure.json` — DES §4.5), `failed_frame` (the earliest failing on-screen check's frame, else one cut from the take at `failed_at_sec`), `proves`, `legs` and `checks[] {id, kind, sentence, passed, at_sec, evidence[] (root-relative paths), vault_entry, detail}`; the segments under `demo-video/segments/<key>/`, and the take stitched from each chapter's kept video (the good take, else the failed take the recorder kept) into `demo-video/demo.mp4` with `demo-video/chapters.md` markers and `demo-video/poster.jpg`. **The seal is now the form crew recomputes** (`walkthrough-acceptance.ts`, WT-W2): sha256 over `"<sha256 hex>  <posix relative path>\n"` lines in UTF-8 byte order — the tool hashed `"<path>:<sha>\n"` in locale order, so every live take would have been denied as "walkthrough evidence changed after it was sealed". Like crew, the seal refuses a root holding a link or a non-regular entry outside `app/`/`data/`, or a file it cannot read: `record` then writes `INCONCLUSIVE` with `cause: unsealable_root` and prints the seal line with `bundle_sha: null` (crew reads it as not sealed and denies); `seal --root` exits 1 and says why. A chapter whose take failed has its kept video published at `demo-video/segments/<key>/segment.mp4` too (a copy; `guard.json` and `failed-<take>/failure.json` still say it failed), since that is the one path crew reads a chapter as recorded from. A segment key outside `^[a-z0-9][a-z0-9-]*$` (what `record.mjs` and crew accept) is refused as `storyline_refused`, naming the key, instead of being dropped by the view silently. `record.mjs` exports `stitchParts` (the one stitch, also used by its own `--stitch`) and `extractFrame`. Tests: `tests/demo/test_walkthrough.py` (the seal against a Python recompute of crew's form, `chapters.json`, the running progress read mid-take, the key rule, and a PASS+FAIL recording checked field by field).
- **`_estate_client.py` keeps estate's diagnostics block (wicked-garden#1211).** The shim read `content[0]` of an MCP result only; estate's RetrievalTools put `STALENESS:` (and since estate#242 `CLAMPED:`, plus `LEXICAL-FALLBACK:`) in the second text block, so every skill going through the shim could not tell a stale or clamped answer from a fresh, complete one. `_unwrap_blocks(envelope)` returns `(payload, diagnostics_lines)`, `call_blocks(tool, arguments)` returns `{"result", "diagnostics"}`, and the CLI's `call` action — the command every skill names — prints `{"result": …, "diagnostics": [...]}` so the seat reading stdout sees the marker (additive: `result` is where it always was; a consumer that never reads `diagnostics` sees no change). `call`/`_unwrap` keep their one-value contract. The search skill and its hotspots ref say where the marker now appears. The governed read-verb allowlist the skill lint mirrors (`tests/test_skill_governed_grounding.py`) is unchanged: wicked-core's `ESTATE_READ_VERBS` still lacks `lineage`/`traverse`/`hotspots` (wicked-core#729 open), and garden must not coach a verb the fence denies.

### Changed
- **Domain vendor: the schema bundle `VERSION` follows the owner to 1.2.1.** wicked-core#699 bumped its governance schema bundle to 1.2.1 (conformance-rules 1.2.0 declares the DC-S1 project-rule fields it already documented). `skills/domain/vendor/VERSION` now matches, so `tests/domain/test_schema_vendor_pin.py` passes again against a current wicked-core checkout. `domain-model.schema.json` is byte-unchanged, and documents still carry `schema_version: "1.0.0"`.

## [12.42.0] — 2026-10-03

### Changed
- **Demo recorder: encodes while it records; no frame file touches disk.** Before, `scripts/demo/stage.mjs` wrote every changed screencast frame as a JPEG (q95, 1920x1080: ~8 MB/s, about 5 GB per 10-minute take) and `postprocess.mjs` encoded them afterwards from an ffconcat list. Now a 30 fps ticker hands the newest screencast picture to an ffmpeg child over stdin (`-f image2pipe`), which writes the take's master `segments/<key>/capture.mp4` live: H.264 at a near-lossless CRF 12 with one-second fragments (`+frag_keyframe+empty_moov`), so a take that dies leaves a file that plays up to its last complete second. Master frame k is the picture at t0 + k/30, so wall clock → video time stays one line and `videoClock()` keeps its contract (`outAt`, the trim, the time-lapse spans). `buildVideo()` is now a cut of the master: `trim` for the opening, a `select` that keeps one frame in `factor` across every `Stage.fast()` span and re-times the rest back to back, the chapter markers, the final CRF 17 pass; no frame files are read. Each segment keeps `capture.mp4` + `timeline.json` (what `--reencode` re-cuts from) in place of `frames/`; a failed take's `failed-<take>/` keeps the master only when no video could be cut from it, as it kept the frames. The timeline is rewritten at every mark, so a recorder killed mid-take leaves a cuttable master and clock. A dead encoder fails the take at its next step (`encoder_failed`) instead of filming into nothing. `DEMO_KEEP_FRAMES=1` also dumps every screencast frame to `frames/` (with `timeline.json` `frames` timestamps) for debugging. Measured on one take against the 12.41.0 recipe run on the same frames: see `tests/demo/test_live_encode.py` (SSIM against the frames recipe and against a lossless build of the frames; the pipe's video is as close to the frames as the single-encode recipe was). `contact_sheet.py` already read the video. Timelines recorded by earlier versions (frames, no master) are not re-cut: re-record the segment.

## [12.41.0] — 2026-10-03

### Added
- **Demo: `walkthrough.mjs record` turns a storyline into a sealed, vault-checked proof (WT-G2, DES-walkthrough-proof §4.4–4.7).** `wicked-garden run scripts/demo/walkthrough.mjs record` reads `WICKED_EVIDENCE_ROOT`, `WICKED_RUN_ID`, `WICKED_RUN_UNIT` and `WICKED_TREE` and copies the storyline into the root. It `git archive`s the tree into `<root>/app/`, starts the fixture by argv on a free loopback port with `DATA_DIR=<root>/data`, and records each segment through the existing recorder with the fixture origin as the one writable origin. At each `ctx.check(id)` it captures by collector: `locator`, `probe` (parses json, jsonl, sqlite-json or text), `artifact` (under `DATA_DIR` only; absolute paths and `../` are refused), `guard` (foreign writes, console errors) or `join`. Captures are recorded into a vault anchored at `<root>/vault/`, never an ancestor vault, under a contract derived from the storyline, and each chapter is cross-checked. A chapter is PASS only from the vault's cross-check. A failing verifier or a check that is never reached is FAIL. A vault, `jq` or ledger that is missing or failing makes the chapter INCONCLUSIVE, never PASS. `unjailed_host`, `fixture_unavailable`, `storyline_refused` and the disk cap list every chapter as INCONCLUSIVE. Ledger rows (`crew_run_id`, `step_id`, `tree`, `take`) and a 2.1 manifest per chapter with `scenario_evidence.walkthrough` go under `<root>/.wicked-qe/`. Last, the tool writes `result.json` and `progress.json` and prints `WALKTHROUGH-SEAL` (`tree`, `storyline_sha`, `contract_shas`, `bundle_sha` over every file except `app/` and `data/`, `overall`, `chapters`). `seal --root` recomputes it. `record.mjs` exports `makeSegmentRecorder` and `stage.mjs` takes a console handler that is attached before navigation. Tests: `tests/demo/test_walkthrough.py` against `tests/demo/fixtures/`.

## [12.40.0] — 2026-10-02

### Added
- **QE ledger rows name the governed crew run they were written in (WT-G4, DES-walkthrough-proof §4.14).** Inside a wicked-crew run (`WICKED_RUN_ID` set), the qe-runner's `runs` row (`scripts/qe/runner/src/evidence.mjs`), the gate's `verdicts` row (`scripts/qe/lib/gate.mjs`), the accept playbook's run and verdict rows and every QE specialist's verdict write carry a top-level `crew_run_id`, so crew's acceptance reader attributes the QE run `kind: 'stamped'` instead of inferring it from the run's lifetime. Outside a governed run nothing is stamped. One helper, `scripts/qe/lib/crew-run.mjs`.
- **`mem`: the decision-report codebook for wicked-crew's chat recorder (DC-S5, DES-decision-capture §4.3.3).** `skills/mem/refs/decision-report.md` (under 2 KB, strict frontmatter) tells a chat seat how to end its reply with a fenced `wicked-decisions` JSON block: `quote`, `decision_text`, `type`, `codify`, `ambiguous`, `steering_type`, `approves_proposal`, `same_as`. The unit is the (previous reply, operator message) pair: when the operator approves or picks from the seat's proposal, `decision_text` is written from the approved proposal plus any amendment, never from the operator's short wording. Labels are suggestions; crew decides what is remembered. `tests/mem/test_decision_report_codebook.py` pins the size, the parse, the vocabulary and the pair rule, plus a local-only copy guard against the operator corpus.
- **Packs: `wicked-pack.json` spec 2 with `editors[]` and `blocks[]`, and `pack check` for them (EP-G1, DES-artifact-editor-plugins §5.2).** A spec-2 manifest keeps every spec-1 field and adds artifact editors (one self-contained HTML entry inside the pack, pinned by sha256, with kinds, sizes, protocol and permissions, each with its reason) and blocks (the preset that produces the pack's kind, with the pack skills it uses). `domains` becomes optional when `editors` is present. Spec-1 packs stay valid. `pack check` gains PK060–PK072, one code and message per refusal: the entry escaping the pack (including by symlink), not one `.html` file, over its limit or the host's 5 MiB cap, a hash mismatch, a script/stylesheet/frame loaded from outside the file, an unknown kind/size/permission or one without its "why", a malformed block, a block naming a skill the pack does not ship. A `wicked`/`wicked-*` editor id is refused in every pack, and since this is a structural check, `pack register --force` refuses it too. The JSON schema matches, and now accepts the `$schema` key its own fixture already carried.

### Changed
- **Demo recorder: the fixture origin is the one write door, and a failed take keeps its evidence (WT-G1, DES-walkthrough-proof).** `scripts/demo/readonly.mjs` `armGuard(context, { writableOrigin })` replaces `armReadOnly`: with `record.mjs --fixture-origin <origin>` (a loopback http(s) origin you started for the recording; anything else is refused before recording), writes and page WebSocket frames to exactly that origin pass, and every other write is still aborted and listed. With no fixture origin a recording stays fully read-only. The environment switch that lifted the guard is deleted. A take that fails now keeps its timeline, a video built from the frames it has, and `failure.json` (error, blocked requests, `failed_at_sec`) under `segments/<key>/failed-<take>/`; the stitch and `--reencode` refuse a segment whose last take failed (`failed_take`). `guard.json` gains `take`, `failed` and `writableOrigin`; `recording.json` labels a segment `fixture-writable`.

## [12.39.0] — 2026-09-29

### Added
- **`repo-learn` + `governed-worker`: a capture unit ends with a machine-readable capture report (wicked-core#535, BC-80).** A capture-learnings run whose skill loaded but never ran produced 0 proposals and reported `completed` — nothing told that apart from a repository with nothing worth capturing. The capture unit's output now ends with `wicked-capture-report {"derived": N, "submitted": M, "failed": K}`, **always**, including a degrade and a legitimate 0 (an honest `0/0/0` is a pass). A proposal counts as `submitted` only when the shim answered `{"ok": true, …}`, so `submitted` below `derived`, or any `failed`, is the loss the engine's capture-report floor stops — the derived items are in the unit's fenced `json` block and a human must act on them. Stated in `skills/repo-learn/SKILL.md` ("In a governed run" step 3 and the degrade rules), `skills/repo-learn/refs/capture-proposals.md` and `governed-worker` A4, so every carrier of the honest-counts rule spells it the same way.
- **`mcp` skill: a governed unit reaches MCP tools through the wicked-crew broker on every seat (DES-MCP-TOOLS-001 S4).** `scripts/mcp/shim.py list` answers the tools the unit's capability token (`WICKED_MCP_TOKEN`) may try, each with its class and whether a call runs (`allow`) or waits for approval (`ask`); `scripts/mcp/shim.py call mcp:<server>/<tool> --args JSON` sends the call to the broker (`WICKED_CREW_URL`, `POST /api/v1/mcp/call`) and prints its answer. It prints one JSON object and exits by outcome: `0` ok, `3` denied or withheld, `4` pending approval, `5` unavailable (budget, breaker, upstream), `2` no MCP channel or bad arguments, `1` anything else. The token is never printed. Standard library only. `skills/mcp/SKILL.md` names the commands, the exit codes and the rules (only through the broker, the token is a credential, a denied call is final); `tests/mcp/test_mcp_shim.py` pins the shim against a broker-shaped HTTP server.
- **`mcp-scaffold` skill: build an MCP server the wicked-crew broker can register and govern (DES-MCP-TOOLS-001 S5b).** `skills/mcp-scaffold/` ships two zero-dependency stdio templates (`assets/node/server.mjs`, `assets/python/server.py`) that answer `initialize` (with version negotiation), `ping`, `tools/list` and `tools/call`, with one read and one write example tool. `scripts/mcp/scaffold.py` stamps a template into a directory and never overwrites; `scripts/mcp/probe.py` spawns any stdio server with a minimal environment, runs `initialize` + `tools/list` (following `nextCursor`) and derives each tool's class the way the broker does (`readOnlyHint: true` is read, `destructiveHint` absent or true is destructive, otherwise write; no annotations is write). The skill states the rules the broker relies on: honest annotations, secrets only from the injected environment, stdout for protocol frames only, and first-use approval before any call runs. `tests/mcp/test_mcp_scaffold.py` proves both templates answer initialize + tools/list in CI.

- **Demo recorder is read-only against the app it films (wicked-studio#373, wicked-crew#565).** `scripts/demo/readonly.mjs` aborts every request that is not GET/HEAD/OPTIONS, and every WebSocket frame the page sends, while `record.mjs` records; the segment then fails `side_effect_blocked`, naming each, even when the blocked write made the storyline's own wait time out. A blocked or failed take is never kept as video: it leaves only its `guard.json` (no `segment.mp4`, no `timeline.json` for `--reencode` to rebuild from), and `--reencode` and `--stitch` refuse to run while any segment's last take was blocked, so it is never rebuilt, stitched, or quietly left out. A read-only recording blocks service workers, whose requests the guard's routes would not see. `recording.json` says `readOnly` only when every stitched segment's guard blocked nothing. `DEMO_ALLOW_WRITES=1` lifts the guard, for disposable targets only. Each segment writes `guard.json`, and the stitch writes `recording.json` (`readOnly` is true only when every stitched segment was recorded read-only). `tests/demo/test_readonly_recorder.py` proves no write reaches a local app whose submit button the storyline presses.

### Fixed
- **`claims_scan.py` #1184: the citation rule is now written down and implemented once — a `data-source="path:N"` asserts the text of THE ELEMENT THAT CARRIES IT and is verified against that element's own text, never a sibling's and never a wider block.** Every carrier of a line citation is checked against its own `all_text()`: the element, each inline wrapper between it and its block (previously dropped entirely), and the block. The dedup key is `(source, id(carrier))`, so two inline siblings carrying the same source are two checks against two texts — the layer-5 skip, where a wrong citation on one `<span>` was satisfied by its sibling's text, is gone. Verification now needs a CONTENT word in common (a `STOPWORDS`-only overlap verifies nothing and is reported as such), and a range `path:N-M` is scored against the best span of ITS OWN WIDTH instead of against single lines, so a wide range no longer ties its way to a pass; a verified range is counted and disclosed separately (`cited_ranges`, in the summary as "N by line range"). `add()`'s dedup key gained the detail, so two different bad citations on one element are two findings and `stats["cite_off"]` can no longer disagree with the findings list. The rule is stated in the module docstring, beside `_check_cite_off`, and in `skills/draft/refs/claims.md`. Both sides of the span comparison are scored on CONTENT tokens, so a line sharing nothing but "it is" can no longer outscore the cited line that carries the claim's one content word (which reported a correct citation as `cite-off`), and the finding dedup keys on NODE IDENTITY rather than `path()` — which carries no sibling index — so two sibling carriers with the same text and the same bad source are two findings.
- **`claims_scan.py` cite-off dedup: this file has now produced the same defect class at three layers — `return None` meaning "verified", then the double-report, then this sibling skip (keying the dedup on `path()` instead of node identity) — each fix introducing the next; the next reader should approach this code expecting that pattern.**
- **`claims_scan.py` #1178: a `data-source="path:N"` whose line number is past end-of-file (or ≤ 0) is now a `cite-off` finding instead of silently clamping to the last line and reporting clean.** Both the single-line spec `N` and the range spec `N-M` fail closed when `N > len(lines)`, `N < 1`, or (for the range) `M > len(lines)`, with a detail naming the real file length (e.g., `"data-source README.md:9999 is past end of file (3 lines)"`).
- **`claims_scan.py` #1179: a citation whose overlap with the block text is beaten by a strictly higher-scoring line elsewhere in the file is now a `cite-off` finding instead of silently passing on shared stopwords.** A block whose true text is on line 1, cited at line 2, where the two lines share only stopwords (`"is"`, `"the"`, `"for"`), now produces `cite-off`. The cited line must be the best or tied-best match to pass; the hint message names the nearest-match line.
- **`claims_scan.py` #1181 (three sub-cases): `_check_cite_off` now distinguishes VERIFIED (`""`) from COULD-NOT-VERIFY (`_UNVERIFIABLE` sentinel), which the caller treats as a `cite-off` finding. `None` means path-only citation (no `:N` suffix, nothing to verify); `""` means verified clean.** Could-not-verify cases that previously returned `None` and incremented `cited_lines`: (A) an inline-wrapped citation — `<li data-source="README.md:1"><span>text</span></li>` — is now resolved through the enclosing block's `all_text()` and the block's own direct `data-source` attributes, so the invisible citation is checked against the full block text; (B) a block whose token set is all single characters (e.g. `"7"`) now keeps digit tokens (`len(t) >= 2 or t.isdigit()`), and an empty set after filtering fails closed per the sentinel; (C) a `data-source` that names a directory no longer passes the `is_file()` check, and an `OSError` on one repo now `continue`s to the next rather than aborting the entire search.
- **`claims_scan.py`: a `data-source="path:N"` on an existing file now verifies that the cited lines carry the block's own text — a mismatch is reported as `cite-off` ("data-source README.md:7 does not carry this text — nearest match: line 4") and fails the floor exactly like `dangling-source` (#1176).** Path-only citations remain valid; inherited (ancestor-level) citations are not checked for line content — only per-element citations are verified. The summary line gains `cited_lines (N cite-off)` counts. `skills/draft/SKILL.md` §3 Grounded now instructs authors to re-open the file at the line before writing the citation, and the verdict table's FAIL row lists `cite-off`. `self_check.py` surfaces `cite-off` automatically (it calls `claims_scan.run`).
- **`scripts/ci/validate.py` judges the checkout you asked about, not every tree nested inside it (#1180, second half).** Check 8 walked `root.glob("**/*.json")`, which descends into gitignored scratch (`tmp/` held 11,518 files after run `b7084e9d`) and into nested checkouts — governed-run worktrees are created inside the repo — so an operator running the validator in a run worktree got exit 1 with 5 errors that were pytest's deliberately-malformed fixtures and another tree's files: a failure a correct tree could not avoid, whose obvious wrong fix was to edit the fixtures. The file list now comes from git's own view of the tree (`ls-files --cached --others --exclude-standard`), which is exactly "tracked, or new and not ignored" and reports a nested repository as one opaque entry instead of walking into it; outside a git work tree the filesystem walk remains, now with a warning that says scratch and nested checkouts cannot be excluded. `validate.py` also takes `--root <checkout>` so the tree under judgement can be named (the default is unchanged). `tests/test_validate_scope.py` rebuilds the incident tree and pins both halves, including that the pre-fix glob DOES report the two foreign files. The first half of #1180 (`tmp/` unignored) landed in #1182.

## [12.38.1] — 2026-09-15

### Fixed
- **Drop dangling `wicked-garden-crew-*` / `wicked-garden:propose-process` skill references from `governed-worker` (and a latent workflow ref) that blocked a fresh skills publish (12.38.0 regression).** B18 deleted those `crew-*` / `propose-process` skills, but crew's core-closure body scan doesn't honor the not-a-skill shield, so the vestigial refs failed a fresh skills publish (garden 12.38.0 / crew 0.7.38 smoke S02). Also adds a `scripts/ci/validate.py` dangling-skill-ref guard mirroring crew core-closure, so a dangling reference fails CI at source (#1174).

## [12.38.0] — 2026-09-15

### Changed
- **Wave-2 catalog batch B16 (DES-L6 B14–B17; third of the 40 `qe-*` workers): 10 qe specialist workers (`qe-mutation-test-engineer`, `qe-observability-test-engineer`, `qe-production-quality-engineer`, `qe-release-readiness-engineer`, `qe-requirements-quality-analyst`, `qe-risk-assessor`, `qe-scenario-executor`, `qe-security-test-engineer`, `qe-semantic-reviewer`, `qe-snapshot-hygiene-auditor`) go cross-CLI (fixall L6-B16; D-21 — BC-37 / BC-39).** Each drops its Claude-only frontmatter for the closed key set with `metadata.role: worker` and loses the fork sentence; `qe-security-test-engineer` (1777 → 1015) and `qe-snapshot-hygiene-auditor` (1070 → 621) descriptions are trimmed under 1024 (example blocks dropped, security's two NOT/advisor lists condensed). `qe-scenario-executor`'s "Use the Read tool to read the scenario file" reads "Open the scenario file with your file reader". The `qe-mutation-test-engineer` `VERDICT={PASS|FAIL} REVIEWER=… RUN_ID=…` output footer becomes the D-9 grammar on separate lines and leaves `verdict_spelling.legacy_footer_files` (2 → 1, leaving only `qe-visual-regression-engineer` for B17 — the verdict-spelling test fixture target, whose `legacy_footer_files` entry and `_LEGACY_FOOTER` fixture rows move together in B17). `tests/cross_cli_baseline.json` shrinks by exactly this batch (13 pairs across 10 files → 18; 0 stale; nothing added); `components.json` unchanged. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the 10 workers in `skillsSnapshotHanded` with 0 `seatConstraint`, and a mutation run writes `VERDICT: PASS|FAIL` on its own line.
- **Wave-2 catalog batch B17 (DES-L6 B14–B17; the LAST 10 of the 40 `qe-*` workers): `qe-test-automation-engineer`, `qe-test-code-quality-auditor`, `qe-test-data-manager`, `qe-test-designer`, `qe-test-impact-analyzer`, `qe-test-oracle`, `qe-test-strategist`, `qe-testability-reviewer`, `qe-ui-component-test-engineer`, `qe-visual-regression-engineer` go cross-CLI — completing all 40 qe workers (fixall L6-B17; D-21 — BC-37 / BC-39).** Each drops its Claude-only frontmatter for the closed key set with `metadata.role: worker` and loses the fork sentence; `qe-test-code-quality-auditor`'s over-long description (1117 → 615) drops its `<example>` block. `qe-visual-regression-engineer`'s `VERDICT={PASS|FAIL} REVIEWER=… RUN_ID=…` output footer becomes the D-9 grammar on separate lines (`VERDICT: PASS|FAIL` / `REVIEWER:` / `RUN_ID:`) and leaves `verdict_spelling.legacy_footer_files` — which is now **EMPTY** (all 40 qe footers normalized across B14–B17). Per the B14 carry-forward, the verdict-spelling test fixture moves WITH the list: `tests/test_skill_portability.py`'s three `_LEGACY_FOOTER` rows keyed to `qe-visual-regression-engineer` and the corpus quiet entry are removed (no legacy file survives to point at), `_LEGACY_FOOTER` becomes a generic example, and a legacy-footer-shaped line is now a verdict-spelling hit in EVERY file. `tests/cross_cli_baseline.json` shrinks by exactly this batch (11 pairs across 10 files → **7**; 0 stale; nothing added) — the remaining 7 entries are non-L6 files (`mem`, `search`, `search/codebase-narrator`, `repo-learn`, `wickedizer`, cleared by their owners / B18). `components.json` unchanged. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the 10 workers in `skillsSnapshotHanded` with 0 `seatConstraint`, and a visual-regression run writes `VERDICT: PASS|FAIL` on its own line. With B17, every `qe-*` worker skill is cross-CLI.
- **Wave-2 catalog batch B18 (DES-L6 — the final L6 garden lint/guard/cleanup batch): N1 CI-hard-fail when PyYAML is unimportable in a CI context, the `#1157` dispatch-lint bare-identifier gap, the `#1156` capability-router retirement, the retired `crew-*` trio stub removal, and five engineering unpaired-fence refs (fixall L6-B18; D-21 — BC-38).** `scripts/ci/validate.py` gains `ci_yaml_requirement_error()` — in a CI context (`CI` / `GITHUB_ACTIONS`) it now FAILS when PyYAML is unimportable, so the frontmatter guard can never silently fall back to the weaker stdlib approximation if a future edit drops `pip install pyyaml` from a workflow; locally the graceful stdlib fallback stays (N1, the 12.37.1 / 12.37.2 guard-durability follow-up). The `claude-dispatch` / `claude-tool-call` lint (`tests/portability_rules.garden.json`) now also catches a bare CAPITALISED first positional argument followed by more args (`Agent(Explore, prompt=…)`, `Read(FilePath, encoding)`) — the `#1157` lookahead gap; a lone `X(Cap)` prose noun (`recall replaces Grep/Glob/Agent(Explore)`) and the plurals `Task(s)` / `Agent(s)` stay quiet (adversarial rows added; 0 new corpus hits — guard hardening). The Claude-plugin capability-router is retired (`#1156`): `scripts/_capability_resolver.py` (322 lines) and `scripts/_capability_registry.py` (334 lines) are deleted, `hooks/scripts/bootstrap.py` drops SessionStart step 3b and `_resolve_capabilities()`, `scripts/_session.py` drops the unread `resolved_capabilities` field, `.claude/commands/wg-check.md` drops §4b + §12 + the summary-table row, `scripts/ci/find_orphan_agents.py` drops the `_capability_registry` root-allowlist clause, and the ADR 0001 injected-edge table notes the runtime router is retired (estate's `agent → tool` edge reads the `tool-capabilities:` frontmatter directly — no registry import). The resolver failed open and NOTHING read its result, so nothing observable changes; this supersedes the loom-extraction spec's "stays in garden" disposition (which meant "don't migrate to loom", not "never retire"). The three retired `crew-implementer` / `crew-researcher` / `crew-reviewer` module stubs (folded into `wicked-garden-governed-worker` §Creator/Neutral/Evaluator in an earlier batch) are deleted; `governed-worker`'s History block marks the three names `<!-- not-a-skill -->`; `components.json` regenerates (skills 140 → 137). Five `skills/engineering/**/refs/*.md` (architecture-template-design, debugging/process, component-template-structure, interface-template-maintenance, interface-template-structure) promote their outer three-backtick `markdown` wrapper (opener + closer) to a four-backtick fence so a three-backtick inner block nests per CommonMark (delisted from `FENCE_PAIRING_BASELINE`). Archetype role ruling: `skills/archetype/SKILL.md` stays `metadata.role: worker` (system-reminder-triggered, not user-invocable) — no change. `tests/cross_cli_baseline.json` is UNCHANGED (its remaining 7 entries are non-L6 `mem` / `search` / `search/codebase-narrator` / `repo-learn` / `wickedizer` files, cleared by their owners' PRs). Deferred with reasons: the colon-form (`wicked-garden:x:y`) token (54 corpus hits across three semantic categories — slash-invocation, bare skill-name cross-refs, and bus `source_agent` JSON payloads — needs a spec + shrink baseline), `detect_state.py` and description-historical treatment (need specs), four ambiguous-boundary fence refs (`examples-saas-trading`, `event-schemas-best-practices`, `scenario-format`, `qe-incident-to-scenario-synthesizer` — swallowed-sections / pre-wrapper classes, a focused fence follow-up), the crew fixture v3 re-vendor (no v3 upstream), and the two retirements (mem-capture / mem-ingest ride L4's mem PR; smaht is a product PR needing the user's call).
- **The `smaht` domain is retired whole (fixall L6; BC-77 — APPROVED by the user 2026-09-15).** The pull-model context-assembly domain — its skills (`smaht` router + `briefing`/`state`/`events-import` refs, and the `discovery`/`intent`/`propose-skills` sub-skills) and the `scripts/smaht/**` package (adapters, `context_package`, `knowledge_graph`, `propose_skills`, `cheatsheet_store`) — is deleted; garden drops from 9 domains to 8. **Routing is unchanged:** the session-intent primitive that drives archetype routing (auto-detection in `hooks/scripts/prompt_submit.py::_detect_intent` + the sticky `state.intent`) lives in the hook and `_session.py`, never in smaht — the `smaht-intent` skill was only the manual OVERRIDE writer. Retiring it removes the override path (`state.intent_explicit` and the `<wg intent="X" t=N />` label are dropped; auto-detected intent was already invisible, so the observable directive stream is unchanged) while the UserPromptSubmit hook still classifies every prompt to an archetype. No production code imported `scripts/smaht` (verified); consumers are rewired: the `smaht` entry leaves the domain lists (`_agents.py`, `_validate_registry.py`, `specialist_resolver.py`, `find_orphan_agents.py`, `components.json`, `_relevance_bulkadd.py`), the `reset.py` domain map, and the routing tables in `skills/core/SKILL.md` + `docs/domains.md`; the live `wicked.garden.fact.extracted` bus event (now produced by `scripts/mem/session_fact_extractor.py`) is relabelled off the `smaht` domain; `notification.py`'s dead context-pressure flag writes (whose reader — the v2 orchestrator — was deleted in #428) are removed. The six GENERAL onboarding/install scenarios mis-filed under `scenarios/smaht/` (fresh-install, plugin-degradation, mcp-integration, the two onboarding guards, wizard-environment-scan — 0 smaht refs; they exercise core plugin bootstrap) are RELOCATED to `scenarios/core/` (preserving coverage and re-rooting `wicked-garden-wickedizer`); the 3 genuinely smaht-specific scenarios are deleted. `tests/hooks/test_prompt_submit_intent.py` is the gate: intent auto-detects, no override field/label survives, and archetype routing classifies with smaht gone. `find_orphan_agents` stays 0 orphaned; `validate.py` / registry / sync pass. Cross-lane follow-ups (NOT in this PR): `scenarios/search/lifecycle-scoring.md` (L4-owned) references the deleted `smaht.adapters.domain_adapter` — scenarios are not CI-executed, so it rides L4's cleanup; and `site/src/data/garden.ts` still lists the `smaht` domain (rides the site lane). The `_context_backend` stats folder keeps its legacy `smaht` name (renaming would orphan on-disk stats).
- **The estate shim scopes capture proposals to the run's studio project (BC-79 reader half; #1172).** `scripts/_estate_client.py` reads `WICKED_RUN_PROJECT` (stamped on the worker env by wicked-core's WRAPPED carrier since core-ts 0.7.29) into `facets.project` before `propose(...)` sends a capture, so an approved capture lands at the run's project scope instead of the state-home default; absent or blank — an older core that does not stamp it, or a non-run invocation — leaves `facets` unchanged, preserving prior behavior. `_scope_facets_to_run_project` never mutates the caller's dict; `tests/test_estate_client.py` covers the set / override / absent / blank paths.

## [12.37.2] — 2026-09-15

### Changed
- **Guard upgrade (fast-follow to the 12.37.1 frontmatter-drop incident): the SKILL.md frontmatter guard now runs the real `yaml.safe_load` in CI, not a stdlib approximation (fixall L6-guard-upgrade).** The hotfix's stdlib structural check caught the three observed shapes but a reviewer's adversarial battery found 8 cases the publish's parser REJECTS while the stdlib guard PASSED — most seriously the same frontmatter-drop class under a NESTED `metadata:` / `mandates:` key (the block every wave-2 skill carries), plus tab-indentation, mis-indented nested maps, unterminated quotes, colon-in-unquoted-value, and a col-0 sequence item mixed into the mapping. `scripts/ci/validate.py::frontmatter_yaml_error` now calls `yaml.safe_load` on every frontmatter block — the exact mirror of the skills publish's parser — so nothing the publish would reject goes green in CI, and it still flags the SILENT subclass a plain parse accepts (a bare-token list value absorbed into a `|`/`>` block scalar); a stdlib structural check remains only as a graceful fallback if PyYAML is unimportable. `pip install pyyaml` is added to `.github/workflows/validate.yml`, `test.yml` (alongside pytest) and `release.yml`'s pre-publish `test_cmd` (PyYAML is a declared garden dependency; the legs previously ran bare, which is why the first guard had to be stdlib). `tests/test_validate_frontmatter.py` gains the 8 divergence rows (each now FAILS the guard), a guard-mirrors-`yaml.safe_load` check across the battery, and the live-tree clean assertion.
- **Hotfix (frontmatter-drop class; ship-blocker for 12.37.1 → cut as 12.37.2): three translated skills had a dropped `tool-capabilities:` key that left its value line(s) ORPHANED in the frontmatter (fixall L6-hotfix).** `skills/data-engineer/SKILL.md` (batch B8) left `  - data-query` after the key was removed, which made the frontmatter INVALID YAML (`expected <block end>, but found '<block sequence start>'`) — `yaml.safe_load` refused it, blocking the ENTIRE skills publish (rig can't republish → `baseSkillPolicy=require` refuses every launch). Two more of the same class were absorbed into a `|` block description (valid YAML, corrupt content, so `yaml.safe_load` did not catch them): `skills/agentic-safety-reviewer/SKILL.md` (B8, `  - security-scanning`) and `skills/platform-security-engineer/SKILL.md` (B6, `  - security-scanning` + `  - version-control`). All orphaned value lines are deleted (the `tool-capabilities` key was intentionally dropped in those batches; its values go with it). **Systemic guard:** `scripts/ci/validate.py` now runs a strict STRUCTURAL frontmatter check on every SKILL.md (stdlib only — garden CI runs the validate/test legs with a bare interpreter, no PyYAML, so it cannot import the publish's `yaml.safe_load`; the check reproduces the one failure mode that matters) and FAILS on an orphaned value line under a scalar key (the syntax break that stopped 12.37.1's publish) AND on a bare-token list value absorbed into a `|` block scalar (the silent subclass); `tests/test_validate_frontmatter.py` carries the adversarial rows (an orphan after a quoted scalar, an orphan absorbed into a `|` block, a nested-map orphan, and missing frontmatter all fail; clean frontmatter, a `|` block, `mandates:` lists, and legitimate prose bullets pass) plus a live-tree assertion. Root cause: the cross-CLI batches' frontmatter rewriter dropped a key's line without its indented value lines, and garden CI read frontmatter with a lenient regex, not a strict YAML parse — so it slipped through fifteen batches. A full repo sweep of all 140 SKILL.md confirms these three were the only affected files.
- **Wave-2 catalog batch B9 (DES-L6 B11): the `jam` and `persona` domains — two routers, `jam-brainstorm-facilitator` / `jam-council`, three refs — are cross-CLI, and the `persona-agent` worker is RETIRED into `persona/refs/as.md` (fixall L6-B9; D-21 — BC-37 / BC-39).** The routers carry the closed key set with `metadata.role: router` (`jam` phases `clarify,design`; `persona` phases `*`): `jam`'s `brainstorm` and `council` sub-actions hand off to the two worker skills through Hand-off paragraphs carrying the exact asks (the routing table says "Hand-off →", the Workers section drops "forked", council seats are "separate-worker seats"); `persona`'s Source Priority names "the harness's plugin cache" instead of a `.claude/plugins` path. The two jam workers are `role: worker` (Claude hint keys, fork sentences and the pre-v12.25 `Task(subagent_type=…)` compat tails dropped — reached by name through a Hand-off; "dispatched by" → "handed off by" in their descriptions); the facilitator's `TaskCreate(` / `TaskUpdate(` session tracking reads as "track the session in the harness's task list where it has one, else your working notes" with the subject, metadata and appends named, its three `Skill(skill="wicked-garden-mem", …)` recall/store calls are Hand-off paragraphs and its Step 1b names the `wicked-garden-search` skill; the council's "subagent tier" is "the separate-worker tier" (its seat-independence Hand-off was already cross-CLI) and its outcome store is a Hand-off paragraph. `persona-agent` (a 122-line fork worker whose whole job was to run the profile the `as` action assembled) is retired: `persona/refs/as.md` Step 5 "Embody the persona" carries the profile as a ```markdown template and a new "Embodying the persona" section carries the worker's behavioral guidelines, archetype patterns, response format and task-type adaptations verbatim (harness-neutral tool wording); `skills/persona-agent/` is deleted, `components.json` regenerated (`fork_skills` 73 → 72, skills 144 → 143), `docs/domains.md` says so. `jam/refs/revisit.md`'s two mem calls are Hand-off paragraphs; `council-verdict.md` says "worker returns". `tests/test_skill_naming.py` loses the ">= 3 skills keep a `subagent_type` compat key" floor — the batches drop the key on purpose (BC-37), so the drop is not silent; the well-formedness test still runs over the two remaining declarers (`mem-capture`, `mem-ingest`) until B10 retires them. Kept on purpose: the `{topic-slug}` / `{persona}` template placeholders, description trigger phrases → the B18 colon-form token. `tests/cross_cli_baseline.json` shrinks by exactly this batch (20 pairs across 7 files → 119; 0 stale; nothing added — the deleted `persona-agent/SKILL.md` entry goes with the file). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives both routers and the two jam workers in `skillsSnapshotHanded` with 0 `seatConstraint`, a jam `brainstorm` unit on that seat hands off to `wicked-garden-jam-brainstorm-facilitator` by name, and a persona `as` unit embodies the persona inline with no `Skill(` in its output.
- **Wave-2 catalog batch B10 (DES-L6 B12): the fold/retire batch — `integration-discovery` RETIRED, `runtime-exec` folded into `core/refs/runtime.md`, `engineering-conformance-reviewer` folded into `engineering/refs/conformance.md`, and `smaht` (+ `discovery` / `intent` / `propose-skills` / `refs/briefing.md`), `mem-capture` and `mem-ingest` are cross-CLI (fixall L6-B10; D-21 — BC-37 / BC-39).** `wicked-garden-integration-discovery` (a `user-invocable: false`, `status: experimental` capability router nothing dispatched — the `integration-discovery` strings in `_domain_store.py` / `_session.py` / `domain_adapter.py` name the routing mechanism, not the skill) is deleted with its four refs. `wicked-garden-runtime-exec`'s body moves verbatim into `skills/core/refs/runtime.md` minus its frontmatter, H1 and the shared launcher paragraph `core/SKILL.md` already carries, and the router's Runtime section points at it; `wicked-garden-engineering-conformance-reviewer`'s body moves verbatim into `skills/engineering/refs/conformance.md`, a pointer lands at the end of the router's Knowledge modules section, `scripts/platform/guard_pipeline.py` stops telling the operator to invoke a skill that no longer exists, and `docs/outgov-per-turn.md` names the ref. The `smaht` router carries the closed key set with `metadata.role: router` (phases `*`; description 1042 → under 1024 chars — the alias line drops and `wicked-garden:search` reads as the `wicked-garden-search` skill), loses its fork sentence and the dispatch-fallback sentence, and its Quick Reference's two `Skill(skill="wicked-garden-mem", …)` calls become one Hand-off paragraph (the symbol-lookup comment now says "through the estate read-only shim", matching the grounding doctrine that landed in 12.37.1); `discovery` / `intent` / `propose-skills` are `role: module` (discovery's "Fork-worker dispatches (`Skill(skill=…)`, or the legacy `subagent_type=…` compat form)" detection bullets describe Hand-off paragraphs and worker names, propose-skills reads "the harness's session transcripts"), and `refs/briefing.md`'s fallback memory call is a Hand-off paragraph. `mem-capture` and `mem-ingest` get the closed key set with `metadata.role: worker` — bodies untouched. **Scope deviation from DES B12, disclosed:** the DES says those two workers and `smaht` RETIRE "— `mem/SKILL.md` untouched", but both clauses cannot hold — the L4-owned `skills/mem/SKILL.md` dispatches `wicked-garden-mem-ingest` and `wicked-garden-mem-capture` by name at four sites (and `mem/refs/scopes.md` at one), so deleting them dangles five identifiers in files this lane does not own and `unresolved-skill-name` fails loud on exactly that (B9's guard); `wicked-garden-smaht-intent` is a live user-override path in `hooks/scripts/prompt_submit.py` and `scripts/_session.py`, `core/SKILL.md` lists smaht in two routing tables, and `docs/domains.md` counts it among the 9 domains. Both are translated here and their retirement is owed as a follow-up that carries the L4 router edit (mem) and the hook/docs changes (smaht) in the same PR. `tests/cross_cli_baseline.json` shrinks by exactly this batch (26 pairs across 10 files → 93; 0 stale; nothing added — the deleted files' entries go with them); `.claude-plugin/components.json` regenerated (`fork_skills` 72 → 69 — `engineering-conformance-reviewer` and `integration-discovery` leave with their deleted files and `smaht` leaves the set because it is now `metadata.role: router` instead of a `context: fork`-inferred worker; `runtime-exec` was already a module); `scripts/wg/_relevance_bulkadd.py` drops the two rows for the deleted dirs and the `portability_rules.garden.json` corpus entry pinned to the retired `runtime-exec` file is re-pointed at its new home, so no corpus row names a deleted file. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives `wicked-garden-smaht`, `wicked-garden-mem-capture` and `wicked-garden-mem-ingest` in `skillsSnapshotHanded` with 0 `seatConstraint` and none of the three retired names, and a smaht `briefing` unit on that seat hands off to `wicked-garden-mem` by name with no `Skill(` in its output.
- **Wave-2 catalog batch B11 (DES-L6 B13): the `qe` router and its refs go cross-CLI (fixall L6-B11; D-21 — BC-37 / BC-39; C7).** The router carries the closed key set with `metadata.role: router` (phases `*`; description trimmed 1339 → 1012 chars), its "Fork workers (dispatch with the Skill tool)" section is "Workers", and the dispatch-guard names the hand-off instead of "the Skill call". Nine dispatch fences across `accept` (writer / executor / reviewer), `author`, `execute`, `insight`, `plan`, `review` become Hand-off paragraphs that keep each worker's full arg brief verbatim in a ```markdown block; the "Every id … invoke it with the Skill tool" intros read "reach it by name through a Hand-off", the shared "Dispatch uses the Skill tool on Claude Code …" fallback sentences are dropped, the `Skill(skill="wicked-garden-mem")` / `-search` recalls in `accept` / `campaign` are Hand-off paragraphs or plain skill references, and the "one `Skill(...)` call each" dispatch prose in `execute` / `plan` / `campaign` reads "one hand-off". Two arg-body tool nouns ("Read the scenario via the Read tool", "Use the Read tool to open") say "with your file reader"; the reviewer-isolation enforcement tables in `accept` / `campaign-grading` are keyed by capability ("a host that enforces `allowed-tools`") instead of naming "Claude Code"; and `integration.md`'s retained-for-compat `subagent_type` wire-field note is marked historical. **C7 (DES B13):** the router's preflight is scoped to writing actions (author / execute / intake / accept) — read-only actions (plan / insight / review) never force setup — and `plan.md`'s preflight reads "config is optional for planning; never run setup from plan". Every `.wicked-testing/` dual-read line (router :36/:68/:69, `accept` :103/:104/:124, `campaign` :250) is marked `<!-- historical -->` (the functional bash lines via a trailing `# <!-- historical -->` comment so the illustrative command still parses). No lint rule or regex changed. `tests/cross_cli_baseline.json` shrinks by exactly this batch (30 pairs across 10 files → 63; 0 stale; nothing added); `components.json` unchanged (the qe router was already a router; the 40 `qe-*` workers are B14–B17). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives `wicked-garden-qe` in `skillsSnapshotHanded` with 0 `seatConstraint`, and a qe `accept` unit on that seat hands off to `wicked-garden-qe-acceptance-test-{writer,executor,reviewer}` by name (no `Skill(` in its output).
- **Wave-2 catalog batch B14 (DES-L6 B14; first of the 40 `qe-*` workers): 10 qe specialist workers (`qe-a11y-test-engineer`, `qe-acceptance-test-{executor,reviewer,writer}`, `qe-ai-feature-test-engineer`, `qe-chaos-test-engineer`, `qe-code-analyzer`, `qe-compliance-test-engineer`, `qe-contract-testing-engineer`, `qe-coverage-archaeologist`) go cross-CLI (fixall L6-B14; D-21 — BC-37 / BC-39).** Each drops its Claude-only frontmatter (`context: fork`, `model`, `effort`, `max-turns`, `allowed-tools`, `phase_relevance`, `archetype_relevance`) for the closed key set with `metadata.role: worker`, and the "This skill is designed to run as an isolated worker …" fork sentence is removed. Four over-long descriptions are trimmed under 1024 (a11y 1160 → 772, ai-feature 1593 → 991, chaos 1046 → 508, compliance 1289 → 807 — the illustrative `<example>` blocks removed, ai-feature's NOT/Cross-ref lists condensed). The three acceptance workers' dispatch is translated: `qe-acceptance-test-executor` and `-writer`'s `Skill(skill="wicked-garden-mem", …)` recalls are Hand-off paragraphs, the executor's "Use Bash tool" / "Use Read tool" evidence rows say "your shell" / "your file reader", and the reviewer's enforcement note is keyed by capability ("a host that enforces `allowed-tools`") instead of naming "Claude Code". The `qe-chaos-test-engineer` and `qe-compliance-test-engineer` `VERDICT={PASS|FAIL} REVIEWER=… RUN_ID=…` output footers become the D-9 grammar on separate lines (`VERDICT: PASS|FAIL` / `REVIEWER: …` / `RUN_ID: …`) and leave `verdict_spelling.legacy_footer_files` (7 → 5); the verdict-spelling test fixture + corpus entry re-point from chaos to `qe-visual-regression-engineer` (a survivor through B17). B14 also converted the LAST `Skill(skill="wicked-garden-…")` dispatch call-form in the catalog, so `test_reference_extraction_is_not_vacuous`'s Skill-ref non-vacuity assert inverts to the zero-invariant (a reappearing `Skill(` ref is now a regression; the launcher-count guards keep the test non-vacuous) — the B9 review's N2 item, retired by the batch that made it come due. `tests/cross_cli_baseline.json` shrinks by exactly this batch (21 pairs across 10 files → 42; 0 stale; nothing added); `components.json` unchanged (all 10 were already `context: fork`-inferred workers). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the 10 workers in `skillsSnapshotHanded` with 0 `seatConstraint`; a qe `accept` unit on that seat hands off to `wicked-garden-qe-acceptance-test-{writer,executor,reviewer}` by name (no `Skill(` in its output) and a chaos/compliance run writes `VERDICT: PASS|FAIL` on its own line.
- **Wave-2 catalog batch B15 (DES-L6 B14–B17; second of the 40 `qe-*` workers): 10 qe specialist workers (`qe-data-quality-tester`, `qe-e2e-orchestrator`, `qe-exploratory-tester`, `qe-flaky-test-hunter`, `qe-fuzz-property-engineer`, `qe-iac-test-engineer`, `qe-incident-to-scenario-synthesizer`, `qe-integration-test-engineer`, `qe-load-performance-engineer`, `qe-localization-test-engineer`) go cross-CLI (fixall L6-B15; D-21 — BC-37 / BC-39).** Each drops its Claude-only frontmatter for the closed key set with `metadata.role: worker` and loses the "This skill is designed to run as an isolated worker …" fork sentence; `qe-incident-to-scenario-synthesizer`'s over-long description (1165 → 643) drops its illustrative `<example>` block. The `qe-flaky-test-hunter` and `qe-iac-test-engineer` `VERDICT={PASS|FAIL} REVIEWER=… RUN_ID=…` output footers become the D-9 grammar on separate lines (`VERDICT: PASS|FAIL` / `REVIEWER:` / `RUN_ID:`), and `qe-incident-to-scenario-synthesizer`'s concrete `VERDICT=PASS …` footer becomes `VERDICT: PASS` + separate lines; all three leave `verdict_spelling.legacy_footer_files` (5 → 2, leaving `qe-mutation-test-engineer` (B16) and `qe-visual-regression-engineer` (B17, the verdict-spelling test fixture target)). No dispatch/prose in these 10 (a full ungrouped sweep confirmed it); no test-fixture move (the fixture points at visual-regression, which stays legacy). `tests/cross_cli_baseline.json` shrinks by exactly this batch (11 pairs across 10 files → 31; 0 stale; nothing added); `components.json` unchanged. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the 10 workers in `skillsSnapshotHanded` with 0 `seatConstraint`, and a flaky/iac/incident run writes `VERDICT: …` on its own line.

## [12.37.1] — 2026-09-14

### Changed
- **`search` and `mem` have ONE way to the estate on every seat and in every session kind — the
  two-ladder structure and the "human session" branch that routed symbol lookup to an estate MCP
  tool are DELETED (FIX-IT-ALL L4-⑨b; D1 / D2; F-RC1-045 class in text, wave-1 P6 NO-GO recon Q1 /
  Q4 #2).** After #1146 the `search` skill still said "resolve … with the estate `SearchEntity`
  tool", listed "the estate MCP tools when connected" as rung 1 of a *human session* ladder, gated
  the shim command behind "in a governed run" (a chat is not one), and its description — shown in
  the skill listing before load — sent symbol lookup to "the wicked-estate MCP's SearchEntity";
  `mem` gated `--readonly` the same way and called the engine "MCP tools". Now: every graph read
  and every store read is the read-only shim — `wicked-garden run scripts/_estate_client.py --readonly call '{"tool":"<X>","arguments":{…}}'`, store
  pinned by `WICKED_ESTATE_DB` / `WICKED_HOME` / `WICKED_MEMORY_DB` — on every seat (claude, codex,
  pi, copilot, opencode) and in every session kind (a governed run's unit, a chat turn, a human
  session); `SearchEntity` / `BlastRadius` / `Lineage` / `RankHotspots` / `rules.recall` are named
  as tools reached through it, never as things to "connect"; the `wicked-estate` CLI is not a rung
  (write verbs never from a seat, read verbs not how a seat grounds); a seat names the path that
  answered (`shim` / `ungrounded`). `SearchEntity` `name` (exact / substring symbol) vs `query`
  (full-text over the knowledge stores; 0 hits for a code symbol) is documented (F-W1-006).
  `hotspots` / `service-map` / `answer` / `mem/refs/scopes.md` say the same one way. The `search`
  description fits the 1024-character bound (its `description-too-long` baseline entry is gone —
  0 stale, nothing added). No word "MCP" survives in `skills/search/**` or `skills/mem/**`.
- **repo-learn = wicked-crew's three `capture-learnings` units; the deliverable-file fallback is
  DELETED; one grounding rung (FIX-IT-ALL L4-⑨; D-20 / R13, R12 text; F-RC1-048 C2, F-RC1-049).**
  `skills/repo-learn/SKILL.md` described FOUR phases while crew's def dispatches THREE units
  (`churn` / `hotspots` / `capture` — `Phase n/3`), so a unit could not tell which row was its
  work; the skill now names the three units (hotspots + read = unit 2), says "do only that row's
  work; proposals are submitted ONLY in the capture unit", and describes the estate SHIM as the
  one grounding transport (wicked-core ≥ 0.7.26 registers no estate MCP on any seat). The
  "deliverable file the run names" fallback is gone from `SKILL.md` and
  `refs/capture-proposals.md` — nothing in wicked-crew ever consumed it, so it promised a record
  that never existed: on a failed `propose` the fenced `json` block in the unit's OUTPUT is the
  only record, and counts read `derived N / submitted M / failed K`. The governed ladder in
  `repo-learn` and `search` collapses to ONE rung — shim in `--readonly`; if it answers
  `ok: false` or the fence denies the call, write `estate: not available (<reason>)` and continue
  UNGROUNDED (never a grep approximation as the graph answer, never a retry of a denied call);
  the read-only CLI stays fence-allowed but is no longer a documented rung. `mem/SKILL.md` and
  the `_estate_client.py` docstrings now say the `WICKED_RUN_*` markers are stamped on the
  worker's own environment by both carriers (the primary governed-mode cue) — code unchanged.

- **Wave-2 catalog batch B3 (DES-L6 B5): `swarm` (+ `refs/fan-out`, `recon-synthesis`, `independent-verification`, `receipts-and-evidence`), `worktrees`, `workflow` (+ `refs/integration`) are cross-CLI (fixall L6-B3; D-21 — BC-37 / BC-39; the swarm verifier speaks the D-9 verdict grammar).** Three frontmatters carry the closed key set with `metadata.role: worker` plus `phases` / `archetypes` (`status: stable` and `context: fork` dropped); the three fork-isolation sentences are gone. **Verdict grammar in the swarm verifier wave:** `PARTIAL` is no longer a verdict — `independent-verification.md` renders `PASS / FAIL` and an incomplete or overstated change is FAIL with the gap named; the receipt template's `verdict:` field is `PASS | FAIL`; "never inflate a FAIL-with-a-gap to PASS"; the GAP / PARTIAL / ALREADY-COVERED marks for recon-finding COVERAGE are a different vocabulary and stay. `recon-synthesis.md`'s checkpoint no longer names `AskUserQuestion` (a harness without a native question prompt asks in plain text and waits). `worktrees` describes worktree-isolated agents generically and locates worktrees through `git worktree list` plus `<project state dir>/worktrees/crew-*` — the Claude-specific `.claude/worktrees/agent-*` path and a home-directory example path are gone from the body. `workflow/refs/integration.md`: the `TaskCreate(` / `TaskUpdate(` pseudo-calls become the field list every harness's task list can carry, with one **Hand-off (harness-specific)** paragraph for the Claude Code task-list tools; the three `Skill(skill="wicked-garden-mem", …)` calls are Hand-off paragraphs (store decision, recall, store episode). `tests/cross_cli_baseline.json` shrinks by exactly this batch (11 pairs across 5 files → 305; 0 stale; nothing added); `components.json` unchanged (the three stay workers). **Folded from the B2 review (review-garden-1147):** N1 — the fork-isolation sentence B1 removed from its workers is now gone from `classify`, `ground` and `runtime-exec` too, `classify` no longer says "You are `context: fork`" or cites `allowed-tools`, and `prove` says "never as a hand-off"; N2 — the setup / install / reset question-mode text says the detector keys on the Claude harness's dangerous-mode flag only and every other seat reads PLAIN_TEXT regardless (the detector itself, `scripts/setup/detect_state.py`, is a later L6 item — no tooling change in a text batch); N3 — on wicked-crew ≤ 0.7.35 the translated ROUTERS (`core`, `deliberate`, `prove`, `draft`, `domain`) publish `kind: module` too, not only the workers (fork-first then `user-invocable`; cosmetic — the studio badge; 0 functional consumers) until crew's role-first `skillKindOf` (0.7.36); N4 — `docs/cross-cli-skill-format.md` documents the `Hand-off (harness-specific)` variant; N5 — the `runtime-exec → core/refs/runtime.md` fold is owned by L6's fold/retire batch (wave-2 B10 = DES B12, with mem-capture / mem-ingest / smaht / integration-discovery); N6 — `governed-worker` E1 says an in-tree tee is refused (R7). **Fan-out is role-keyed and runs on every seat (review-garden-1148 H2):** the swarm's implementer and verifier waves are Hand-offs to `wicked-garden-governed-worker` (Creator / Evaluator) or the named verifier skill, one per unit — in parallel where the harness runs parallel sub-agents, **serially otherwise as the sanctioned degradation** (`serial_reason` recorded; each unit's output in its own scratch file); the structural rule that survives every harness is verifier ≠ implementer, and "fork skill" / the model hint are gone. `workflow/refs/integration.md`'s cut `TaskUpdate(` fence is repaired (H1: fences even again; every heading after it renders as a heading) and the remaining task-tool residue (`TaskList()` / `TaskGet(`, the PreToolUse sentences, the persistence path) lives inside the harness-specific Hand-off (M1); the setup PLAIN_TEXT bullet keeps its STOP-and-wait sentence and install's PLAIN_TEXT label says it is the normal mode on every non-Claude seat (N1). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives `wicked-garden-swarm` / `wicked-garden-worktrees` / `wicked-garden-workflow` in `skillsSnapshotHanded` with 0 `seatConstraint`, and a swarm verifier unit on that seat ends its receipt with `PASS` or `FAIL` only.
- **Wave-2 catalog batch B4 (DES-L6 B6): `archetype` + its 8 playbook refs (`build`, `decide`, `incident`, `migrate`, `modernize`, `review`, `ship`, `specify`) are cross-CLI (fixall L6-B4; D-21 — BC-37 / BC-39).** The v11 work-shape playbook dispatcher keeps every archetype's phase shape, produces, HITL discipline and cost band byte-for-byte — only the dispatch prose changes. `archetype/SKILL.md` carries the closed key set with `metadata.role: worker` (what `skill_role()` inferred at HEAD — `components.json`, crew's `skillKindOf` and the AgentProfile registry classify it the same as before); `context: fork`, `user-invocable`, `allowed-tools` and the fork-isolation sentence are gone. The eight refs' gate paragraphs no longer name `wicked-loom` as a "required peer": the gate re-derives **through the garden's in-process gate engine** (`scripts/qe/vault_gate.py` → `scripts/loom/`, which shells `wicked-vault cross-check`), and **wicked-vault is the one required peer** (installed by the `wicked-garden-core` skill's `setup` action); the fail-closed semantics (`gate: "unavailable"`, `satisfied: false`, `--no-require`) are unchanged. `review.md`'s specialist dispatch (`Skill(skill="…")` + the fork sentence) is a **Hand-off** naming the worker skills, and the stale `wicked-garden:jam:council` colon name is the real `wicked-garden-jam-council` skill. `tests/cross_cli_baseline.json` shrinks by exactly this batch (12 pairs across 9 files → 293 after B3's 11; 0 stale; nothing added); `components.json` unchanged. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives `wicked-garden-archetype` in `skillsSnapshotHanded` with 0 `seatConstraint`, and an archetype `review` unit on that seat hands off to a worker skill by name (no `Skill(` in its output) while its gate still fails closed without the vault.
- **Wave-2 catalog batch B5 (DES-L6 B7): the `engineering` domain — the router, `engineering-api-documentarian` / `engineering-conformance-reviewer` / `engineering-migration-engineer` / `engineering-solution-architect`, ten nested knowledge modules and three refs — is cross-CLI; the F-RC1-013 architecture half is closed (fixall L6-B5; D-21 — BC-37 / BC-39).** The router carries the closed key set with `metadata.role: router` (phases `design,build,review`; description ≤ 1024 with the same triggers); the four workers `role: worker` (Claude hints, fork sentences and the pre-v12.25 `Task(subagent_type=…)` compat tails dropped — a worker is reached by name through a Hand-off); the nested modules `role: module` (`portability` / `status` / the `# TODO … Claude Code supports 'paths'` comments dropped) — `engineering/debugging`, the one nested skill that carried `context: fork` and is referenced by name nowhere, is a module too (`.claude-plugin/components.json` regenerated, `fork_skills` 74 → 73). The router's "Fork workers" table is "Workers" with a Hand-off paragraph; the debug step names the `superpowers` plugin's `systematic-debugging` skill where the seat has it and gives the inline loop otherwise; `architecture`'s `TaskCreate(` block is the task-field description pointing at `wicked-garden-workflow`'s `refs/integration.md`; `wicked-garden:platform:security-engineer` → the skill name; "wicked-loom / wicked-vault availability" → "the gate engine / wicked-vault". **F-RC1-013 (architecture half):** `architecture/refs/architecture-template-deployment.md`'s three `../` template links are `<path to …>` placeholders crew's publisher no longer resolves. **Six pre-existing fence breaks repaired** (each made everything after it render as code): a doubled closer (`versioning-breaking-changes`), an unclosed trailing block (`versioning-migration-strategies`), a stray EOF closer (`interface-template-lifecycle`), a stray closer + a 3-backtick wrapper holding 3-backtick blocks → 4-backtick wrapper (`component-template-maintenance`, `refs/docs.md` README template), and `core/SKILL.md`'s wrapped prose line that began with "```json fence for paste)" — a fence opener to any CommonMark renderer (B2's file, folded forward). **Folded from the B4 review (review-garden-1149):** the eight gate paragraphs read "The gate engine ships inside wicked-garden; wicked-vault (the evidence backend) is the one required peer" (N1); the seven plugin colon-form names in `decide` / `build` / `incident` / `migrate` / `modernize` are skill names — the platform ones the `wicked-garden-platform-health` module and the `wicked-garden-platform` skill's `traces` / `incident` actions (N2 — 24 distinct colon names remain catalog-wide; a B18 token or a docs-pass sanction is owed); `review.md` lists the Evaluator section of the `wicked-garden-governed-worker` **floor**, not a "worker skill" (N3); B4's bullet total corrected to 293 after B3. Deferred, owner named: the DES's `conformance-reviewer → ref` fold (with `runtime-exec → core/refs/runtime.md`) lands in L6's fold/retire batch (wave-2 B10 = DES B12); `scripts/platform/guard_pipeline.py:1217` names the skill by name and is unchanged. `tests/cross_cli_baseline.json` shrinks by exactly this batch (28 pairs across 16 files → 265; 0 stale; nothing added). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the router and the four workers in `skillsSnapshotHanded` with 0 `seatConstraint`; an `arch` unit on that seat hands off to `wicked-garden-engineering-solution-architect` by name, and a publish over this garden reports 0 `unresolved-ref` warnings for the architecture template (F-RC1-013 closed on both halves).
- **Wave-2 catalog batch B6 (DES-L6 B8): the `platform` domain — the router, `platform-security-engineer` / `platform-compliance-officer` / `platform-privacy-expert`, and twelve nested modules — is cross-CLI (fixall L6-B6; D-21 — BC-37 / BC-39).** The router carries the closed key set with `metadata.role: router` (phases `build,review,operate`), its "Fork workers" section is "Workers" with a Hand-off paragraph naming the three worker skills; the workers `role: worker` (Claude hints, fork sentences and the pre-v12.25 `Task(subagent_type=…)` compat tails dropped — reached by name through a Hand-off), and each worker's `TaskUpdate(` findings block is "append the analysis to the current task's description — the harness's task list where it has one (`wicked-garden-workflow`'s `refs/integration.md`), else your working notes" with the description template kept verbatim; the nested modules `role: module` (`peer-health` keeps `bootstrap`; `portability` and the `# TODO … Claude Code supports 'paths'` comments dropped) — `audit` / `compliance` / `prereq-doctor` lose the dispatch fallback sentence, their `TaskUpdate(` one-liners read as task-description appends, their `Skill(skill="wicked-garden-mem", …)` recalls and `prereq-doctor`'s self-dispatch are Hand-off paragraphs, `errors` names the `wicked-garden-engineering-debugging` module instead of a `skills/engineering/debugging/` path (review-garden-1150 N4), and `peer-health` says "no external loom process". `tests/cross_cli_baseline.json` shrinks by exactly this batch (32 pairs across 16 files → 233; 0 stale; nothing added); `components.json` unchanged. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the router and the three workers in `skillsSnapshotHanded` with 0 `seatConstraint`, and a platform `security` unit on that seat hands off to `wicked-garden-platform-security-engineer` by name, recording findings as task text or working notes.
- **Wave-2 catalog batch B7 (DES-L6 B9): the `product` domain — the router, `product-a11y-expert` / `product-requirements-analyst` / `product-ui-reviewer` / `product-ux-designer` / `product-value-strategist`, nineteen nested modules and two refs — is cross-CLI (fixall L6-B7; D-21 — BC-37 / BC-39).** The router carries the closed key set with `metadata.role: router` (phases `clarify,design,test,review`); its `strategy --focus all` and `ux-review --focus all` steps replace the `Skill(skill="wicked-garden-product-…")` blocks with Hand-off paragraphs naming the worker skills (the ux-review Hand-off carries all three asks, run concurrently where the harness can), `align` persists status in the harness's task list where it has one (`wicked-garden-workflow`'s `refs/integration.md`), else working notes, the `screenshot` action opens the image with the harness's file reader, and "Knowledge modules and fork workers" is "Knowledge modules and workers"; the five workers `role: worker` (Claude hints, fork sentences and the pre-v12.25 `Task(subagent_type="wicked-garden:product:…")` compat tails dropped — reached by name through a Hand-off; `wicked-garden:search` ids read "the `wicked-garden-search` skill"), and each worker's `TaskCreate(` / `TaskUpdate(` findings block is "track / append in the harness's task list where it has one, else your working notes" with the subject and description template kept verbatim in a ```markdown fence; the nested modules `role: module` (phases `clarify,design,review`; `portability` dropped) — `listen` / `requirements-analysis` / `strategy` and the `requirements-example-export-integration` ref lose the dispatch fallback sentence and their `Skill(skill="wicked-garden-mem", …)` store/recall calls are Hand-off paragraphs, their `TaskCreate(` / `TaskUpdate(` blocks read as task-list entries, `screenshot` / `refs/screenshot.md` / `accessibility` / `ux-review` / `product-ui-reviewer` say "the harness's file reader" and "the seat's multimodal vision" instead of the Read tool and Claude's vision, and `accessibility` / `ux-review` / `visual-review` name the `wicked-garden-search` skill. Kept on purpose: `resolve_path.py wicked-garden:product` (a script argument — the store id, not a skill reference), the `{local_root}/wicked-garden:product/voice/…` path segments, and the description trigger phrases (`former /wicked-garden:product:{action} invocation`) — the B18 colon-form token rules on those. `tests/cross_cli_baseline.json` shrinks by exactly this batch (57 pairs across 27 files → 176; 0 stale; nothing added); `components.json` unchanged (no fork skill leaves the set). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives the router and the five workers in `skillsSnapshotHanded` with 0 `seatConstraint`, and a product `ux-review --focus all` unit on that seat hands off to `wicked-garden-product-ux-designer`, `wicked-garden-product-ui-reviewer` and `wicked-garden-product-a11y-expert` by name, recording findings as task text or working notes. Review fold (review-garden-1153): the five `Read(file_path=…)` and one `Glob(pattern=…)` pseudo-call fences in `screenshot`, `refs/screenshot.md` and `analyze` read as harness-neutral instructions, the ux-review fan-out reads like the swarm's ("in parallel where your harness runs parallel sub-agents, serially otherwise — record `serial_reason`"), and the portability lint gains an eighth cross-CLI token, `claude-tool-call` (`Read(` / `Write(` / `Edit(` / `MultiEdit(` / `Bash(` / `Glob(` / `Grep(` / `WebFetch(` / `WebSearch(` / `NotebookEdit(` with an argument shape) — the class was lint-blind for two batches; its baseline is empty, every hit was in this batch.
- **Wave-2 catalog batch B8 (DES-L6 B10): the `data` and `agentic` domains — two routers, `agentic-architect` / `agentic-performance-analyst` / `agentic-safety-reviewer` / `data-engineer`, five agentic knowledge modules and seven refs — are cross-CLI (fixall L6-B8; D-21 — BC-37 / BC-39).** The routers carry the closed key set with `metadata.role: router` (`agentic` phases `design,review`; `data` phases `clarify,design,build`, its description trimmed under 1024 chars and its `# TODO … Claude Code supports 'paths'` hint dropped): `agentic`'s "Heavyweight full review" hands off to the three worker skills — in parallel where the harness runs parallel sub-agents, serially otherwise with `serial_reason` recorded — through a Hand-off paragraph, and `data`'s inline-vs-delegated paragraph hands off to `wicked-garden-data-engineer` the same way (its H1 is "Data Domain", no colon id). The four workers are `role: worker` (Claude hint keys incl. `tool-capabilities` — it resolves into `allowed-tools` — fork sentences and `data-engineer`'s pre-v12.25 `Task(subagent_type=…)` compat tail dropped; `wicked-garden:search` ids read "the `wicked-garden-search` skill"; each `TaskUpdate(` findings block is "append the findings to the current task's description — the harness's task list where it has one, else your working notes" with the template kept verbatim in a ```markdown fence; `agentic-architect`'s ADK checklist says "review how each agent is instantiated" instead of naming `Agent(model=...)`). The two oversized workers shed `skill-too-large`: `agentic-performance-analyst` (721 lines) and `agentic-safety-reviewer` (685 lines) keep their focus, integration, anti-pattern and quick-reference sections and point at new `refs/process.md` (the step-by-step process, incl. the per-strategy optimization template) and `refs/output-format.md` (the report template, now a 4-backtick wrapper because it holds ```-blocks) — 141 / 145 lines after. The five agentic modules are `role: module` (`portability` dropped). Refs: `data/refs/data-examples.md`'s `TaskCreate(` block is a task-list entry; the three pre-existing early-closing template wrappers (`agentic/refs/design.md`, `agentic/review-methodology/refs/issue-taxonomy-quality-testing.md`, `data/refs/ml.md`) are 4-backtick wrappers and leave `FENCE_PAIRING_BASELINE` (7 left). The `claude-dispatch` regex learns that an assignment, constructor or lambda context (`x = Agent(`, `new Agent({`, `lambda: Agent(`, `t = Task(`) is framework code in a sample, not a dispatch — the agentic domain's six CrewAI / AutoGen / ADK sample refs were the only files it mis-flagged (four table rows pin it; a bare `Agent(prompt=…)` still trips). Kept on purpose: the `TaskCreate/TaskUpdate with metadata={…}` prose bullets (no call shape, as in B5–B7), the description trigger phrases, and `agentic/refs/design.md`'s `agentic:review` / `agentic:audit` action shorthands → the B18 colon-form token. `tests/cross_cli_baseline.json` shrinks by exactly this batch (36 pairs across 18 files → 140; 0 stale; nothing added); `components.json` unchanged. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives both routers and the four workers in `skillsSnapshotHanded` with 0 `seatConstraint`, and an agentic `review` heavyweight unit on that seat hands off to `wicked-garden-agentic-architect`, `wicked-garden-agentic-safety-reviewer` and `wicked-garden-agentic-performance-analyst` by name, recording findings as task text or working notes. Revision (review-garden-1154): the dispatch-regex lookbehinds apply to the framework-ambiguous `Task(` / `Agent(` only — `Skill(`, `TaskCreate(`, `TaskUpdate(`, `TodoWrite(` trip in every context (BC-38 holds; four adversarial rows pin it); `agentic-architect`'s and `review-methodology/refs/deliverable-templates.md`'s ```markdown wrappers held tagged blocks and swallowed real sections — 4-backtick wrappers now, and the repo pairing walk flags that signature (a bare fence holding both a heading and a tagged fence; two pre-existing files baselined shrink-only); the `tool-capabilities` frontmatter reader in `scripts/_agents.py` and its vacuous test are deleted (0 declarers) — the resolver / registry / bootstrap step 3b / `wg-check` §4b retire in a dedicated follow-up.
- **Wave-2 catalog batch B2 (DES-L6 B4): the core group — `core` (+ `refs/install`, `report-issue`, `reset`, `setup`, `templates`), `classify`, `deliberate` (+ `refs/run-workflow`), `ground`, `prove`, `runtime-exec` — is cross-CLI (fixall L6-B2; D-21 — BC-37 / BC-39).** Six frontmatters carry the closed key set with `metadata.role` (`router` for `core` / `deliberate` / `prove` with `phases` / `archetypes`; `worker` for `classify` / `ground`; `module` for `runtime-exec`, which is `user-invocable: false` and never dispatched by name — the DES's fold into `core/refs/runtime.md` is a follow-up, not this batch) — `context: fork`, `user-invocable`, `allowed-tools`, `portability`, `phase_relevance`, `archetype_relevance` are gone. Every `Skill(skill="wicked-garden-mem", …)` dispatch (report-issue recall, run-workflow recall + store, setup ingest + three onboarding stores, ground's per-term recall) is now a **Hand-off** paragraph naming the skill and its action; the deliberate `Task(subagent_type="Explore")` block hands its prompt to "your harness's exploration agent" or runs inline; ground's `Agent(Explore)` mentions read the same way; the bus query is a Hand-off to the wicked-bus `query` skill when the bus plugin is present. The setup / install / reset wizards no longer name `AskUserQuestion`: INTERACTIVE mode is "your harness's native question prompt where it has one", PLAIN_TEXT (numbered list, STOP and wait) is the cross-CLI default — the same two modes, same answer verification. `Claude Code` prose is generic ("the host CLI's plugin copy / plugin root", "manual report from the coding-agent session", the four `templates.md` attributions); the one inherently Claude-specific step (setup 6.5, the `.claude/CLAUDE.md` hint block) is a **Hand-off (harness-specific)** paragraph that other seats skip. `wicked-loom` references in `install.md`, `setup.md` and `prove` read "the loom engine / loom package" (the text retires the reference ahead of the CI peer). `.claude-plugin/components.json` regenerated (`fork_skills` 75 → 74: `runtime-exec` is a module). `tests/cross_cli_baseline.json` shrinks by exactly this batch (30 pairs across the 12 files → 316; 0 stale; nothing added). **Also folded from the B1 review (review-garden-1145):** `domain`'s Hand-off drops "(a fresh context)" — the Skill tool no longer isolates once `context: fork` is gone (BC-37); `draft`'s description carries its exact triggers again ("print-ready A4 / Letter", "make it two pages", the 3:1 large-text clause) at ≤ 1024 chars; and, disclosed: on wicked-crew ≤ 0.7.35 the translated workers' snapshot `kind` reads `module` (the studio badge) until crew's role-first `skillKindOf` (PR-L6-3, 0.7.36) — no engine or crew logic reads `kind`. **L4-granted one-liner (review-garden-1146 N4):** `governed-worker` E1 names the notes root as the tee target (`| tee <notes root>/<name>.log`, never into the checkout). BM-style check for the wave-2 P2b/BM re-run: a non-claude seat receives these six skills in `skillsSnapshotHanded` with 0 `seatConstraint`, and a `core` setup on such a seat runs its wizards in PLAIN_TEXT mode end to end.
- **Wave-2 catalog batch B1 (DES-L6 B3): `draft`, `domain`, `domain-extractor`, `domain-modeler`, `domain-coverage` are cross-CLI (fixall L6-B1; D-21 — BC-37 / BC-39; F-RC1-013 half).** The first translated batch after B0: the five frontmatters carry only the closed key set with `metadata.role` (`router` for `draft` / `domain` with `phases` / `archetypes` replacing the legacy `phase_relevance` / `archetype_relevance`; `worker` for the three domain workers) — `context: fork`, `subagent_type`, `model`, `effort`, `max-turns`, `color`, `allowed-tools`, `user-invocable` are gone (no other CLI, nor wicked-crew / wicked-core, read them); the `domain` router's `Task(subagent_type=…)` dispatch is now the one cross-CLI **Hand-off** paragraph naming the three worker skills; the three workers lose the Claude fork-isolation sentence (the Hand-off keeps their output separate on every seat); the `draft` / `domain` descriptions fit the 1024-character bound (same triggers, tighter wording). `skills/domain/vendor/README.md` names the sibling `wicked-core` checkout without the `../wicked-core/…` path token crew's publisher reported as an `unresolved-ref` warning (F-RC1-013, the domain half; the architecture half rides B7). `tests/cross_cli_baseline.json` shrinks by exactly this batch (9 pairs across the 5 files → 346; 0 stale); no baseline entry added. Classification unchanged: the three workers stay workers (`components.json` in sync), the two routers stay routers. BM-style check for the wave-2 P2b/BM re-run: a non-claude seat (pi / opencode / codex) receives these five skills in `skillsSnapshotHanded` with 0 `seatConstraint`, and a `domain` run hands off to the workers by name.
- **Worker identity is role-keyed, not fork-keyed: `metadata.role ∈ {worker, router, module, floor}` read by ONE helper, and the lint judges the Claude shape itself (FIX-IT-ALL L6 B0 / PR-L6-2; garden #1132, F-079, the G2 audit's D1–D4, D6–D8, D10).** Twenty-five loaders, registries, resolvers, CI gates, hooks and tests each re-derived "is this a dispatchable worker?" by line-scanning for Claude Code's `context: fork`; drop that key from a skill and it silently vanished from `AgentLoader`, the specialist resolver, `components.json`, the registry validator and `pack check`, while the portability lint REQUIRED the Claude-first shapes (a "when your harness cannot fork" sentence on every fork worker, a dispatch-fallback sentence beside every `Skill(`, a plain-text fallback beside every `AskUserQuestion`, and ≥ 3 fork skills carrying a `subagent_type`). New `scripts/_skill_meta.py` is the one reader: `skill_role(frontmatter)` returns the declared `metadata.role` (an unknown value is `module`, never a silent worker) and, during the transition, infers the legacy keys in wicked-crew's exact `skillKindOf` order (`context: fork` → worker, `user-invocable: true` → router, else module); `parse_frontmatter`/`read_frontmatter` handle the nested `metadata:` mapping; `claude_only_keys` names every top-level key outside the closed cross-CLI set `{name, description, license, compatibility, metadata, mandates}`; `metadata_value` reads `metadata.phases`/`archetypes` with the legacy `phase_relevance`/`archetype_relevance` fallback (the relevance lint accepts either spelling). Every consumer calls it: `_agents.py` (`load_fork_skills` keeps its name, loads role `worker` only), `_validate_registry.py` (registers workers only — never `wicked-garden-governed-worker`), `crew/specialist_resolver.py` (garden and pack walks), `ci/validate.py` (worker frontmatter check; the router/module line cap is role-aware and moves 200 → 500, the same bound as the new `skill-too-large` token; `worker` and `floor` exempt), `ci/sync_components.py` (`fork_skills` keeps its key name), `ci/find_orphan_agents.py`, `pack/check.py` (**PK015** "a router must not be a worker", **PK016** "a `{vendor}-{domain}-{role}`-named skill must declare `metadata.role: worker`" — a role-less worker-shaped skill now FAILS LOUD with the fix named, never a silent drop; **PK020** exempts `worker` + `floor`), `wg/check_conflation.py`, `wg/check_pattern_a_gate.py`, the hooks' docstrings, and the tests (`test_skill_naming`, `test_help_skill_tree` — help entries are exactly the `router` role — `test_skill_dispatch_refs_resolve` — a `Task(` ref resolves to a `worker`; the `>= 3 fork skills` assertion is gone — and the pack suites). `wicked-garden-governed-worker` declares `metadata.role: floor` (kept as a role: handed to every governed unit, never dispatchable, never an AgentProfile, cap-exempt like a worker). **Lint** (`tests/test_skill_portability.py`, `tests/portability_rules.garden.json`): the three fallback tokens `fork-no-fallback` / `dispatch-no-fallback` / `ask-no-fallback` and their sentences are DELETED (the codemod no longer inserts them); seven cross-CLI tokens are added — `claude-frontmatter-key`, `claude-dispatch` (`Task(` / `Skill(` / `Agent(` / `TaskCreate(` / `TaskUpdate(` / `TodoWrite(` / `subagent_type` / `AskUserQuestion`), `claude-only-prose` (tool nouns, `.claude/` paths, "Claude Code" outside a Hand-off paragraph), `handoff-missing`, `retired-product-ref` (wicked-testing / wicked-brain / wicked-signals / wicked-loom without `<!-- historical -->`), `description-too-long` (> 1024 chars), `skill-too-large` (> 500 lines / 24 KiB) — seeded from HEAD into the new `tests/cross_cli_baseline.json` per (token, file): a listed pair is tolerated, an unlisted hit fails, a listed pair that no longer trips is STALE and fails, so each 12.37.x batch shrinks the file in the same change and the strict release (12.38.0) deletes it. `verdict-spelling` and its legacy-footer list are untouched. **Docs**: `docs/cross-cli-skill-format.md` (the closed key set, the role table, the Hand-off paragraph — the one cross-CLI dispatch shape — and the tooling). No skill BODY changes; `components.json` unchanged (75 workers). Rides garden 12.37.x after 12.37.0; the 12.37.x governed batches (B3–B17) depend on it; the strict lint (B18) lands after wicked-core-ts 0.7.26 (L4 ⑨). **Review (review-L6-B):** the baseline test asserts the file's SHAPE only (`generated_from` sha, every token present, every listed file exists) — never a size floor, because the file is shrink-only and a floor would turn CI red on a batch that did exactly what the design asks; `cross_cli.dispatch_regex` requires an argument shape after the paren (a quote, a keyword argument, a brace, `...`/`…`, or the line end of a multi-line call), so the prose plurals `Task(s)` / `Agent(s)` never trip `claude-dispatch`; stale `context: fork` prose in the pack fixture, `check_conflation` / `check_pattern_a_gate` docstrings and the smaht / health-probe comments now reads role-keyed; `docs/cross-cli-skill-format.md` says the skill TEXT retires the `wicked-loom` reference ahead of the peer itself (still the prove gate's CI peer).

## [12.37.0] — 2026-09-14

### Changed
- **Evaluator verdicts: one grammar — `VERDICT: PASS` or `VERDICT: FAIL`, one plain-text line, the LAST line of the message (FIX-IT-ALL L6-0; the garden half of D-9, mirrored by wicked-crew's qe review text and wicked-core's evaluator-verdict carrier).** The review surfaces said APPROVE / CONDITIONAL / REJECT in one place (`wicked-garden-governed-worker`), `VERDICT={PASS|CONDITIONAL|FAIL} MODE=produced-test` in another (the `qe` router's `review` action), `{PASS|CONDITIONAL|FAIL|SKIP}` in a third (`qe-security-test-engineer`), TWO verdict lines in one message (`qe-test-code-quality-auditor` §8 + §9) and no verdict line at all in an evaluator skill (`domain-coverage`) — a gate cannot read five spellings. wicked-core's evaluator gate (wave 3, core-ts 0.7.27) reads the LAST `^VERDICT[:=]` line of an evaluator unit's output and passes ONLY on the token `PASS`; any other token — or no line — parks the run at the human gate, never a false pass. Every garden text surface now asks for exactly that: `governed-worker` (evaluator method; output contract item 6 "the contract line — the LAST line of your message"; a self-reviewing seat writes no line and the gate treats that as FAIL), `qe/refs/review.md` (vocabulary + the produced-test dispatch — `MODE: produced-test` on its own line), `qe-test-code-quality-auditor` (the §8 audit line becomes `AUDIT: {p0}/{p1}/{p2} REVIEWER: … RUN_ID: …` with no VERDICT token — a smell audit certifies nothing; §9 carries the ONE contract line with `MODE:` / `REVIEWER:` / `RUN_ID:` on their own lines), `qe-security-test-engineer` (`SKIP` → `VERDICT: FAIL` + `reason: not applicable: <why>` — a review with no security surface parks at the gate instead of passing silently), `qe-a11y-test-engineer` / `qe-ai-feature-test-engineer` / `qe-snapshot-hygiene-auditor` (the footer is the grammar with `REVIEWER:` / `RUN_ID:` on their own lines; CONDITIONAL stays a ledger RECORD value, the output line is FAIL with the conditions listed above it), `domain-coverage` (gains the line: PASS iff `coverage == 1.0`, zero unaccounted and no `BLOCK`), `qe/refs/accept.md` (the acceptance reviewer writes PASS|FAIL; `VERDICT_TO_STATUS` is unchanged — PARTIAL / CONDITIONAL / INCONCLUSIVE are legacy record values readers keep mapping) and `wickedizer/refs/patterns.md` (the comparison template's `VERDICT:` heading is prose again). **Behaviour change (D-9, text half):** CONDITIONAL and SKIP are no longer verdicts — unmet conditions and not-applicable reviews FAIL into the human gate; the wicked-ledger `Verdict` enum and the DomainStore `verdict:` records are untouched (record vocabulary). **Lint:** `tests/test_skill_portability.py` gains the garden-only token `verdict-spelling` — every line-leading `VERDICT[:=]` line under `skills/**/*.md` (fenced blocks included) must be `VERDICT: PASS`, `VERDICT: FAIL` or the template `VERDICT: PASS|FAIL`; nothing that is not line-leading is judged. The legacy `VERDICT=… REVIEWER=… RUN_ID=…` footers of seven `qe-*` specialists already parse as PASS/FAIL and are tolerated ONLY in the files listed under `verdict_spelling.legacy_footer_files` in `tests/portability_rules.garden.json`; a listed file with no footer left fails the build, so the qe batches that rewrite them shrink the list in the same change. **Mixed generations:** a skills generation published from garden ≤ 12.36.0 still writes the old words and gates every evaluator unit under core-ts 0.7.27 — publish garden ≥ 12.37.0 first.

## [12.36.0] — 2026-09-13

### Fixed
- **Governed grounding goes through the estate stdio shim in `--readonly` with a pinned store — never the raw write CLI (garden#1130; the garden half of wicked-core#463/#471, ledger F-RC1-045/046/048).** Governed workers ground through `scripts/_estate_client.py` (the DEC-R shim the `mem` domain already uses) because an organization-managed Claude Code `allowedMcpServers` allowlist silently drops a handed `wicked-estate` MCP server, while a script the skill runs is unaffected and works on every seat CLI. The shim gains a governed / read-only mode: with `WICKED_RUN_ID` set (or `--readonly` on the backend argv, or `WICKED_ESTATE_READONLY=1`) every spawn is `wicked-estate-mcp --readonly [--db <store>]`; in a run the store MUST be pinned (`--db <path>`, or `WICKED_ESTATE_DB` / `WICKED_HOME` / `WICKED_MEMORY_DB` in the worker environment) and an unpinned store is refused without spawning (`{"ok": false, "reason": …}`), the same shape the gate hook denies as `no-pin`. `parse_cli_flags` accepts `--readonly` / `--db <path>` anywhere on a backend argv and rejects any other `--flag` as a usage error (a misspelt `--read-only` would otherwise fall through and spawn a WRITE-capable MCP — the remedy the fence coaches must work); `scripts/mem/estate_memory.py` forwards the flags instead of dropping them (before: `argv[2:]` was ignored, so the fence recorded ALLOW on a write-capable MCP). New shim actions: `propose` (`proposal.submit` — the safe write a read-only MCP still permits; `provenance` is never forwarded, the server stamps it from `WICKED_RUN_*`; returns `{ok,id}` or `{ok:false,reason,code}` so a `-32602` shape error is told apart from an unreachable estate) and `mode` (a no-spawn probe of governed / readonly / store_pinned / refusal). The persistent broker restarts when the read-only mode changes, not only when the db does. **Ladders**: `wicked-garden-search` and `wicked-garden-repo-learn` (and `refs/hotspots.md`, `refs/capture-proposals.md`, the `mem` skill) now open with a governed-run rung — the shim in `--readonly` with the store pinned from the env — then read-only CLI subcommands (`query|blast-radius|rank|stats|source|semantic|cross-graph`, `clusters` without `--annotate`), then grep flagged as missing injected edges; `wicked-estate index|scip|tfstate|import-telemetry|compact|watch` and `clusters --annotate` are never a rung in a governed run; every degrade names the rung that answered; a denied call is final (governed-worker A5). **Capture contract**: the repo-learn capture phase submits each proposal through the shim AND writes the exact `{kind_type, payload, facets}` objects as one JSON array to the deliverable file the run names — an absolute path in the unit's declared write root, never inside the repository (governed-worker E1) — so wicked-crew (crew#553) can land them when the shim path is unavailable on a seat; counts are reported derived / submitted / written-to-file / failed. **Lint**: `tests/test_skill_governed_grounding.py` fails the build when a write-CLI invocation appears in a governed-mode block of any skill text (a block that names the write CLI only to forbid it passes), and asserts the three ladders' governed blocks name the shim with `--readonly`. Release ordering: this must ship before any wicked-core-ts release that contains core#471 — that fence's deny remedy coaches `--readonly`, which shims older than this release ignore.

### Added
- **`wicked-garden-governed-worker` — the discipline every governed unit follows, by role (creator / evaluator / neutral), in the cross-CLI skill format (garden#1131; the pilot for garden#1132).** Ten distinct governed runs were lost on 2026-09-13 to one failure class: creators shipped without running the repo's checks and called red results "pre-existing" (F-RC1-019, F-RC1-070), hand-edited generated artifacts (F-RC1-019), evaluators wrote notes or fixes into the guarded worktree and were killed by the guard (F-RC1-060/062, F-RC1-071, F-RC2-037), triage units implemented because a steer addressed to the fix phase reached them (F-RC2-038), units asked "Shall I proceed?" into a headless run (F-RC2-038), skills shelled a denied CLI and retried variants (F-RC1-046), and results were reported "done" with nothing submitted (F-RC1-048). New top-level skill `skills/governed-worker/` carries the fourteen rules (A1–A6 for every unit, C1–C5 creator, E1–E2 evaluator, N1 neutral), the role-inference table, an output contract (what you did · commands + exit codes · derived/submitted/failed counts · verdict or plan · open questions as statements) and a Provenance table citing the ledger id behind each rule. Frontmatter is the cross-CLI closed set only — `name`, `description`, `metadata.role: worker`, `metadata.phases: "*"`, `metadata.roles` — no `context: fork`, `subagent_type`, `model`, `effort`, `max-turns`, `color` or `allowed-tools`; the body names tools generically ("your shell", "your file-edit tool", "the handed estate shim in read-only mode"), so codex / pi / opencode / copilot seats can honour it. wicked-core will prepend a role-keyed base-skill directive to every unit prompt (core#468) and wicked-crew will default it (crew#554); until then the skill is handed like any `skill_ref`.

### Changed
- **`wicked-garden-crew-implementer` / `-crew-reviewer` / `-crew-researcher` retired into `wicked-garden-governed-worker` (Creator / Evaluator / Neutral).** The trio were Claude Code fork-subagent definitions (`context: fork`, `subagent_type`, `model`, `allowed-tools`, `Task(`/`TaskUpdate(` plumbing) that no governed worker was ever handed and no other CLI could honour; their method content (work from the approved design and scenarios in small verified steps; validate against design and evidence with `file:line` verdicts; map structure, name files and risks, hand the plan on) moved into the role sections and each `skills/crew-*/SKILL.md` is now a 7-line redirect stub (`metadata.role: module`). Every in-repo reference follows the fold — swarm (SKILL + `refs/{fan-out,recon-synthesis,ship-discipline,independent-verification}.md`), archetype `refs/review.md`, qe / qe-code-analyzer disambiguation notes, jam-council seat dispatch (now `wicked-garden-governed-worker` with `Role: evaluator`), integration-discovery refs, the smaht delegation hint, the two pre_tool hook messages, the hooks.json #344 note, the site's orchestration group, `.claude/CLAUDE.md`, `.claude/commands/wg-test.md`, and the three tests that pinned worker identity on the trio (repointed to `wicked-garden-engineering-solution-architect`). `components.json` regenerated with `sync_components.py` (fork_skills 78 → 75; skills 143 → 144). No version bump.

## [12.35.0] — 2026-09-13

### Added
- **`wicked-garden-draft` — the quality floor for document deliverables: contrast ≥ 4.5:1, an honoured page budget, cited claims and no placeholders (F-RECON-007/008/009).** The 2026-09 recon ran a governed brochure draft end to end through the studio and the deliverable that landed was unreadable, over-long and partly invented: the hero fact strip, footer requirements and KPI label rendered `rgba(255,255,255,0.14)`-class text on a `#1a1a26` card (≈1.5:1 — invisible in the PNG and the PDF; F-RECON-007), a "two pages" brief printed as **four** A4 pages because two `.page` wrappers each overflowed their sheet (F-RECON-008), and the copy carried an invented "live instance" URL claim, a command-center mock whose figures were called illustrative only inside an HTML comment, and a visible `[PLACEHOLDER: Customer validation]` box (F-RECON-009) — while every gate auto-allowed and the run's deliverable floor proved only that the file existed. Neither garden nor crew carried a document-drafting skill (crew's `interactive-draft` phases have `skill_ref: null`; the contract was inlined prose adapted from wicked-interactive's assist skill), so nothing re-derived any of it. **New top-level skill `skills/draft/`** (user-invocable; `refs/design-floor.md`, `refs/claims.md`, `refs/self-check.md`): design guidance for the three floors — READABLE (every text/background pair ≥ 4.5:1, 3:1 for large text, judged on the COMPOSITED colours; print text ≥ 7pt — thin 6–7pt type never reaches full pixel coverage, which is why the 4.9:1 fact strip still read as grey), SIZED TO THE BRIEF (the RENDERED page count meets the budget the brief names, default = exactly as asked, any format cap disclosed, wrappers are not pages), GROUNDED (every number/URL cites a repo path via `data-source="path:line"` plus a visible Sources strip, mocks carry `data-illustrative` AND a visible label, no placeholder ever ships — gaps go to the notes) — **and one mandatory self-check** the author runs on the saved file before "done", with a `PASS` / `FAIL` / `UNVERIFIED` verdict that is pasted into the reply, never paraphrased. **Runtime (`scripts/draft/`, stdlib-only, reachable as `wicked-garden run scripts/draft/…`)**: `contrast_check.py` cascades the document's own CSS (specificity, source order, inline, `!important`, `var()` with inheritance — including `:root` tokens when the instrumented deliverable has no `<html>` element — `@media print|screen`, alpha compositing over the real background, `opacity`, every gradient stop) and judges every text-bearing element; `page_count.py` reads the rendered count from an exported PDF (page-tree `/Count`, object streams inflated) or a headless-Chrome print (`--render`; `$WICKED_CHROME`), and otherwise reports the structural estimate as **UNVERIFIED (exit 3)** — never a pass; `claims_scan.py` scans the VISIBLE text for placeholders, uncited numbers, uncited/unsourced URLs (bare domains included), hidden or missing mock labels and, with `--repo`, dangling `data-source` paths and URLs no source mentions; `self_check.py` runs all three and exits 0/1/3. Against the recon's landed v1 (kept as `tests/draft/fixtures/recon-brochure-v1.html`) the checks reproduce the findings exactly — footer `.cta-reqs` and `.mockup-kpi-label` at 1.53:1, the 6.8pt fact strip under the size floor, the accent violet at 3.7:1 on cards, 4 PDF pages vs budget 2, the placeholder, the `3 active · 1 needs you` hidden-label mock, the uncited 2 s / 3 s latencies — and pass the same document once the tokens are lifted and the claims cited (`tests/draft/`, 60+ tests: colour maths, cascade, media modes, PDF page trees incl. object streams, a fake-Chrome render path, the citation forms, CLI exit codes). Cross-CLI per the 12.33 convention (skill-relative refs, the exact `## Runtime` block, no Claude-only mechanics; `tests/portability_rules.garden.json` gains quiet/trip corpus entries for the new launcher lines). The core help overview, `components.json` and the site's honest counts move to 143 skills (`draft` folded into the product & UX group). **Hardened after the independent review (same wave):** shrink-to-fit is judged, not rewarded — `zoom`, `transform: scale()`/`matrix()` and `scale:` on any ancestor multiply into the EFFECTIVE text size the 7pt floor is applied to (the reviewer's `body{zoom:.62}` on a corrected brochure went from a full `PASS` at ≈4.3pt to `FAIL`), an unevaluable transform makes the size UNVERIFIED, and the skill text forbids scaling a page to meet a budget; unsupported colour functions (`oklch()`, `lab()`, `color-mix()`, `light-dark()`…) and image-only backgrounds are reported as `[unknown]` UNVERIFIED pairs (exit 3) instead of silently inheriting or being judged "on white"; `@media not print|screen` is evaluated correctly (it was inverted); inline `!important` sits at the top of the cascade; `--mode both` reports a pair once (`print+screen`); colour-declaring rules with selectors the matcher skips (`:nth-child`, `:is`…) leave a note instead of vanishing; the CLIs never crash on a cp1252 console (Windows piped stdout — `errors="replace"`); `page_count.py` fails (exit 1) before it reports unverified when even the estimate exceeds the budget, ignores a forced break on the last element, refuses a `--pdf` path that does not exist (no silent render), and prints offline (`--host-resolver-rules=MAP * ~NOTFOUND`); `claims_scan.py` no longer flags prose dates, numbered headings, `Step N`/`Page N of M` and lone badge numerals; the skill spells out the two "done" states (`PASS`, or `UNVERIFIED` with a disclosure naming which check, why on this seat, and what a reviewer verifies — the check prints the `DISCLOSE` lines) and that `FAIL` is never done; `refs/design-floor.md` ratios recomputed with the module (`#94a3b8` on white is 2.6:1, not 3.2). **Follow-ups (other repos):** wicked-crew's `interactive-draft` / `-edit` / `-chat` phases should set `skill_ref: 'wicked-garden-draft'` and pass the budget/snapshot to the self-check, and the deliverable floor could run `self_check.py` as a deterministic tool phase; wicked-interactive's assist skill Step 5 can point at the same floor.

## [12.34.0] — 2026-09-11

### Changed
- **qe `author` / `review`: run what you claim, cite what you cover, deliver through the run (wave 6 — R4-r2, F-7R2-015/016).** The wave-6 acceptance review of a governed "New test" run found the worker had shipped a Playwright suite it never executed (it failed on its first check when run independently — 0 of 12 assertions reached), sold 22 pre-existing tests as a "29-scenario suite" without a single `file:line`, described wait-gating it had not written, and opened the PR itself with `gh pr create` from its shell — while seven default-allow gates passed it. The `wicked-garden-qe` router's `author` and `review` actions now carry the contract that makes that impossible to do honestly. **author** (`skills/qe/refs/author.md` § Verified-test contract, copied into every code-producing dispatch's args — a fork worker sees only its args): detect the repo's harness first (`package.json` scripts, `vitest`/`jest`/`playwright` configs, `pyproject.toml` pytest, an existing `e2e/` rig) and name the exact command; write BEHAVIOUR tests (observable outcome, never a mock asserting on a mock; know the source change that would fail each test); RUN every produced file with the harness's real command before claiming it and record file · exact command · result in the PLAN's execution table — a test not executed is `unverified`, never `covered`, never "passes"; claim pre-existing coverage only with `path:line` and report new vs pre-existing counts separately; label fixture-bound e2e `needs-fixture` with how to start it and run it against that fixture (selectors/test ids/text verified against the source); carry `not covered` rows for every intent gap; and NEVER `git push` / `gh pr create` / `gh pr merge` — the run's deliver phase opens the PR (standalone, the human does). The PLAN's status vocabulary is closed: `covered` · `unverified` · `needs-fixture` · `failing` · `not covered`. **review** (`skills/qe/refs/review.md` § Reviewing produced tests, dispatched to `wicked-garden-qe-test-code-quality-auditor` §9, which grades in a dedicated produced-test mode where `PASS` is reachable — every claim verified at `path:line`, every produced test executed and green, no `unverified`; P1/P2-only → `CONDITIONAL`; any P0 → `FAIL` — with a guarded source-mutation restore that never `git checkout`s over the author's uncommitted edit): open every `covered` claim at its `file:line` and reclassify unsupported ones; require an execution record for every produced file and FAIL the plan (`[unexecuted-test]`) when one is missing or a `needs-fixture` e2e was never run against its fixture; mutate-or-reason about at least two tested behaviours (apply a source mutation, confirm the test fails, restore — or name the mutation and the catching assertion when the harness cannot run); flag implementation-shaped tests; check every e2e oracle against the source on the visited route; check scope honesty; and never open, edit, merge or push the PR — the verdict goes back to the run. The same rules land in the workers the dispatches reach: `wicked-garden-qe-test-automation-engineer` ("Run what you write"), `wicked-garden-qe-e2e-orchestrator` (fixture named + started, oracles checked against the source, wait for the state you assert), `wicked-garden-qe-ui-component-test-engineer`, and — as one shared run-before-claim / cite / never-ship block pointing at the contract by skill name — the ten code-producing Tier-2 specialists (`test-data-manager`, `contract-testing-engineer`, `integration-test-engineer`, `visual-regression-engineer`, `a11y-test-engineer`, `load-performance-engineer`, `fuzz-property-engineer`, `localization-test-engineer`, `observability-test-engineer`, `data-quality-tester`), so a direct invocation on the flat Codex/Pi/OpenCode layout is bound the same way as a router dispatch. Cross-CLI wording throughout (the 12.33 portability convention — no CLI-specific delivery mechanics; "the run's deliver phase opens the PR"); `tests/test_skill_portability.py` stays at 0 violations and the router stays at the 200-line cap.

### Fixed
- **Domain schema bundle re-vendored at `1.2.0`.** `skills/domain/vendor/VERSION` was still `1.1.0` while the live owner (wicked-core `crates/wicked-governance/schemas/`) had moved to `1.2.0` with the STEERING unification's optional fields on `conformance-rules.schema.json`, so `tests/domain/test_schema_vendor_pin.py::test_vendored_bundle_version_matches_owner_when_present` failed whenever a sibling `wicked-core` checkout was present (CI, with no sibling, skipped it). Re-vendored from wicked-core `main` @ `e421e87` per the vendor README's procedure: `domain-model.schema.json` is confirmed byte-identical to the owner copy (same git blob), only `VERSION` and the README's bundle-history prose moved; the document contract stays `domain-model@1.0.0`.
- **`pyproject.toml` `version` documented as not a release anchor.** It had sat at `1.33.0` since the plugin was 1.x; the release train (`release.yml` → `npm version` → `.github/scripts/sync-plugin-version.mjs`) bumps package.json + `.claude-plugin/{plugin,marketplace}.json` only, this Python project is never built or published, and nothing reads the field — so instead of inventing a fourth anchor it is pinned to the `0.0.0` placeholder with the convention written above it (mirrored in `uv.lock`).

## [12.33.0] — 2026-09-11

### Added
- **Cross-CLI skill portability — one catalog that works wherever it is installed (F-079, #1120).** wicked-garden is installed directly into Claude Code, Codex, OpenCode, Pi and Antigravity by third parties (`npx wicked-installer` → a FLAT, skills-only copy laid out by skill NAME, with no `scripts/`, no venv and no plugin root) and snapshotted by wicked-crew for every seat; only Claude Code ever substituted `${CLAUDE_PLUGIN_ROOT}`, so 77 of the 142 skills crew publishes were `portable: false` and every non-Claude seat was denied them. The skill text itself is now cross-CLI — a convention, a launcher and a lint, all in this release. **Convention** (`.claude/CLAUDE.md`, "Cross-CLI skills"): a skill refers to its OWN files by a base-directory-relative path (`refs/plan.md` — every probed CLI announces or resolves the skill's base directory); to ANOTHER skill by **name** (`wicked-garden-qe` + its `refs/review.md`), never by a filesystem path (`../` and `${CLAUDE_PLUGIN_ROOT}/skills/…` both die in the flat layout); to the shared runtime only through the **launcher** — `wicked-garden run scripts/<x>.py [args]`, `wicked-garden path <dir>`, `wicked-garden python -c …` — with one standard `## Runtime` block per script-backed SKILL.md (exact text in `tests/portability_rules.json`) telling the model what to do when the launcher or Python is missing; harness mechanics carry an inline fallback (fork workers: "when your harness cannot fork, run it inline…"; `Skill(skill=…)` dispatch: "on any other harness open the named skill's SKILL.md and carry it out inline"; AskUserQuestion: plain-text-and-wait). **Launcher** — `scripts/wicked-garden.mjs` (node ≥ 20 — the package's `engines` floor — no deps; POSIX twin `scripts/wicked-garden` and Windows twin `scripts/wicked-garden.cmd` for crew's snapshot PATH; the npm bin `wicked-garden` delegates `run|python|path|root|doctor` to it): root order `WICKED_GARDEN_ROOT` (crew seats; REFUSED loudly when it is not a garden root — never falls back to a different garden) → `CLAUDE_PLUGIN_ROOT` → its own package dir; interpreter `.py` → `<root>/.venv` → `uv run --project <root> --frozen --no-dev` with `UV_PROJECT_ENVIRONMENT` under the user cache dir (never under the root; skipped without `uv.lock`, which the npm package now ships) → `python3` → `python` → `py -3`; `.mjs/.js/.cjs` → node, `.sh` → sh; the child keeps the caller's cwd and gets both root variables; every failure is one JSON line naming what was tried. **Lint** — `tests/test_skill_portability.py` fails CI on any `plugin-root` / `skill-dir-var` / `cwd-script` / `relative-link` / `cross-skill-path` / `unresolved-skill-name` / `missing-runtime-preamble` / `slash-form` / missing-fallback token over every text file under `skills/` (nested modules attributed to their own skill, exactly as crew's catalog does), with the rules as data: `tests/portability_rules.json` is wicked-crew's CANONICAL parity fixture vendored byte-for-byte (every regex, the fence walk, option skipping, bundle existence and `../` resolution come from it; its 86 `cases[]` are re-derived here, and `tests/test_portability_fixture_parity.py` pins the vendored bytes + re-computes its `sha256_of_rules`), `tests/portability_rules.garden.json` carries garden's additions (the exact `## Runtime` block, fallback sentences, name resolver, slash-form ban, bare `scripts/x.py <args>` spans), an EMPTY allowlist, and the non-vacuity guard INVERTED: 0 plugin-root refs (was 471 in 103 files), > 200 launcher calls (248 real call sites — the two template mentions inside each `## Runtime` block are not counted), 0 unresolved names. **Codemod** — `scripts/wg/portability_codemod.py --dry-run|--write` (dev tooling, not shipped) performed the rewrite mechanically (585 changes in 166 files, reproducible from `main`; ~20 sites by hand: inline-Python heredocs, the status-line snippet, the imagery shell wrappers, the legacy `crew:*` command table) and reports every rewrite and every unresolvable target. The four skill-local `scripts/` dirs (gh-cli, glab-cli, github-actions, imagery) are stdlib-only and are invoked base-dir-relatively (`python3 scripts/gh_ops.py …`); nested imagery modules reach the parent's `provider.py` through the launcher. `skills/qe/refs/campaign-ci.md` (a template for the TARGET repo's CI) pins `npx wicked-garden@12 run …`. `tests/test_launcher.py` covers root order, the loud refusal, venv preference, uv-outside-the-root (and never creating `<root>/.venv`), cwd, env handoff, twins + executable bit, `doctor`, Windows path building via the exported pure functions and the bin delegation; `tests/test_skill_dispatch_refs_resolve.py` now checks launcher targets exist. **Hooks**: `hooks/scripts/bootstrap.py` additionally exports `WICKED_GARDEN_ROOT` and prepends `<plugin root>/scripts` to the Bash tool's PATH via `CLAUDE_ENV_FILE`, so `wicked-garden run …` resolves to the plugin's own launcher on Claude Code with no npm install (hooks otherwise keep `${CLAUDE_PLUGIN_ROOT}` — they are Claude-plugin mechanics). **Migration for third parties / other CLIs:** on Codex, Pi, OpenCode and Antigravity the skills-only install has no `scripts/`, so `npm i -g wicked-garden` (or `npx wicked-garden`) is the runtime prerequisite for script-backed skills — the launcher resolves the runtime from its own package and reports what it found with `wicked-garden doctor`; prose-only skills need nothing. Under wicked-crew, `WICKED_GARDEN_ROOT=<snapshot>` + `<snapshot>/scripts` on the seat PATH (a wicked-core change in this wave) make the launcher use the snapshot and its synced `.venv`. Crew's publisher becomes a validator that reports per-reason portability (separate PR); after crew refreshes to this garden, all 142 skills are expected to publish `portable: true`.

## [12.32.2] — 2026-09-10

### Fixed
- **`install.mjs` honours `CLAUDE_CONFIG_DIR` and `--dry-run`; registration is the installer's job (#1117, fixed in #1118).** `cmdInstall()`/`cmdStatus()` hard-coded `~/.claude/plugins/wicked-garden`, so with `CLAUDE_CONFIG_DIR` pointing at a non-default config dir the copy landed in a dir Claude Code never reads, and `--dry-run` (which wicked-installer passes through) was silently treated as an install. The target is now resolved the way wicked-installer's `install-claude.ts` resolves it: `--claude-home <dir>` (repeatable, also `--claude-home=<dir>`) is the full set → `CLAUDE_CONFIG_DIR` (authoritative whenever the key is present; may list several dirs, split on the platform list separator and `,`, `~`-expanded, de-duplicated; present but naming no directory — `""`, `:,`, blanks — fails closed with exit 2 instead of silently landing in `~/.claude`) → `~/.claude` only when the key is absent; the copy lands under `<dir>/plugins/wicked-garden` for EACH resolved dir and `status` reports per dir (config dir + origin, copy version vs package version, leftover transient dirs; an unreadable or corrupt manifest is a named diagnostic and exit 1). **A copy lands stage → verify → atomic swap:** the plugin is copied into a staging dir the run creates (`plugins/.staging-wicked-garden-<pid>-<hex>`, so no pre-existing symlink can ever be written through), the staged tree is lstat-walked (no symlinks; every directory realpath-contained via `path.relative`, case-insensitive on Windows), then rename(2)'d over `plugins/wicked-garden` — a previous copy passes through `plugins/.old-wicked-garden-<pid>-<hex>` and is removed ONLY after the installed tree passed post-swap verification (walk, containment, manifest parse, version == package); if that fails, the failed tree is set aside as `plugins/.failed-wicked-garden-<pid>-<hex>`, the previous copy is renamed back and re-verified, and the run exits 1 naming the failed check — a rollback that itself fails is never swallowed: `ROLLBACK FAILED: previous install left at …, failed install at …` and exit 3 (on any failure before the swap the staging dir is removed and the previous copy is left intact). `plugins/` and `plugins/wicked-garden` are refused when symlinked; manifests are opened `O_NOFOLLOW` (lstat-then-read on Windows); the installed tree is re-walked and re-verified after the swap. Documented residual: a parent directory swapped between our verify and our use (the same discipline as crew's v3.5). The three transient names are not plugins — a leftover after an interrupted install is safe to delete (README + `status` say so). `--dry-run` prints what would be staged/copied and that `uv sync` would run, writes nothing and **spawns nothing** (not even the `command -v uv` probe — proven under a `child_process` spawn-guard preload), exits 0; flags are accepted before or after the command, and `pack` verbs keep their verbatim pass-through. After a copy the script says so honestly — `copied (unregistered)` — and points at `npx wicked-installer install wicked-garden`, because Claude Code loads plugins through its marketplace registry and registration is owned by the installer (wicked-installer#18); the script deliberately does NOT grow a second registration code path. Argument handling is strict: unknown commands, unknown options and stray arguments exit 2 with usage on stderr (`--help`/`-h` print it on stdout); `--claude-home` never swallows an option in either form (`--claude-home --dry-run`, `--claude-home=--dry-run`, `--claude-home=-x`, blank values are usage errors — write `./-x` for a directory whose name starts with `-`); `--dry-run` is an install/update option — `status` is read-only and rejects it, and `--dry-run`/`--claude-home` given with any other command (`--dry-run pack check`, `--version --dry-run`) are a usage error too, never accepted-and-ignored while the command runs for real. A failed `uv sync` is reported (`WARNING` + the uv error on stderr), the summary is a non-success and the exit code is 1 — the copy still lands and setup retries, but the run never claims success. npm `bin`/`prepublishOnly` behaviour is unchanged. Tests: `tests/test_install_mjs.py` drives the real CLI against a temp HOME + temp `CLAUDE_CONFIG_DIR` with PATH reduced to an empty dir (`uv` unreachable unless a failing sentinel is planted; `tests/fixtures/spawn_guard.cjs` proves dry-run spawns nothing; a doctored package copy whose manifest version disagrees with package.json proves a post-swap failure restores the previous copy byte-for-byte, and the test-only `WICKED_GARDEN_INSTALL_FAULT=rollback-restore` proves the ROLLBACK FAILED path; hermetic; never touches the operator's config dirs).

## [12.32.1] — 2026-09-09

### Fixed
- **Skills: the five dangling `${CLAUDE_PLUGIN_ROOT}` paths and the broken qe evidence-schema link (#1111, fixed in #1113).** wicked-crew's skills publish analyzer (crew#480) resolves every plugin-root and relative reference in the shipped plugin against the would-be snapshot; the five targets parked in `tests/test_skill_dispatch_refs_resolve.py::KNOWN_DANGLING_PATHS` are now fixed at the source and the allowlist is empty (the test fails if any of them dangles again). Imagery `alter`/`create` (+ `alter/refs/editing-reference.md` and the `scripts/{edit,generate}.sh` wrappers) invoke `skills/product/imagery/scripts/provider.py` — the sub-skills kept the pre-move `skills/imagery/` path after imagery moved under `skills/product/` (the wrappers' `PLUGIN_ROOT` fallback also climbed one directory too few); the requirements output-format ref's **Templates** section points at the two skeletons already inline instead of a `templates/` directory cut in v12.21; the user-story guide's "generate template" line (a script that never shipped) points at the inline **Template for New Stories** block; the runtime-exec example is written as the quoted `"path/to/your_script.py"` placeholder it always was (copy-safe, and no longer shaped like a plugin-root path); and `skills/qe/refs/evidence.md` cites `schemas/evidence.json` as shipped in the `wicked-vault` npm package (garden never vendored it, so the relative link had nothing to resolve to). `scripts/ci/validate.py` §6 now reports 0 broken script paths (was 11). Deliberately untouched: the architecture deployment-template links (`skills/engineering/architecture/refs/architecture-template-deployment.md`, they target the user's repo) and the domain vendor README's sibling-checkout prose.
- **repo-learn: the tier/severity enum tokens are spelled out unmissably** in the skill, so capture workers stop drifting onto values wicked-estate's `proposal.submit` rejects (#1108).

### Added
- **`wicked-garden-repo-learn`** — churn-led repo-learning skill: churn → hotspots → captured memories + policy proposals (#1107).

### Changed
- Docs: the architecture-wiki skill pointers route to Steering (`STEERING.md` — #1103); site additive messaging refresh — steering, governed knowledge, requirements graph (#1109); stale doc counts, version stamp and markers corrected (#1110).

## [12.32.0] — 2026-08-30

_The detailed bullets below the three summary bullets were relocated here from `[Unreleased]` in the 12.33.0 cut: each landed before the `v12.32.0` tag and first shipped in it (`git tag --contains` on every landing commit), but the 12.32.0 cut summarised them and left the detail under `[Unreleased]`, where the 12.32.1/12.32.2 hotfix cuts deliberately left it._

### Added
- **qe campaign suite complete**: recon+generation w/ dispatch guard, intake propose-as-gate, accept-trio grading, flaky-verdict quarantine, degradation scenarios, campaign rerun+diff, CI recipes (PR subset / governed nightly), vault-backed evidence integrity (content-addressed, redaction-first), AW-25 golden-path evidence chain, dogfood corpus wiring.
- **Per-turn rules source**: stop.py names `rules.recall` as THE per-turn source; guard_pipeline consumes a graph-derived rules dir with content-hash provenance; `WG_OUTGOV` defaults to advisory `warn`.
- **Architecture-wiki pointers** in the mem/search/conformance skills (`knowledge.recall {"scope_prefix":"wiki:"}` + estate `rules.recall`).
- **AW-25 golden path — the wiki pipeline's own evidence-gated proof (recon arch-R21).** The guardrails program now applies its own DoD to itself: a committed, re-runnable acceptance scenario proves seed doc → `wicked-core rules ingest`/`fanout` (isolated stores; enforcement over the crew API, never CLI against a daemon store) → `rules.recall` over the **installed** `wicked-estate-mcp` 0.15.1 returning the rule with its digest-bearing provenance citation → an ISOLATED crew daemon's governed run deterministically tripping the canary trigger (the token rides the run INTENT, so the gate's evaluated context matches with no reliance on the worker model) → the gate denial citing the rule id + wiki URI (`POL-2500`, `wiki://aw25-golden#POL-2500` — via policy criteria AND `conform:` obligations, two independent citation paths) → the ConformanceClaim visible in `GET /runs/:id/acceptance` (deny-dominates, `guardrailed: false`). Ships as `scenarios/qe/aw25-golden-path.md` (scenario-format v1.1, category cli, isolation exclusive), `evidence/aw25-golden/` (seed ruleset with doc↔gate id-twinned `POL-2500`, `run.sh` fail-loud chain script, `campaign-recon.aw25.json` — spec-2 schema-validated plan with a machinery-verified claim ceiling, and the recorded `chain/` evidence 00–07 from a real run), plus `tests/qe/test_aw25_golden_artifacts.py` pinning the artifacts (schema validity, id-twinning, the AC-critical citation assertions in run.sh) hermetically. Evaluator≠creator: the verdict of record is crew's acceptance read, captured verbatim. Findings recorded in the evidence README: the <200-char PHASE SUBSTANCE GATE rejects a too-terse canary BEFORE any claim is recorded (first trip hit exactly this), and the ACP carrier reports `enforcement: enforced` with an empty `armedUnits` list.
- **Flaky-verdict policy at the campaign acceptance gate (TH-21, ADR 0006 — RECON-TEST-HARNESS test-R23).** One flaky scenario can no longer silently deny OR silently pass a nightly campaign, and exclusions always carry reasons. New written policy `skills/qe/refs/campaign-flake-policy.md` + pure policy engine `scripts/qe/lib/flake-policy.mjs`, applied by `campaign-scoreboard.mjs` on every assembly: (a) **bounded diagnostic re-runs with BOTH verdicts recorded** — a re-run lands as its own runs+verdicts rows under the same stable scenario id (TH-6's flake history, now consumed at the gate via `flake_policy.history`); mixed outcomes are a `flake_signal` blocker naming `wicked-garden-qe-flaky-test-hunter` (never best-of-N), >1+2 runs of one rung is a `rerun_bound_exceeded` violation, and a `--runs` selection showing PASS while omitting a same-window deny-graded sibling is a `pass_laundering_risk` violation; (b) **quarantine lane with owner+deadline via the hunter's taxonomy** — the gate consumes the hunter's ledger `tasks` row fail-closed (`quarantined: true` + scenario binding + taxonomy cause + owner + unexpired `quarantine_expires`; invalid/expired records are reported and NOT honored — the scenario keeps denying); (c) **quarantined scenarios are excluded-with-reason** — rows stay on the scoreboard, the exclusion (id/cause/owner/deadline/reason/observed grades) rides `certification.excluded` + `certification.gate_summary`, and `gate.mjs --exclusions-from <scoreboard.json>` appends the canonical clause to `verdict_summary` so it reaches crew's acceptance payload (the 8-field `wicked.qe.gate.*` wire contract untouched; exclusions missing id/reason/owner/deadline exit 3). A fully-quarantined campaign cannot certify; a quarantined PASS is excluded too; structural violations are never excused. Hunter's SKILL.md §5/§6 now pin the machine contract (body gains required `owner`). Tests: `tests/qe/test_campaign_flake_policy.py` (9 CLI cases, hermetic) + `scripts/qe/runner/test/th21-flake-policy.test.mjs` (14 unit cases).
- **qe campaign grading through the accept trio (TH-10, ADR 0006).** New `skills/qe/refs/campaign-grading.md` playbook: campaign evidence bundles grade through the SAME role-isolated reviewer as `refs/accept.md` (evidence PATHS only; isolation hard-enforced on Claude Code via host-level `allowed-tools`, advisory on Gemini/Codex/Cursor/Kiro — the boundary is now written down in both refs), with validate-before-grading against wicked-ledger's evidence-manifest 2.1 contract (schema-fail = INCONCLUSIVE; validator unavailable = fail closed). New deterministic glue `scripts/qe/lib/campaign-scoreboard.mjs` assembles the campaign-proven verbatim scoreboard shape `{id, grade, executor_claim, evidence_ok}` and makes self-grading structurally impossible: verdict rows by executor identities (`qe-runner/executor-claim`, `*executor*`, the `test-designer` dev-loop) are refused as grade sources and reported as `self_grade_attempt` violations; `executor_claim` derives from manifest-2.1 `scenario_evidence.status` (the contract's "executor's claim, never the verdict of record" field). Encodes the scenario-defect vs product-finding fork (verdict-reason tag `[scenario-defect]` → bounded re-author/re-run fix lane; `[product-finding]` → GH issue + idempotent ledger `tasks` mirror via `--mirror-tasks`) so certification terminates: `certification.disposition` is always `certified` or `not-certified`, never pending. Reviewer skill gains the campaign-bundle duties (structural floor re-check, claim-vs-evidence posture, mandatory non-PASS classification). Tests: `tests/qe/test_campaign_scoreboard.py` (8 cases, hermetic via a `WICKED_LEDGER_PKG_DIR` stub).
- **`qe campaign` recon+generation action (TH-7, ADR 0006).** New `campaign` action on the `wicked-garden-qe` router (`skills/qe/refs/campaign.md`): derives a capability inventory from three lenses — the estate code graph when the target repo is indexed, docs recall via `wicked-garden-mem`, and live probing (health endpoints, crew's committed `packages/crew/endpoint-manifest.json`, DOM landmarks) — and emits a dependency-ordered campaign plan CONFORMING to `schemas/campaign-recon.schema.json` v1 (never a parallel format), persisted as a ledger `strategies` row + scenario-format v1 files under `.wicked-qe/campaigns/<name>/`. Assembly/validation glue is `scripts/qe/campaign_plan.py` (stdlib-only, fail-closed): honest `sources.estate: "unindexed"` degradation is DERIVED (an unindexed plan claiming estate-sourced entries is rejected), doc-derived claims are forced `status: "proposed"` pending human review (the incident-to-scenario pending-review pattern), ladder order + rung↔capability binding are enforced beyond the JSON schema, and generated stubs fail until authored (never a silent PASS). Tests: `tests/qe/test_campaign_action.py` validates a generated three-lens plan against the schema itself.
- **qe dispatch guard (TH-7, guard half of the retired agent-surface cleanup — arch-R25 ≡ test-R20).** `scripts/qe/campaign_dispatch.py`: every qe dispatch resolves its specialist through `resolve_specialist()`, which asserts the resolved worker is a shipped `wicked-garden-qe-*` skill and BLOCKS retired `wicked-testing-*` / `wicked-brain-*` names at dispatch with a clear error naming the garden replacement (exit 2 on the CLI; never a silent rewrite). Wired into `skills/qe/SKILL.md` (fork workers) and `skills/qe/refs/execute.md` (dispatch block).

### Fixed
- **Re-landed TH-5's campaign-recon schema, clobbered by #1083's stale-base squash.** PR #1083 (TH-4) was squashed from a branch cut before #1082 merged, silently reverting `schemas/campaign-recon.schema.json`, `tests/qe/test_campaign_recon_schema.py`, and the `schemas/README.md` standalone-contract section. Restored byte-for-byte from the #1082 squash commit. (The same squash also reverted #1081's docs/peer-floor work — flagged to its owning lane, not restored here.)

### Changed
- Site version stamp injected at build from the plugin manifest (DT-7 — can never re-stale).
- campaign-recon schema v2: `desktop` category tiers + `isolation` annotation in one bump.
- **`wicked_ledger_version` floor `^0.2.0` → `^0.4.0` (recon XC-4 — the wicked-ledger 2.1 floor-bump wave).** wicked-ledger 0.4.0 ships evidence-manifest **2.1.0** (optional `scenario_evidence` block + first-class `claim_level` enum, `validateManifest` reviewer entry point — TH-5) and new-feature API surface, so the npm minor moved and the old caret (`^0.2.0` excludes 0.3+) had to move with it. Store compat is unchanged in every direction a garden consumer touches: SQLite `schema_version` stays **3** (no new migrations since 0.1.0), and manifest 2.1 is a **minor** — 2.0.0 bundles still validate (covered by the ledger's backward-compat smoke test) and 2.x readers gate on the major. The pin is single-sourced in `plugin.json`; the six qe skill files (`skills/qe/SKILL.md`, `skills/qe/refs/{accept,insight,integration}.md`, `skills/qe-release-readiness-engineer/SKILL.md`, `skills/qe-test-impact-analyzer/SKILL.md`) reference it symbolically and needed no edits — this completes the ledger-pin half DT-13 deferred to XC-4.
- **Peer-floor and manifest truth pass (recon DT-13).** One consistent vault-floor story: every doc restatement now says **≥ 0.5.0** — the floor `scripts/loom/manifest.py` (`version_pin="0.5"`) and `plugin.json` (`wicked_vault_version ^0.5.0`) have carried since 12.31.0 (checked by the peer registry's health probe: `loom doctor` reports a below-floor vault as `drift` and exits non-zero) — replacing the stale `≥ 0.4.0` (README, CONTRIBUTING, `skills/archetype/refs/{review,incident,migrate,modernize,specify}.md`) and `^0.3.0` (`docs/required-peers.md`) claims. manifest.py + plugin.json are declared the single source; restatements carry a greppable `<!-- vault-floor -->` marker, and `docs/required-peers.md` documents the bump procedure. `skills/core/refs/setup.md` now checks the probed vault version against the floor and tells a below-floor (e.g. 0.4.x) user to upgrade via `npm i -g wicked-vault@latest`.
- **`docs/required-peers.md` rewritten to the shipped truth.** The vault install command is now the working `npm i -g wicked-vault` form (was `npx wicked-vault-install`, which E404s on a fresh machine — no npm package of that name exists; it's a bin of `wicked-vault`). The loom row no longer presents a required external peer pinned `^0.2.0`: the engine has been absorbed in-package (`scripts/loom/`, dispatched in-process by `scripts/_loom.py`) since 12.27.0. **Decision (recon OQ-4):** the standalone `wicked-loom` npm package (0.4.0, not deprecated) is not a sanctioned install path — the pin is deleted, not bumped; `WICKED_LOOM_BIN` stays a debugging escape hatch.
- **`.claude-plugin/plugin.json`: deleted the retired `wicked_brain_version` pin** (`^0.18.0` — wicked-brain retired 2026-08, Phase 5-S7; nothing reads the key). The `wicked_ledger_version ^0.2.0` pin is deliberately untouched here — it moves with the coordinated wicked-ledger 2.1 floor-bump wave.
- **`.claude-plugin/marketplace.json`: retired-layers copy fixed** — "testing/brain/bus are opt-in layers" → estate/bus are the opt-in layers; wicked-testing and wicked-brain are retired (QE ships in-catalog as the `qe` domain; memory lives in wicked-estate).
- **`docs/brain-chunk-format.md`: retirement banner added** (recon DT-18) — the doc read as live instructions to write chunks into `~/.wicked-brain`, which is a frozen archive that must never be written; the format is preserved as historical reference for the chunks migrated into wicked-estate.
- **Site: the wicked-interactive card tells the document-engine story** (recon DT-12) — wicked-interactive moved planes rather than retiring: it is the foundation's document engine (storage, version lineage, HTML/PDF/PPTX/video rendering) that wicked-crew spawns and proxies, not a standalone visual builder. Install command unchanged (two-step marketplace add + install).
- **Backfilled the 12.30.0 and 12.31.0 changelog entries below** (recon DT-17) — the previous release entry was 12.29.1 while npm shipped 12.31.0; the vault-direct-peer entry that sat under [Unreleased] shipped in 12.31.0 and now lives there.

## [12.31.0] — 2026-08-25

### Changed
- **Phase 5 — wicked-brain retired; memory/knowledge/context re-homed onto wicked-estate.** The `mem` domain now runs over wicked-estate (S7 brain folds: vision ingest, session capture, cited answer — #1048); the auto-memorize loop rebuilt on estate (#1050); context assembly retargeted from wicked-brain onto wicked-estate (S4 — #1044) and the wicked-brain route retired outright — estate-only context stack (S7 — #1056). Reach plumbing: estate reach-shim so garden hooks can reach the estate stdio MCP (S2 — #1041) and a persistent stdio broker for ~50x faster estate calls (S3).
- **ADR 0005 — the code-relationship graph re-homed to wicked-estate** (supersedes ADR 0004 — #1040): remaining graph consumers re-homed (S5: A1/A2/A4/A5/A6 + Section B — #1049) and wicked-patch's graph reader retargeted (A3 — #1045).
- **Phase 6 — wicked-testing retired; QE ships in-catalog.** wicked-testing's capability set became the garden `qe` domain (Phase 6b — #1047); the wicked-testing peer retired and its `wicked_testing_version` pin dropped (Phase 6c — #1051); qe event/domain rebrand — `.wicked-qe` store dirname, qe stamps, in-catalog helpers, `wicked_vault_version` floor `^0.4.4` → `^0.5.0` and `wicked_ledger_version` `^0.1.0` → `^0.2.0` (#1052). (Earlier in the same release, the testing floor had been bumped `^0.8.0` → `^0.10.0` — #1037 — before the peer's retirement mooted it.)
- **wicked-vault became a direct infra peer — no longer installed "via wicked-testing"** (#1039). `wicked-vault` is published from its own repo (mikeparcewski/wicked-vault): self-contained, zero runtime deps. The loom peer registry (`scripts/loom/manifest.py`) installs it directly (`install_cmd` = `["npm", "install", "-g", "wicked-vault@latest"]`, was `["npx", "wicked-testing", "install"]`); `plugin.json` `wicked_vault_version` floor `^0.4.0` → `^0.4.4` (raised again to `^0.5.0` by #1052 in this same release). Narrative corrected across `plugin.json` / `marketplace.json` descriptions, `docs/getting-started.md`, and `skills/core/refs/setup.md`; fixed a hardcoded `~/Projects/wicked-vault` dev path in `scripts/compiler/phase0/wire_vault.py`.
- Site: wave-2 capability deep-dive — the catalog, the qe wall, the extension pitch (#1055); shared chrome re-pins (studio first-class — #1058, and digest updates); baseline Playwright smoke suite for the signature widgets (#1046).
- Docs accuracy: removed the sunsetted Gemini CLI from the harness list and panel description (#1065).
- Dependency wave: astro 7.2.x, react 19.2.18, motion v13, svgo, npm_and_yarn group.

### Added
- **Third-party extension contract (packs)** — drop-in packs, shipped conformance gate, crew routing (#1057).
- Event hygiene: 6 wicked-core production events cataloged + a 4-segment `wicked.<domain>.<noun>.<verb>` format validator (#1061); 3-segment QE event names renamed to canonical 4-segment (#1060).

### Fixed
- Drift-guard: crew contract check re-pointed at `wicked-crew-api-types` (#1054).
- Bootstrap perf: CH-02 legacy-scan result cached, eliminating a ~20s rglob on session start (#1064).
- E2E: `BootstrapEndToEndTests` isolated from shared `HOME` state (#1066).

## [12.30.0] — 2026-07-30

### Added
- **Domain extraction pipeline:** structural extraction loop — clusters, blast-radius framing, parallel workers (#1020); Message Batches API pipeline + direct-API adapter for rule extraction (#1025).

### Fixed
- Domain-extraction robustness chain: infra failures abort the pass instead of RISK-flooring (#1021); zero-yield batches abort as infra-suspect and floors never overwrite content (#1022, #1023); one in-pass retry before infra abort (#1024); batch timeouts retry once before flooring (#1026); rule statements phrased in product-functional terms with config trivia floored honestly (#1027); trailing-dot-tolerant symbol-id matching so model-normalized ids recanonize (#1028).
- Scaffolding: YAML-quote template name placeholders — unquoted `{{name}}` broke codex's skill loader (#1029).

### Changed
- Site: version-free kicker chip — npm is the version authority (#1018).
- CI: notify wicked-installer on release tags (#1030).
- DoD bookkeeping: L3-009/L3-010 evidence checked off against the 12.29.1 release (#1015); shared deps updated to v19.2.8 (#1008).

## [12.29.1] — 2026-07-21

### Added
- **Wicked-patch propagation tests (L2-013/L2-014).** `scripts/engineering/patch/tests/test_propagation_plan.py` — 10 new tests across `PropagationMultiFilePlanTests` (L2-013: RENAME_FIELD plan covers all referencing files, excludes unrelated files, all symbols in `all_affected`, concrete file set matches expected) and `PropagationPlanCompletenessTests` (L2-014: `format_plan` shows plan before patches, source file full path present, impact symbol names present, `Total: N symbols in M files` footer, source symbol name). Uses synthetic SQLite patch-schema DB; no live wicked-brain required. 26 patch tests pass total.

### Fixed
- Synced `package.json` version with `plugin.json` (was stuck at 12.28.1 after the 12.29.0 release; now 12.29.1 across all three files).
- Test docstring accuracy: `test_propagation_plan.py` docstring now says "minimal subset of the patch-schema" (not "mirrors exactly"); `test_rename_plan_file_count_matches_all_affected_symbols` uses concrete expected set (not tautological derivation); `test_format_plan_shows_all_impact_symbol_names` caveat added about 10-symbol truncation.

## [12.29.0] — 2026-07-21

### Added
- **`wicked.garden.sentinel.unverified_task_done` bus event.** Fixes a silent swallow at `hooks/scripts/task_completed.py:299` — the `unverified_task_done` sentinel was emitted but never registered in `_SENTINEL_EVENTS`, so the hook silently dropped it. Added to `_SENTINEL_EVENTS`, `BUS_EVENT_MAP`, and `_validate_registry.py` `_AUDIT_MARKER_EVENTS`. BUS_EVENT_MAP now has 52 events (was 51).
- **Cross-platform `npm test` script.** Adds `scripts/ci/run_pytest.js` and wires it as the `test` script in `package.json`, enabling `npm test` as a uniform test runner on macOS, Linux, and Windows.

### Fixed
- **Event naming compliance.** Renamed two non-conforming events to past-tense verbs per the 4-segment `wicked.<domain>.<noun>.<past-tense-verb>` grammar: `wicked.garden.guard.findings` → `wicked.garden.guard.surfaced`; `wicked.garden.modernize.stack_gap` → `wicked.garden.modernize.gap_emitted`.
- **`_SENTINEL_EVENTS` frozenset completeness.** `unverified_task_done` added to the guard set so the task-completed hook correctly detects and gates on it.
- Removed orphaned rollout/experiment events from `_validate_registry.py` that had no corresponding call sites.

## [12.28.1] — 2026-07-12

### Fixed
- **Peer version floors unblocked (P0).** `wicked_testing_version` `^0.7.0`→`^0.8.0` and `wicked_brain_version` `^0.15.0`→`^0.18.0`. The testing floor is *enforced fail-closed* and its caret excluded the published wicked-testing 0.8.0, hard-blocking garden's produces-gate for anyone on testing 0.8.0.
- Dropped the dead `npx wicked-vault-install` command from user docs (vault installs automatically via wicked-testing) and stale standalone references to absorbed/archived products (wicked-loom is now internal to garden; wicked-understanding is archived) from the plugin description + docs.

## [12.28.0] — 2026-07-12

### Changed
- **Skills-only plugin.** The former `agents/` and `commands/` are now skills — 94 skills across 12 domains (34 `context: fork` workers). Former commands became actions of consolidated domain router skills; former agents became `context: fork` worker skills (with `subagent_type` back-compat aliases). The `agents/` directory is removed from the distributed plugin.
- **jam-council `allowed-tools: ["*"]`** — council members get full garden-tool access for additional processing (the multi-model council is the router; `classify` remains the one-member-deep fast path).

## [12.27.0] — 2026-07-07

### Added
- **npm package**: wicked-garden is now published to npm. `npx wicked-garden install` copies the plugin to `~/.claude/plugins/wicked-garden/` — no git required. `npx wicked-garden status` shows the installed version.
- **`install.mjs`**: standalone installer with `install`, `update`, `status`, `--version` subcommands. Runs `uv sync` for Python deps if `uv` is available; otherwise defers to `/wicked-garden:setup`.
- **wicked-loom absorbed**: peer-resolution engine (`manifest`, `resolve`, `compose`, `gate`) now ships in `scripts/loom/` — no separate `wicked-loom` package needed. `_loom.py` dispatches internally; `WICKED_LOOM_BIN` env override still wins.
- **`/wicked-garden:platform:peer-health`** command: user-facing replacement for `npx wicked-loom doctor` (`--peer`, `--strict`, `--json` flags).

### Changed
- `plugin.json`: removed `wicked_loom_version` peer requirement.
- `commands/setup.md`: §2.7b uses internal Python import check; corrected `WICKED_LOOM_CUTOVER=off` doc (FAIL CLOSED, no fallback).
- `commands/install.md`: removed external `npm i -g wicked-loom` step.

## [12.26.0] — 2026-07-07

### Added
- **`POST /hooks`** — register a bus event hook (`event_pattern`, `command`). Returns 201 with id and timestamps. Hooks are persisted in the SQLite store.
- **`GET /hooks`** — list all registered hooks.
- **`DELETE /hooks/{id}`** — deregister a hook by id; returns 404 if not found.
- **`POST /council/vote`** — cast a vote on an active council session (`session_id`, `voter_id`, `vote`); appends to the votes JSON array; returns 404 if session not found.
- **Idempotency key on `wicked.garden.council.voted`** — key format: `garden:wicked.garden.council.voted:{session_id}:{sha256(session_id)[0:16]}:0` per DEC-00010.

### Fixed
- **Consumer self-consumption** — daemon no longer re-consumes its own `wicked.garden.council.voted` events (belt-and-suspenders: prefix filter + explicit early-return guard).
- **Thread-safe DB writes** — `_store_event()` and `_save_cursor()` in consumer.py now wrap all writes in `get_write_lock()` (threading.Lock).
- **Nested HTTP error format** — all `server.py` error responses now return `{"error": {"code": "...", "message": "..."}}` via `_err()` helper (18 endpoints updated).
- **`wicked_testing_version` pin** — bumped `^0.6.0` → `^0.7.0`; caret probe locks 0.x pins to minor, so wicked-testing 0.7.x was out-of-range and crew commands were blocked.

### Changed
- **`context: fork` on all 23 agents** — added to every `.md` in `agents/` with fully-qualified `wicked-garden:{domain}:{name}` names, enabling cross-CLI skill discovery.
- **`context: fork` on 12 skills** — archetype, classify, deliberate, ground, integration-discovery, multi-model, persona, runtime-exec, smaht, swarm, wickedizer, worktrees; name prefix fixed to `wicked-garden:` on the 10 that had bare names.

## [12.25.1] - 2026-06-17

### Bug Fixes
- fix(peers): `wicked_testing_version` pin `^0.4.0` → `^0.6.0` — the caret probe locks 0.x pins to the minor, so the current wicked-testing **0.6.x** line was out-of-range against `^0.4.0` and crew commands were blocked. Widen the enforced peer floor (mirrors the earlier `^0.3.0` → `^0.4.0` fix). Sibling floors `wicked_vault ^0.4.0` / `wicked_bus ^2.0.0` still cover 0.4.3 / 2.2.3; the declarative `wicked_brain` / `wicked_loom` floors are unchanged.

## [12.21.0] - 2026-06-12

### Changed
- Evidence-based agent-surface reduction: per-agent blinded lift eval (tests/agents/EVAL_RESULTS.md) found 13 generic 'be a senior X' agents + the product-management skill produce lift=0 vs the base model — removed them (36→23 agents); kept solution-architect/ux-designer/value-strategist (lift+1). References degraded to kept lenses/inline; resolver falls back for unknown roles. Also fixed 5 dead script pointers (doc rot).

## [12.20.0] - 2026-06-12

### Changed
- refactor(persona): Removed 6 proven-redundant generic built-in personas (lift=0 per tests/persona/EVAL_RESULTS.md); kept platform/qe/agentic as methodology exemplars; generic role names now fall back gracefully; persona:define is the product. Net surface reduction.

## [12.19.1] - 2026-06-12

### Bug Fixes
- fix(qe): the trust-spine `ProveEndToEndTests` now **RUN and GATE in CI** instead of skipping — they execute against any **resolvable** vault (PATH / `npm i -g` / `node_modules`, mirroring `vault_gate.resolve_vault`), CI installs the published peers, and `WICKED_REQUIRE_E2E=1` (set in `.github/workflows/test.yml`) makes a SKIP of these tests a hard build failure. The PASS / REJECT / independent-attestation path is now actually covered (no more GREEN-BUT-HOLLOW).
- fix(persona): `delete_persona(name)` resolves name → UUID id before deleting — custom personas are keyed by an auto-generated id in the DomainStore, so delete-by-name silently failed and left the persona in place. Adds a define → delete round-trip test.

### Chores
- chore(qe): propagate the explicit `--actor "${WICKED_VAULT_ACTOR:-garden-prove}"` to every hard-gate record-then-attest playbook (`skills/archetype/refs/{review,incident,migrate,specify}.md`) so wicked-vault **>= 0.4.0** does not refuse an independent attestation for a weak/ambient worker identity; peer floor `wicked_vault_version` pinned `^0.4.0`. Documented in `.claude/CLAUDE.md`.
- chore(persona): ran the persona-lift eval (blinded, independent grader) and recorded the result honestly in `tests/persona/EVAL_RESULTS.md` — **lift = 0 on all 3 cases** vs a strong base model. The built-in methodology personas are illustrative/redundant for these textbook cases; the `persona:define` mechanism (inject HOUSE methodology the base model cannot know) is the actual product. Recorded, not asserted.
- chore: bump 12.19.0 → 12.19.1.

## [12.19.0] - 2026-06-12

### Features
- feat(persona): triage methodology vs generic personas — sharpen the methodology personas, add a `not_focus` scope guard + GOOD-pattern template to `persona:define`, and demote the generic tail by presentation. Adds `tests/persona/` (deterministic lift suite + eval-case schema).
- feat(help): regenerate `/help` from the live command tree (drop retired crew/delivery; add prove/archetype/persona/compile/intent/where-am-i) with a `tests/test_help_command_tree.py` lint that fails if help drifts from `commands/`.
- feat(routers): add requirements/review sprawl routers and intent-revealing descriptions for smaht/wickedizer/ground.

### Bug Fixes
- fix(qe): `scripts/qe/prove.py` records evidence under an explicit `--actor` (`WICKED_VAULT_ACTOR` → default `garden-prove`) so the hardened **wicked-vault (>= 0.4.0)** trusts an independent attestation and `prove --with-attestations` can reach PASS — without weakening independence (a self-attest by the doer is still refused). `tests/qe/test_prove.py` updated in lockstep. (#945)
- fix(qe): the trust-spine `ProveEndToEndTests` now RUN against any **resolvable** vault (PATH / `npm i -g` / `node_modules`), not only a sibling checkout or `WICKED_VAULT_BIN` — mirrors `vault_gate.resolve_vault`. CI sets `WICKED_REQUIRE_E2E=1` so a SKIP of these tests is a hard failure (no more GREEN-BUT-HOLLOW).
- fix(qe): propagate the wicked-vault >= 0.4.0 explicit-`--actor` requirement to every record-then-attest path — the hard-gate playbooks (`skills/archetype/refs/{review,incident,migrate}.md`, plus `specify.md`) now record with `--actor "${WICKED_VAULT_ACTOR:-garden-prove}"` so an independent `attest` is not refused for weak/ambient worker identity. The compiler-emitted integrity gate (record + cross-check, no attest) is intentionally unchanged. Peer floor `wicked_vault_version` pinned `^0.3.0` → `^0.4.0`.
- fix(persona): `delete_persona(name)` resolves name → UUID id before deleting — custom personas are keyed by an auto-generated id in the DomainStore, so delete-by-name silently failed and left the persona in place. Adds a define → delete round-trip test.

### Chores
- chore: remove dead `daemon/council.py` pointer; bump 12.18.4 → 12.19.0.

## [12.18.4] - 2026-06-10

### Bug Fixes
- fix(sentinel): `.githooks/pre-push` resolved its interpreter with `python3 … || python …`, so a deliberate sentinel rejection (non-zero exit) re-ran the script via bare `python` — on machines without one, the block reason was buried under `python: command not found`. The hook now resolves the interpreter once (`command -v python3 || command -v python`) and `exec`s it, preserving the sentinel's exit code; no python at all fails closed with a clear message. (#932)

## [12.18.3] - 2026-06-10

### Bug Fixes
- fix(peers): `wicked_testing_version` pin `^0.3.0` → `^0.4.0` — the caret probe locks 0.x pins to the minor, so wicked-testing 0.4.0 (current) was rejected and crew commands were blocked. `wicked_brain_version` `^0.14.0` → `^0.15.0` to match the brain codegraph floor garden's ADR 0004 integration relies on (declarative only — no probe enforces it).
- fix(site): refresh marketing-site content against repo reality — wicked-testing "41 specialist agents" → 40 and "6 CLIs" badge → 5 (0.4.0 roster trim + Copilot removal), family hero stat 81 → 80 agents; bench install script for wicked-bus corrected from a nonexistent Claude-plugin install to `npm i wicked-bus` + `npx wicked-bus-install`.

### Features
- feat(site): the brain card and memory-bed tour stop now cover the wicked-brain code graph (v0.15.0) — blast-radius, callers, and lineage on demand.

### Chores
- chore: remove dead wicked-testing tier-coupling (gate-policy path retired at v11); ci: bump GitHub Actions to Node 24-ready majors; docs: link the GitHub Pages site at the top of the README; chore(deps): bump astro (#926).

## [12.18.2] - 2026-06-10

### Bug Fixes
- fix(brain): auto-start + port-resolution fix — no more false "server not running" notices. (Backfilled entry; released as the version-bump commit `36894f5`.)

## [12.18.1] - 2026-06-10

### Chores
- chore: remove the superseded in-garden code-relationship graph (now in wicked-brain, ADR 0004) — deletes `scripts/_codegraph.py`, `scripts/codegraph/*` (5 injected-edge extractors), and `tests/codegraph/`; zero live consumers remained. Rewires `search:hotspots` freshness onto `search:index`; marks ADR 0001 superseded. wicked-patch's `codegraph_db.py` adapter is unchanged. No behavior change.

## [12.18.0] - 2026-06-10

### Features
- feat(codegraph): move the code-relationship graph to wicked-brain (ADR 0004) — blast-radius/lineage/callers are now brain's `graph-*` actions + the `wicked-brain:graph` skill, backed by a codegraph static graph + injected edges (bus/dispatch/capability). `search:blast-radius`/`lineage`/`index` rewired to thin wrappers over brain.
- feat(codegraph): garden ships its proprietary archetype→playbook edges via the drop-in extractor `.codegraph-extractors/archetype.mjs`, discovered + run by brain's extractor registry (real-repo verified on this repo).
- docs: ADR 0004 records the inversion of ADR 0001; AGENTS.md is now a thin pointer to `.claude/CLAUDE.md`.

### Bug Fixes
- fix(sentinel): claim-gate the answer tier at the Stop boundary — it now fires only on a real done/passing/shipped claim with no verdict for HEAD (debounced per sha), instead of on any Bash call during planning. The buggy PostToolUse ref-watch is removed; the pre-push block tier is unchanged.

## [12.17.0] - 2026-06-09

### Features
- feat: the claim sentinel — state-transition gates without command lists (ADR-worthy core) (6ff25f5)

### Bug Fixes
- fix(search): index.md — codegraph init required before first index (found on real-repo test) (013d5a6)

### Chores
- Merge pull request #925 from mikeparcewski/fix/index-init-and-release-prep (5ab3d85)
- Merge pull request #924 from mikeparcewski/feat/claim-sentinel (589650e)

## [12.16.0] - 2026-06-09

### Features
- feat: integrate wicked-understanding as the repo-playbooks opt-in layer (full: layer + wired in) (cade19d)

### Chores
- Merge pull request #923 from mikeparcewski/feat/integrate-wicked-understanding (99d56dc)

## [12.15.0] - 2026-06-09

### Features
- feat: two required peers (the gate), three opt-in layers + curated-toolkit reframe (ADR 0003) (ad7f312)

### Chores
- Merge pull request #922 from mikeparcewski/feat/toolkit-optin-peers (14107cf)

## [12.14.0] - 2026-06-09

### Bug Fixes
- fix(search): hotspots query from codegraph graph instead of brain curl (a7cf0a0)

### Documentation
- docs: tighten the reframe — concise + fun (0e609e2)
- docs: reframe wicked-garden as gap-filler for coding-agent harnesses (not 'an SDLC') (931a2a8)

### Chores
- Merge pull request #921 from mikeparcewski/docs/reframe-gap-filler (4843d73)
- Merge pull request #920 from mikeparcewski/fix/hotspots-codegraph (c2e821e)

## [12.13.0] - 2026-06-09

### Bug Fixes
- fix(search): dynamic brain port + cut 5 broken admin wrappers + finish delivery retire (27b64df)
- fix(ci): find_orphan_agents excludes relative to repo root, not absolute path (92f3b15)
- fix(search): make blast-radius/lineage injected layer actually work (#916) (305ff3e)

### Refactoring
- refactor: retire delivery domain and jam post-hoc viewer endpoints (f087c2b)

### Chores
- Merge pull request #919 from mikeparcewski/cleanup/final-search-trim (149331a)
- Merge pull request #918 from mikeparcewski/cleanup/retire-delivery-jam-viewers (e953ef4)
- Merge pull request #917 from mikeparcewski/fix/codeintel-injected-edges-916 (bcd6444)

## [12.12.0] - 2026-06-09

### Refactoring
- refactor(agentic,jam,persona,smaht): collapse rubric-wrapper commands to inline skill-refs (ADR 0002 pattern) (7eeb8e7)
- refactor(platform): collapse 8 dispatch-only commands to inline rubrics (0d86a74)
- refactor(data,delivery): collapse 7 rubric-wrapper commands to inline skill-refs (ADR 0002 pattern) (8ce6f2b)
- refactor(engineering): collapse 5 rubric-wrapper commands to inline skill-refs (ADR 0002 pattern) (d26cec6)
- refactor(product): collapse 12 rubric-wrapper commands to inline skill-refs (cleanup ADR 0002 pattern) (264e619)

### Chores
- Merge pull request #915 from mikeparcewski/cleanup/agent-purge-and-sync (8ab295b)
- cleanup: purge 3 orphaned agents + re-derive registry + anti-drift tools (ADR 0002 phase 6) (932b4b8)
- Merge pull request #914 from mikeparcewski/cleanup/agentic-jam-persona-smaht-collapse (61aa0c8)
- Merge pull request #913 from mikeparcewski/cleanup/data-delivery-collapse (9c5548d)
- Merge pull request #912 from mikeparcewski/cleanup/platform-collapse (20621c2)
- Merge pull request #911 from mikeparcewski/cleanup/engineering-collapse (a9cf769)
- Merge pull request #910 from mikeparcewski/cleanup/product-collapse (b785732)

## [12.11.0] - 2026-06-09

### Features
- feat(codegraph): add dispatch + capability injected-edge extractors; wire blast-radius/lineage to graph (95c5205)
- feat(patch): revive wicked-patch via codegraph — adapter builds its --db from the code-graph (3c904f1)

### Chores
- Merge pull request #909 from mikeparcewski/feat/codegraph-injected-extractors (37b7be2)
- Merge pull request #908 from mikeparcewski/feat/patch-codegraph-db (49686b8)

## [12.10.1] - 2026-06-09

### Chores
- Merge pull request #907 from mikeparcewski/chore/remove-dead-commands (a10f2b0)
- chore: remove dead commands (crew:archive, delivery:process-health) + major-cleanup plan (ADR 0002) (504883f)

## [12.10.0] - 2026-06-09

### Features
- feat(codegraph): adopt codegraph as the static graph engine + injected-edge extractor (ADR 0001) (88cb6c1)
- feat: wire real security scanners + make archetype steering actionable (6e1ae61)

### Bug Fixes
- fix: repair 9 confirmed-broken wicked-garden command surfaces (678f972)

### Chores
- Merge pull request #906 from mikeparcewski/fix/broken-commands-batch (254677a)
- Merge pull request #905 from mikeparcewski/feat/security-scanners-and-actionable-steering (1c1329f)
- Merge pull request #904 from mikeparcewski/feat/code-relationship-graph (805b5a3)

## [12.9.0] - 2026-06-09

### Features
- feat(qe): real SEMANTIC spec-to-code review — the agent the script always referenced but never existed (631d1b5)

### Chores
- Merge pull request #903 from mikeparcewski/feat/semantic-reviewer-agent (215e536)

## [12.8.0] - 2026-06-09

### Features
- feat(qe): prove.py validates OUTPUTS, not just exit codes (regex_match/not_contains/jq_pred) (d7d3dd2)

### Chores
- Merge pull request #902 from mikeparcewski/feat/prove-output-verifiers (213da9b)

## [12.7.1] - 2026-06-09

### Bug Fixes
- fix(qe): prove.py --with-attestations actually enforces (was a vacuous hard gate in v12.7.0) (7d0f85b)

### Chores
- Merge pull request #901 from mikeparcewski/fix/prove-attestation-enforcement (b14cd27)

## [12.7.0] - 2026-06-09

### Features
- feat(qe): prove.py supports --with-attestations (universal across hard gates) (3df9d57)

### Documentation
- docs(archetypes): recommend prove.py frictionless gate in all 7 gating playbooks (08e2c05)

### Chores
- Merge pull request #900 from mikeparcewski/feat/prove-universal (c80bd6a)

## [12.6.0] - 2026-06-09

### Features
- feat(qe): prove.py — the one-line re-derivation verb (gate without the ritual) (37d586e)

### Documentation
- docs(build): recommend prove.py as the frictionless gate path (c3132be)

### Chores
- Merge pull request #899 from mikeparcewski/feat/prove-verb (43d98c5)

## [12.5.2] - 2026-06-09

### Tests
- test(e2e): fix CI environment assumption — own $HOME, test both configured + unconfigured (9398b08)
- test(e2e): real-surface harness — gate CLI, bootstrap, routing, resilience (Tiers A+C) (f83cf90)

### Chores
- Merge pull request #898 from mikeparcewski/test/e2e-three-tier-harness (685c007)
- ci: install node + wicked peers so tests/e2e gate+resilience RUN (not skip) (8e59ba7)

## [12.5.1] - 2026-06-09

### Bug Fixes
- fix: vault_gate CLI imports _loom (gate was failing closed via its own documented commands) (d0ce3eb)

## [12.5.0] - 2026-06-09

### Features
- feat(capabilities): register apm/tracing/logging/telemetry; lock agent caps to the registry (cde4bda)

### Bug Fixes
- fix(detector): match 'roll out' (spaced) for the ship archetype (54048e0)
- fix(phase-manager): align hard-gate map to the catalog (drop specify/decide over-reach) (9c042f1)
- fix: loom gate re-derives against project_dir, not process cwd (#891 regression) (ea8a3f8)

### Documentation
- docs: reconcile with the v12 loom cutover (loom is the gate; five required peers) (f66010d)
- docs(spec): record loom migration terminal outcome (§6 remainder stays in garden) (#895) (eb228d0)

## [12.4.0] - 2026-06-08

### Features
- feat: flow surface — loom-authoritative hard-gate park decision (fail-closed floor) (#893) (a4bab29)

## [12.3.0] - 2026-06-08

### Features
- feat: wicked-loom contract — loom is the sole gate/resolve path (delete in-process re-derivation) (#891) (7e4492a)
- feat: wicked-loom cutover — garden shells to loom resolve/gate/flow (additive, flag-gated) (#890) (ae928a7)
- feat(#878): worktree cwd-leak guard on Bash PreToolUse (#888) (859d2a0)

### Documentation
- docs: wicked-loom north-star spec (extract the orchestration runtime) (#889) (16c3e70)

## [12.2.0] - 2026-06-01

### Features
- skill(engineering): large-scale-migration — the map→transform→gate leverage pattern for cross-cutting migrations / refactors / renames / dialect-ports (21b1842)

### Bug Fixes
- fix(#879): clean up the two rotted test files outside tests/ (#885) (7db380d)

This project follows [Semantic Versioning](https://semver.org/).

The version line restarted at **v11.0.0** with the v11 work-shape archetype
reframe. The pre-v11 changelog (versions 0.x through 10.x) is preserved in
the git history but is not maintained as living documentation — those
releases describe a prior architecture (universal pipeline + rigor tier
dial) that was replaced wholesale.

---

## [12.1.0] — 2026-05-25

**All four siblings are now required, and the work mode is visible on screen.**

### Required peers (all four)

- **wicked-brain and wicked-bus join wicked-testing and wicked-vault as required peers.** `/wicked-garden:setup` now verifies all four and blocks without them; the SessionStart hook warns. `plugin.json` pins all four (`wicked_brain_version` `^0.14.0`, `wicked_bus_version` `^2.0.0`). The stance is **required at install, resilient at runtime**: a transient outage (brain server down, bus unavailable) degrades gracefully and never bricks a session — it never means a gate treats missing evidence as a pass (that path fails closed). See [`docs/required-peers.md`](docs/required-peers.md).

### Features

- **A work-mode status line** (`scripts/statusline.py`, opt-in via `settings.json` — see getting-started or `/wicked-garden:setup` step 6.6). Renders the live archetype · intent · phase · gate verdict at the bottom of the screen — `🌱 wg │ build·migrate │ intent: feature │ phase: implement │ ⚖ PASS`. Reads existing session state only (one read), fail-soft (degrades to `🌱 wg │ idle`, never blocks a render).

### Documentation

- **Rethought, not patched.** The docs were reoriented from the deleted v6 crew model to v12. README restructured around what/why/how (leads with the re-derived-evidence trust pitch, not the pipeline rationale); ETHOS rewritten (required-infrastructure / resilient-at-runtime; the nine archetypes named; the *"done is not claimed; done is re-derived"* slogan); `docs/domains.md` reframed off the dead orchestrator; new [`docs/required-peers.md`](docs/required-peers.md) + [`docs/compiler.md`](docs/compiler.md); `docs/v11/archetypes.md` corrected (hard gates are enforced at runtime). Stale `crew:*` references removed from setup.

### Notes

- The status line's two bugs (wrong field name, mismatched sanitization) were caught by independent review, not by the tests that shipped CI-green — those were tautological. The fix added a guard test cross-checking the renderer's fields against the real `SessionState` schema. *Honest verdicts beat green dashboards.*

---

## [12.0.0] — 2026-05-25

**"Done" is re-derived, not asserted — and the garden can compile that guarantee onto any repo.**

Every gating archetype's produces-gate stops trusting a self-asserted "done"
and re-derives it through [wicked-vault](https://www.npmjs.com/package/wicked-vault),
a new **required** peer. A new compiler emits that same re-derivation as a
self-contained harness into any repo.

### Breaking changes

- **wicked-vault is now a required peer** (`^0.3.0`; sibling to wicked-bus /
  wicked-brain / wicked-testing). `/wicked-garden:setup` verifies it and blocks
  without it, and the SessionStart hook warns. Install with
  `npx wicked-vault-install`. Offline/dev kill-switch: `WICKED_VAULT_BIN=""`
  (see CONTRIBUTING.md).

### Features

- **Vault-backed gates for all gating archetypes** (`scripts/qe/vault_gate.py`).
  The gate runs `wicked-vault cross-check` — re-hashing the recorded evidence
  and re-running its verifier — instead of `evidence_tracker`'s
  satisfied-when-claimed model. A claimed-but-false "tests pass" is REJECTED; a
  missing vault **fails closed** rather than passing on a self-assertion. Hard
  gates (review / incident / migrate) require an *independent* attestation —
  the evaluator is not the agent that did the work.
- **The compiler emit stage + `/wicked-garden:compile`** (`scripts/compiler/`).
  Detects a repo's test/lint/build commands and emits a self-contained,
  vault-backed gate into `<repo>/.wicked/` (contract + a stdlib-only `gate.py`
  + a claims-vs-evidence lint + README) that runs with **no wicked-garden
  runtime present** (resolves the vault via `npx`). Optionally installs the
  triggers that fire it — a git pre-push hook and a GitHub Actions workflow
  whose toolchain setup is derived from the detected ecosystem. Multi-claim
  contracts (test/lint/build), each pinned to its own verifier.

### Notes

- 422 tests; proven on an unseen repo (memos) and self-hosted on wicked-garden
  (which surfaced and fixed a detector scoping bug).
- Follow-up: #879 — two rotted test files CI never collected, found while
  self-hosting the compiler.

---

## [11.1.3] — 2026-05-08

**Council command + 4 sibling commands had broken refs the validator missed.**

The validator at v11.1.2 caught script-path drift in YAML/JSON fields
and `${CLAUDE_PLUGIN_ROOT}/...` strings, but missed two reference
shapes that hide inside markdown code fences and prose:

- **Bare `scripts/<domain>/<file>.py` paths** — references that don't
  use the `${CLAUDE_PLUGIN_ROOT}` prefix.
- **`from <module> import …` Python imports** — references that name
  a module deleted in a v11 cleanup.

`commands/jam/council.md` had a documented `from crew.hitl_judge import …`
example pointing at a script deleted in PR #866. The council itself ran
fine; the post-synthesis HITL judge step was broken. 9 other places
across `commands/delivery/`, `commands/engineering/`, `commands/smaht/`
had similar breaks (mostly references to the deleted
`scripts/crew/crew.py::find-active` auto-resolver).

### Fixed

- `commands/jam/council.md` — replaced the HITL judge code example with
  inline prose heuristics that the agent applies. Council itself
  unchanged; only the gate-feeding step removed.
- `commands/delivery/process-health.md`, `commands/smaht/state.md`,
  `commands/smaht/briefing.md` — replaced the v6 `crew.py find-active`
  invocations with v11 explicit-`--project` semantics.

### Added

- `scripts/ci/validate.py` now checks two additional reference shapes:
  bare `scripts/.../*.py` paths anywhere in commands/agents markdown,
  and `from <module> import` patterns whose module name doesn't exist
  under `scripts/` or `hooks/scripts/`. Stdlib + common third-party
  + obvious-template-placeholder names are whitelisted to keep the
  signal-to-noise ratio high.

The validator is now strict enough that a future v11 cleanup will
catch its own drift on the next CI run rather than the next user run.

390 / 390 tests still passing.

---

## [11.1.2] — 2026-05-08

**marketplace.json plugin version sync.**

The marketplace registration's `plugins[0].version` field had drifted —
stuck at `8.8.1` across the three v11 releases (`v11.0.0`, `v11.1.0`,
`v11.1.1`) because nobody bumped it. The plugin manifest reported
`11.1.1`; the marketplace listing reported `8.8.1`. Anyone consulting
the marketplace registration saw a stale number.

### Fixed

- `.claude-plugin/marketplace.json` `plugins[0].version` bumped to
  `11.1.2` to match `.claude-plugin/plugin.json`.

### Added

- `scripts/ci/validate.py` now enforces the version-parity invariant.
  When `plugin.json` and `marketplace.json` disagree on the plugin's
  version, validation fails with a named error: *"marketplace.json
  plugins[name=X].version = '8.8.1' does not match plugin.json version
  = '11.1.1'. Bump both together."* This catches the same drift class
  on the next release attempt rather than the release after.

No behavior change beyond the version bump and the validator addition.
Tests still 390/390 passing.

---

## [11.1.1] — 2026-05-08

**Closes the wicked-brain + wicked-bus persistence verification gap.**

Spent a session probing the plugin's relationship with both companion
plugins. Brain persistence turned out to be functional (11,582 indexed
items, 108 memories, search round-trip verified). Bus integration had
a real bug: v11 archetype events were never registered in
`BUS_EVENT_MAP`, so v11 wicked-garden was invisible to the bus despite
the bus itself being healthy (19,790+ events from companion plugins).

### Fixed

- v11 archetype events now register + emit (PR #874). Five new event
  types in `scripts/_bus.py::BUS_EVENT_MAP`:
  - `wicked.archetype.created` — archetype-mode project init
  - `wicked.archetype.advanced` — phase approved; carries next_phase
  - `wicked.archetype.completed` — final phase approved
  - `wicked.archetype.hard_gate_passed` — confirmed_by + evidence
  - `wicked.archetype.classified` — LLM classifier result persisted
- `phase_manager.create_project` emits `wicked.archetype.created` on
  archetype-mode projects.
- `phase_manager.approve_phase` emits `wicked.archetype.advanced` on
  every archetype approval, plus `wicked.archetype.hard_gate_passed`
  when `confirmed_by` was supplied, plus `wicked.archetype.completed`
  when `is_complete()` flips true.
- `scripts/classify/persist.py` emits `wicked.archetype.classified`
  when the LLM classifier writes its result.

All emits fail-open: bus unavailable never blocks the disk write.

### Verified

- **Brain persistence**: search returns 42 hits for `Session goal` —
  the prompt-submit hook's `_write_brain_memory()` writes are reaching
  the FTS5 index. Brain server runs on port 4243; 72 MB SQLite DB at
  `~/.wicked-brain/projects/wicked-garden/.brain.db`.
- **Bus round-trip**: real CLI invocation
  (`phase_manager create … --archetype-mode build` + two approves)
  advances `newest_event_id` by 3, with per-type counters incrementing
  as expected.

### Tests

390 passing (was 384 in v11.1.0; +6 new in `TestBusEmits`).

---

## [11.1.0] — 2026-05-08

**Closes the structural gaps in the v11.0.0 reframe.** v11.0.0 was the
research-grade reframe shipped in two hours; v11.1.0 closes 11 of the
12 items on the post-v11.0.0 critique. The remaining item (wicked-brain
persistence) needs real session traffic to validate, not a marathon.

### Added

- **LLM-based archetype classifier** via the new `wicked-garden:classify`
  skill (PR #869). The skill prompts the model to reason through the
  user's prompt, classify into archetype(s), identify boolean signals,
  and persist to SessionState via `scripts/classify/persist.py`. The
  prompt-submit hook prefers persisted classifications over the regex
  detector — regex is now Tier 2 fallback. When regex returns only
  triage, the hook emits a `<wg classify-due />` directive inviting the
  model to classify properly. New SessionState fields: `archetypes_v11`,
  `signals_v11`, `classified_at`.
- **Runtime hard-gate enforcement** (PR #870). Five archetype phases —
  `migrate:cutover`, `incident:mitigate`, `review:remediate-or-accept`,
  `specify:validate`, `decide:record` — now require non-empty
  `--confirmed-by` AND `--confirmation-evidence` to advance. The audit
  trail records both fields with `hard_gate=True`. The doctrine of
  "hard:* gate" is now mirrored in `phase_manager` code, not just
  playbook prose.
- **5 restored QE utilities** under `scripts/qe/` (PR #868), framed as
  v11 library tools the archetype playbooks call when relevant:
  - `verdict_schema.py` (~250 LOC) — validates review-archetype
    verdict artifacts. Slimmed from the v6 `gate_result_schema.py`.
  - `verdict_audit.py` (~140 LOC) — append-only audit log of verdicts.
    Slimmed from v6 `gate_ingest_audit.py` + `dispatch_log.py`. No
    HMAC; v11 review enforces banned-reviewer checks at validation.
  - `conditions_manifest.py` — track CONDITIONAL findings to
    resolution. Idempotent re-init preserves prior resolutions.
    `all_resolved()` answers the contract question.
  - `content_sanitizer.py` — strip prompt-injection patterns from
    reviewer free-text fields. Floor not wall.
  - `evidence_tracker.py` — track per-archetype produces contracts
    (e.g. `shipped-code` + `test-report` for build).
- **v6→v11 project state migration tool**
  (`scripts/setup/migrate_v6_projects.py`, PR #871). Detects v6-v10
  projects in the DomainStore via phase-list pattern matching,
  proposes the closest v11 archetype, and (with `--apply`) translates
  state in place. Original phase plan preserved in
  `extras.v11_migration_source` for audit.
- **End-to-end integration test** for the full migrate lifecycle —
  catalog hydration → state transitions per phase → hard-gate refusal
  → hard-gate advance → `is_complete` (PR #870).
- **58-prompt calibration corpus** (PR #872). Exercises all 9
  archetypes plus paraphrase, multi-archetype, ambiguous edge cases.
  Three locked-in tests assert overall recall ≥ 85%, overall precision
  ≥ 80%, per-archetype recall ≥ 70%. Actual: **100% per-archetype
  recall**, 90%+ precision after phrase tuning.
- **GitHub Actions workflow** `.github/workflows/test.yml` runs the
  full pytest suite + smokes phase_manager CLI archetype-mode + smokes
  the archetype detector + smokes verdict_schema validation + asserts
  the migrate:cutover hard gate refuses without confirmation and
  advances with it. End-to-end CI for v11.

### Changed

- `hooks/scripts/prompt_submit.py` — `_build_archetype_directive` now
  accepts `state`, prefers persisted LLM classification, emits
  `<wg classify-due />` directive when regex returns only triage. Tag
  format carries `classified="llm"` or `classified="regex"`.
- `.claude-plugin/archetypes.json` — phrase lists tuned to 100% recall
  on the calibration corpus. Added paraphrase coverage for build
  (refactor / patch / wire up), migrate (rename the / expand the /
  retire the / take the / column out), incident (production is broken
  / postmortem / memory leak / paging us), ship (ship to / ship the),
  review (take a look at / look at this pr), decide (pick a / pick
  between / which database / which queue / which framework), and
  explore (what should we / how might we / brainstorm / approaches to
  / not sure how / ideas for).
- `agents/crew/reviewer.md`, `agents/product/requirements-analyst.md`,
  `commands/setup.md`, `commands/smaht/briefing.md` — replaced
  references to deleted v6 modules (traceability.py, qe-evaluator
  naming sweep, _stack_signals, archetype_detect, affected_repos)
  with v11 equivalents (evidence_tracker, conditions_manifest, the v6
  migration script, an explanatory note).
- `skills/archetype/refs/build.md` and `refs/review.md` — playbooks
  now reference the restored `scripts/qe/*` utilities at the right
  phase boundaries.

### Removed

- `daemon/` (~8600 LOC, PR #871) — the v6-v10 projector daemon was
  wired to gate-result schemas, dispatch-log HMACs, and projection
  resolvers, all of which v11.0.0 deleted. v11 treats the bus as an
  audit substrate, not a projection enforcement layer.
- `.github/workflows/benchmark.yml` — enforced p95 SLO on
  `_load_gate_result` (deleted in v11.0.0). Trigger paths no longer
  exist; the workflow was dormant clutter.
- 227 lines of dead code in `hooks/scripts/prompt_submit.py` (PR #867)
  — `_assemble_current_chain`, `_consume_facilitator_reeval`,
  `_consume_phase_start_gate`, plus their call sites and event-type
  references that pointed at deleted v6 modules.

### Test summary

384 tests passing across 8 directories: tests/, tests/crew/, tests/qe/,
tests/calibration/, tests/hooks/, tests/fixtures/, plus utilities.
Calibration: 100% per-archetype recall on the 58-prompt corpus.

---

## [11.0.0] — 2026-05-07

**Reframe: work-shape archetypes replace the universal pipeline.**

The fixed `clarify → design → test-strategy → challenge → build → test → review`
pipeline with a rigor-tier dial is gone. Each prompt now classifies into one
or more **work-shape archetypes** (`triage` · `explore` · `specify` · `decide` ·
`ship` · `review` · `incident` · `build` · `migrate`), each of which owns its
own phase shape, produces contract, HITL discipline, and cost band.

### What's new

- **`.claude-plugin/archetypes.json`** — canonical catalog. Each archetype
  declares its phases, produces, HITL level, cost band, maturity, and
  detection signals (phrase list + boolean flags).
- **`scripts/crew/archetypes_v11.py`** — detector + steering engine. CLI
  shim for shell + agent integration. Stdlib-only.
- **`skills/archetype/`** — agent-facing entry point. Slim `SKILL.md`
  (101 lines) + 9 ref playbooks (62–97 lines each), one per archetype.
  Each playbook documents the archetype's phases, produces contract,
  HITL discipline, run procedure, exit condition, and anti-patterns.
- **`commands/archetype/`** — 9 slash commands, one per archetype, for
  direct user invocation.
- **`hooks/scripts/prompt_submit.py`** — UserPromptSubmit hook now emits
  a slim `<wg archetype="X" score="Y" />` system-reminder when a prompt
  routes to a work shape. `simple-edit` intent stays silent.
- **`scripts/crew/scope_delta.py`** — scope-delta heuristic to catch
  silent project-sized additions to wave plans.
- **`scripts/crew/phase_manager.py`** — slim project-state manager
  (~370 lines, down from ~6000+). State CRUD + `--archetype-mode` for
  new projects. No gate machinery.

### What's gone

The v6–v10 universal-pipeline machinery has been deleted:

- **Agents**: `crew/contrarian`, `crew/facilitator`, `crew/gate-adjudicator`,
  `crew/gate-evaluator`, `crew/independent-reviewer`, `crew/phase-executor`,
  `crew/process-facilitator`, `crew/qe-orchestrator`. Kept:
  `crew/implementer`, `crew/researcher`, `crew/reviewer` (general purpose).
- **Commands**: all of `crew/` except `crew/archive` (general project
  management).
- **Skills**: `propose-process`, `facilitator-score`, all of `skills/crew/`.
- **Plugin configs**: `gate-policy.json`, `phases.json`, `autonomy-policy.json`,
  `finding-classification.json`.
- **Scripts**: gate-result schema validators, gate-dispatch, dispatch-log
  HMAC, conditions-manifest, content-sanitizer, consensus-gate, autonomy
  policy table, reconcile / reconcile_v2, propose-process facilitator
  rubric, validate-plan / validate-reeval-addendum, reeval-addendum,
  archetype_detect (v6.3 target-kind classifier), challenge-manifest,
  rigor-escalator, hitl-judge, gate-adjudicator, semantic-alignment,
  convergence, swarm-trigger, factor-questionnaire, plus ~50 more
  legacy scripts in `scripts/crew/`.
- **Docs**: `MIGRATION-v7.md`, `V7-AC-TRACEABILITY.md`, `crew-workflow.md`,
  `cross-phase-intelligence.md`, `autonomy.md`, `spc.md`, all of
  `docs/v9/`, `docs/audits/`, `docs/calibration/`, `docs/cluster-a/`,
  `docs/composition/`, `docs/council/`, `docs/evidence/`, `docs/research/`.

### Migration note

There is no migration. v11 is a clean break from v6–v10. Projects authored
under the prior architecture continue to load (the project state schema
is forward-compatible) but the gate / rigor / phase machinery is no
longer enforced. New projects should be created with
`phase_manager create … --archetype-mode <archetype>`, or simply by
letting the UserPromptSubmit hook auto-route.

### Pre-v11 history

Versions 0.x through 10.x lived in the git log under tags `v0.1.0`
through `v9.2.18`. Major themes across that span:

- **v0–v3**: initial plugin scaffold, command + agent surface, hooks.
- **v4–v5**: smaht context-assembly orchestrator (HOT/FAST/SLOW/SYNTHESIZE
  tiered router). Replaced in v6.
- **v6**: facilitator-driven dynamic phase plan, gate-policy×rigor matrix,
  archetype-aware gate-adjudicator (target-kind classifier).
- **v7**: AC traceability, semantic reviewer, convergence-verify gate.
- **v8**: dropped `/wicked-garden:mem:*` (memory moved to wicked-brain).
- **v9**: bus-as-truth cutover for gate-critical artifacts; drop-in
  plugin contract; 14 default-on `WG_BUS_AS_TRUTH_*` tokens.
- **v10**: intent variable replacing the 5-classifier cascade;
  steering-not-blocking principle; slim-body contract for commands
  and skills.
- **v10.x dogfood PRs (#854–#860)**: surface fixes that pointed at the
  deeper structural issue v11 solved — hardcoded deliverable filenames,
  gate-result schema field aliases, gate-vocabulary unification,
  reeval-log auto-stub, phase-plan authority hydration, CONDITIONAL
  condition-resolution mechanism, scope-delta HITL trigger.

For each of those releases, see the corresponding tag in git history.

[Unreleased]: https://github.com/mikeparcewski/wicked-garden/compare/v12.76.0...HEAD
[12.76.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.75.7...v12.76.0
[12.68.4]: https://github.com/mikeparcewski/wicked-garden/compare/v12.68.3...v12.68.4
[12.68.3]: https://github.com/mikeparcewski/wicked-garden/compare/v12.68.2...v12.68.3
[12.68.2]: https://github.com/mikeparcewski/wicked-garden/compare/v12.68.1...v12.68.2
[12.68.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.68.0...v12.68.1
[12.68.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.67.0...v12.68.0
[12.67.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.66.1...v12.67.0
[12.66.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.66.0...v12.66.1
[12.66.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.65.1...v12.66.0
[12.65.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.65.0...v12.65.1
[12.65.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.64.0...v12.65.0
[12.64.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.63.0...v12.64.0
[12.63.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.62.0...v12.63.0
[12.62.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.61.0...v12.62.0
[12.61.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.60.0...v12.61.0
[12.60.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.59.0...v12.60.0
[12.59.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.58.0...v12.59.0
[12.58.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.57.0...v12.58.0
[12.57.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.56.0...v12.57.0
[12.56.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.55.1...v12.56.0
[12.55.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.55.0...v12.55.1
[12.55.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.54.0...v12.55.0
[12.54.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.53.3...v12.54.0
[12.53.3]: https://github.com/mikeparcewski/wicked-garden/compare/v12.53.2...v12.53.3
[12.53.2]: https://github.com/mikeparcewski/wicked-garden/compare/v12.53.1...v12.53.2
[12.53.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.53.0...v12.53.1
[12.53.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.52.1...v12.53.0
[12.52.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.52.0...v12.52.1
[12.52.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.51.1...v12.52.0
[12.51.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.51.0...v12.51.1
[12.51.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.50.0...v12.51.0
[12.50.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.49.0...v12.50.0
[12.49.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.48.0...v12.49.0
[12.48.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.47.0...v12.48.0
[12.47.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.46.0...v12.47.0
[12.46.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.45.0...v12.46.0
[12.45.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.44.0...v12.45.0
[12.44.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.43.0...v12.44.0
[12.43.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.42.0...v12.43.0
[12.42.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.41.0...v12.42.0
[12.41.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.40.0...v12.41.0
[12.40.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.39.0...v12.40.0
[12.39.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.38.1...v12.39.0
[12.38.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.38.0...v12.38.1
[12.38.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.37.2...v12.38.0
[12.37.2]: https://github.com/mikeparcewski/wicked-garden/compare/v12.37.1...v12.37.2
[12.37.1]: https://github.com/mikeparcewski/wicked-garden/compare/v12.37.0...v12.37.1
[12.37.0]: https://github.com/mikeparcewski/wicked-garden/compare/v12.36.0...v12.37.0
