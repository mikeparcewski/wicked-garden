"""The recorder extension (lane c-rec-extend, R-B folds F1-F4): four source routes, the `attach` verb on approved fixtures,
and the `in: "content"` lint lifted for an attested scratch target. Node-only unit tests, no browser."""

from __future__ import annotations

import json
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from tests.demo.test_scratch_write_path import PRELUDE, DEMO, needs_node, _node as _scratch_node
from tests.demo.test_demo_record import _node as _plain_node, _story

SOURCE_ROUTES = ("test", "check", "ask", "query")


@needs_node
def test_the_four_source_routes_are_writes_only_on_a_verified_consented_scratch_daemon():
    got = _scratch_node("""
const { srv, origin } = await daemon('good');
const ok = policyFor(origin);
const unconsented = policyFor(origin, undefined, false);
const plain = demoPolicy({ appOrigin: origin, launchPath: '/', target: { kind: 'loopback_app', studio: true } });
const app = demoPolicy({ appOrigin: origin, launchPath: '/', target: { kind: 'crew_app', id: 'x' } });
await attestScratch(ok); await attestScratch(unconsented);
const d = (p, path, m = 'POST') => decide(p, { method: m, url: origin + path }).allow;
const out = {};
for (const r of ['test', 'check', 'ask', 'query']) out[r] = [d(ok, `/api/v1/sources/s/${r}`), d(unconsented, `/api/v1/sources/s/${r}`), d(plain, `/api/v1/sources/s/${r}`), d(app, `/api/v1/sources/s/${r}`)];
out.siblings = ['describe', 'profile', 'privileges', 'safety', 'test-call'].map((r) => d(ok, `/api/v1/sources/s/${r}`));
out.others = [d(ok, '/api/v1/sources/s/allow-writes', 'PUT'), d(ok, '/api/v1/sources/web/install'), d(ok, '/api/v1/mcp/servers'), d(ok, '/api/v1/mcp/servers/preview'), d(ok, '/api/v1/apps/produce'), d(ok, '/api/v1/sources/s/test', 'GET'), d(ok, '/api/v1/sources/s/test/x'), d(ok, '/api/v1/sources/%74est'), d(ok, '/api/v1/sources/s/../../auth/tokens')];
console.log(JSON.stringify(out));
srv.close();
""")
    for r in SOURCE_ROUTES:
        assert got[r] == [True, False, False, False], r
    assert got["siblings"] == [False] * 5
    # the sixth is a GET (a read: always allowed); the third and fourth are the REST fixture source's save and preview (taken on a
    # verified consented scratch daemon; crew checks the body); every other one is refused
    assert got["others"] == [False, False, True, True, False, True, False, False, False]


def test_noframe_lint_is_lifted_only_for_an_attested_scratch_target():
    out = json.loads(_plain_node("""
import { noFrameOf } from './demo-record.mjs';
const probe = { overall: 'PASS', recorded_view: 'page', frames: 0 };
const scratch = { target: { kind: 'loopback_app', studio: true, scratch: { id: 'x' } } };
const plain = { target: { kind: 'loopback_app', studio: true } };
console.log(JSON.stringify([noFrameOf(probe, scratch, true), noFrameOf(probe, scratch, false), noFrameOf(probe, scratch, undefined), noFrameOf(probe, plain, true), noFrameOf({ ...probe, frames: 2 }, plain, true), noFrameOf(null, plain, true)]));
""").strip().splitlines()[-1])
    assert out == [False, True, True, True, False, False]


NAV = "{ appOrigin: 'http://127.0.0.1:9300', launchPath: '/', scratch: %s, fixtures: %s }"


def _check(steps, scratch=True, fixtures=("people.csv",)):
    story, chapters = _story(steps)
    return json.loads(_plain_node(
        "import { checkStoryline } from './storyline-data.mjs';"
        f"const s = {json.dumps(story)}, c = {json.dumps(chapters)};"
        f"try {{ checkStoryline(s, c, {NAV % (json.dumps(scratch), json.dumps(list(fixtures)))}); console.log(JSON.stringify({{ ok: true }})); }}"
        "catch (e) { console.log(JSON.stringify({ code: e.code, where: e.where, msg: e.message })); }"
    ).strip().splitlines()[-1])


