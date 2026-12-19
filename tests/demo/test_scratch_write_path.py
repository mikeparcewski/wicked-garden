"""The governed write path (DESIGN-WRITEPATH.md): writes only to a scratch daemon that proves itself.

Node-only unit tests (no browser): the policy, the attestation (against a real local HTTP server that signs like crew's
scratch daemon will), the deny list, the editor-entry document and armPolicy's receipt, with a fake Playwright context.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[2] / "scripts" / "demo"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

PRELUDE = """
import crypto from 'node:crypto';
import http from 'node:http';
import { demoPolicy, decide, attestScratch, attestMessage, writeProofMessage, scratchWrite, editorEntryPath, armPolicy, wsAllowed } from './readonly.mjs';
const kp = crypto.generateKeyPairSync('ed25519');
const other = crypto.generateKeyPairSync('ed25519');
const pubOf = (k) => k.publicKey.export({ format: 'jwk' }).x;
const ID = 'launch-0001-abcd';
// A scratch daemon stand-in: signs exactly what crew's will. `mode` picks how it misbehaves.
async function daemon(mode = 'good') {
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://x');
    if (u.pathname !== '/api/v1/scratch/attest' || mode === 'absent') { res.statusCode = 404; return res.end('{}'); }
    const origin = `http://127.0.0.1:${srv.address().port}`;
    const key = mode === 'wrongkey' ? other.privateKey : kp.privateKey;
    const id = mode === 'wrongid' ? 'someone-elses-launch' : ID;
    const claimed = mode === 'wrongorigin' ? 'http://127.0.0.1:1' : origin;
    const sig = crypto.sign(null, Buffer.from(attestMessage(u.searchParams.get('c'), mode === 'replay' ? 'x' : claimed, id)), key).toString('base64url');
    res.setHeader('content-type', 'application/json');
    res.end(JSON.stringify({ scratch: true, id, origin: claimed, auth: mode === 'authon' ? 'required' : 'off', sig }));
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  return { srv, origin: `http://127.0.0.1:${srv.address().port}` };
}
// `consented`: the person's approval of the plan is on record (the engine's approved snapshot); the probe runs before it.
const policyFor = (origin, scratch = { id: ID, pub: pubOf(kp) }, consented = true) => {
  const p = demoPolicy({ appOrigin: origin, launchPath: '/repos', target: { kind: 'loopback_app', studio: true, scratch } });
  if (p.gate) p.gate.consented = consented;
  return p;
};
"""


def _node(body: str) -> dict:
    out = subprocess.run(
        ["node", "--input-type=module", "-e", PRELUDE + "\n" + body],
        cwd=DEMO, capture_output=True, text=True, timeout=60,
    )
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


@needs_node
def test_a_scratch_target_is_checked_and_never_on_a_real_daemons_port():
    got = _node("""
const t = (o, s) => { try { demoPolicy({ appOrigin: o, launchPath: '/', target: { kind: 'loopback_app', studio: true, scratch: s } }); return 'ok'; } catch (e) { return 'refused'; } };
console.log(JSON.stringify({
  good: t('http://127.0.0.1:9300', { id: ID, pub: pubOf(kp) }),
  p7701: t('http://127.0.0.1:7701', { id: ID, pub: pubOf(kp) }),
  p7702: t('http://127.0.0.1:7702', { id: ID, pub: pubOf(kp) }),
  badId: t('http://127.0.0.1:9300', { id: 'x', pub: pubOf(kp) }),
  badKey: t('http://127.0.0.1:9300', { id: ID, pub: 'short' }),
  noKey: t('http://127.0.0.1:9300', {}),
  // scratch without the studio flag is ignored: a plain loopback app keeps no gate
  plain: demoPolicy({ appOrigin: 'http://127.0.0.1:9300', launchPath: '/', target: { kind: 'loopback_app', scratch: { id: ID, pub: pubOf(kp) } } }).gate,
}));
""")
    assert got == {"good": "ok", "p7701": "refused", "p7702": "refused", "badId": "refused", "badKey": "refused", "noKey": "refused", "plain": None}


@needs_node
def test_the_consent_crew_recorded_is_kept_in_checked_shape_for_the_receipt():
    got = _node("""
const mk = (consent) => demoPolicy({ appOrigin: 'http://127.0.0.1:9300', launchPath: '/', target: { kind: 'loopback_app', studio: true, scratch: { id: ID, pub: pubOf(kp), consent } } }).target.scratch.consent;
console.log(JSON.stringify({ good: mk({ actor: 'priya', at: '2026-12-18T00:00:00Z', repos: ['a', 3, 'b'] }), odd: mk('yes'), missing: mk(undefined) }));
""")
    assert got == {"good": {"actor": "priya", "at": "2026-12-18T00:00:00Z", "repos": ["a", "b"], "fixtures": []}, "odd": None, "missing": None}


@needs_node
def test_writes_are_refused_until_the_origin_proves_it_is_the_launched_daemon():
    got = _node("""
