---
name: wicked-garden-editor-scaffold
description: |
  Build an artifact editor plugin or a third-party run plugin ("phase plugin") for
  wicked-studio: scaffold a wicked-pack.json spec-2 pack with one self-contained HTML
  entry speaking wicked.editor/2 (/1 to older hosts) or wicked.editor/3 (run plugins:
  observe topics and run.details panels), ask only for the permissions or observe topics
  it needs, re-pin its hash, run the conformance cases in headless Chromium against
  studio's own plugin host, then install it into a wicked-crew daemon's editors.

  Use when: "build an editor plugin", "make a custom editor", "an editor for
  this artifact kind", "build a phase plugin", "build a run plugin", "scaffold an editor",
  "check my editor plugin", "run the editor conformance", "install this editor plugin",
  studio Settings → Developer → "Create an editor plugin", `/plugin phase`, or a phase
  of the `editor-plugin` workflow. NOT for granting an editor's permissions
  (studio Settings does that) or for editing a document (studio's built-in
  editors do that).
metadata:
  role: router
  phases: "*"
  archetypes: "build"
---

# Editor scaffold

Scaffold → write the editor → pin → conformance → install. The editor you build runs in
studio's **plugin host** (DES-EDITOR-PLUGINS-001, DES-EDITOR-PLUGIN-CONTRACT-001): sandboxed frames with no network and no
same-origin access, one MessagePort, and every request checked against the grants the operator
allowed. The editor never learns a URL, an id or a path, and it can never send, approve, launch,
deliver or remember anything; those stay host actions behind a human click.

## Runtime
Script-backed steps use the `wicked-garden` launcher: `wicked-garden run <plugin-root-relative path, e.g. scripts/…> [args]`. It is on PATH after `npm i -g wicked-garden`; otherwise use `npx wicked-garden run …`; inside a wicked-crew run it is `"$WICKED_GARDEN_ROOT/scripts/wicked-garden"`.
If none of these is available, or Python 3 is missing, skip the script-backed step, say so, and follow the manual alternative where one is given next to it — never invent the script's output.
Relative paths in this skill are relative to the directory that contains this SKILL.md.

## 1. Scaffold

```
wicked-garden run scripts/editor/scaffold.py --vendor <vendor> --id <vendor>-<name> --title "<plain words>" --kinds <kind[,kind]> [--permissions <id[,id]>] [--surfaces <file.json>] --out <dir>
wicked-garden run scripts/editor/scaffold.py --kind run-plugin --vendor <vendor> --id <vendor>-<name> --title "<plain words>" [--observe <topic[,topic]>] --out <dir>
```

- **The pack** is `wicked-pack.json` spec 2 with one `editors[]` entry (or, with `--kind run-plugin`,
  one `plugins[]` entry, `plugins/<id>/index.html`, and `samples/events.ndjson` — see `refs/run-plugin.md`), plus
  `editors/<id>/index.html` (the whole editor: ONE file, every script and style inline) and a
  README. `--out` may be a repo root or a subdirectory; every file it would write must be absent
  (it refuses naming the first collision and writes nothing).
- **Names**: the vendor and the id are kebab-case; the id starts with `<vendor>-`. `wicked` and
  `wicked-*` are reserved for the editors that ship inside studio and are refused in every pack.
- **Kinds** are the artifact kinds it opens (`^[a-z][a-z0-9-]{1,40}$`): `page`, `document`,
  `deck`, `demo-video`, `walkthrough`, `rfp-response`, `mcp-server` (an MCP inspector: see
  *Kind mcp-server*), or a kind of your own.
- **Surfaces** (protocol 2): the default declares an interactive card with a "Next part" action and
  the host's "Ask about it", an options panel with one plugin tab ("Parts") and one host-drawn
  controls tab ("View"), and full screen with Simple/Advanced. `--surfaces` takes your own
  declaration (checked by the same rules the host uses; see *Surfaces*). The scaffold writes the
  same JSON into the manifest and the entry's `plugin.ready`.
- **Permissions** default to `artifact.read,selection.chip,ui.fullscreen`. Ask for no more than the
  editor uses (see *Permissions*). `network.media` is refused: a pack editor has no network.
- It prints JSON with the pack path, the editor's sha256 and the next commands.
- **Manual alternative:** copy `assets/pack/` into `<dir>`, rename `editors/__EDITOR_ID__` to
  your id, replace `__EDITOR_ID__`, `__EDITOR_VERSION__`, `__EDITOR_TITLE__`, `__EDITOR_KINDS__`
  and `__EDITOR_SURFACES__` (the JSON declaration), delete `__PAGE_EDIT_CHECK__` before the
  README's *Install it* heading, and write `wicked-pack.json` by hand in the shape above, with
  `"protocol": [1, 2]` and the same `surfaces`.