def test_attach_names_an_approved_fixture_on_a_scratch_target_and_nothing_else():
    good = {"attach": {"target": {"role": "button", "name": "Upload"}, "file": "people.csv"}}
    assert _check([good])["ok"]
    assert _check([good], scratch=False).get("code") == "storyline_refused"   # an ordinary target never attaches
    for bad in ("other.csv", "../people.csv", "/etc/passwd", "a/b.csv", "people.csv ", "", "x" * 65):
        got = _check([{"attach": {"target": {"role": "button", "name": "Upload"}, "file": bad}}])
        assert got.get("code") == "storyline_refused", (bad, got)
        assert got["where"].endswith(".attach.file"), got
    assert _check([{"attach": {"target": {"role": "button", "name": "Upload"}, "file": "people.csv", "path": "/etc/passwd"}}]).get("code") == "storyline_refused"
    assert _check([{"attach": {"target": {"role": "button", "name": "Upload"}, "file": "people.csv"}, "optional": True}]).get("code") == "storyline_refused"
    assert _check([good], fixtures=()).get("code") == "storyline_refused"      # none approved


def _fixture_run(body: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="fx-"))
    try:
        (tmp / "fixtures").mkdir()
        out = subprocess.run(["node", "--input-type=module", "-e",
                              "import fs from 'node:fs'; import crypto from 'node:crypto'; import { readFixture, checkedFixtures } from './fixtures.mjs';\n"
                              f"const root = {json.dumps(str(tmp))};\n" + body],
                             cwd=DEMO, capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout.strip().splitlines()[-1])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@needs_node
def test_a_fixture_is_read_once_and_must_hash_to_what_crew_wrote_in_launch_json():
    got = _fixture_run("""
const bytes = Buffer.from('name,age\\nAna,16\\n');
fs.writeFileSync(root + '/fixtures/people.csv', bytes);
const list = [{ name: 'people.csv', sha256: crypto.createHash('sha256').update(bytes).digest('hex'), bytes: bytes.length }];
const run = (l, n) => { try { const r = readFixture(root, l, n); return { ok: true, same: r.buffer.equals(bytes), isBuffer: Buffer.isBuffer(r.buffer) }; } catch (e) { return { code: e.code }; } };
const out = { good: run(list, 'people.csv'), unlisted: run(list, 'other.csv'), dots: run(list, '../people.csv'), empty: run([], 'people.csv'), badList: run([{ name: 'people.csv', sha256: 'zz', bytes: 3 }], 'people.csv') };
fs.writeFileSync(root + '/fixtures/people.csv', 'name,age\\nEve,99\\n');          // same size, different bytes
out.swapped = run(list, 'people.csv');
fs.writeFileSync(root + '/fixtures/people.csv', 'x');                                // different size
out.resized = run(list, 'people.csv');
fs.rmSync(root + '/fixtures/people.csv'); fs.writeFileSync(root + '/real.csv', bytes); fs.symlinkSync(root + '/real.csv', root + '/fixtures/people.csv');
out.symlink = run(list, 'people.csv');
out.checked = checkedFixtures([...list, { name: '../x', sha256: list[0].sha256, bytes: 1 }, { name: 'people.csv', sha256: list[0].sha256, bytes: 1 }, 'junk']).length;
console.log(JSON.stringify(out));
""")
    assert got["good"] == {"ok": True, "same": True, "isBuffer": True}
    assert got["unlisted"] == {"code": "fixture_unlisted"} and got["dots"] == {"code": "fixture_unlisted"} and got["empty"] == {"code": "fixture_unlisted"}
    assert got["badList"] == {"code": "fixture_unlisted"}
    assert got["swapped"] == {"code": "fixture_changed"} and got["resized"] == {"code": "fixture_changed"} and got["symlink"] == {"code": "fixture_changed"}
    assert got["checked"] == 1


@needs_node
def test_stage_attach_hands_the_page_bytes_never_a_path_and_only_on_a_proven_scratch_daemon():
    got = json.loads(_plain_node("""
import { Stage } from './stage.mjs';
const calls = [];
const chooser = { setFiles: async (f) => calls.push({ files: f }) };
const page = { waitForEvent: async () => chooser };
const loc = { first: () => ({ click: async () => {} }) };
const mk = (gate, fixtureOf) => {
  const s = Object.create(Stage.prototype);
  Object.assign(s, { policy: { gate, fixtureOf }, page, diagnostics: {}, now: () => 1 });
  s.reveal = async () => {}; s.moveTo = async () => ({ x: 1, y: 1 }); s.stage = async () => {};
  return s;
};
const fx = (n) => ({ name: n, sha256: 'ab', buffer: Buffer.from('hi') });
const run = async (s) => { try { await s.attach(loc, 'people.csv'); return 'ok'; } catch (e) { return String(e.message).slice(0, 40); } };
const out = {
  none: await run(mk(null, fx)), unverified: await run(mk({ verified: false, consented: true }, fx)), unconsented: await run(mk({ verified: true, consented: false }, fx)),
  nofixtures: await run(mk({ verified: true, consented: true }, undefined)),
};
const s = mk({ verified: true, consented: true }, fx);
out.good = await run(s);
const f = calls[0]?.files;
out.shape = f ? { keys: Object.keys(f).sort(), isBuffer: Buffer.isBuffer(f.buffer), type: typeof f } : null;
out.logged = s.diagnostics.attached?.map((a) => a.name);
console.log(JSON.stringify(out));
""").strip().splitlines()[-1])
    for k in ("none", "unverified", "unconsented", "nofixtures"):
        assert got[k].startswith("attach: only"), (k, got[k])
    assert got["good"] == "ok"
    assert got["shape"] == {"keys": ["buffer", "mimeType", "name"], "isBuffer": True, "type": "object"}
    assert got["logged"] == ["people.csv"]