const out = {};
const w = (p) => decide(p, { method: 'POST', url: p.appOrigin + '/api/v1/repos' });
for (const mode of ['good', 'wrongkey', 'wrongid', 'wrongorigin', 'replay', 'authon', 'absent']) {
  const { srv, origin } = await daemon(mode);
  const p = policyFor(origin);
  const before = w(p).allow;
  const a = await attestScratch(p);
  out[mode] = { before, ok: a.ok, after: w(p).allow };
  srv.close();
}
console.log(JSON.stringify(out));
""")
    assert got["good"] == {"before": False, "ok": True, "after": True}
    for bad in ("wrongkey", "wrongid", "wrongorigin", "replay", "authon", "absent"):
        assert got[bad] == {"before": False, "ok": False, "after": False}, bad


@needs_node
def test_a_dead_origin_or_a_real_daemon_without_the_route_never_attests():
    got = _node("""
const p = policyFor('http://127.0.0.1:9');
const a = await attestScratch(p, { timeoutMs: 500 });
console.log(JSON.stringify({ ok: a.ok, verified: p.gate.verified }));
""")
    assert got == {"ok": False, "verified": False}


@needs_node
def test_after_a_proof_only_the_scratch_origin_takes_writes_and_the_deny_list_holds():
    got = _node("""
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
await attestScratch(p);
const d = (m, u) => decide(p, { method: m, url: u.startsWith('http') ? u : origin + u }).allow;
console.log(JSON.stringify({
  repo: d('POST', '/api/v1/repos'), settings: d('PUT', '/api/v1/settings'), chat: d('POST', '/api/v1/chats'),
  appQuery: d('POST', '/api/v1/apps/x/query'), mcpPreview: d('POST', '/api/v1/mcp/policies/preview'),
  realDaemon: d('POST', 'http://127.0.0.1:7701/api/v1/runs'), otherPort: d('POST', 'http://127.0.0.1:7702/api/v1/runs'),
  localhostAlias: d('POST', 'http://localhost:' + new URL(origin).port + '/api/v1/repos'),
  tokens: d('POST', '/api/v1/auth/tokens'), seatLogin: d('POST', '/api/v1/seats/claude/container-login'),
  seatLogout: d('POST', '/api/v1/seats/claude/logout'), terminal: d('POST', '/api/v1/terminals'),
  mcpServer: d('POST', '/api/v1/mcp/servers'), mcpCall: d('POST', '/api/v1/mcp/call'), restart: d('POST', '/api/v1/system/restart'),
  cluster: d('POST', '/api/v1/system/cluster/install'), editorInstall: d('POST', '/api/v1/editors'), editorEnable: d('POST', '/api/v1/editors/e/enabled'), editorRemove: d('DELETE', '/api/v1/editors/e'), editorGrants: d('POST', '/api/v1/editors/e/grants'), editorEntryGrant: d('POST', '/api/v1/editors/e/1/entry-grant'), webInstall: d('POST', '/api/v1/sources/web/install'),
  nestedDemo: d('POST', '/api/v1/projects/p/demo'), demoFile: d('POST', '/api/v1/projects/p/demo/file'), demoScript: d('PUT', '/api/v1/runs/r/demo/script'), marker: d('POST', '/api/v1/scratch/x'),
  encoded: d('POST', '/%61pi/v1/auth/tokens'), dotdot: d('POST', '/api/v1/repos/../auth/tokens'), doubleEnc: d('POST', '/api/v1/%2561uth/tokens'),
  notApi: d('POST', '/oauth/cb'), root: d('POST', '/x'), get: d('GET', '/api/v1/auth/tokens'),
  open: d('POST', '/api/v1/open'), scripts: d('POST', '/api/v1/scripts'), preset: d('PUT', '/api/v1/presets/x'), skillNew: d('POST', '/api/v1/skills'),
  deliver: d('POST', '/api/v1/runs/r/deliver'), publish: d('POST', '/api/v1/projects/p/product/publish'), voiceModel: d('POST', '/api/v1/voice/model'), localModel: d('PUT', '/api/v1/local-models'),
  runLaunch: d('POST', '/api/v1/runs'), gate: d('POST', '/api/v1/runs/r/gate'), docs: d('POST', '/api/v1/projects/p/interactive/api/docs'), memory: d('POST', '/api/v1/memory/retire'), unknownFuture: d('POST', '/api/v1/brand-new-thing'), schedulePut: d('PUT', '/api/v1/schedules/s'), scheduleRun: d('POST', '/api/v1/schedules/s/run'), learnRun: d('POST', '/api/v1/learn/schedules/s/run-now'), evals: d('POST', '/api/v1/testing/default-evals/run'), scheduleDel: d('DELETE', '/api/v1/schedules/s'), learnDel: d('DELETE', '/api/v1/learn/schedules/s'), campCancel: d('POST', '/api/v1/campaigns/c/cancel'), campResume: d('POST', '/api/v1/campaigns/c/resume'), campDel: d('DELETE', '/api/v1/campaigns/c'), demoExport: d('POST', '/api/v1/runs/r/demo/export'), demoDocument: d('POST', '/api/v1/runs/r/demo/document'), srcPreview: d('POST', '/api/v1/mcp/servers/preview'), srcSave: d('POST', '/api/v1/mcp/servers'), srvSecret: d('PUT', '/api/v1/mcp/servers/x/secret'), srvDelete: d('DELETE', '/api/v1/mcp/servers/x'), srvTest: d('POST', '/api/v1/mcp/servers/x/test'), mcpCall: d('POST', '/api/v1/mcp/call'), steeringEvals: d('POST', '/api/v1/testing/evals/run'),
  wrongMethod: d('DELETE', '/api/v1/chats'), schedules: d('POST', '/api/v1/schedules'), campaigns: d('POST', '/api/v1/campaigns'), sourceDescribe: d('POST', '/api/v1/sources/s/describe'), localModels: d('POST', '/api/v1/local-models/test'), mcpInspect: d('POST', '/api/v1/mcp-inspect/sessions'), appActions: d('POST', '/api/v1/apps/a/actions/x/run'), steeringImport: d('POST', '/api/v1/governance/steering/import'), linked: d('POST', '/api/v1/linked-issues/preview'), seatBase: d('PUT', '/api/v1/repos/r/seat-base'), freeze: d('PUT', '/api/v1/deliveries/freeze'),
}));
srv.close();
""")
    allowed = {k for k, v in got.items() if v}
    assert allowed == {"repo", "settings", "chat", "appQuery", "mcpPreview", "get", "runLaunch", "gate", "docs", "memory", "campaigns", "schedulePut", "scheduleRun", "learnRun", "evals", "scheduleDel", "learnDel", "campCancel", "campResume", "srcPreview", "srcSave", "mcpServer", "demoExport", "demoScript", "editorInstall", "editorEnable", "editorRemove", "nestedDemo"}, got


@needs_node
def test_before_the_person_approves_the_plan_the_only_scratch_write_is_the_first_run_settings():
    got = _node("""
