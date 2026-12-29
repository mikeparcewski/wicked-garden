---
name: wicked-garden-engineering-patch
description: |
  Language-agnostic code generation and change propagation. Use this skill when
  adding fields to entities, renaming symbols across files, or propagating changes
  that affect multiple files. Use when: "add field", "add a field to this entity",
  "rename everywhere", "rename this field across the codebase", "remove this
  field and all its usages", "propagate change", "generate migration",
  "update all references", "apply saved patches", "show what a change would
  affect" (patch-plan propagation preview), "create a new language generator
  for wicked-patch". Replaces the former /wicked-garden:engineering:
  {add-field,rename,remove,apply,patch-plan,new-generator} commands.

  This is the CODE MUTATION counterpart to wicked-garden-search (which is read-only).
metadata:
  role: module
  phases: "design,build"
  archetypes: "*"
---

# wicked-patch

Generate and propagate code changes across your entire codebase using the symbol graph.

For a local graph, build the symbol database below before running a preview or generating patches.

```bash
wicked-garden run scripts/engineering/patch/patch.py --db .wicked/patch-symbols.db <sub-action> [args]
```

The local examples use this database. On a brokered seat omit `--db` as described below.
`apply` and `generators` need no database. `new-generator` is an authoring guide.

The propagation diagram, quick-start recipes, per-action examples, the sample
`PROPAGATION PLAN` / `GENERATED PATCHES` output, the patches-file JSON schema,
and the language/type/SQL-dialect reference tables live in
[refs/output-samples.md](refs/output-samples.md).

## Runtime
Script-backed steps use the `wicked-garden` launcher: `wicked-garden run <plugin-root-relative path, e.g. scripts/…> [args]`. It is on PATH after `npm i -g wicked-garden`; otherwise use `npx wicked-garden run …`; inside a wicked-crew run it is `"$WICKED_GARDEN_ROOT/scripts/wicked-garden"`.
If none of these is available, or Python 3 is missing, skip the script-backed step, say so, and follow the manual alternative where one is given next to it — never invent the script's output.
Relative paths in this skill are relative to the directory that contains this SKILL.md.

## Sub-actions

| Sub-action | Purpose |
|------------|---------|
| `patch-plan` | Show what would be affected — propagation preview, no patches |
| `add-field` | Add field with propagation |
| `rename` | Rename across all usages |
| `remove` | Remove field everywhere (DELETES code — see warning) |
| `apply` | Apply saved patches from a JSON file |
| `new-generator` | Author a new language generator ([refs/new-generator.md](refs/new-generator.md)) |

## patch-plan — propagation preview

Show what would be affected by a change without generating patches. **Distinct
from the engineering domain skill's `plan` action** (a human implementation plan
with risks and tests) — `patch-plan` is the impact preview for mechanical patches.
The CLI subcommand is `plan`.

**Arguments**: `symbol_id` (required — symbol to analyze); `--change`
(`add_field` | `rename_field` | `remove_field` | `modify_field`); `--depth`
(max traversal depth, default 5); `--json` (append a JSON summary after the text plan).

```bash
wicked-garden run scripts/engineering/patch/patch.py --db .wicked/patch-symbols.db plan "<symbol_id>" --change "<change_type>" [--json]
```

See [refs/output-samples.md](refs/output-samples.md) for examples and the sample `PROPAGATION PLAN` output.

## add-field — add a field and propagate

Add a field to an entity/class and propagate to all affected files.

**Arguments**: `symbol_id` (required — e.g. `path/Entity.java::EntityName`);
`--name` (required — field name); `--type` (required — String, Integer, Boolean,
Date, etc.); `--column` (database column name, defaults to SNAKE_CASE of name);
`--label` (UI label for form fields); `--required` (mark field non-nullable);
`--output`/`-o` (save patches to JSON file); `--apply` (apply patches
immediately); `--verbose`/`-v` (show full diffs).

```bash
wicked-garden run scripts/engineering/patch/patch.py --db .wicked/patch-symbols.db add-field "<symbol_id>" \
  --name "<name>" \
  --type "<type>" \
  [--column "<column>"] \
  [--required] \
  [--verbose]
```

See [refs/output-samples.md](refs/output-samples.md) for examples, a JPA entity walkthrough (generated Java/SQL), and the `GENERATED PATCHES` output.

## rename — rename a field/symbol across all usages

**Arguments**: `symbol_id` (required); `--old` (required — current field name);
`--new` (required — new field name); `--output`/`-o` (save patches to file);
`--apply` (apply patches immediately); `--verbose`/`-v` (show full diffs).

```bash
wicked-garden run scripts/engineering/patch/patch.py --db .wicked/patch-symbols.db rename "<symbol_id>" --old "<old_name>" --new "<new_name>" [--verbose]
```

Rename uses stored relationships, not same-name type matches. It refuses uncovered reads in related files and warns about other matches; Python class/function edits stay in their resolved lexical scope. See [coverage limits](refs/output-samples.md). Generators can update:

