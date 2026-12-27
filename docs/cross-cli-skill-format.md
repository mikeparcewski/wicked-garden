# Cross-CLI skill format

The [installer](getting-started.md#what-each-agent-gets) can deliver
Garden to Claude Code, Codex, OpenCode, Pi and Antigravity. Crew can
supply skills to a worker in a job. Write each skill so that its name,
role, references and instructions make sense in each context. Claude Code
hooks remain specific to that plugin.

[The metadata reader](../scripts/_skill_meta.py) resolves the role.
[Portability tests](../tests/test_skill_portability.py#L744) check the files
for known incompatible patterns. A passing result says nothing about
whether a host started a second worker or executed a script.

## Frontmatter keys

```yaml
---
name: wicked-garden-<dir segments joined by '-'>
description: "One paragraph. What it does, when to use it. ≤ 1024 characters."
license: MIT                       # optional
compatibility: any                 # optional
mandates:                          # optional — skills this one requires the seat to hold
  - wicked-garden-core
metadata:                          # string → string; the ONLY nesting
  role: worker                     # worker | router | module | floor  (required)
  phases: "build,review"           # or "*" — replaces the legacy phase_relevance
  archetypes: "build,modernize"    # or "*" — replaces the legacy archetype_relevance
---
```

Exactly these top-level keys: `name`, `description`, `license`, `compatibility`, `metadata`,
`mandates`. Everything else — `context`, `subagent_type`, `allowed-tools`, `model`, `effort`,
`max-turns`, `color`, `user-invocable`, `disable-model-invocation`, `tool-capabilities`,
`phase_relevance`, `archetype_relevance`, `portability`, `status` — is a Claude Code plugin hint
no other CLI (and neither wicked-crew nor wicked-core) reads; the lint token
`claude-frontmatter-key` flags it. `metadata` values are strings (`"a,b"` lists, `"*"` for all).

## `metadata.role` — the closed role set

| role | meaning | who reads it |
|---|---|---|
| `worker` | a dispatchable specialist (`skills/<domain>-<role>/`); the only role loaders register as an AgentProfile / crew phase worker | `_agents.py`, `_validate_registry.py`, `crew/specialist_resolver.py`, `ci/sync_components.py`, `ci/find_orphan_agents.py`, `pack/check.py` PK015/PK016, hooks |
| `router` | an operator-facing entry point (`skills/<domain>/SKILL.md`), listed in help | `tests/test_help_skill_tree.py`, `pack/check.py` PK015 |
| `module` | A guide selected by a workflow, a nested reference used by a router or worker, or a retired redirect stub | workflow and skill loaders |
| `floor` | a discipline handed whole to every governed unit (`wicked-garden-governed-worker`); never dispatchable, never an AgentProfile, exempt from the router line cap like a worker | `ci/validate.py` cap, `pack/check.py` PK020 |

Explicit `metadata.role` takes precedence. An unrecognized value is read
as `module`. Legacy files without that field can infer `worker` from
`context: fork`, `router` from `user-invocable: true`, and otherwise
`module`. New files should declare the role. The [pack checker](../scripts/pack/check.py#L834)
rejects worker names without a worker role after inference. See
[the pack guide](extending.md#add-a-specialist) for vendor prefixes and
the separate limits for a third-party pack.

## Add a provider to infrastructure planning

A provider guide is a top-level **module**. You can read its `SKILL.md`
directly. When Studio and Crew support infrastructure guides, the workflow
selects a published guide by capability and provider. Publishing a guide
cannot grant permissions, enable a managed cluster for local setup or install
a cloud integration.

1. Copy the [AWS example](../skills/platform-setup-aws/SKILL.md) into a new
   `SKILL.md`. Choose an unused short key such as `sandbox`: a lowercase
   letter, then lowercase letters, digits or hyphens, at most 48 in all. Give
   the skill a unique name such as `wicked-garden-platform-setup-sandbox`.
   Keep `metadata.role: module`, `metadata.capability: infrastructure` and
   the existing portability fields. Update `metadata.provider` to the key,
   `metadata.label` to a short display name and `metadata.reference` to a
   public HTTPS page from the provider. Use plain string values.
   Crew leaves a guide out of the picker, without a message, unless both fit:
   - The label starts with a letter or digit and has at most 64 characters.
     Besides letters, digits and spaces it may use only `. , / & ( ) · + _ -`.
     `Lab: West` does not fit because of the colon.
   - The link has at most 300 characters and a public host name, with no
     sign-in details, port, spaces, backslash or `#` part. The only query it
     may have is a single `?topic=` with one or more of `A-Z`, `a-z`, `0-9`,
     `_` and `-`, without accents.
2. Write a short read-only guide for that provider. Cover access requirements,
   new and existing targets, one way to narrow down a failure, and who must
   approve a change. Request only redacted status. Include the source link.
   Review the text before publishing. Keep the file under 4 KiB and avoid
   references from core skills, which make a guide mandatory.
3. In Studio open **Behaviors → Skills** and choose **Add skill…**.
   Paste your `SKILL.md` or use **Choose a file…**. Review the instructions
   and the name from the header. A different name in the form blocks saving.
   Choose **Add skill** when you are ready. For several files or a replacement,
   enter the complete JSON map of relative paths to file contents, including
   `SKILL.md`. A replacement removes files left out of the map.
4. Resolve any findings and choose **Publish**. In chat, type
   `/infra @sandbox What should I verify first?`. To change the guide for
   this message, click the selected name or **Choose a guide**. Send the
   question to one helper without attachments. Check that the plan matches
   the guide. A human administrator handles inspection and setup separately.
   If the picker is unavailable, read the guide directly for planning.
5. To withdraw the guide, disable the skill and publish again. Refresh the
   chat. The picker excludes duplicate provider keys until the conflict
   is resolved and a new version is published.

When shipping a built-in guide with Garden, put it in
`skills/platform-setup-<key>/SKILL.md`, regenerate the derived inventory
with `python3 scripts/ci/sync_components.py`, and run the portability and
infrastructure guide tests. After installing the updated Garden, refresh
the baseline and publish in Studio.

## Dispatch: the Hand-off paragraph

No `Task(`, `Skill(`, `Agent(`, `TaskCreate(`/`TaskUpdate(`/`TodoWrite(`, `subagent_type` or
`AskUserQuestion` in a skill body (`claude-dispatch`; for the framework-ambiguous `Task(` / `Agent(` only, an assignment, constructor
or lambda context — `x = Agent(`, `new Agent({`, `lambda: Agent(` — is framework code in a sample, not a
dispatch; `Skill(`, `TaskCreate(`, `TaskUpdate(`, `TodoWrite(` trip in every context), and no Claude tool call either — `Read(`,
`Write(`, `Edit(`, `MultiEdit(`, `Bash(`, `Glob(`, `Grep(`, `WebFetch(`, `WebSearch(`, `NotebookEdit(`
with an argument shape after the paren (`claude-tool-call`): say what to do with your harness's file
reader / shell / file search instead. The one cross-CLI dispatch shape is a paragraph that starts with
`Hand-off` and names the skill:

> **Hand-off** — open the `wicked-garden-qe` skill and run its `review` action with the PLAN path
> as the argument; on Claude Code this is the Skill tool, on any other seat open the named skill
> from your catalog and carry it out inline, then continue here.

Inside that paragraph Claude-specific words are allowed; anywhere else a tool noun (`the Read
tool`), a `.claude/` path or the words `Claude Code` is `claude-only-prose`. A file that dispatches
without a Hand-off paragraph is `handoff-missing`. A line ending in `<!-- historical -->` is never a
finding (it documents a retired shape).

**The `Hand-off (harness-specific)` variant.** A step that exists on ONE harness only (the setup
wizard's `.claude/CLAUDE.md` hint block; the task-list tools' field mapping) is written as a paragraph
starting `**Hand-off (harness-specific)**` that names the harness, says what it does there and says
what every other seat does instead (usually: skip it). It hands the step to the harness, not to a
skill; the same exemption applies inside it. Use it sparingly — a step every seat can do is written
generically instead.

## Products and size

Use the current names for quality checks (the `qe` domain), memory and search
(wicked-estate through the `mem` and `search` skills) and the in-process gate
(`scripts/loom/`). When documenting a migration, mark the line that quotes a
retired product with `<!-- historical -->` to identify it for `retired-product-ref`.
The [catalog limits](../tests/portability_rules.garden.json) are 1,024
characters per description and 500 lines or 24 KiB per `SKILL.md`.
Move longer material into `refs/`. Refer to files relative to the skill
directory. For a script shipped with Garden, use
`wicked-garden run scripts/<path>`. The launcher selects the plugin root
and interpreter while keeping the caller’s working directory.

## Tooling

Run these from a complete checkout with the development dependencies
installed.

```sh
python3 -m pytest tests/test_skill_portability.py tests/test_skill_meta.py
python3 scripts/ci/validate.py
python3 scripts/_validate_registry.py
```

Then load the skill in the hosts you support. Check references, script
availability, handoffs and the result of one realistic request.