const { srv, origin } = await daemon('good');
const p = policyFor(origin, undefined, false);
await attestScratch(p);
const d = (m, u) => decide(p, { method: m, url: origin + u }).allow;
const before = { settings: d('PUT', '/api/v1/settings'), repo: d('POST', '/api/v1/repos'), chat: d('POST', '/api/v1/chats') };
p.gate.consented = true;
const after = { repo: d('POST', '/api/v1/repos') };
console.log(JSON.stringify({ before, after }));
srv.close();
""")
    assert got == {"before": {"settings": True, "repo": False, "chat": False}, "after": {"repo": True}}


@needs_node
def test_a_plain_studio_target_stays_read_only_and_the_editor_entry_loads_as_a_document():
    got = _node("""
const p = demoPolicy({ appOrigin: 'http://127.0.0.1:9300', launchPath: '/apps', target: { kind: 'loopback_app', studio: true } });
const nav = (u) => decide(p, { method: 'GET', url: 'http://127.0.0.1:9300' + u, nav: 'app' }).allow;
console.log(JSON.stringify({
  write: decide(p, { method: 'POST', url: 'http://127.0.0.1:9300/api/v1/repos' }).allow,
  entry: nav('/api/v1/editors/wicked-apps/0.24.0/entry'), entryEnc: nav('/%65ditors/x'), apiDoc: nav('/api/v1/runs'),
  entryEncoded: nav('/api/v1/%65ditors/wicked-apps/1/entry'), entryDots: nav('/api/v1/editors/../runs/x/entry'),
  fn: [editorEntryPath('/api/v1/editors/a/1/entry'), editorEntryPath('/api/v1/editors/a/1/entry/x'), editorEntryPath('/api/v1//editors/a/1/entry')],
}));
""")
    assert got == {"write": False, "entry": True, "entryEnc": False, "apiDoc": False, "entryEncoded": True, "entryDots": False, "fn": [True, False, False]}


FAKE = """
function fakeContext() {
  const c = { routes: [], wss: [], handlers: {}, init: [] };
  c.addInitScript = async () => {};
  c.on = (ev, fn) => { c.handlers[ev] = fn; };
  c.route = async (_p, fn) => { c.routes.push(fn); };
  c.routeWebSocket = async (_p, fn) => { c.wss.push(fn); };
  return c;
}
// `proof`: how the answer to a write vouches for its origin: 'good' (signed like crew's daemon), 'none' or 'wrong' (another key).
function fakeRoute(method, url, proof = 'good') {
  const req = { method: () => method, url: () => url, isNavigationRequest: () => false, frame: () => null, headers: () => ({ 'content-type': 'application/json' }) };
  const r = { request: () => req, calls: [], fetches: [], abort: async (w) => r.calls.push('abort:' + w), fallback: async () => r.calls.push('fallback'), fulfill: async () => r.calls.push('fulfill'),
    fetch: async (o) => {
      r.fetches.push(o);
      const n = o.headers?.['x-wicked-scratch-nonce'];
      const headers = {};
      if (n && proof !== 'none') headers['x-wicked-scratch-proof'] = crypto.sign(null, Buffer.from(writeProofMessage(n, new URL(url).origin, ID)), (proof === 'wrong' ? other : kp).privateKey).toString('base64url');
      return { status: () => 201, headers: () => headers };
    } };
  return r;
}
"""


@needs_node
def test_every_write_is_logged_without_query_or_body_and_a_second_origin_is_still_refused():
    got = _node(FAKE + """
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
const ctx = fakeContext();
const { blocked, diagnostics } = await armPolicy(ctx, p);
const send = async (m, u) => { const r = fakeRoute(m, u); await ctx.routes[0](r); return r.calls[0]; };
const a = await send('POST', origin + '/api/v1/repos?token=SECRET');
const b = await send('POST', origin + '/api/v1/auth/tokens');
const c = await send('POST', 'http://127.0.0.1:7701/api/v1/runs');
const d = await send('GET', origin + '/api/v1/repos');
console.log(JSON.stringify({ a, b, c, d, writes: diagnostics.writes.map((w) => [w.method, w.path, w.status]), blocked: blocked.length, scratch: diagnostics.scratch.id, attests: diagnostics.scratch.attested_at.length >= 1, leaked: JSON.stringify(diagnostics).includes('SECRET') }));
srv.close();
""")
    assert got["a"] == "fulfill" and got["d"] == "fallback"
    assert got["b"] == "abort:blockedbyclient" and got["c"] == "abort:blockedbyclient"
    assert got["writes"] == [["POST", "/api/v1/repos", 201]]
    assert got["blocked"] == 2 and got["scratch"] == "launch-0001-abcd" and got["attests"] is True and got["leaked"] is False


@needs_node
def test_armPolicy_refuses_to_start_on_an_origin_that_does_not_attest():
    got = _node(FAKE + """
