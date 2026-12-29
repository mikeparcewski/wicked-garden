# Share your own skill pack

Start with one procedure your team uses often. Decide what the agent should
do, what it should check and where it needs a person. The example below
gives Claude Code a procedure for changing a database schema. You can check
the pack locally before you install it.

[First pack](#your-first-pack) · [Worker roles](#add-a-specialist) ·
[Editors](#spec-2-editors-and-blocks) · [Registration](#install-and-register)

## Your first pack

In an empty working directory, create these two files under the paths
shown. The directory name of the skill matches its `name` in frontmatter.

**`acme-db-pack/wicked-pack.json`**

```json
{
  "spec": 1,
  "name": "acme-db",
  "vendor": "acme",
  "version": "0.1.0",
  "description": "How we roll out a schema change.",
  "skills_dir": "skills",
  "domains": [{ "name": "db" }]
}
```

**`acme-db-pack/skills/acme-db/SKILL.md`**

```markdown
---
name: acme-db
metadata:
  role: router
description: |
  How we roll out a schema change.
  Use when: "add a column", "rename a column", "drop a table".
---

# Schema changes

1. Add the new column. Keep the old one.
2. Write to both. Fill the old rows in batches.
3. Move the readers. Wait one release.
4. Ask the owner of each report. Only then drop the old column.

Never do two of these in one release.
```

Run the checker from the directory containing `acme-db-pack`.

```sh
npx wicked-garden pack check ./acme-db-pack
```

A successful check means the files fit the pack format. Read the procedure
and any shell commands before installing. For this sample, ask the agent
to describe a change to a test schema and wait before editing. A written
step asking for approval relies on the person and agent following it.
Enforce required approvals separately in the job or repository.

## Add a specialist

The complete examples under `tests/fixtures/` need a [Garden source checkout](https://github.com/mikeparcewski/wicked-garden).

For a larger pack, give each domain one entry skill (a router) and
optionally add workers. The [manifest schema](../schemas/wicked-pack.schema.json)
describes the fields. The [SEO fixture](../tests/fixtures/packs/acme-seo/)
shows a complete older pack with two workers.

```text
acme-seo-pack/
├── wicked-pack.json
└── skills/
    ├── acme-seo/SKILL.md
    ├── acme-seo-keyword-analyst/SKILL.md
    └── acme-seo-content-auditor/
        ├── SKILL.md
        └── refs/
```

- Name each router `{vendor}-{domain}` and set `metadata.role: router`.
  Give each worker the name `{vendor}-{domain}-{role}` and set
  `metadata.role: worker`. An older pack can use legacy role hints.
  Use the [portable format](cross-cli-skill-format.md) for new work.
- Match each skill directory to its frontmatter name. Use lowercase
  letters, digits and hyphens, up to 64 characters. The `wicked-` prefix
  is reserved.
- Keep router and module files within the pack checker’s 200-line limit.
  Worker and floor roles are exempt from that particular rule. Descriptions
  over 120 words and reference files over 350 lines trigger warnings.
- Where two skills have overlapping names or duties, explain when to use
  each. The checker looks for reciprocal references in `NOT THIS WHEN`
  blocks.
- A worker definition helps Garden find a specialist. It cannot create a
  separate process or grant tool permissions on its own. Confirm what the
  agent host and workflow actually provide.

### A larger manifest

```json
{
  "spec": 1,
  "name": "acme-seo",
  "vendor": "acme",
  "version": "0.1.0",
  "description": "ACME's SEO domain pack.",
  "skills_dir": "skills",
  "domains": [
    {
      "name": "seo",
      "specialist": {
        "role": "seo-engineering",
        "description": "SEO specialist for keyword strategy and audits.",
        "enhances": ["design", "build", "review"]
      },
      "produces": [
        { "archetype": "review", "produces": ["seo-audit"], "gate": "vault" }
      ]
    }
  ],
  "peers": { "wicked-garden": ">=12.0.0", "wicked-vault": ">=0.8.0" },
  "provenance": { "source": "https://github.com/acme/acme-seo-pack", "publisher": "acme" }
}
```

## Spec 2 editors and blocks

Manifest `spec: 2` keeps every spec-1 field and adds two arrays. A spec-1 pack stays valid as it is.

- `editors[]`: artifact editors the pack ships. Each one is **one self-contained HTML file** inside the
  pack (`entry`), pinned by its `sha256`, with an `id`, a plain-words `title`, its own `version`, the
  `protocol` versions it speaks, the artifact `kinds` it opens, the `sizes` it supports (`inline` is
  required), and the `permissions` it asks for, each with a `why` shown at install. An optional
  `limits.bundleBytes` may only be lower than the host's cap (5 MiB). With `editors` present, `domains`
  is optional: an editor-only pack ships no skills.
- `blocks[]`: the block that **produces** the pack's kind: an `id`, a `label`, a `preset` JSON file
  inside the pack, the `produces_kind`, and the pack `skills` it uses (approved together at install).

`wicked` and `wicked-*` editor and block ids are refused in every pack: first-party editors ship inside
wicked-studio and first-party blocks are core presets. Example (garden's own spec-2 fixture):
[`tests/fixtures/packs/acme-terms/`](../tests/fixtures/packs/acme-terms/).

### Author an editor: the terms checker

[`acme-terms`](../tests/fixtures/packs/acme-terms/) is a complete example: a terms-check domain with
both its router and checker skills, a block that produces a document, and an editor for `document`
and `rfp-response` artifacts. Its editor reads the content, lists banned-term hits, contributes checks,
and points at the sentence you select. **Replace everywhere** replaces the terms in one saved version.
The sample keeps its skills and block so authors can see how these parts fit together.

Start in a new directory with the same scaffold used to build the sample:

```bash
wicked-garden run scripts/editor/scaffold.py --vendor acme --id acme-terms --title "Terms checker" --kinds document,rfp-response --permissions artifact.read,selection.chip,artifact.write,checks.contribute --out ./terms-editor
```

This writes `wicked-pack.json`, `editors/acme-terms/index.html`, and a README. The scaffold speaks
`wicked.editor/2` and `/1` to an older host. It supplies the handshake, MessagePort request/reply
handling, ping, size changes, theme, key forwarding and typing behavior. Keep that plumbing; replace
the viewer's `render()` and the sections marked `YOUR EDITOR`. Keep the manifest's `surfaces` and the
entry's `SURFACES` declaration in agreement when changing the card, options or full-screen UI.

In the sample's [entry](../tests/fixtures/packs/acme-terms/editors/acme-terms/index.html), follow the
read, render, point and save paths:

1. Request `artifact.read` after the handshake and retain the returned content and version. Render the
   document text as well as the hits so a document with no banned terms still shows what it opened.
   Use DOM nodes and `textContent` for artifact text; parsing HTML must not execute its scripts.
2. Find the banned terms and send `checks.contribute` for the hits. Build the list from the content
   the host supplied, with anchors back to its sentences.
3. With `selection.chip` granted, send `selection.set` with the selected sentence's anchor. The host
   turns that selection into a composer chip; the permission is named `selection.chip`.
4. Mark the **Replace everywhere** button `data-wicked-save` so conformance can exercise the actual
   save control. Its `addEventListener` handler builds the replacement content and makes one
   `version.write` request against the read version, using the `artifact.write` permission. One click
   saves one version; the control is disabled when there are no terms to replace. Keep typing
   separate from this action, and report a refused save visibly.

#### The policy crew serves

The entry is one self-contained HTML file with inline style and script. Crew inserts its WebRTC guard
prelude into each executable inline script and serves a third-party editor with a `script-src` that
contains exactly the hashes of those prefixed scripts. A second, inline-only policy prevents loading
an external script even when it has a matching integrity hash. Both policies apply together. Crew
refuses more than 200 inline scripts; this sample uses **one**.

Use `addEventListener` for controls. Inline `on*` event handlers, `javascript:` URLs, script text built
at run time, `eval` and `new Function` cannot run under this policy. Keep all executable script text in
the shipped entry. The frame has `connect-src 'none'`, `frame-src 'none'`, `child-src 'none'`, no workers,
no form submissions and no base URL changes. It cannot load a child frame from a URL or contact the
network. Images in the editor must use `data:` or `blob:`; fonts must use `data:`. Pack check also
refuses outside script, stylesheet and frame references. Request host operations over the granted
MessagePort API.

Garden's conformance runner serves the candidate exactly this way (the prelude, the hash-only and inline-only
script policies, no URL frames and the 200-script limit). Check the installed editor against the host and grants you plan to use.
Any script the browser refuses in the editor's frame, or in a document inside it, fails case `9-liveness`
(`r1-handshake` for a run plugin). Cases 10 and 11 measure focus and animation from an isolated world, so an
editor cannot answer them by replacing DOM functions.

#### Describe the editor's card

Each `editors[]` entry can declare a one-line `description` and a `visuals` object. The sample uses:

```json
{
  "description": "Find banned terms, point at their sentences, and replace them in one saved version.",
  "visuals": {
    "icon": "editors/acme-terms/icon.svg",
    "color": "#224a5e"
  }
}
```

| Field | Authoring rule |
|---|---|
| `description` | A string; whitespace is collapsed to one line. Keep that line at most 160 characters. |
| `visuals.icon` | A pack-relative `.svg`, `.png` or `.webp` image, at most 16 KiB. |
| `visuals.color` | A six-digit hex color such as `#224a5e`. |
| `visuals.preview` | A pack-relative image filename, or an object with `light` and/or `dark` filenames; each image is at most 200 KiB. |
| `visuals.live` | A boolean; `true` allows a live preview. |

Image names match `^[A-Za-z0-9][A-Za-z0-9._/-]{0,120}$`, contain no `..` segment, and resolve inside
the pack root. Every directory on the way and the image itself must be a real entry, never a symlink;
the file's content must match its extension. Paths are relative to the manifest, so keep them unchanged
when copying an editor into another pack. These fields are cosmetic: malformed values produce warning
`PK089` and the pack still passes. Valid fields remain usable when another cosmetic field is bad.
Garden stages accepted image files with the entry. Confirm that your installed versions of Studio and Crew display the optional fields.

#### Pin, check, and run conformance

After every entry edit, update its pinned hash, then check the pack and exercise it in Chromium:

```bash
wicked-garden run scripts/editor/pin.py ./terms-editor
npx wicked-garden pack check ./terms-editor --json
wicked-garden run scripts/editor/conformance.py --pack ./terms-editor --studio-dist /path/to/wicked-studio/dist --json
```

The conformance runner needs Python Playwright, its Chromium browser, and a built wicked-studio dist
containing the conformance host page. The `--studio-dist` route runs against that local build. An
existing crew host can instead be selected with `--host-url <crew-origin>`. A missing browser is a
failure, never a passing report. Inspect every case, including the save, content display, keyboard,
theme and surface checks. Re-run pin, pack check and conformance after changing the entry; the saved
hash names its exact bytes and grants are tied to that build.

To verify the checked-in sample, use the same commands with
`tests/fixtures/packs/acme-terms` as the pack directory. Pack check should report no warnings.

#### Install the whole pack: editor, skills and block

A pack that also ships skills or blocks installs through one consent. The plan
(`--dry-run`) lists:
- the editor's permissions;
- every skill, with the name crew adds it as (`wicked-garden-<skill dir>`, so a worker invokes it as
  `wicked-garden:<skill dir>`);
- every block, with its preset's phases.

The approved install stages the skills tree and each block’s preset beside the editor. It sends
Crew the approved skill and block lists. Read the install result to see which parts succeeded. A block preset's `phases` must be catalog phases (the sample uses `critique`); crew refuses
any other phase and names the options. A skill or preset file edited after the plan refuses the
approved install, so the operator is asked again.

For both manual examples below, run on the Crew host and set
`WICKED_CREW_URL` to that service’s origin before previewing. The manual
installer sends no personal Crew token. If Crew requires sign-in, these
commands can preview a plan but cannot register the editor. The governed
`editor-plugin` workflow asks you to approve its own pack before installing it.

```bash
wicked-garden run scripts/editor/install.py --dir tests/fixtures/packs/acme-terms --crew-url "$WICKED_CREW_URL" --dry-run
wicked-garden run scripts/editor/install.py --dir tests/fixtures/packs/acme-terms --crew-url "$WICKED_CREW_URL" \
  --target "$APPROVED_CHOICE_ID" --json
```

For a pack with skills or blocks, review the plan first and set
`APPROVED_CHOICE_ID` to the selected `choices[].id` before the second
command. The identifier binds approval to the files you reviewed. If a
file changes, request and review a fresh plan.

This needs a version of Crew that supports approval for skills and blocks.
If the server returns HTTP 501 with `pack_ships_skills_or_blocks`, install
the editor on its own as described below.

#### Install the editor-only pack

The scaffolded `terms-editor` directory above is already editor-only. To install the sample's editor
by itself, copy its `editors/` directory (including `icon.svg`) into a new pack, and use a manifest
containing its editor declaration and pack identity without `domains`, `skills_dir` or `blocks`.
For example, run this Python from the garden checkout:

```python
import json
from pathlib import Path
import shutil

source = Path("tests/fixtures/packs/acme-terms")
target = Path("acme-terms-editor")
target.mkdir()  # Refuse to overwrite an existing pack.
shutil.copytree(source / "editors", target / "editors")
manifest = json.loads((source / "wicked-pack.json").read_text(encoding="utf-8"))
editor_only = {key: manifest[key] for key in ("spec", "name", "vendor", "version", "description", "editors")}
editor_only["name"] = "acme-terms-editor"
(target / "wicked-pack.json").write_text(json.dumps(editor_only, indent=2) + "\n", encoding="utf-8")
```

Run pack check and conformance on that copy, then inspect the install plan and install it into your
chosen existing crew host:

```bash
wicked-garden run scripts/editor/install.py --dir ./acme-terms-editor --crew-url "$WICKED_CREW_URL" --dry-run
wicked-garden run scripts/editor/install.py --dir ./acme-terms-editor --crew-url "$WICKED_CREW_URL" --json
```

The installer stages the manifest, entry, accepted declared images, the skills tree and block presets
(when the pack has them) and README when present under
`<root>/<name>/current/`, where the root is `--install-root`, else `$WICKED_EDITOR_INSTALL_ROOT`, else
`$WICKED_HOME/editors`, else `~/.wicked/editors`. Crew re-runs pack check and conformance against the staged copy
before recording the editor; a refusal restores the previous installation. `--target daemon-off`
installs it disabled. Manage the editor on Studio’s **Plugins** page. For a governed build,
choose **Create a plugin** on that page. The `editor-plugin` workflow presents its install
request, and the approved install step applies the plan.

## Check the install result

Read `outcome` and the installed entries in the
[editor installer](../scripts/editor/install.py#L34) response. Exit 1 can
mean that the server refused the install, that some parts succeeded, or
that the client never received an answer.

- On a refusal, the installer restores the previous confirmed copy when
  available.
- `partial` means the editor is installed and there is more to resolve,
  such as skills that were not published. Read the error, fix the cause
  and retry.
- `unknown` means the request may still finish. Check the registry before
  assuming that nothing changed. The installer keeps the staged copy and
  any previously confirmed version for recovery.
- A grant error can leave the editor usable while requiring a later prompt.
  Verify the effective grants in the host.

## Install and register

For an ordinary skill pack, run these commands only after reviewing the
source. The first command performs the local conformance check. The second
acquires the pack, checks it, installs the skills and registers it. The last
two commands show what Garden can discover and whether peer versions meet
declared requirements.

```sh
npx wicked-garden pack check ./acme-db-pack --json
npx wicked-installer pack add ./acme-db-pack
npx wicked-garden pack list --json
npx wicked-garden pack floors
```

The standard installer copies ordinary pack skills into the active Claude
Code configuration folders. A pack supplied as a native Claude Code plugin
uses its own loading path. The basic pack installer does not place these
skills in every host that supports Garden. A Studio editor with approved
skills uses the separate Crew process described above.

For an existing local folder, `npx wicked-garden pack register ./acme-db-pack`
adds a registry record. A normal registration runs conformance before
writing the record. `npx wicked-garden pack unregister acme-db` removes the
record. To remove a pack installed through the installer, use
`npx wicked-installer pack remove acme-db`. Check for other discovery
paths if the pack still appears.

### Discovery, routing and trust

The [registry](../scripts/_pack_registry.py#L250) considers these paths in order.

1. `WICKED_PACK_PATH`, a platform-separated list of roots or directories of packs.
2. The registration file at `~/.something-wicked/wicked-garden/packs/registered.json`,
   or the file named by `WICKED_PACK_REGISTRY`.
3. Applicable directories under `~/.claude/plugins/` and the marketplace cache.
4. Child packs of the current project’s `.wicked/packs/` directory.

Discovery reads a manifest. It does not perform every conformance check or
load a skill into an agent. The [specialist resolver](../scripts/crew/specialist_resolver.py)
looks up built-in workers first. Registered packs can contribute workers and
their declared evidence requirements to the catalog. Those requirements
are **not automatically attached** to a plan. Configure the checks your
workflow should run and confirm the result in the job.

The [pack checker](../scripts/pack/check.py) exits 0 for a conforming pack,
including one with warnings, and 1 on errors. It checks naming, roles,
declared contracts, version syntax and editor files. A forced registration
can bypass that check. Peer version findings are advisory. Registration
records hashes and declared provenance, which cannot authenticate a publisher.
Treat packs as dependencies that can instruct an agent to run commands.

[Sample pack tests](../tests/packs/test_e2e_toy_pack.py) ·
[Registration tests](../tests/packs/test_pack_registry.py) ·
[What’s tested, and the limits](whats-tested.md#packs-and-tool-servers)
