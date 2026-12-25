// Part of the wicked-garden-demo skill: the recorder's write guard.
//
// A demo recording must never do work on an app someone else uses: no run launched, no gate approved, no
// record created or deleted as a by-product of making a video (wicked-crew#565). So while it records, the
// browser sends no writes — every request whose method is not GET, HEAD or OPTIONS is aborted, whatever its
// origin, and so is every WebSocket frame the page sends (what the server pushes still arrives, so a live
// view keeps updating). The segment then fails `side_effect_blocked`, naming each.
//
// The one door is the fixture origin: a disposable app you (or the walkthrough tool) started on a loopback
// port for this recording, named with `record.mjs --fixture-origin <origin>`. Writes and page WebSocket
// frames to exactly that origin (scheme, host and port) pass; everything else stays blocked and listed.
// With no fixture origin the recording is fully read-only. There is no environment switch.

import crypto from "node:crypto";
import { SCRATCH_WRITES } from "./scratch-routes.mjs";
import { checkedFixtures } from "./fixtures.mjs";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
const LOOPBACK_HOST = /^(localhost|[a-z0-9-]+\.localhost|127(?:\.\d{1,3}){3}|\[::1\])$/i;

/**
 * Opt the ephemeral browser out of usage collection before either a probe or a take navigates.
 * Studio can run inside the stage or a nested app frame. The init script runs in each new document
 * before the app's own scripts. Neither this signal nor the header grants any request permission.
 */
export async function recorderContext(browser, options = {}) {
  const context = await browser.newContext({
    ...options,
    serviceWorkers: "block",
    extraHTTPHeaders: { ...options.extraHTTPHeaders, DNT: "1" },
  });
  await context.addInitScript(() => {
    if (navigator.doNotTrack !== "1") Object.defineProperty(navigator, "doNotTrack", { value: "1", configurable: true });
  });
  return context;
}

/**
 * The fixture origin a recording may write to, normalised to `scheme://host[:port]`; null when none is given.
 * Throws unless it is an http(s) URL on a loopback host: the door is for an app started on this machine.
 */
export function fixtureOrigin(url) {
  if (url === undefined || url === null || url === "") return null;
  let u;
  try {
    u = new URL(String(url));
  } catch {
    throw new Error(`the fixture origin must be a loopback http(s) origin, e.g. http://127.0.0.1:4310 (got ${url})`);
  }
  if (!/^https?:$/.test(u.protocol) || !LOOPBACK_HOST.test(u.hostname)) {
    throw new Error(`the fixture origin must be a loopback http(s) origin, e.g. http://127.0.0.1:4310 (got ${url})`);
  }
  return u.origin;
}

/** The http(s) origin of a URL (a ws:/wss: URL maps to http:/https:), or null when it has none. */
function originOf(url) {
  try {
    const u = new URL(String(url));
    if (u.protocol === "ws:") u.protocol = "http:";
    else if (u.protocol === "wss:") u.protocol = "https:";
    return /^https?:$/.test(u.protocol) ? u.origin : null;
  } catch {
    return null;
  }
}

/** Whether the guard aborts a request: a write-class method on http(s), unless it goes to the fixture origin. */
export function blocks(method, url, writableOrigin = null) {
  if (SAFE_METHODS.has(String(method).toUpperCase())) return false;
  if (!/^https?:/i.test(String(url))) return false;
  return !(writableOrigin && originOf(url) === writableOrigin);
}

/** Whether the guard drops a WebSocket frame the page sends on `wsUrl`: always, unless it goes to the fixture origin. */
export function blocksFrame(wsUrl, writableOrigin = null) {
  return !(writableOrigin && originOf(wsUrl) === writableOrigin);
}

/**
 * Arm the guard on a Playwright browser context; returns the list it appends every blocked request to.
 * `writableOrigin` is the value fixtureOrigin() returned (null = fully read-only).
 */
