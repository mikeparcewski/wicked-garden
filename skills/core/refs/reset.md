# Action: reset

Reset wicked-garden to a clean state — selectively clear wicked-garden local
state. Shows what exists and lets the user choose what to reset.

## Arguments

- `--all` selects the project domains, subject to `--keep`. Treat the shared config separately.
- `--only {domains}`: Comma-separated list of specific domains to clear
- `--keep {domains}`: Comma-separated domains to preserve when using `--all`
- `--force` skips the final prompt for an unambiguous selection. It never expands the scope.
- `--list-projects`: List all projects with stored state (each working directory is a separate project)
- `--all-projects`: Operate on all projects, not just the current one

## Project Scope

The default scope is the current project. `crew`, `mem`, `search`, `delivery` and `jam` use project directories. **`config` is shared across this account’s projects.** Clearing it deletes `~/.something-wicked/wicked-garden/config.json`, including setup and issue tracker preferences. Only include it when the user explicitly requests a shared configuration reset. Keep it for project resets, including “all” or `--all-projects`.

## Question Mode

Detect whether a native question prompt is usable (INTERACTIVE) or every question goes out as a plain-text list (PLAIN_TEXT). The detector keys on the Claude harness's dangerous-mode flag only — on any other seat read PLAIN_TEXT regardless of its answer:

```bash
wicked-garden python -c "
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(os.environ['WICKED_GARDEN_ROOT']) / 'scripts'))
from _session import SessionState
state = SessionState.load()
print('PLAIN_TEXT' if state.dangerous_mode else 'INTERACTIVE')
"
```

## Instructions

### 1. Scan Current State

Run a dry-run scan to see what exists:

```bash
wicked-garden run scripts/_run.py scripts/reset.py --json
```

First handle `--list-projects` and `--all-projects` as described below. For the current project, show `project` and `project_root` and the `paths` of the selected domains where `exists` is true. Show shared config separately.

For `--list-projects` run `wicked-garden run scripts/_run.py scripts/reset.py --list-projects --json` and display `projects`. Stop after showing the list.

For `--all-projects` use the same list command. Show each project’s slug, path and domain directories before choosing targets. The ordinary scan covers only the current project. The confirmed command applies the same selection to every listed project.

Stop if the requested scope has no matching state or if the scan failed.

### 2. Show State and Ask What to Clear

If `--all` or `--only` was passed, resolve the requested domains and exclusions before Step 3. Split comma-separated names, validate each one and stop for clarification on unknown or conflicting selections. Never add `config` implicitly.

**Otherwise**: Present the found domains and let the user choose.

Show a numbered list of domains that have state, plus an "All" option:

```
## Current wicked-garden state (project: {project_slug})

Found {n} domain(s) with local data:

  1. crew — Crew project data (4 KB)
  2. mem — Legacy local memory (8 KB)
  3. search — Search index (2.1 MB)
  a. All listed project domains

Which domains would you like to reset? (comma-separated numbers, or 'a' for all)
```

List only present project domains. For multiple projects, use the union of listed domain directories. The directory names for `crew`, `mem`, `search`, `delivery` and `jam` are `wicked-crew`, `wicked-garden:mem`, `wicked-garden:search`, `wicked-delivery` and `wicked-jam`.

**INTERACTIVE mode**: the native question prompt would apply, but since there may be more than 4 options use plain text instead (native prompts support up to 4 options).

**In both modes**: Present as plain text and STOP. Wait for the user to reply.

Parse the user's reply:
- Single number → that domain only
- Comma-separated numbers (e.g., "1,3,5") → those domains
- "a" or "all" → all listed project domains
- Domain names (e.g., "crew, jam") → those domains directly

Echo back: "You selected: **{domain list}**."

### 3. Confirm

Accept only the domain names listed under Project Scope. Show the project scope, selected domains and paths. If shared config was explicitly requested, show its path and account-wide effect. Stop on ambiguous or empty selections. `--force` skips only the following prompt. Do not pass it to the script.

Present a confirmation:

```
This will permanently clear {selected domains} in {named projects or explicit shared configuration scope}.

1. Yes, clear selected data
2. Cancel

Please reply with 1 or 2.
```

STOP and wait. If the user cancels, say "Reset cancelled." and stop.

### 4. Execute Reset

Use a nonempty space-separated allowlist of the selected domain names, with all `--keep` exclusions already removed. The script’s `--all` includes shared config, so use `--only` even for “all”.

```bash
wicked-garden run scripts/_run.py scripts/reset.py --confirm --only {selected_domains_space_separated} --json
```

Append `--all-projects` only for an explicit request covering every project. List projects again before using it. If the list changed, stop and show the new scope first. A shared config reset alone uses `--only config` without `--all-projects`.

### 5. Report Results

Report `cleared`, `skipped` and `errors` from the JSON. With `--all-projects` report each entry in `projects` separately. A missing domain may be absent from both `cleared` and `skipped`.

```
## Reset complete

Cleared: crew, jam
Skipped: config, mem, search, delivery
Errors: none

If shared config was cleared, run the wicked-garden-core setup action to reconfigure.
```

If there were errors, show them and suggest manual cleanup.
