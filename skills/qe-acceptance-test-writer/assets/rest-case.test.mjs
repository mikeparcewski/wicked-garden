// An acceptance case for a server made by `wicked-garden-mcp-scaffold --rest` (wicked-core#2109).
// wicked-core runs the server from the builder's tree and runs this file in a separate container
// under the node test runner with the TAP reporter: no tree, no node_modules, only node: builtins.
// The case is an HTTP client of ACCEPT_URL. It runs the server's upstream itself, as a stub on
// 127.0.0.1:18081, where the manifest's prepare step points the server. Keep the test() blocks
// the plan's step claims, drop the others, and add one for any claim the template lacks.
import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";

// ---- FILL from the plan's ACCEPTANCE-CASE step ----
const TOOL = "__TOOL__"; // the tool under test
const ARGS = {}; // its arguments
// The upstream request the tool must make: its method, its path as the server sends it (query
// included), the headers it must carry (the server's credential: "Bearer wicked-accept-dummy"
// for the bearer scheme, "Bearer stub-access" for oauth2) and, for a tool that sends one, its JSON
// body (undefined: not checked). Then what the stub answers, a 2xx with any JSON value.
const UPSTREAM = {
  method: "GET",
  path: "__UPSTREAM_PATH__",
  headers: { authorization: "Bearer wicked-accept-dummy" },
  requestBody: undefined,
  status: 200,
  body: { __UPSTREAM_BODY__: true },
};
const TOKEN_PATH = null; // oauth2-client-credentials only: the tokenUrl's path, e.g. "/oauth/token"
// ---- end FILL ----

const BEARER = "wicked-accept-bearer"; // ggignore: made-up local test bearer, the manifest's MCP_SERVER_BEARER
const BASE = (process.env.ACCEPT_URL ?? "").replace(/\/+$/, "");
if (!BASE) throw new Error("ACCEPT_URL is not set: the engine runs this case");
const isObject = (v) => v !== null && typeof v === "object";
if (TOOL.startsWith("__") || UPSTREAM.path.startsWith("__") || (isObject(UPSTREAM.body) && "__UPSTREAM_BODY__" in UPSTREAM.body)) {
  throw new Error("fill the case: TOOL, ARGS and UPSTREAM are still the template's");
}
const AUTH = { authorization: `Bearer ${BEARER}` };
const WRONG = { authorization: "Bearer not-the-bearer" };

const seen = [];
const stub = createServer((req, res) => {
  let body = "";
  req.setEncoding("utf8");
  req.on("data", (chunk) => (body += chunk));
  req.on("end", () => {
    seen.push({ method: req.method, path: req.url, headers: req.headers, body });
    const json = (status, value) =>
      res.writeHead(status, { "content-type": "application/json", connection: "close" }).end(JSON.stringify(value));
    if (TOKEN_PATH !== null && req.method === "POST" && req.url === TOKEN_PATH) {
      return json(200, { access_token: "stub-access", token_type: "bearer", expires_in: 3600 });
    }
    if (req.method === UPSTREAM.method && req.url === UPSTREAM.path) return json(UPSTREAM.status, UPSTREAM.body);
    return json(404, { error: "the stub has no such route" });
  });
});
before(() => new Promise((resolve, reject) => stub.once("error", reject).listen(18081, "127.0.0.1", resolve)));
after(() => new Promise((resolve) => {
  stub.close(resolve);
  stub.closeAllConnections();
}));

// One JSON-RPC message to /mcp. A 2xx reply is JSON or an event stream that carries the reply.
async function rpc(message, session, headers = AUTH) {
  const res = await fetch(`${BASE}/mcp`, {
    method: "POST",
    headers: {
      ...headers,
      "content-type": "application/json",
      accept: "application/json, text/event-stream",
      ...(session ? { "mcp-session-id": session } : {}),
    },
    body: JSON.stringify({ jsonrpc: "2.0", ...message }),
  });
  const text = await res.text();
  let frames = [];
  if (res.ok && (res.headers.get("content-type") ?? "").includes("text/event-stream")) {
    frames = text.split(/\r?\n/).filter((l) => l.startsWith("data:") && l.slice(5).trim()).map((l) => JSON.parse(l.slice(5)));
  } else if (res.ok && text.trim()) {
    frames = [JSON.parse(text)];
  }
  return { status: res.status, session: res.headers.get("mcp-session-id") ?? session, reply: frames.find((f) => f.id === message.id) };
}