export async function armGuard(context, { writableOrigin = null } = {}) {
  const blocked = [];
  await context.route("**/*", (route) => {
    const req = route.request();
    if (blocks(req.method(), req.url(), writableOrigin)) {
      blocked.push(`${req.method()} ${req.url()}`);
      return route.abort("blockedbyclient");
    }
    return route.fallback();
  });
  // An app can launch or approve over a WebSocket as well as over HTTP: fail closed on the page's frames.
  if (typeof context.routeWebSocket !== "function") {
    throw new Error("the recorder's write guard needs Playwright 1.48 or newer (BrowserContext.routeWebSocket)");
  }
  await context.routeWebSocket(/.*/, (ws) => {
    ws.connectToServer();
    // Without a page-side handler, the page's frames are forwarded to the server (the fixture's socket).
    if (!blocksFrame(ws.url(), writableOrigin)) return;
    // With a page-side handler set, the page's frames are no longer forwarded; the server's still are.
    ws.onMessage(() => {
      blocked.push(`WS send ${ws.url()}`);
    });
  });
  return blocked;
}

/** The typed failure a segment ends with when the guard blocked anything. */
export function sideEffectError(segmentKey, blocked) {
  const list = blocked.slice(0, 5).join("; ") + (blocked.length > 5 ? `; and ${blocked.length - 5} more` : "");
  const err = new Error(
    `side_effect_blocked: segment ${segmentKey} tried to write to the app (${list}). The recorder sends no writes: ` +
      `show the control without pressing it, or record against a disposable app you started on a loopback port ` +
      `and name it with --fixture-origin <origin>.`,
  );
  err.code = "side_effect_blocked";
  return err;
}

// ---- the engine-run recorder's request policy (DES-DEMO-RECORD-001 §3.4, wicked-core#1249) ---------------------
//
// The demo_record and demo_probe Tools run on the host, in the engine's jail, with ONE loopback port open: the app
// under demo, which may be the crew daemon itself (an Apps app at /apps/<id>). The jail stops every other port; this
// policy decides what the browser may do on that one:
//   - a document load of the frame the storyline drives (or any frame inside it) stays on the app origin, under the
//     launch path, whatever its method; the stage page itself never navigates; no popup or second page opens;
//   - the app's own requests: GET/HEAD on the app origin, OPTIONS for CORS preflights, and — on a crew app only —
//     the one POST crew classifies as a named read, the launched app's query (`/api/v1/apps/<id>/query`), which
//     must not redirect;
//   - a document's redirect chain is walked and every hop decided before the browser sees the first one;
//   - a WebSocket is decided BEFORE it connects: on a crew app, or on crew's own origin when crew flagged it
//     (`target.studio`: Studio's pages, which need the event stream to render), exactly `/ws`, else none; the page's
//     frames are dropped. The studio flag opens the socket only: every non-GET request stays refused (some crew GETs do idempotent bookkeeping as the local actor; GETs are allowed). Web workers are not allowed (their sockets would bypass the socket rule).
// Everything else is aborted and listed; the take fails `side_effect_blocked`. The policy never comes from the
// storyline: the engine hands in the origin, the launch path and the target crew named at launch.

const POLICY_SAFE = new Set(["GET", "HEAD", "OPTIONS"]);
const MAX_HOPS = 5;
// route.fetch has Playwright's default 30 s timeout. A write the recorder proxies can be a synchronous seat or build
// call (a source Ask, a chat message, a produce) that takes longer than that, so the fetch waits up to two minutes.
export const ROUTE_FETCH_TIMEOUT_MS = 120_000;
/** The blocked-request line for a redirect chain that has no time left. */
export function chainBudgetSpent(method, url) {
  return `${method} ${url} (no time left: the redirect chain's ${ROUTE_FETCH_TIMEOUT_MS / 1000} s budget is spent)`;
}
/**
 * The timeout for one hop of a redirect chain: what is left of the chain's one overall budget (not a fresh 120 s per hop, so
 * five hung hops cannot hold a page ten minutes), or 0 when it is spent.
 */
export function hopTimeoutMs(startedAt, now = performance.now(), budget = ROUTE_FETCH_TIMEOUT_MS) {
  return Math.max(0, Math.ceil(budget - (now - startedAt)));
}
/**
 * The first path segments of Studio's own client routes (read off the shipped Studio bundle and checked by loading each
 * one on a daemon: every one renders a page, any other first segment renders Studio's "Page not found"). A studio target
 * may load only these as a DOCUMENT; the daemon's own handlers (`/api`, `/ws`, anything else) are never in the list, so a
 * new daemon route is refused until Studio grows a page of that name and this list is updated.
 */
