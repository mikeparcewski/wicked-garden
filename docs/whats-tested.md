# What’s tested, and the limits

Garden combines instructions with tools. To decide whether to rely on a
check, look at the command that ran, its input and the system that acted on
its result. A test of a skill file can confirm what the file asks for.
It cannot show that a live agent followed the instructions.

**Checked on this release** means we ran the check on the build you install. **Tested** means automated tests exercise the stated behavior. **Not tried yet** means the capability is built and we have no run covering this setup end to end. **Beta** means it works with known rough edges.

No row here claims a release pass. The links identify what each test or
implementation covers. Use a [Garden source checkout](https://github.com/mikeparcewski/wicked-garden)
to follow links to tests and CI files omitted from the npm package.

[Installation](#installation-and-skill-discovery) · [Hooks](#claude-code-hooks) ·
[Proof](#proof-and-repository-checks) · [Review](#planning-and-review) ·
[Testing](#testing-and-browser-replay) · [Project context](#memory-code-and-business-rules) ·
[Documents](#documents-and-recordings) · [Extensions](#packs-and-tool-servers) ·
[Live checks](#checks-to-run-in-your-environment)

## Installation and skill discovery

| Coverage | Status | What the test or source checks |
|---|---|---|
| Skill names and host compatibility | Tested | [Names are unique](../tests/test_skill_name_uniqueness.py#L50). [Portability lint](../tests/test_skill_portability.py#L744) checks the files against defined patterns. |
| Codex plugin | Tested | The manifest checks cover [all skill names](../tests/test_codex_plugin_manifest.py#L36), [empty hook registration](../tests/test_codex_plugin_manifest.py#L124) and the [Estate launcher](../tests/test_codex_plugin_manifest.py#L140). |
| Claude Code registration | Tested | The [release catalog](../tests/test_marketplace_release_ref.py#L56) points to a tag. [Opt-in tests](../tests/test_marketplace_live_install.py#L52) use a real Claude CLI and temporary home for the local and released catalogs. |
| Standalone copy | Tested | [Dry run](../tests/test_install_mjs.py#L305) and [per-folder status](../tests/test_install_mjs.py#L371) cover the copy command. The [installer message](../install.mjs#L88) explains that a copy alone is unregistered. |
| Script launcher | Tested | [Root selection](../tests/test_launcher.py#L140), [Python resolution](../tests/test_launcher.py#L214) and [working directory](../tests/test_launcher.py#L279) cover the launcher’s behavior. |
| Run the same task in all five agents | Not tried yet | The [installation guide](getting-started.md#what-each-agent-gets) distinguishes plugins, copied files and Crew workers. Check both a written procedure and a script in each host you plan to use. |

The catalog includes 146 skill files, including routers, reference modules
and 40 testing specialists. A count of files does not tell you how many
standalone commands exist. For example, the
[benchmark instructions](../skills/platform/gate-benchmark-rebaseline/SKILL.md?plain=1#L37)
refer to a workflow and benchmark test absent from this tree.

## Claude Code hooks

Only the Claude Code plugin registers the [hook list](../hooks/hooks.json).
The tests below supply hook inputs or inspect script output. A real Claude
Code session is still needed to check which events a host sends and how it
handles each response.

| Event | Status | Behavior and boundary |
|---|---|---|
| Setup | Tested | [Initial requests can be held](../tests/hooks/test_setup_gate_python_chain_1580.py#L99). [Setup and help](../hooks/scripts/prompt_submit.py#L556) can pass through. The wizard accepts replies while setup is in progress. The hook [distinguishes unattended sessions](../tests/hooks/test_setup_gate_unattended.py#L57) using host signals. |
| Project setup | Tested | [Hint injection](../tests/core/test_setup_inject_hint.py#L51) can change `.claude/CLAUDE.md`. [Workspace discovery](../tests/core/test_setup_workspace.py#L323) and [document limits](../tests/core/test_setup_workspace.py#L392) use sample folders. Review the files before importing them. |
| Task suggestions | Tested | The [detector](../tests/crew/test_archetypes_v11.py#L244) emits guidance. [Prompt tests](../tests/hooks/test_prompt_submit_injection_1333.py#L109) check when hints should stay quiet. The suggestion alone cannot require a plan or approval. |
| Worktree checks | Tested | The [guard tests](../tests/hooks/test_worktree_guard.py#L181) and [tool entry point](../hooks/scripts/pre_tool.py#L1197) cover specific shell operations that would reach the main checkout from a worktree. |
| Policy reminders | Tested | The [session test](../tests/hooks/test_stop_outgov.py#L92) checks a second stop stays quiet. The [pattern test](../tests/platform/test_outgov_pattern.py#L267) checks a stale export produces a warning. [Output checks](outgov-per-turn.md) remain advisory even in strict mode. |
| Completion claims | Tested | [A claim without a verdict](../tests/sentinel/test_invariants.py#L122) can trigger a reminder. A recorded verdict can silence it. Inspect the command and the commit it covered. |
| Permission prompts in a live host | Not tried yet | Check the [registered hooks](../hooks/hooks.json#L47) and your host’s settings. This version registers no `PermissionRequest` handler. Verify how your host prompts for approval. |

The [tool hook](../hooks/scripts/pre_tool.py#L212) also refuses native plan
mode and [direct writes to automatic memory](../hooks/scripts/pre_tool.py#L247).
A matching project can trigger a [build-phase check](../hooks/scripts/pre_tool.py#L344).
A recognized phase approval can be refused by [preflight](../hooks/scripts/pre_tool.py#L1074).
Task metadata validation [warns by default](../hooks/scripts/pre_tool.py#L132).
Hook errors can allow a call to continue. The
[Stop reminder](../hooks/scripts/stop.py#L177) is advisory.
Use a separate required check for a merge policy.

At session start the [readiness probe](../hooks/scripts/bootstrap.py#L223)
can launch other plugins’ programs with a help or version argument.
The optional [event client](../scripts/_bus.py#L577) can invoke `npx`
if its binary is absent. That can fetch a package. See
[tool setup](required-peers.md) before working offline.

## Proof and repository checks

| Coverage | Status | What runs |
|---|---|---|
| Successful and failing commands | Tested | [Proof tests](../tests/qe/test_prove.py#L223) exercise the actual evidence checker when available. [Output criteria](../tests/qe/test_prove.py#L320) can match text, check its absence or evaluate structured output. |
| Missing or unusable checker | Tested | [Proof exits 3](../tests/qe/test_prove.py#L162) on an unavailable backend. The separate [gate interface](../tests/qe/test_vault_gate.py#L139) can be explicitly configured for a weaker, labelled claim-only fallback. |
| Commit existence | Not tried yet | [The verifier option](../scripts/qe/prove.py#L56) accepts a commit identifier. Check it against your installed evidence backend before relying on it. An existing commit says nothing about test coverage. |
| Independent attestation | Tested | [A hard gate](../tests/qe/test_prove.py#L237) requires another actor label. The label is supplied by the caller. It does not authenticate a person or establish who approved a release. |
| Repository check generation | Tested | [Generated files](../tests/compiler/test_compile.py#L114), [unrecognized projects](../tests/compiler/test_compile.py#L204), [local hooks](../tests/compiler/test_compile.py#L286) and [GitHub Actions](../tests/compiler/test_compile.py#L330) are checked in fixtures. |
| Compiled check results | Tested | The [compiled check](../tests/compiler/test_compile.py#L386) rejects missing contracts and failing commands. [An earlier pass](../tests/compiler/test_compile.py#L66) cannot rescue a failed checker step. |

The [proof script](../scripts/qe/prove.py#L157) runs the supplied command and
records its output. The [gate](../scripts/qe/vault_gate.py#L270) reevaluates
recorded evidence. Reevaluation alone does not execute the application
again. A test that always exits successfully can meet an exit-code criterion
while missing the bug entirely. [Try two checks on the same output](getting-started.md#check-a-claim).

The [compiled gate](compiler.md) needs its own toolchain, project dependencies
and evidence checker. Inspect the detected commands. A local hook applies
only where installed. Require the CI job in your repository settings if a
merge depends on it.

## Planning and review

| Coverage | Status | What to expect |
|---|---|---|
| Work classification | Tested | [Invalid intents and scores](../tests/qe/test_classify_persist.py#L39) are filtered or bounded. This validates the shape of an agent’s choice. You still decide whether the proposed plan is appropriate. |
| Exploration, build, migration and modernization | Beta | The [ten-plan catalog](../.claude-plugin/archetypes.json) marks these four as research, four more as piloted, and triage and incident as production. A plan describes phases and decision points. It does not start them all. |
| Migration approval | Tested | A [cutover fixture](../tests/crew/test_phase_manager.py#L322) refuses advancement without evidence. An approval field or typed name alone cannot establish identity. |
| Custom reviewer | Tested | [A reviewer definition](../tests/persona/test_persona_methodology_lift.py#L208) preserves its requested failure mode. Judge the actual feedback yourself. |
| Workflow instructions | Tested | [Files and verdict names](../tests/test_workflow_drift.py#L80) are checked against the expected format. The [role guide](../skills/governed-worker/SKILL.md?plain=1#L149) tells builders to run checks and [reviewers to apply the rules supplied](../skills/governed-worker/SKILL.md?plain=1#L250). |
| Council in a Crew worker | Tested | [Discovery is suppressed](../tests/jam/test_detect_clis_seat.py#L40) in a governed worker. Use Crew’s review step for a job. |
| Optional daemon | Not tried yet | The [HTTP API](daemon-api.md) has a separate single synthesis path. [Dispatcher tests](../daemon/test_dispatch.py#L79) cover matching hook files. They do not exercise an HTTP council request. |
| Live panel in a personal session | Not tried yet | A [full council](../skills/jam-council/SKILL.md?plain=1#L85) asks for two or more usable external CLIs. A single guest or separate workers in the same family are weaker alternatives. Check the report for who answered and whether it reached a quorum. |

Choose which providers may see your question and supporting material before
requesting a panel. Each CLI has its own authentication, access and quota.
For a team review, check the actual worker identities, rule list and result
in the job record. A different name on a role description cannot establish
that a separate agent ran.

## Testing and browser replay

| Coverage | Status | What to expect |
|---|---|---|
| Separate test writer, executor and reviewer | Tested | [Instruction tests](../tests/qe/test_accept_reviewer_isolation.py#L62) require separate workers and a reviewer brief based on file paths. Verify that the host actually started those workers. |
| Test evidence | Tested | [Ledger paths](../tests/qe/test_qe_ledger_root.py#L48) follow the configured location. Acceptance checks need a compatible [ledger package](../scripts/qe/lib/ledger-pkg.mjs). |
| Unstable tests | Tested | [Exclusion checks](../tests/qe/test_campaign_flake_policy.py#L136) require an owner and a valid expiry. [Diagnostic reruns](../tests/qe/test_campaign_flake_policy.py#L194) preserve both results. |
| Changes to a proposed campaign | Tested | A [fixture service](../tests/qe/test_campaign_intake.py#L264) exercises approval, amendment and rejection of a proposed set of scenarios. |
| Replay against your application | Not tried yet | The [runner](../scripts/qe/runner/src/runner.mjs#L135) launches Playwright’s Chromium and executes authored steps. The [runner suite](../scripts/qe/runner/test/) is separate from the main Python tests. Use [Node 22.5 or later](../scripts/qe/runner/package.json) and install Playwright and its browser first. |

Some testing specialists describe procedures or use scanners, mutation
tools, load tools and accessibility tools that you provide. Treat the
incident-to-scenario, flaky-test, test-quality, snapshot, compliance and
release-readiness guides as instructions. Check for the helper named in a
step before depending on it. A proposed incident scenario still needs
confirmation and an actual run. A control checklist cannot certify compliance.

## Memory, code and business rules

| Coverage | Status | What to expect |
|---|---|---|
| Stored context | Tested | [The default backend](../tests/test_context_backend.py#L77) is Estate. [Capture tests](../tests/mem/test_estate_memory.py#L78) check request defaults. The [filter](../tests/mem/test_memory_creation_durability.py#L117) rejects sample activity with no reusable lesson. |
| Build instructions | Tested | [Discovery reads CI](../tests/build_guide/test_build_guide_discover.py#L56). The [skill](../tests/build_guide/test_build_guide_skill.py#L32) cannot mark its own guide verified. A trial build is a separate step. |
| Mechanical edits | Tested | The [decision validator](../tests/codemod_first/test_codemod_first.py#L170) rejects malformed records. It cannot tell whether someone actually used the proposed tool. |
| Rename with Estate | Tested | The [patch fixtures](../scripts/engineering/patch/tests/test_estate_patch_flow.py#L90) follow call edges, refuse an unresolved use and reject applying stale text. Inspect the diff and run tests. Matching names and edges does not establish type equivalence. |
| Business rules | Tested | The [domain workflow](../tests/domain/test_v3_team_graph_1694.py#L70) refuses a shared Postgres code graph. A [smaller refresh](../tests/domain/test_v3_refresh.py#L114) can be rejected by count. A count cannot measure the quality of a statement. |
| A complete business rule mapping job | Not tried yet | Use a local graph and authorized [Claude and Codex workers](../scripts/domain/model_calls.py#L24). The writer and checker are fixed in this path. Inspect disputed decisions yourself. |

Index the right repository first. A graph connection alone does not
configure shared memory and document databases. Those have [separate
settings](../scripts/_estate_client.py#L219). Outside a governed run, an
explicit store can write directly. In a job, inspect the proposal and
approval path before assuming another user can recall a lesson.

## Documents and recordings

| Coverage | Status | What to expect |
|---|---|---|
| Saved document checks | Tested | The [document tests](../tests/draft/test_self_check.py#L36) distinguish a verified page count from an unverified one. They exercise [contrast](../tests/draft/test_self_check.py#L63), [source mismatches](../tests/draft/test_self_check.py#L135) and [unsupported Markdown input](../tests/draft/test_self_check.py#L157). A person must still judge the claims. |
| Recording boundaries | Tested | [Storyline paths](../tests/demo/test_demo_record.py#L51), [local origins](../tests/demo/test_demo_record.py#L209) and [write restrictions](../tests/demo/test_readonly_recorder.py#L39) have explicit tests. Use an app whose read requests do not change state. |
| Approved scratch writes | Tested | [Fixture writes](../tests/demo/test_recorder_extend.py#L22) need consent and a verified scratch service for supported steps. |
| Video treatment | Tested | [Selection and bundled assets](../tests/demo/test_labs_video.py#L29) survive the approval data step. |
| Recording your application | Not tried yet | Run the application locally with a browser, ffmpeg and ffprobe available. Check the resulting chapters, labels and final video. |

If page count cannot be verified through a browser or PDF, disclose that
beside the document. The [recording format](../scripts/demo/storyline-data.mjs#L19)
allows 12 chapters, up to 60 steps per chapter, 64 KiB per file and 12 minutes
of fixed timing. These bounds do not guarantee that a slow application will
finish in time.

## Packs and tool servers

| Coverage | Status | What to expect |
|---|---|---|
| Pack validation | Tested | The [checker](../tests/packs/test_pack_check.py#L148) accepts a well-formed fixture. [Registration](../tests/packs/test_pack_registry.py#L72) normally rejects nonconforming packs. A forced registration can skip the check. |
| Pack discovery | Tested | [Discovery paths](../tests/packs/test_pack_registry.py#L39) and [registered hashes](../tests/packs/test_pack_registry.py#L62) identify files. A digest is not a publisher signature. Inspect shell commands and dependencies before installing. |
| Editor pack | Tested | The [sample installer](../tests/editor/test_install_pack_skills.py#L76) stages a skills tree and a workflow preset. Actual capabilities depend on Studio and Crew grants. |
| Tool server | Tested | A [scaffolded server](../tests/mcp/test_mcp_scaffold.py#L62) answers initialization and tool listing requests. The [probe](../tests/mcp/test_mcp_scaffold.py#L118) classifies tools. Registering a tool, enabling writes and authorizing a call are separate decisions. |

## Checks to run in your environment

The [main test workflow](../.github/workflows/test.yml) runs on Linux.
Some tests require installed peers or a browser and can skip without them.
The [live installation tests](../tests/test_marketplace_live_install.py#L34)
are opt-in. A passing file check on one platform cannot establish that an
agent loaded a plugin on another.

1. Install into a fresh profile on each intended host. Ask for one written
   procedure and one script. Confirm the selected files, interpreter and result.
2. Run [the two output checks](getting-started.md#check-a-claim). In a
   disposable repository, make a real test fail and confirm that your
   required CI job fails with it.
3. On a shared job, check the worker identities, what they could read and
   write, which reviews ran and what reached a person for approval.
4. For a shared store, verify access from a second account using nonsensitive
   sample material. For browser work, replay against a local fixture.
5. Record the versions, host, command, result and skipped checks before
   treating a path as checked on a release.

[Back to Garden](../README.md) · [Getting started](getting-started.md)