## 2. Write the editor: the contract

The template's plumbing is what the conformance run checks; keep it and put your editor in
`render()` and the handlers marked YOUR EDITOR.

- **Handshake**: post ONE `plugin.ready {editor, version, protocol:[1,2], surfaces}` to `parent`
  (`surfaces` byte-for-byte the manifest's); take the first `host.hello` that carries a port; from
  then on every message rides that port. `host.hello.protocol` is what the host chose: speak 1 to
  an older host (sizes only), 2 to a new one (surfaces; see *Surfaces*).
- **Requests** (`{p:'wicked.editor', v:1, type, id, payload}`) get one reply `{re, ok, payload |
  error}`. `artifact.read` → `{version, content}` where `content` is `{type:'html', html}`,
  `{type:'demo', …}`, `{type:'walkthrough', view}` or `{type:'rfp', requirements, answers}`.
  Render content with `textContent` or `DOMParser` — never as live markup.
- **Writes** (`version.write {base, ops, summary}`) carry text and colours only: `{op:'text',
  anchor, value, before}`, `{op:'style', anchor, style:{background?, color?}}`, `{op:'remove',
  anchor}`. A `stale` or `head_moved` reply is shown to the user, never retried silently. An editor that asks
  `artifact.write` marks the control that saves an edit with `data-wicked-save` (conformance case 7 fills its
  empty text fields with valid values, presses the first visible marked control and expects exactly one version).
  Mark toggles that open folded fields with `data-wicked-reveal`: case 7 first clicks each visible one once.
- **Show what you open**: an editor opens an artifact to show it. Ask `artifact.read`, read on the handshake and
  render it (case 18 reads your frame and its visible nested frames, 3 deep and 16 frames at most; a protocol-2
  editor is judged on its full surface, else its card), and read again on `artifact.changed`.
- **Events you answer**: `host.ping` within 2 s; `host.size` (inline / pane / full — the same
  frame, never a reload or a re-read); `host.theme`; `artifact.changed` (re-read unless `by` is
  `this-editor`). Ignore any unknown `type`; a malformed message is dropped, never a crash.
- **Keys**: forward only `Escape`, `Mod+K`, the navigation chords `Alt+J/K/P/G/B/T/U` and `Alt+/`,
  and Tab at the edges, as `ui.key` (never `Alt+A`, `Alt+R`, `Alt+X` or `Alt+N`: the host drops a
  decision chord, and three drops tear the editor down);
  the FIRST printable key goes to the composer as ONE `ui.typed {grapheme}`; Backspace and
  Delete never remove anything. A key never approves, deletes or sends.
- **No network, no animation by default**, every control reachable by keyboard with a visible
  focus ring, `prefers-reduced-motion` honoured.
- After every edit of the entry, **re-pin** its hash (the host refuses a changed bundle, and a
  grant is keyed by that hash): `wicked-garden run scripts/editor/pin.py <dir>`. Then
  `wicked-garden run scripts/pack/check.py <dir>`.

## Surfaces (protocol 2)

The host draws the editor in up to three places from its `surfaces` declaration: the **card** in the
run's thread (host chrome, its declared actions as HOST buttons, Options, Full screen), the
**options** tabs in the host panel (plugin-rendered frames, or host-drawn controls whose values the
editor owns), and **full screen** (host header, Simple/Advanced, the chat drawer). The card and full
screen are one instance that morphs (`host.surface`): never reload. A host action (`host.action`)
carries no user activation. Labels are 1-24 plain characters and never use the host's decision
words (approve, accept, deliver, merge, send, launch, delete, remove, stop, deny, allow, grant,
install). The shape, every message and its reply, and the bounds are in `refs/surfaces.md`; read it
before you change the declaration.

For a Page editor, state exactly which fragments it supports. If it promises standard Studio Page
editing, follow the optional exported-Page check in the generated README. The host sample covers
a complete HTML document with an unmarked style. It cannot confirm named-theme fragment support.
Use only an operator-selected private fixture and keep it out of the pack and the report.

## 3. Conformance

```
wicked-garden run scripts/editor/conformance.py --pack <dir> [--host-url <crew URL> | --studio-dist <dir>] [--timeout <s>] --json
```

Runs each editor in headless Chromium inside studio's own conformance host page, proxied from
the daemon (`--host-url`, else `$WICKED_CREW_URL` — never a typed port) or served from a studio
`dist`. It serves the candidate's entry on the bundle route itself (hash-checked, no network) and
runs: 0 manifest (`pack check`), 1 handshake, 2 sizes, 3 no network, 4 permissions withdrawn,
5 typing never acts, 6 key forwarding, 7 an edit saved through your `data-wicked-save` control (first click each
visible `data-wicked-reveal` toggle once to open folded fields; one version; a
viewer that asks no `artifact.write` passes), 8 strict input, 9 liveness, 10 keyboard reach, 11 theme,
12 the pinned hash, 18 it shows what it is handed (it asks `artifact.read`, the page's text is visible in it, and it
reads again when another version lands); for a protocol-2 editor, 13 the surfaces the host renders are the manifest's,
14 the card (height, actions answered in 2 s), 15 each options tab mounted as its own options
instance, told its tab (and `host.tab` to the others and back; the controls' values),
16 full screen (no reload; each mode echoed in 2 s); for a protocol-1 editor, 17 cases 1-6 and 8-12 under the
protocol-2 host. Its report lists the gaps it cannot see (case 7 drives only your marked control,
your other edits are your own tests'; axe is not run; WebRTC is invisible to request interception). Each page load and
daemon read may take `--timeout` seconds (else `$WG_EDITOR_CONFORMANCE_TIMEOUT`, default 120): a slow
host never fails a correct editor, and the editor's own 3 s / 2 s deadlines never stretch (crew's install
reads the variable from the daemon's environment, inside its own overall cap). Exit 0 all
passed, 1 a case failed (named in the report), 3 no headless browser — **fail closed**: never
call an editor conformant without the run. **Manual alternative:** none; report the editor as
not verified.

**In a governed run the engine runs it on the host** (the editor-plugin workflow's `conformance` step,
`--engine`): jailed to the script's own loopback port, the host page from crew's studio dist, the
interpreter from crew's private Playwright venv. Its record (`[editor conformance record — unit N]`)
is what the review cites. A seat has no headless browser, so an in-seat run exits 3: that is not a
finding, and you never need to reproduce the engine's run.

## 4. Install (`install`)

```
wicked-garden run scripts/editor/install.py (--from-run | --dir <dir>) [--target <choice>] [--dry-run] [--crew-url <origin>] [--json]
wicked-garden run scripts/editor/install.py --uninstall <pack name> [--crew-url <origin>]
```

Idempotent by the pack's `name`: stage into `<root>/<name>/current/` (`$WICKED_EDITOR_INSTALL_ROOT`,
else `$WICKED_HOME/editors`, else `~/.wicked/editors`: a program-owned place; the copy it replaces is kept in `previous/`), then `POST /api/v1/editors` on the daemon,
which re-runs `pack check` **and the conformance run itself** before it records the editor in its
registry. A refusal rolls the staged copy back and exits 1, with nothing installed. An install crew finished only in part (its
`skillsError` or `withdrawn.error`: the editors are in, but the pack's skills or an update's withdrawals are
not) prints `"ok": false, "outcome": "partial"` with crew's reason and exits 1;
install the pack again once that is fixed. `--target daemon` (the default)
installs it on; `daemon-off` installs it turned off. `--dry-run` writes nothing and prints the
one JSON plan line the install's consent gate shows. Each choice id carries a digest of the planned
manifest. For packs with skills or blocks, review the plan and pass the approved `choices[].id` as
`--target`. If the pack changes after planning, plan and approve it again. After install the editor is listed in studio
**Settings → Developer → Editor plugins** and opens in the editor dev host.

## Permissions

| Permission | Lets the editor | Third-party default |
|---|---|---|
| `artifact.read` | read the artifact it opens | allowed |
| `selection.chip` | point at parts in the message box | allowed |
| `checks.contribute` | add its own notes (never a verdict) | allowed |
| `ui.fullscreen` | go full screen (the host's container) | allowed |
| `artifact.write` | change it, as versions you can undo | asks |
| `artifact.theme` | change its theme (protocol 2 `theme.set`), as versions you can undo | asks |
| `composer.draft` | suggest a message (the operator sends it) | asks |
| `checks.read`, `sources.read`, `media.read`, `artifact.export` | see checks, sources, media; download | asks |
| `mcp.session` | start and talk to the MCP servers you connect it to | granted only by its install consent |

The operator's grants are decided by steering (deny dominates) and keyed by
`editor:<id>@<version>#<sha256>/<permission>`: a new version or a changed entry asks again.
No rule allows `mcp.session`. The install plan says "This plugin can start and talk to MCP servers"
with the build's token, and approving the install writes that one token. It is never a write grant.

## Kind `mcp-server`

An MCP inspector: the host connects to the server and the editor sends `mcp.request {method, params?}`
(`tools/call` only from a click; 60 s) and renders the `mcp.state` and `mcp.log` events. A write
tool on a registered server answers `write_not_granted` (403) until a human enables it on the MCP
tools page. A server re-saved since the connect answers `server_changed` (409): reconnect. The full
contract (methods, errors, events, conformance) is in `refs/mcp-server.md`; read it before you build one.
A finished one ships with garden, made by this scaffold: `wicked-garden path packs/garden-mcp-inspector`
(install it with `install.py --dir` on that path).

## Kind `phase plugin` (run plugin, protocol 3)

When the brief says `Kind: phase plugin.` (or you are building a third-party run plugin for a job's
Details panel), read `refs/run-plugin.md` and follow it: scaffold with `--kind run-plugin`, declare
`plugins[]` (`protocol: [3]`, `inline: "run-thread"`, `observe: [{topic, why}]` matching `wicked.run.*`
per §C2, `panels: [{slot: "run.details", id, title, instances?, order, defaultOpen?, summary?}]`,
`samples: "samples/events.ndjson"`, no `permissions`), handle `host.hello.observe` and `events.batch`
rows `{id, topic, ...}` rendered as text only (never markup), optionally post `panel.summary`, and
pass the run-plugin conformance cases `r0-manifest`..`r5-hash-pinned` (reported under `plugins[]`).

## In a governed run

You are in one when a wicked-crew phase directive or the `wicked-garden-governed-worker`
skill was handed to you (`WICKED_RUN_ID` is set). Follow `wicked-garden-governed-worker`, and:

- **scope**: settle the editor's id and title, the kinds it opens, what it shows and lets the
  user do, the permissions that needs (each with its plain-words why), and the target directory
  (the root of a near-empty repo, or a subdirectory such as `editors-pack/` of an existing one).
  If the brief says `Kind: phase plugin.`: settle the plugin's `id`, `title`, `observe[]` topic
  patterns (`wicked.run.*`, each with its plain-words `why` shown in the install consent), and
  `panels[]` section in `run.details` (no `kinds` or `permissions`; see `refs/run-plugin.md`).
  Read `GET $WICKED_CREW_URL/api/v1/editors` and pick an id no installed editor or plugin holds.
- **design**: the contract table — each host → plugin message it handles, each plugin → host
  request it makes with the permission it needs, its surfaces declaration (card actions, options
  tabs, full-screen modes), its sizes, keys, theme and focus behaviour —
  checked against section 2 (and `refs/mcp-server.md` for kind `mcp-server`).
  If the brief says `Kind: phase plugin.`: design the protocol-3 contract (`plugin.ready`,
  `host.hello.observe`, `events.batch` row deduplication and text-only rendering, `panel.summary`,
  `host.ping`, `host.theme`, `plugins[]`, `observe[]`, `panels[]`, and `samples/events.ndjson`)
  against `refs/run-plugin.md`. Name every deviation.
- **build**: scaffold (section 1; if the brief says `Kind: phase plugin.`, use
  `scaffold.py --kind run-plugin` per `refs/run-plugin.md`), write the entry, re-pin and pass
  `pack check`. The engine runs the conformance cases on the host right after this step (section 3;
  `r0-manifest`..`r5-hash-pinned` for a phase plugin); a failed case comes back to you as a
  send-back naming the case. Fix it, re-pin, and pass `pack check` again.
- **test**: judge the engine's `[editor conformance record]` for the tree under review (every
  required case passed for every editor, or `r0-manifest`..`r5-hash-pinned` under `plugins[]` if
  the brief says `Kind: phase plugin.`; the tree is the one you review) and the entry's own
  behaviour. Do not run the harness in your seat; its absence there is not a finding.
- **security-review**: grants requested vs used (every permission the manifest asks for has a
  request in the code that needs it; or, if the brief says `Kind: phase plugin.`, every `observe[]`
  topic pattern is justified, no `permissions` key is present, and `events.batch` rows are rendered
  as text only, never markup), no network or outside reference, no message beyond the protocol.
- **install-plan / install**: Tool phases run `install.py --from-run --dry-run --json` (`--plan`;
  if the brief says `Kind: phase plugin.`, the plan lists `plugins: [{id, version, observe: [{topic, why}]}]`
  and the `EDITOR-GRANTS` topic tokens), the operator's consent gate offers its choices with their
  files, then `install.py --from-run --target <the approved choice>`. Do not install, register or
  serve the editor or plugin yourself. An exit 1 with `"outcome": "partial"` means the editors are
  installed and crew's `error` says what was not finished: report it, and do not uninstall.