export const STUDIO_PAGE_ROOTS = new Set([
  "agents", "apps", "build", "everything", "insights", "jobs", "learn", "mcp", "memory", "needs", "plugins", "projects",
  "repo-detail", "repos", "report", "rules", "runs", "s", "skills", "sources", "steering", "system", "testing", "theme", "understand",
  "watch", "workflows",
]);
/**
 * Whether a studio document path is a Studio page. The server decodes the path before it routes (`/%61pi/v1/x` is
 * `/api/v1/x`), so the allowlist test runs on the DECODED, dot-resolved, lower-cased path. A path that does not decode,
 * or that still holds an escape after one decode (double encoding), a backslash or a NUL, is refused outright.
 * This guards DOCUMENT navigation only: subresource GETs on the origin (the page's own API reads) are allowed.
 */
export function studioPagePath(pathname) {
  let decoded;
  try { decoded = decodeURIComponent(String(pathname)); } catch { return false; }
  if (/%[0-9a-f]{2}/i.test(decoded) || /[\\\u0000]/.test(decoded)) return false;
  const stack = [];
  for (const seg of decoded.split("/")) {
    if (seg === "" || seg === ".") continue;
    if (seg === "..") { stack.pop(); continue; }
    stack.push(seg);
  }
  // The root, or a first segment Studio has a page for (case-sensitive routes: the lower-cased form must equal the raw one).
  return stack.length === 0 || (STUDIO_PAGE_ROOTS.has(stack[0].toLowerCase()) && stack[0] === stack[0].toLowerCase());
}

/**
 * The one daemon route a Studio page may load as a DOCUMENT: an editor's entry page (Apps, video, doc editors draw it in an
 * iframe), `GET /api/v1/editors/<name>/<version>/entry`. A read; tested on the same decoded, dot-resolved path as
 * {@link studioPagePath}, so `%65ditors` and `..` tricks do not widen it.
 */
export function editorEntryPath(pathname) {
  let decoded;
  try { decoded = decodeURIComponent(String(pathname)); } catch { return false; }
  if (/%[0-9a-f]{2}/i.test(decoded) || /[\\\u0000]/.test(decoded) || decoded.includes("//") || /(^|\/)\.\.?(\/|$)/.test(decoded)) return false;
  return /^\/api\/v1\/editors\/[A-Za-z0-9._-]{1,128}\/[A-Za-z0-9._-]{1,64}\/entry$/.test(decoded);
}

