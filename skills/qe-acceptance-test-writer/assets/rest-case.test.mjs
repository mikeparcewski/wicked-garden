// An acceptance case for a `--rest` MCP server (wicked-core#2109). wicked-core runs the server
// from the builder's tree and runs this file in a separate container under the node test
// runner with the TAP reporter: no tree, no node_modules, only node: builtins. The case is an HTTP client of ACCEPT_URL. It runs the server's upstream
// itself, as a stub on 127.0.0.1:18081, where the manifest's prepare step points the server.
import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";

// ---- FILL from the plan's ACCEPTANCE-CASE step ----
const TOOL = "__TOOL__"; // the tool under test
const ARGS = {}; // its arguments
// The upstream request the tool must make (path as the server sends it, query included) and
// what the stub answers. The REST and MCP results must carry this body.
const UPSTREAM = { method: "GET", path: "__UPSTREAM_PATH__", status: 200, body: { __UPSTREAM_BODY__: true } };
const TOKEN_PATH = null; // oauth2-client-credentials only: the tokenUrl's path, e.g. "/oauth/token"
// ---- end FILL ----

const BEARER = "wicked-accept-bearer"; // ggignore: made-up local test bearer; serve.env MCP_SERVER_BEARER
const BASE = process.env.ACCEPT_URL;
if (!BASE) throw new Error("ACCEPT_URL is not set: the engine runs this case");
if (TOOL.startsWith("__") || UPSTREAM.path.startsWith("__") || "__UPSTREAM_BODY__" in UPSTREAM.body) {
  throw new Error("fill the case: TOOL, ARGS and UPSTREAM are still the template's");
}
const AUTH = { authorization: `Bearer ${BEARER}` };

const seen = [];
const stub = createServer((req, res) => {
  seen.push({ method: req.method, path: req.url });
  req.resume();
  const json = (status, body) => res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
  if (TOKEN_PATH !== null && req.method === "POST" && req.url === TOKEN_PATH) {
    return json(200, { access_token: "stub-access", token_type: "bearer", expires_in: 3600 });
  }
  if (req.method === UPSTREAM.method && req.url === UPSTREAM.path) return json(UPSTREAM.status, UPSTREAM.body);
  return json(404, { error: "the stub has no such route" });
});
before(() => new Promise((resolve, reject) => stub.once("error", reject).listen(18081, "127.0.0.1", resolve)));
after(() => new Promise((resolve) => stub.close(resolve)));

// One JSON-RPC message to /mcp. The reply is JSON or an event stream that ends with the reply.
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
  const frames = !res.ok ? [] : (res.headers.get("content-type") ?? "").includes("text/event-stream")
    ? text.split("\n").filter((l) => l.startsWith("data:")).map((l) => JSON.parse(l.slice(5)))
    : text.trim() ? [JSON.parse(text)] : [];
  return { status: res.status, session: res.headers.get("mcp-session-id") ?? session, reply: frames.find((f) => f.id === message.id) };
}

const INIT = { method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "wicked-accept", version: "0" } } };

async function mcpSession() {
  const init = await rpc({ id: 1, ...INIT });
  assert.equal(init.status, 200);
  assert.ok(init.reply?.result?.serverInfo, "initialize answered with serverInfo");
  await rpc({ method: "notifications/initialized" }, init.session);
  return init.session;
}

function restCall(headers = AUTH) {
  return fetch(`${BASE}/api/tools/${TOOL}`, {
    method: "POST",
    headers: { ...headers, "content-type": "application/json" },
    body: JSON.stringify(ARGS),
  });
}

test("the MCP endpoint and the REST surface refuse a request without the bearer", async () => {
  assert.equal((await rpc({ id: 1, ...INIT }, undefined, {})).status, 401);
  assert.equal((await restCall({})).status, 401);
  assert.equal((await fetch(`${BASE}/api/openapi.json`)).status, 401);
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
  assert.ok(listed.reply.result.tools.some((t) => t.name === TOOL));
});

test("a REST call reaches the upstream and answers its body, as MCP tools/call does", async () => {
  seen.length = 0;
  const res = await restCall();
  assert.equal(res.status, 200);
  const rest = await res.json();
  assert.deepEqual(seen.filter((r) => r.path !== TOKEN_PATH), [{ method: UPSTREAM.method, path: UPSTREAM.path }]);
  assert.deepEqual(JSON.parse(rest.content[0].text), UPSTREAM.body);

  const session = await mcpSession();
  const called = await rpc({ id: 3, method: "tools/call", params: { name: TOOL, arguments: ARGS } }, session);
  assert.deepEqual(called.reply.result, rest);
});