def test_the_routes_digest_in_the_generated_list_is_the_digest_of_its_entries():
    """scratch-routes.mjs carries ROUTES-SHA256 (crew pins the same value): recompute it from the entries so drift fails here too."""
    import hashlib
    import re
    text = (DEMO / "scratch-routes.mjs").read_text()
    pinned = re.search(r"ROUTES-SHA256 ([0-9a-f]{64})", text).group(1)
    entries = re.findall(r'^  \["([A-Z]+)", /(.*)/\],$', text, re.M)
    assert len(entries) >= 100
    # The generator hashes `METHOD <python regex>`; the .mjs file writes the same regex with each `/` escaped.
    digest = hashlib.sha256("\n".join(f"{m} {r.replace(chr(92) + '/', '/')}" for m, r in entries).encode()).hexdigest()
    assert digest == pinned
    assert pinned == "ef016419336f34cdc24cc50d94ad51300b1ef7d011e65443c57479f9d9308f65"


@needs_node
def test_a_scratch_target_reads_env_into_a_frozen_policy_that_carries_fixtureof():
    """garden#1730 regression: readEnv assigned `policy.fixtureOf` on demoPolicy's frozen object, so every scratch take died
    at the probe ("object is not extensible"). The real demoPolicy and readEnv, a real fixture file, no stubs."""
    root = Path(tempfile.mkdtemp())
    try:
        (root / "fixtures").mkdir()
        data = b"a,b\n1,2\n"
        (root / "fixtures" / "people.csv").write_bytes(data)
        sha = hashlib.sha256(data).hexdigest()
        got = (_scratch_node(f"""
import {{ readEnv }} from './demo-record.mjs';
const target = {{ kind: 'loopback_app', studio: true, scratch: {{ id: ID, pub: pubOf(kp), consent: {{ actor: 'p', at: '2026-12-18T00:00:00Z', repos: [], fixtures: [{{ name: 'people.csv', sha256: '{sha}', bytes: {len(data)} }}] }} }} }};
const env = {{ WICKED_DEMO_ROOT: {json.dumps(str(root))}, WICKED_DEMO_APP_ORIGIN: 'http://127.0.0.1:9300', WICKED_DEMO_LAUNCH_PATH: '/repos', WICKED_DEMO_TARGET: JSON.stringify(target) }};
const {{ policy }} = readEnv(env);
const again = readEnv(env).policy;
let unlisted = null; try {{ policy.fixtureOf('nope.csv'); }} catch (e) {{ unlisted = e.code; }}
const f = policy.fixtureOf('people.csv');
// the shared mutable gate must survive the copy: the gate the stage and attestScratch see is the one on the policy
policy.gate.consented = true;
const plain = readEnv({{ ...env, WICKED_DEMO_TARGET: '{{"kind":"loopback_app"}}' }}).policy;
console.log(JSON.stringify({{ frozen: Object.isFrozen(policy), fn: typeof policy.fixtureOf, name: f.name, bytes: f.buffer.length, unlisted,
  gate: policy.gate && policy.gate.consented === true, distinct: policy.gate !== again.gate, plainNoFixtureOf: plain.fixtureOf === undefined, plainFrozen: Object.isFrozen(plain),
  targetFrozen: Object.isFrozen(policy.target) }}));
"""))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    assert got == {"frozen": True, "fn": "function", "name": "people.csv", "bytes": 8, "unlisted": "fixture_unlisted",
                   "gate": True, "distinct": True, "plainNoFixtureOf": True, "plainFrozen": True, "targetFrozen": True}


