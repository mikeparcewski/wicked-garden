# Cross-CLI skill format

wicked-garden is installed into Claude Code, Codex, OpenCode, Pi and Antigravity by third
parties and snapshotted by wicked-crew for every seat. Only Claude Code reads Claude Code's
plugin frontmatter — so a skill's identity, dispatch shape and prose must not depend on it.
This page is the format; `scripts/_skill_meta.py` is its one reader; the lint
(`tests/test_skill_portability.py`) enforces it, strictly: the 12.37.x translation batches are
done and the baseline they burned down was deleted (B18), so every hit fails.

## Frontmatter: the closed key set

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

**Transition inference** (`skill_role()`, mirrors wicked-crew's fallback order): a declared
`metadata.role` always wins (an unknown value reads `module` — never a silent worker); with none
declared, `context: fork` → `worker`, `user-invocable: true` → `router`, else `module`. Pack
authors: a `{vendor}-{domain}-{role}`-named skill with no `metadata.role: worker` **fails**
`pack check` (PK016) — a worker is never dropped silently.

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
3. Open **Skills** in Studio and choose **Add skill**, or **Import skill** in
   newer versions. If the form shows
   **Skill name** and **Files map (JSON)**, enter the name from the header
   and supply a JSON object with `SKILL.md` as the key and the complete file
   text as its string value. Encode line breaks as `\n` and escape any quotes
   in the text. If your build offers file import, you can instead choose or
   paste `SKILL.md` or select **Start with a setup guide**. Review the text
   and its source before saving.
4. Resolve any findings and choose **Publish**. If Studio and Crew offer
   infrastructure guides, open **Governance → Seats → Runtime** or type
   `/infra ` in a conversation to choose the guide. You can also type
   `/infra @sandbox What should I verify first?`. Check that the proposed
   next step matches the guide. The choice applies to this message. If
   these controls are missing, read the guide directly for planning.
5. To withdraw the guide, disable the skill and publish again. If you have
   the Runtime tab or guide picker, refresh it. The picker excludes duplicate
   provider keys until the conflict is resolved and a new version is published.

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

`wicked-testing`, `wicked-brain`, `wicked-signals` are retired and `wicked-loom` was replaced (CI no longer installs it; DES-L6 B6 / review F3)
by the in-process gate (`scripts/loom/`) — name their successors (the `qe` domain, wicked-estate through the `mem` /
`search` skills, the built-in gate) or mark the line `<!-- historical -->` (`retired-product-ref`).
A SKILL.md stays under 500 lines and 24 KiB (`skill-too-large`; `scripts/ci/validate.py` applies
the same bound to routers and modules); detail goes in `refs/`. Skill-relative paths, the
`## Runtime` block and the launcher rules from 12.33 are unchanged.

## Tooling

- `python3 tests/test_skill_portability.py` — the report (0 violations). There is no baseline: it
  was deleted at B18 and `test_cross_cli_baseline_is_gone` fails if one comes back.
- `python3 scripts/ci/validate.py && python3 scripts/_validate_registry.py` — the release gate,
  role-aware.