// ---- the governed write path: a SCRATCH daemon the recording itself started (DESIGN-WRITEPATH.md) ------------------
//
// A studio target may carry `scratch: {id, pub}` (crew writes it ONLY for the throwaway daemon it spawned for this
// launch; `pub` is that daemon's per-launch Ed25519 public key, base64url). Writes to the app origin are then allowed,
// but only while the origin has PROVEN it is that daemon: a fresh challenge it must sign with the private key only the
// scratch daemon holds, re-checked before every chapter and whenever the last proof is older than ATTEST_MAX_AGE_MS.
// Nothing else changes: other origins, workers, popups and the deny list below stay refused.
export const ATTEST_MAX_AGE_MS = 15_000;
/** A WRITE is decided on a proof no older than this: a swapped port is caught within a second, not within a chapter. */
export const ATTEST_WRITE_AGE_MS = 1_000;
/** The message the scratch daemon signs on the answer to a write: the recorder's nonce, the origin and the launch id. */
export function writeProofMessage(nonce, origin, id) { return `wicked-scratch-write|${nonce}|${origin}|${id}`; }
/** Whether a write's answer proves the responder is the scratch daemon (detective: the write has already been answered). */
export function writeProofOk(policy, nonce, headerValue) {
  try {
    const { id, pub } = policy.target.scratch;
    const key = crypto.createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: pub }, format: "jwk" });
    return typeof headerValue === "string" && crypto.verify(null, Buffer.from(writeProofMessage(nonce, policy.appOrigin, id)), key, Buffer.from(headerValue, "base64url"));
  } catch { return false; }
}
const FORBIDDEN_SCRATCH_PORTS = new Set(["7701", "7702"]);
/** Refused even on a scratch daemon (credentials, host code execution, recursion). Matched on the decoded, normalised path. */
export const SCRATCH_DENY = [
  [/^\/api\/v1\/auth(\/|$)/, "tokens and sign-in"],
  [/^\/api\/v1\/seats\/[^/]+\/(login|logout|login-callback|container-login|container-logout)$/, "seat sign-in"],
  [/^\/api\/v1\/local-models\/[^/]+\/secret$/, "a stored secret"],
  [/^\/api\/v1\/mcp\/(servers\/(?!preview$).+|oauth|call|registry|ask)(\/|$)/, "an MCP server (a command), sign-in or call (only the REST fixture source's preview and save are taken)"],
  [/^\/api\/v1\/terminals(\/|$)/, "a terminal (runs programs)"],
  [/^\/api\/v1\/system\/(restart|cluster|seat-images)(\/|$)/, "daemon or cluster control"],
  [/^\/api\/v1\/editors\/[^/]+\/(grants|[^/]+\/entry-grant)$/, "granting an editor a permission (code)"],
  [/^\/api\/v1\/sources\/web\/install$/, "installing a web source (a container)"],
  [/^\/api\/v1\/skills\/(publish|[^/]+\/(files|replace)|support)(\/|$)/, "writing skill code"],
  [/^\/api\/v1\/(projects\/[^/]+\/demo\/|runs\/[^/]+\/(demo(?!\/(export|script)$)|walkthrough))/, "a recording inside a recording (only a read-only demo of the daemon's own origin starts, behind the crew daemon's own check)"],
  [/^\/api\/v1\/scratch(\/|$)/, "the scratch daemon's own marker"],
  [/^\/oauth(\/|$)/, "sign-in"],
  [/^\/api\/v1\/runs\/[^/]+\/(deliver|redeliver|tracker-actions)$/, "writing to GitHub, a tracker or another outside system"],
  [/^\/api\/v1\/projects\/[^/]+\/product\/publish$/, "publishing to an outside tracker"],
];
/** The decoded, dot-resolved path of a request URL, or null when it does not normalise (then it is refused). */
export function normalisedPath(pathname) {
  let decoded;
  try { decoded = decodeURIComponent(String(pathname)); } catch { return null; }
  if (/%[0-9a-f]{2}/i.test(decoded) || /[\\\u0000]/.test(decoded)) return null;
  const stack = [];
  for (const seg of decoded.split("/")) {
    if (seg === "" || seg === ".") continue;
    if (seg === "..") { stack.pop(); continue; }
    stack.push(seg);
  }
  return "/" + stack.join("/");
}
/**
 * Whether a write on a verified scratch daemon is allowed: `{allow, reason}`. Only a route on the explicit write list (scratch-routes.mjs: Studio's own
 * flows) passes, and never one on the deny list; before the person's approval of the plan is on record (`consented`) the only write is the first-run
 * settings completion the probe's page makes.
 */
export function scratchWrite(pathname, method = "POST", consented = true) {
  const n = normalisedPath(pathname);
  const m = String(method).toUpperCase();
  if (n === null) return { allow: false, reason: "a path that does not normalise" };
  if (!n.startsWith("/api/v1/")) return { allow: false, reason: "not a daemon API path" };
  for (const [re, why] of SCRATCH_DENY) if (re.test(n)) return { allow: false, reason: `refused even on a scratch daemon: ${why}` };
  if (!SCRATCH_WRITES.some(([wm, re]) => wm === m && re.test(n))) return { allow: false, reason: "a route a scratch recording does not write to" };
  if (!consented && !(m === "PUT" && n === "/api/v1/settings")) return { allow: false, reason: "the person's approval of this plan is not on record yet" };
  return { allow: true, reason: "a write to the scratch daemon" };
}
/** The message the scratch daemon signs: bound to the nonce, its own origin and the launch id. */
export function attestMessage(nonce, origin, id) { return `wicked-scratch|${nonce}|${origin}|${id}`; }
/**
 * Ask the origin to prove it is this launch's scratch daemon. Returns `{ok, reason, at}`; sets `policy.gate.verified`.
 * `fetchImpl` is a test seam.
 */