const INIT = { method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "wicked-accept", version: "0" } } };

async function mcpSession() {
  const init = await rpc({ id: 1, ...INIT });
  assert.equal(init.status, 200);
  assert.ok(init.reply?.result?.serverInfo, "initialize answered with serverInfo");
  const ack = await rpc({ method: "notifications/initialized" }, init.session);
  assert.ok(ack.status >= 200 && ack.status < 300, `notifications/initialized: HTTP ${ack.status}`);
  return init.session;
}

async function restCall(headers = AUTH) {
  return fetch(`${BASE}/api/tools/${TOOL}`, {
    method: "POST",
    headers: { ...headers, "content-type": "application/json" },
    body: JSON.stringify(ARGS),
  });
}

async function status(response) {
  const res = await response;
  await res.body?.cancel();
  return res.status;
}

// The one upstream call since `seen` was cleared, as UPSTREAM describes it.
function assertUpstreamCalled() {
  const calls = seen.filter((r) => r.path !== TOKEN_PATH);
  assert.deepEqual(calls.map((r) => `${r.method} ${r.path}`), [`${UPSTREAM.method} ${UPSTREAM.path}`]);
  for (const [name, value] of Object.entries(UPSTREAM.headers)) assert.equal(calls[0].headers[name.toLowerCase()], value, name);
  if (UPSTREAM.requestBody !== undefined) assert.deepEqual(JSON.parse(calls[0].body), UPSTREAM.requestBody);
}

// A tool result carries the stub's body: a string as is, any other value as its JSON.
function assertCarriesUpstreamBody(result) {
  assert.notEqual(result.isError, true, JSON.stringify(result));
  const text = result.content[0].text;
  if (typeof UPSTREAM.body === "string") assert.equal(text, UPSTREAM.body);
  else assert.deepEqual(JSON.parse(text), UPSTREAM.body);
}

test("the MCP endpoint and the REST surface refuse a missing or wrong bearer", async () => {
  for (const headers of [{}, WRONG]) {
    assert.equal((await rpc({ id: 1, ...INIT }, undefined, headers)).status, 401);
    assert.equal(await status(restCall(headers)), 401);
    assert.equal(await status(fetch(`${BASE}/api/openapi.json`, { headers })), 401);
  }
});

test("the OpenAPI document lists the tool", async () => {
  const res = await fetch(`${BASE}/api/openapi.json`, { headers: AUTH });
  assert.equal(res.status, 200);
  const doc = await res.json();
  assert.equal(doc.openapi, "3.1.0");
  assert.ok(Object.hasOwn(doc.paths, `/tools/${TOOL}`), `paths: ${Object.keys(doc.paths).join(", ")}`);
});

test("MCP tools/list lists the tool", async () => {
  const session = await mcpSession();
  const listed = await rpc({ id: 2, method: "tools/list", params: {} }, session);
  assert.equal(listed.status, 200);
  assert.ok(listed.reply.result.tools.some((t) => t.name === TOOL));
});

test("a REST call and an MCP tools/call each reach the upstream and answer its body", async () => {
  seen.length = 0;
  const res = await restCall();
  assert.equal(res.status, 200);
  const rest = await res.json();
  assertUpstreamCalled();
  assertCarriesUpstreamBody(rest);

  const session = await mcpSession();
  seen.length = 0;
  const called = await rpc({ id: 3, method: "tools/call", params: { name: TOOL, arguments: ARGS } }, session);
  assert.equal(called.status, 200);
  assertUpstreamCalled();
  assert.deepEqual(called.reply.result, rest);
});