@needs_node
def test_every_proxied_write_waits_past_playwrights_30s_default_for_a_seat_call():
    """garden#1735: route.fetch defaults to 30 s and a source Ask / chat message is a synchronous seat call (35 s measured), so
    the take failed with the write row status null. A 35 s stub is too slow for CI: the real armPolicy route handler runs
    against a fake route whose fetch records its options, and the timeout must be set and longer than the seat call."""
    from tests.demo.test_scratch_write_path import FAKE
    got = _scratch_node(FAKE + """
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
const ctx = fakeContext();
await armPolicy(ctx, p);
const out = {};
for (const path of ['/api/v1/sources/s/ask', '/api/v1/chats/c1/messages', '/api/v1/sources/s/query']) {
  const r = fakeRoute('POST', origin + path);
  await ctx.routes[0](r);
  out[path] = { call: r.calls[0], timeout: r.fetches[0]?.timeout };
}
console.log(JSON.stringify(out));
srv.close();
""")
    assert len(got) == 3
    for path, v in got.items():
        assert v["call"] == "fulfill", path
        assert isinstance(v["timeout"], int) and v["timeout"] >= 120_000, (path, v)


@needs_node
def test_runprobe_carries_a_scratch_target_from_the_env_to_the_first_attest():
    """garden#1733 review follow-up (a): the whole env -> policy -> guard path through the real runProbe entry, no browser
    needed to see it. A daemon that answers the launch URL but cannot attest ends the probe at `scratch_not_attested`
    (or at `recorder_deps_missing` on a host with no Chromium); never at `engine_refused` (the #1730 defect)."""
    root = Path(tempfile.mkdtemp())
    try:
        (root / "fixtures").mkdir()
        got = _scratch_node(f"""
import {{ runProbe }} from './demo-record.mjs';
import fs from 'node:fs';
const srv = http.createServer((req, res) => {{ res.setHeader('content-type', 'application/json'); res.end(req.url.startsWith('/api/v1/scratch/attest') ? '{{}}' : '<html></html>'); }});
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${{srv.address().port}}`;
const target = {{ kind: 'loopback_app', studio: true, scratch: {{ id: ID, pub: pubOf(kp), consent: {{ actor: 'p', at: '2026-12-18T00:00:00Z', repos: [], fixtures: [] }} }} }};
const root = {json.dumps(str(root))};
const v = await runProbe({{ WICKED_DEMO_ROOT: root, WICKED_DEMO_JAIL: 'test', WICKED_DEMO_APP_ORIGIN: origin, WICKED_DEMO_LAUNCH_PATH: '/repos', WICKED_DEMO_TARGET: JSON.stringify(target) }});
const onDisk = JSON.parse(fs.readFileSync(root + '/probe/result.json', 'utf8'));
console.log(JSON.stringify({{ overall: v.overall, cause: v.cause, disk: onDisk.cause }}));
srv.close();
""")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    assert got["overall"] == "INCONCLUSIVE"
    assert got["cause"] in ("scratch_not_attested", "recorder_deps_missing"), got
    assert got["disk"] == got["cause"]


@needs_node
def test_the_scratch_and_consent_objects_of_the_policy_are_frozen_all_the_way_down():
    """garden#1733 review follow-up (b): the gate is the policy's one mutable part."""
    got = _scratch_node("""
const p = demoPolicy({ appOrigin: 'http://127.0.0.1:9300', launchPath: '/repos', target: { kind: 'loopback_app', studio: true, scratch: { id: ID, pub: pubOf(kp),
  consent: { actor: 'p', at: '2026-12-18T00:00:00Z', repos: ['r'], fixtures: [{ name: 'a.csv', sha256: 'ab'.repeat(32), bytes: 3 }] } } } });
const s = p.target.scratch, c = s.consent;
const tryWrite = (f) => { try { f(); return false; } catch { return true; } };
console.log(JSON.stringify({ frozen: [Object.isFrozen(s), Object.isFrozen(c), Object.isFrozen(c.repos), Object.isFrozen(c.fixtures), c.fixtures.length > 0 && Object.isFrozen(c.fixtures[0])],
  edits: [tryWrite(() => { 'use strict'; s.id = 'x'; }), tryWrite(() => { c.actor = 'x'; }), tryWrite(() => { c.repos.push('y'); }), tryWrite(() => { c.fixtures[0].name = 'z'; })], gateMutable: (() => { p.gate.consented = true; return p.gate.consented; })() }));
""")
    assert got["frozen"] == [True] * 5
    assert got["edits"] == [True] * 4
    assert got["gateMutable"] is True