export async function attestScratch(policy, { fetchImpl = fetch, timeoutMs = 5000 } = {}) {
  const gate = policy.gate;
  // One proof in flight per daemon: concurrent writes share it instead of racing to flip `verified`.
  if (gate?.inflight) return gate.inflight;
  if (gate) gate.inflight = attestOnce(policy, { fetchImpl, timeoutMs }).finally(() => { gate.inflight = null; });
  return gate ? gate.inflight : attestOnce(policy, { fetchImpl, timeoutMs });
}
async function attestOnce(policy, opts) {
  const r = await attestRaw(policy, opts);
  // A failed proof withdraws the permission; a proof in flight does not (a write beside a renewal must not fail for it).
  if (!r.ok && policy.gate) policy.gate.verified = false;
  return r;
}
async function attestRaw(policy, { fetchImpl, timeoutMs }) {
  const gate = policy.gate;
  if (!gate) return { ok: false, reason: "no scratch target" };
  const { id, pub } = policy.target.scratch;
  const nonce = crypto.randomBytes(16).toString("hex");
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetchImpl(`${policy.appOrigin}/api/v1/scratch/attest?c=${nonce}`, { redirect: "manual", signal: ctl.signal });
    if (r.status !== 200) return { ok: false, reason: `the origin answered ${r.status} to the attestation` };
    // Read at most 4 KB of what the origin sends (it is not trusted yet).
    let text = "";
    const reader = r.body?.getReader();
    if (!reader) return { ok: false, reason: "the attestation has no body" };
    for (let n = 0; ; ) {
      const { done, value } = await reader.read();
      if (done) break;
      n += value.length;
      if (n > 4096) { await reader.cancel().catch(() => {}); return { ok: false, reason: "the attestation is too large" }; }
      text += Buffer.from(value).toString("utf8");
    }
    const j = JSON.parse(text);
    if (j.id !== id || j.origin !== policy.appOrigin || j.auth !== "off" || typeof j.sig !== "string") return { ok: false, reason: "the attestation names another launch, origin or auth mode" };
    const key = crypto.createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: pub }, format: "jwk" });
    if (!crypto.verify(null, Buffer.from(attestMessage(nonce, policy.appOrigin, id)), key, Buffer.from(j.sig, "base64url"))) return { ok: false, reason: "the attestation signature does not verify" };
    const at = Date.now();
    gate.verified = true;
    gate.verifiedAt = at;
    if (gate.attestedAt.length < 50) gate.attestedAt.push(new Date(at).toISOString());
    return { ok: true, reason: "attested", at };
  } catch (e) {
    return { ok: false, reason: `the attestation failed: ${String(e?.name === "AbortError" ? "timeout" : e?.message ?? e).slice(0, 120)}` };
  } finally {
    clearTimeout(timer);
  }
}

/** A launch path as the engine hands it: a plain path, optionally with a query. */
export const LAUNCH_PATH_RE = /^\/[A-Za-z0-9._~%/?&=+-]*$/;

/**
 * A checked policy from the engine's values: `{appOrigin, launchPath, target: {kind: "crew_app", id, queryPath} |
 * {kind: "loopback_app", studio?: true}}`. `launchUrl` is the exact path (and query) the person launched; `launchPath` is its
 * pathname without a trailing slash, the base every navigation must stay under.
 */