const { srv, origin } = await daemon('wrongkey');
let code = null;
try { await armPolicy(fakeContext(), policyFor(origin)); } catch (e) { code = e.code; }
console.log(JSON.stringify({ code }));
srv.close();
""")
    assert got == {"code": "scratch_not_attested"}


@needs_node
def test_the_pages_frames_are_dropped_on_every_target_scratch_included():
    got = _node(FAKE + """
const wsRun = async (policy) => {
  const ctx = fakeContext();
  const { diagnostics } = await armPolicy(ctx, policy);
  const sent = [];
  let onMsg = null;
  const ws = { url: () => policy.appOrigin.replace('http', 'ws') + '/ws', close: () => {}, connectToServer: () => ({ send: (m) => sent.push(m) }), onMessage: (f) => { onMsg = f; } };
  ctx.wss[0](ws);
  onMsg('hello');
  return { sent: sent.length, dropped: diagnostics.ws_frames_dropped };
};
const { srv, origin } = await daemon('good');
const scratch = await wsRun(policyFor(origin));
const studio = await wsRun(demoPolicy({ appOrigin: origin, launchPath: '/jobs', target: { kind: 'loopback_app', studio: true } }));
console.log(JSON.stringify({ scratch, studio }));
srv.close();
""")
    assert got["scratch"] == {"sent": 0, "dropped": 1}
    assert got["studio"] == {"sent": 0, "dropped": 1}


@needs_node
def test_a_stale_proof_is_renewed_before_a_write_is_decided():
    got = _node(FAKE + """
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
const ctx = fakeContext();
const { diagnostics } = await armPolicy(ctx, p);
const n0 = p.gate.attestedAt.length;
p.gate.verifiedAt = Date.now() - 60000;               // the proof went stale
const r = fakeRoute('POST', origin + '/api/v1/repos');
await ctx.routes[0](r);
const renewed = p.gate.attestedAt.length > n0;
srv.close();                                          // the daemon goes away: the next write must be refused
p.gate.verifiedAt = Date.now() - 60000;
const r2 = fakeRoute('POST', origin + '/api/v1/repos');
await ctx.routes[0](r2);
console.log(JSON.stringify({ first: r.calls[0], renewed, second: r2.calls[0], verified: p.gate.verified }));
""")
    assert got == {"first": "fulfill", "renewed": True, "second": "abort:blockedbyclient", "verified": False}


@needs_node
def test_a_write_answered_by_an_origin_that_cannot_vouch_for_itself_never_reaches_the_page():
    got = _node(FAKE + """
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
const ctx = fakeContext();
const { blocked } = await armPolicy(ctx, p);
const out = {};
for (const proof of ['good', 'none', 'wrong']) {
  p.gate.verified = true; p.gate.verifiedAt = Date.now();
  const r = fakeRoute('POST', origin + '/api/v1/chats', proof);
  await ctx.routes[0](r);
  out[proof] = { call: r.calls[0], nonceSent: /^[0-9a-f]{32}$/.test(r.fetches[0].headers['x-wicked-scratch-nonce']), verifiedAfter: p.gate.verified };
}
out.blocked = blocked.length;
console.log(JSON.stringify(out));
srv.close();
""")
    assert got["good"] == {"call": "fulfill", "nonceSent": True, "verifiedAfter": True}
    assert got["none"] == {"call": "abort:blockedbyclient", "nonceSent": True, "verifiedAfter": False}
    assert got["wrong"] == {"call": "abort:blockedbyclient", "nonceSent": True, "verifiedAfter": False}
    assert got["blocked"] == 2


@needs_node
def test_a_put_or_delete_is_sent_once_and_answered_from_that_one_response():
    got = _node(FAKE + """
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
const ctx = fakeContext();
await armPolicy(ctx, p);
const out = {};
const urls = { PUT: '/api/v1/persona', PATCH: '/api/v1/projects/p1', DELETE: '/api/v1/chats/c1', POST: '/api/v1/chats' };
for (const m of ['PUT', 'PATCH', 'DELETE', 'POST']) {
  const r = fakeRoute(m, origin + urls[m]);
  await ctx.routes[0](r);
  out[m] = [r.fetches.length, r.calls.join(',')];
}
console.log(JSON.stringify(out));
srv.close();
""")
    assert got == {m: [1, "fulfill"] for m in ("PUT", "PATCH", "DELETE", "POST")}


@needs_node
def test_the_receipt_keeps_every_write_of_a_take_that_failed():
    got = _node("""
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { scratchReceipt } from './demo-record.mjs';
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'rcpt-'));
fs.mkdirSync(path.join(d, 'seg1'));
fs.writeFileSync(path.join(d, 'seg1', 'guard.json'), JSON.stringify({ failed: true, diagnostics: { writes: [{ t: 'x', method: 'POST', path: '/api/v1/repos', status: 201 }], ws_frames_sent: 3, scratch: { attested_at: ['a', 'b'] } } }));
const p = policyFor('http://127.0.0.1:9300');
const r = scratchReceipt(p, [path.join(d, 'seg1'), path.join(d, 'seg2-never-recorded')]);
const plain = scratchReceipt(demoPolicy({ appOrigin: 'http://127.0.0.1:9300', launchPath: '/', target: { kind: 'loopback_app', studio: true } }), [path.join(d, 'seg1')]);
console.log(JSON.stringify({ writes: r.writes.map((w) => w.path), sent: r.ws_frames_sent, attested: r.scratch.attested_at, id: r.scratch.id, plain }));
""")
    assert got == {"writes": ["/api/v1/repos"], "sent": 3, "attested": ["a", "b"], "id": "launch-0001-abcd", "plain": {}}


@needs_node
def test_a_renewal_in_flight_does_not_withdraw_the_permission_a_write_beside_it_uses():
    got = _node("""
const { srv, origin } = await daemon('good');
const p = policyFor(origin);
await attestScratch(p);
const inflight = attestScratch(p);                 // a renewal starts...
const during = p.gate.verified;                    // ...and permission is still held while it runs
await inflight;
console.log(JSON.stringify({ during, after: p.gate.verified }));
srv.close();
""")
    assert got == {"during": True, "after": True}
