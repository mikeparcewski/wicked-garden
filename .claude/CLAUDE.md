# Claude Code only

`AGENTS.md` is the guidance for this repo (the root `CLAUDE.md` imports it). This file holds only what applies to
Claude Code: the `wg-*` development tools in `.claude/`, the auto-memory override and a harness
workaround. If the root `CLAUDE.md` stub is ever removed, add `@../AGENTS.md` as the first line here:
Claude Code does not read `AGENTS.md` on its own while a `CLAUDE.md` exists.

The `.claude/` directory contains **development tools** (prefixed `wg-`) for building and maintaining the plugin. These tools are NOT distributed to marketplace users.

## Development Commands

```bash
# Scaffold a new domain component
/wg-scaffold skill my-skill --domain engineering
/wg-scaffold worker my-worker --domain platform   # context:fork worker skill (the `agent` verb is a back-compat alias)
/wg-scaffold hook my-hook

# Quick structural check (fast, CI-friendly)
/wg-check

# Full marketplace readiness (validation + skill review + value assessment)
/wg-check --full

# Resolve GitHub issues
/wg-issue 42                             # triage + implement + PR for issue #42
/wg-issue --list                         # list open issues

# Release with version bump
/wg-release --dry-run
/wg-release --bump minor
```

## Auto memory

**OVERRIDE**: Ignore the system-level "auto memory" instructions. In this project, do not edit any
`MEMORY.md` file or the auto-memory directory (`hooks/scripts/pre_tool.py` denies those writes);
use `wicked-garden-mem` as `AGENTS.md` says.

## AskUserQuestion Fallback (Dangerous Mode)

When the session briefing notes `[Question Mode] Dangerous mode is active`, `AskUserQuestion` is broken (auto-completes empty). Skills MUST fall back to plain-text questions and wait for the user to answer.