export function demoPolicy({ appOrigin, launchPath, target }) {
  const origin = fixtureOrigin(appOrigin); // loopback http(s) origin, normalised; throws otherwise
  if (!origin) throw new Error("the demo policy needs the app origin");
  const exact = String(launchPath || "/");
  if (!LAUNCH_PATH_RE.test(exact) || exact.startsWith("//")) throw new Error(`the launch path is not a plain path: ${exact}`);
  const pathname = new URL(exact, origin).pathname;
  let base = pathname.length > 1 ? pathname.replace(/\/+$/, "") || "/" : "/";
  let t = { kind: "loopback_app" };
  if (target && target.kind === "crew_app") {
    const id = String(target.id ?? "");
    if (!/^[A-Za-z0-9._-]{1,128}$/.test(id)) throw new Error(`the crew app id is not a plain name: ${id}`);
    const queryPath = `/api/v1/apps/${id}/query`;
    if (target.queryPath !== undefined && target.queryPath !== queryPath) throw new Error(`the query path must be ${queryPath}`);
    t = { kind: "crew_app", id, queryPath };
  } else if (target && target.kind === "loopback_app") {
    // crew's own origin (Studio's pages), flagged by crew in launch.json (the engine hands it through verbatim).
    // Only a literal `true` counts: anything else is a plain loopback app, so an old or odd value fails closed.
    if (target.studio === true) {
      t = { kind: "loopback_app", studio: true };
      const sc = target.scratch;
      if (sc !== undefined) {
        // A throwaway daemon this launch started: a checked id and public key, never on a real daemon's port.
        if (!sc || typeof sc !== "object" || !/^[A-Za-z0-9-]{8,64}$/.test(String(sc.id)) || !/^[A-Za-z0-9_-]{43}$/.test(String(sc.pub))) throw new Error("the scratch target needs an id and an Ed25519 public key");
        if (FORBIDDEN_SCRATCH_PORTS.has(new URL(origin).port)) throw new Error("a scratch daemon is never on a real daemon's port");
        // The person's consent as crew recorded it at launch, echoed into the receipt (checked shapes only).
        const c = sc.consent;
        const consent = c && typeof c === "object" && typeof c.actor === "string" && typeof c.at === "string" && Array.isArray(c.repos)
          ? { actor: c.actor.slice(0, 200), at: c.at.slice(0, 40), repos: c.repos.filter((x) => typeof x === "string").slice(0, 5).map((x) => x.slice(0, 512)), fixtures: checkedFixtures(c.fixtures) } : null;
        // Frozen all the way down (the gate is the policy's one mutable part): nothing edits the consent after the check.
        if (consent) { Object.freeze(consent.repos); consent.fixtures.forEach((f) => Object.freeze(f)); Object.freeze(consent.fixtures); Object.freeze(consent); }
        t = { kind: "loopback_app", studio: true, scratch: Object.freeze({ id: String(sc.id), pub: String(sc.pub), consent }) };
      }
      // Studio is one client-side app: a click moves between its pages without a request, so the frame "leaves" the
      // launch path. Its pages are all reads (every non-GET request is still refused), so the navigation base is the origin root.
      base = "/";
    }
  } else if (target) {
    throw new Error(`unknown demo target kind: ${target.kind}`);
  }
  // `gate` is the one mutable part: whether the scratch daemon has proven itself lately (never for a plain target).
  const gate = t.scratch ? { verified: false, verifiedAt: 0, attestedAt: [], inflight: null, consented: false } : null;
  return Object.freeze({ appOrigin: origin, launchUrl: exact, launchPath: base, target: Object.freeze(t), gate });
}

/** Whether `pathname` is the policy's launch path or below it (segment boundary). */
export function underPath(pathname, base) {
  return base === "/" ? String(pathname).startsWith("/") : pathname === base || String(pathname).startsWith(base + "/");
}

/**
 * The decision for one request: `{allow, reason}`. `nav` is what the request loads: `"app"` = a document of the
 * frame the storyline drives (or a frame inside it), `"stage"` = the stage page's own frame, `null` = a subresource.
 */
export function decide(policy, { method, url, nav = null }) {
  const m = String(method).toUpperCase();
  let u;
  try { u = new URL(String(url)); } catch { return { allow: false, reason: "unparseable URL" }; }
  if (nav === "stage") return { allow: false, reason: "the stage page never navigates" };
  if (!/^https?:$/.test(u.protocol)) {
    // A document from data:, blob: or about: would replace the app with something it never served.
    if (nav === "app") return { allow: false, reason: `a ${u.protocol} document in the app frame` };
    // As a subresource they never leave the browser.
    return { allow: ["data:", "blob:"].includes(u.protocol), reason: `scheme ${u.protocol}` };
  }
  if (u.origin !== policy.appOrigin) return { allow: false, reason: "not the app's origin" };
  if (nav === "app") {
    // Studio's navigation base is the origin root: a document there is a Studio page, never a daemon handler.
    if (policy.target.studio === true && !studioPagePath(u.pathname) && !(m === "GET" && editorEntryPath(u.pathname))) return { allow: false, reason: "a daemon endpoint, not a Studio page" };
    if (!underPath(u.pathname, policy.launchPath)) return { allow: false, reason: `the app frame left ${policy.launchPath}` };
    return m === "GET" || m === "HEAD" ? { allow: true, reason: "a page of the app" } : { allow: false, reason: "a form that writes" };
  }
  if (POLICY_SAFE.has(m)) return { allow: true, reason: "read" };
  if (m === "POST" && policy.target.kind === "crew_app" && u.pathname === policy.target.queryPath && !u.search) {
    return { allow: true, reason: "the launched app's query (a named read)" };
  }
  // The governed write path: only a scratch daemon that proved itself (attestScratch) takes writes, minus the deny list.
  if (policy.gate && policy.gate.verified === true) return { ...scratchWrite(u.pathname, m, policy.gate.consented === true), write: true };
  return { allow: false, reason: policy.gate ? "a write, and the scratch daemon is not attested" : "a write" };
}