- Field declarations
- Getter/setter method names
- Property references (`this.oldName` → `this.newName`)
- JSP EL expressions (`${entity.oldName}` → `${entity.newName}`)
- Form bindings (`path="oldName"` → `path="newName"`)
- TypeScript interfaces and type aliases
- SQL column names (generates ALTER TABLE RENAME COLUMN)
- Service layer references, and test files (with warning)

## remove — remove a field and all its usages

**Arguments**: `symbol_id` (required); `--field` (required — field name to
remove); `--output`/`-o` (save patches to file); `--apply` (apply patches
immediately); `--verbose`/`-v` (show full diffs).

```bash
wicked-garden run scripts/engineering/patch/patch.py --db .wicked/patch-symbols.db remove "<symbol_id>" --field "<field_name>" [--verbose]
```

### Warning

This operation DELETES code. Use an empty, permitted output directory outside the checkout.
Set `PATCH_OUT` to its path. The writer also replaces `manifest.json` beside the saved file.

```bash
# Generate and save patches
wicked-garden run scripts/engineering/patch/patch.py --db .wicked/patch-symbols.db remove SYMBOL --field foo -o "$PATCH_OUT/patches.json"

# Review
cat "$PATCH_OUT/patches.json"

# Apply when confident
wicked-garden run scripts/engineering/patch/patch.py apply "$PATCH_OUT/patches.json"
```

## apply — apply patches from a saved JSON file

**Arguments**: `patches_file` (required — path to patches JSON file);
`--dry-run` (load the JSON and show counts only. It skips the apply-time safety checks).

Each replaced range must still hold the text the patch was made from. If one does not (its file
changed there, or lines moved, since the patches were generated), apply refuses the whole set and
writes nothing: regenerate them. A change elsewhere in a file does not stop the apply.

```bash
wicked-garden run scripts/engineering/patch/patch.py apply "<patches_file>" [--dry-run]
```

See [refs/output-samples.md](refs/output-samples.md) for the save→review→dry-run→apply workflow and the patches-file JSON schema.

## new-generator — create a new language generator

Create a new language generator for wicked-patch with scaffolding, golden test
fixtures, and conformance validation. Arguments: `language` (required, e.g.
"scala", "swift", "elixir"); `framework` (optional ORM/framework, e.g. "Slick",
"CoreData", "Ecto"); `extensions` (optional file extensions, defaults to
lowercase language). Follow the full 7-step authoring workflow (generator
template with TYPE_MAP, `__init__.py` registration, golden fixture JSON,
`test_conformance.py` additions, run tests, report) in
[refs/new-generator.md](refs/new-generator.md).

## Language & type reference

Supported languages (`.java`, `.py`, `.ts`/`.js`, `.jsp`, `.sql`), the generic→
per-language type mappings, and SQL dialect support (PostgreSQL / Oracle / MySQL /
SQL Server, selected from metadata or detected in the SQL) are tabulated in
[refs/output-samples.md](refs/output-samples.md#language--type-reference).

## Building the symbol database (wicked-estate)

wicked-patch reads a `--db` translated from the wicked-estate code graph
(ADR 0005). Build the store, then translate it:

```bash
wicked-estate index . --db .codegraph/estate.db   # or reuse a crew-materialized store
wicked-garden run scripts/engineering/patch/estate_db.py \
  --estate-db .codegraph/estate.db --out .wicked/patch-symbols.db
```

**In a governed run** (a unit of a wicked-crew run; when unsure, assume so) the store is
handed to you — pass it as `--estate-db "$WICKED_ESTATE_DB"`; never run `wicked-estate index`
inside a run (the write CLI is denied there; the `wicked-garden-search` ladder applies).

`estate_db.py` auto-discovers the store (`$WICKED_ESTATE_DB`, then
`.codegraph/estate.db`, then `.wicked-estate/graph.db`); pass the resulting
`--db .wicked/patch-symbols.db` to the patch sub-actions. Symbol ids keep the
patch-native `file::Name` scheme (e.g. `src/app.py::Order`).

**On a container seat** (`WICKED_ESTATE_BROKER` set) `estate_db.py` exits 3: there is no graph
to translate. Run `plan`, `add-field`, `rename` and `remove` WITHOUT `--db`, from the repo root
on a clean tree, with the target's full path (`src/app.py::Order`) and patches saved outside the
tree (`-o` with a path outside the repo): each reads exactly its own scope through crew's broker (estate's
`ExportScope`), checked against HEAD. A stale, re-indexing, incomplete, too large or redacted scope
prints the reason, exits 3 and generates nothing: then do the change by hand (list the sites with
the call below). `apply` needs no `--db`. Never ask for the graph to
be mounted or run `wicked-estate index` inside a run.

```bash
wicked-garden run scripts/_estate_client.py --readonly call '{"tool":"BlastRadius","arguments":{"symbol":"<name>"}}'
```

## Safety Features

- **Dry-run by default**: Shows patches without applying
- **Confirmation prompt**: Asks before applying
- **Patch files**: Save for review before applying
- **Warnings**: Highlights test files and unsupported types
- **Reversible**: Use git to undo

## CLI Reference

```bash
wicked-garden run scripts/engineering/patch/patch.py --help
wicked-garden run scripts/engineering/patch/patch.py generators  # List supported languages
```
