# Garden skills by task

A domain is a group of related skills. Open the linked `SKILL.md` file to
see the actual instructions, available actions and any tools the agent
needs. In chat, name the skill or describe the task and ask which skill
the agent chose. An action name in these tables is a request to your
agent, not a terminal command.

[Engineering](#engineering) · [Testing](#testing) · [Code search](#code-search) ·
[Memory](#memory) · [Operations](#operations) · [Product](#product) ·
[Documents](#documents-and-demos) · [Data](#data) · [Apps](#apps) ·
[Decisions](#decisions-and-reviewers) · [Agent design](#agent-design) ·
[Business rules](#business-rules) · [Work plans](#work-plans)

## Engineering

[`wicked-garden-engineering`](../skills/engineering/SKILL.md) covers changes
to an existing codebase and the first steps in a new project.

| Action | What to ask for |
|--------|-------------|
| `review` | Code review from a senior engineering perspective |
| `arch` | Architecture analysis and recommendations |
| `debug` | Systematic debugging with root cause analysis |
| `plan` | Review changes against the codebase and plan steps |
| `docs` | Generate or improve documentation |
| `release` | Prepare a release pull request for review |
| `scaffold` | Start a CLI, service or library |

For a change across many files, ask
[`wicked-garden-codemod-first`](../skills/codemod-first/SKILL.md) to look
for an existing migration tool and estimate how many edits remain.
Use the [patch skill](../skills/engineering/patch/SKILL.md) for a propagation
preview, rename, added field or saved patch. A graph-based patch needs Git
and an indexed Estate graph. Inspect unresolved references before applying.

For a new teammate, start with the
[build guide](../skills/build-guide/SKILL.md). Compare the commands with
CI. Crew’s build probe can try the result in a separate working copy.

## Testing

[`wicked-garden-qe`](../skills/qe/SKILL.md) routes testing work to the
relevant specialists. Pick a single action or follow a test through the
whole process.

| Action | What to ask for |
|---|---|
| `setup`, `plan` | Check the project setup and prioritize risks. |
| `author` | Turn a requirement into a scenario or test. |
| `campaign`, `intake` | Build a set of scenarios and ask for a decision on the plan. |
| `execute`, `review` | Run a scenario, record the evidence and review the files. |
| `insight` | Read the existing test history. |
| `accept` | Request separate workers to author, execute and judge the tests. Check that the host supplied them. |

Try the [unit test quality guide](../skills/engineering/unit-test-quality/SKILL.md)
on a test you suspect would pass with the implementation missing.
For a specific claim, run a [proof check](getting-started.md#check-a-claim).
See [testing and replay](whats-tested.md#testing-and-browser-replay) for the
test ledger, browser setup and tools you supply.

## Code search

[`wicked-garden-search`](../skills/search/SKILL.md) uses Estate. Confirm
that the map covers the repository and version you intend to query.

| Action | What to ask for |
|--------|-------------|
| `index` | Build or refresh the Estate code graph |
| `blast-radius` | Dependencies and dependents of a symbol, including injected (string-keyed) links |
| `path` | Trace the recorded steps between two symbols |
| `lineage` | Trace recorded references from one part of the system to another |
| `service-map` | Detect service architecture from infra files |
| `hotspots` | Most-referenced symbols (find god-objects / coupling) |
| `narrate` | Codebase orientation / architecture walkthrough (nested `codebase-narrator` skill) |
| `answer` | Request [cited answers](../skills/search/refs/answer.md) from Estate and any explicitly authorized connected source |

The graph can include extra links from registered extractors. A missing
edge does not prove there is no dependency. Check the source before a
large change.

## Memory

[`wicked-garden-mem`](../skills/mem/SKILL.md) works with project memory
and indexed documents in Estate. Use `recall` for a previous decision,
`answer` for a cited answer and `ingest` to index selected files.
Other actions include `review`, `maintain`, `capture` and `forget`.
Confirm the scope before removing records.

A standalone `store` can write directly. In a governed job, `propose`
offers a lesson for review. Check the [configured stores](required-peers.md#add-estate-for-context)
before assuming another person can see an accepted lesson.

## Operations

[`wicked-garden-platform`](../skills/platform/SKILL.md) covers incident
triage and operational checks.

| Action | What to ask for |
|--------|-------------|
| `security` | Run the scanners you have installed and triage findings |
| `incident` | Incident response and triage |
| `infra` | Infrastructure review and IaC analysis |
| `traces` | Distributed tracing analysis |

Use the [incident plan](../skills/archetype/refs/incident.md) to separate
immediate mitigation from the later investigation. Ask who will confirm
recovery and own each follow-up. The [audit](../skills/platform/audit/SKILL.md)
and [compliance](../skills/platform/compliance/SKILL.md) instructions help
organize evidence. They cannot issue a certification.

## Product

[`wicked-garden-product`](../skills/product/SKILL.md) covers requirements,
design and feedback.

| Action | What to ask for |
|--------|-------------|
| `elicit` | Requirements elicitation through structured inquiry |
| `acceptance` | Define acceptance criteria from requirements |
| `listen` | Gather customer feedback from the sources you authorize |
| `analyze` | Analyze feedback for themes and sentiment |
| `synthesize` | Generate actionable recommendations |
| `align` | Facilitate stakeholder alignment |
| `strategy` | ROI, value proposition, competitive analysis |
| `ux` | UX flow design and analysis |
| `ux-review` | UX and design quality review |
| `mockup` | Wireframe and prototype generation |
| `screenshot` | Screenshot-based UI review (multimodal) |
| `a11y` | WCAG 2.1 AA accessibility audit |
| `visual-direction` | Choose a visual form for a section or document |

For a new requirement, start with
[requirements analysis](../skills/product/requirements-analysis/SKILL.md).
Use the [requirements graph](../skills/product/requirements-graph/SKILL.md)
to link requirements and acceptance criteria. You can
[navigate an existing graph](../skills/product/requirements-navigate/SKILL.md)
or [migrate a single document](../skills/product/requirements-migrate/SKILL.md).
A request for `acceptance` defines criteria. Testing those criteria is
a separate task.

## Documents and demos

[`wicked-garden-draft`](../skills/draft/SKILL.md) includes briefs, messages,
updates, proposals and revisions. For an RFP, give it the questions and
your approved source files. The [response guide](../skills/draft/refs/respond.md)
asks the agent to keep the question numbers, cite support and flag gaps.
Check the saved output for readability and the required length.

[`wicked-garden-demo`](../skills/demo/SKILL.md) distinguishes `plan`,
`record` and `review`. Rehearse on a local fixture and review what the
recording captured before sharing. See [document and recording limits](whats-tested.md#documents-and-recordings).

## Data

[`wicked-garden-data`](../skills/data/SKILL.md) covers supplied files,
schemas and connected sources.

| Action | What to ask for |
|--------|-------------|
| `analyze` | Interactive data analysis on files (plain English → SQL via DuckDB) |
| `profile` / `validate` / `quality` | Data profiling, schema validation, quality reports |
| `pipeline` | Data pipeline design and review |
| `ml` | ML model review and training pipeline design |
| `ontology` | Dataset ontology recommendations |
| `shapes <source>` | Use the [source structure](../skills/data/refs/shapes.md) to propose joins and descriptions for human review in Studio |

In a Crew job, query access to a connected source depends on project
settings and the broker. Confirm what the approved source and operation
permit before requesting live rows.

## Apps

[`wicked-garden-apps`](../skills/apps/SKILL.md) supports the Studio and
Crew workflows. The build step prepares `apps.json` and query files. The
review step assesses the change. The publish check uses its own evidence.
Creating a definition does not authorize a connection, a write action or
publication. Review those decisions in the host.

## Decisions and reviewers

Use [`wicked-garden-jam`](../skills/jam/SKILL.md) for `quick` exploration,
a `brainstorm`, a `council` evaluation or a `revisit` of an earlier choice.
A [full council](../skills/jam-council/SKILL.md) needs at least two usable
external CLIs in a personal session. The participating tools receive the
question. A Crew worker skips other CLI discovery. For a job, use the
review step in the workflow.

[`wicked-garden-persona`](../skills/persona/SKILL.md) can `list` profiles,
`define` a reviewer or respond `as` a saved persona. Save a question
such as “What happens if this payment retries?” to bring it to future
reviews. A persona used within the current session is a viewpoint. For a
separate reviewer, confirm that a different worker actually ran.

## Agent design

[`wicked-garden-agentic`](../skills/agentic/SKILL.md) reviews agent
systems and workflows.

| Action | What to ask for |
|--------|-------------|
| `review` | Full agentic codebase review with framework detection |
| `design` | Interactive architecture design guide |
| `audit` | Review trust, safety and controls against the requested criteria |
| `frameworks` | Research and compare frameworks |

Choose engineering `review` for source code, agentic `review` for a
system of agents, product `ux-review` for an interface, or the
[review plan](../skills/archetype/refs/review.md) for a structured
verdict. A workflow still has to enforce the decision.

## Business rules

[`wicked-garden-domain`](../skills/domain/SKILL.md) supports Crew’s
domain extraction job. Use a local Estate graph. The
[model calls](../scripts/domain/model_calls.py#L24) assign statements to
Claude and checks to Codex. Both must be available. Review the cited
lines, settle disputed statements and revisit them when the code changes.
A [shared Postgres graph](../tests/domain/test_v3_team_graph_1694.py#L70)
cannot run this path.

## Work plans

The [archetype skill](../skills/archetype/SKILL.md) describes ten kinds of
work. A plan can bring several skills together. For a schema migration,
for example, search for callers, plan the change, ask for a rollback at
each step and run tests before cutover. The
[catalog](../.claude-plugin/archetypes.json) lists phases, expected
outputs, human checkpoints and maturity. The
[original design note](v11/archetypes.md) gives the history.

The [governed worker guide](../skills/governed-worker/SKILL.md) gives
builders and reviewers different instructions. Crew and the repository
configuration determine which checks are required.
See [what blocks and what advises](../README.md#what-blocks-what-advises)
and [the testing guide](whats-tested.md).