/**
 * Whether a WebSocket may connect: exactly the app origin's `/ws` (crew's event stream) on a crew app or on crew's own
 * origin (Studio's pages, `target.studio`), else never. The socket is read-only either way: page frames are dropped.
 */
export function wsAllowed(policy, wsUrl) {
  if (policy.target.kind !== "crew_app" && policy.target.studio !== true) return false;
  try {
    const u = new URL(String(wsUrl));
    const http = u.protocol === "ws:" ? "http:" : u.protocol === "wss:" ? "https:" : null;
    // `/ws?` (an empty query) is not `/ws`: the serialised URL must carry no `?` at all.
    return http !== null && `${http}//${u.host}` === policy.appOrigin && u.pathname === "/ws" && !u.search && !u.hash && !String(wsUrl).includes("?");
  } catch {
    return false;
  }
}

/** Runs in every frame before the app's own scripts: no web workers (their sockets bypass routeWebSocket). */
export const NO_WORKERS_SCRIPT = `(() => {
  for (const k of ["Worker", "SharedWorker"]) {
    try { Object.defineProperty(globalThis, k, { value: undefined, configurable: false, writable: false }); } catch {}
  }
})();`;

/**
 * Arm the policy on a Playwright context. `navOf(frame)` says what a frame is: "app" (the frame the storyline drives
 * or one inside it), "stage" (the stage page's main frame) or null. Returns `{blocked, diagnostics}`: `blocked` fails
 * the take; `diagnostics` (refused sockets, dropped page frames) do not.
 */
export async function armPolicy(context, policy, { navOf = () => "app", onBlocked = () => {} } = {}) {
  const blocked = [];
  const push = blocked.push.bind(blocked);
  // Every refusal is also reported as it happens (the recorder notes WHEN, for the failure's moment in the video).
  blocked.push = (...items) => { onBlocked(); return push(...items); };
  const diagnostics = { ws_refused: [], ws_frames_dropped: 0, ws_frames_sent: 0, writes: [] };
  if (policy.gate) {
    // The proof comes first: no scratch write is ever decided on an origin that has not signed a fresh challenge.
    const a = await attestScratch(policy);
    if (!a.ok) throw Object.assign(new Error(`the scratch daemon did not prove itself: ${a.reason}`), { code: "scratch_not_attested" });
    diagnostics.scratch = { id: policy.target.scratch.id, origin: policy.appOrigin, attested_at: policy.gate.attestedAt };
    // Sockets carry the person's frames for as long as the page lives: the proof is renewed in the background and a
    // failed renewal drops every later frame (a socket never inherits a stale proof).
    const renew = setInterval(() => { void attestScratch(policy); }, ATTEST_MAX_AGE_MS / 3);
    renew.unref();
    context.on("close", () => clearInterval(renew));
  }

  await context.addInitScript({ content: NO_WORKERS_SCRIPT });
  // Studio emits usage events on first paint. Opt out in this disposable recording context
  // before the UI loads. Keep the request guard unchanged, including for analytics posts.
  if (policy.target.studio === true || policy.target.kind === "crew_app") {
    await context.addInitScript((origin) => {
      if (window !== window.top || location.origin !== origin) return;
      try { localStorage.setItem("wicked.studio.usage", "off"); }
      catch { /* Studio also skips usage when browser storage is unavailable. */ }
    }, policy.appOrigin);
  }
  // A worker that started anyway (a frame the init script missed) or a second page is a refusal, never ignored.
  context.on("page", (page) => {
    page.on("worker", (w) => blocked.push(`a web worker started (${w.url()}): workers are not allowed while recording`));
  });
  await context.route("**/*", async (route) => {
    const req = route.request();
    let nav = null;
    try { nav = req.isNavigationRequest() ? navOf(req.frame()) : null; } catch { /* a request with no frame */ }
    // Point-of-use check: a write is decided on a proof no older than ATTEST_MAX_AGE_MS.
    if (policy.gate && !POLICY_SAFE.has(req.method().toUpperCase()) && Date.now() - policy.gate.verifiedAt > ATTEST_WRITE_AGE_MS) await attestScratch(policy);
    const d = decide(policy, { method: req.method(), url: req.url(), nav });
    let row = null;
    if (d.allow && d.write) {
      // Logged without query or body: the receipt names what was written, never what it carried.
      row = { t: new Date().toISOString(), method: req.method().toUpperCase(), path: new URL(req.url()).pathname, status: null };
      diagnostics.writes.push(row);
      diagnostics.scratch = { ...diagnostics.scratch, attested_at: policy.gate.attestedAt };
    }
    if (!d.allow) {
      blocked.push(`${req.method()} ${req.url()} (${d.reason})`);
      return route.abort("blockedbyclient");
    }
    if (!/^https?:/i.test(req.url())) return route.fallback();
    const m = req.method().toUpperCase();
    if (nav === null && (m === "GET" || m === "HEAD" || m === "OPTIONS")) {
      // The app's own reads stream as usual (an event stream must not be buffered). A redirect off the app's port
      // meets the jail; a redirect on it is still a read of the app.
      return route.fallback();
    }
    // Documents and the query POST: Playwright routes only a request's FIRST url and the browser follows a redirect
    // without asking again, so the chain is walked here and every hop decided before the browser sees any of it.
    try {
      let url = req.url();
      const chainStart = performance.now(); // monotonic: a clock correction must not stretch the budget
      for (let hop = 0; ; hop++) {
        const budget = hopTimeoutMs(chainStart);
        if (budget === 0) {
          blocked.push(chainBudgetSpent(m, url));
          return route.abort("timedout");
        }
        const nonce = row !== null ? crypto.randomBytes(16).toString("hex") : null;
        const r = await route.fetch({ url, maxRedirects: 0, timeout: budget, ...(nonce !== null ? { headers: { ...req.headers(), "x-wicked-scratch-nonce": nonce } } : {}) });
        const status = r.status();
        if (row !== null) {
          row.status = status;
          if (!writeProofOk(policy, nonce, r.headers()["x-wicked-scratch-proof"])) {
            // The write was answered, but not by the scratch daemon: nothing reaches the page, the take fails.
            policy.gate.verified = false;
            row.status = null;
            blocked.push(`${m} ${url} (answered by an origin that did not prove it is the scratch daemon)`);
            return route.abort("blockedbyclient");
          }
        }
        const location = r.headers()["location"];
        if (status < 300 || status >= 400 || !location) {
          // The query POST is answered with what was fetched (a read must not run twice). A document is let
          // through to the browser's own request instead: a document the route fulfilled has no network address
          // in Chromium's eyes, and its loopback requests (its socket) would then be refused as a public page's.
          // A checked redirect chain is followed by the browser the same way.
          // A write (or the query POST) is answered with what was fetched: it must not run twice.
          return m === "GET" || m === "HEAD" ? route.fallback() : route.fulfill({ response: r });
        }
        if (m !== "GET" && m !== "HEAD") {
          blocked.push(`${m} ${url} (a redirected ${m}: the recorder follows none)`);
          return route.abort("blockedbyclient");
        }
        if (hop >= MAX_HOPS) {
          blocked.push(`${m} ${req.url()} (more than ${MAX_HOPS} redirects)`);
          return route.abort("blockedbyclient");
        }
        const next = new URL(location, url).href;
        const hd = decide(policy, { method: m, url: next, nav });
        if (!hd.allow) {
          blocked.push(`${m} ${next} (a redirect from ${url}: ${hd.reason})`);
          return route.abort("blockedbyclient");
        }
        url = next;
      }
    } catch {
      return route.abort("failed");
    }
  });
  if (typeof context.routeWebSocket !== "function") {
    throw Object.assign(new Error("the recorder's request policy needs Playwright 1.48 or newer (BrowserContext.routeWebSocket)"), { code: "recorder_deps_missing" });
  }
  await context.routeWebSocket(/.*/, (ws) => {
    if (!wsAllowed(policy, ws.url())) {
      diagnostics.ws_refused.push(ws.url());
      ws.close();
      return;
    }
    ws.connectToServer();
    // A page-side handler stops the page's frames from being forwarded; the server's still arrive. Scratch or not, the page
    // sends nothing over the socket: crew's `/ws` takes no inbound command, so a forwarded frame would only be an unlogged,
    // undenied channel (every real action is an HTTP write, listed in the receipt).
    ws.onMessage(() => { diagnostics.ws_frames_dropped += 1; });
  });
  return { blocked, diagnostics };
}
