# MCP tool contract

**TypeScript (the skeleton's contract):**

- Register every tool through `defineTool(server, config, tool)` (`src/tools/registry.ts`). It
  wraps `execute` in a `mcp.tool.call` span, a request-scoped child logger (`getLogger()`
  inside the handler), the `mcp.tool.calls` / `mcp.tool.duration` / `mcp.tool.errors`
  instruments, the per-tool rate limit (`rateLimitPerMin`) and `canAccess: requireSession`.
  Throw `UserError` for a failure the caller should see — it comes back as `isError`.
- **Generated tools (branch A)** come from `tools.json`: `src/tools/generated.ts` registers
  each entry with its JSON Schema (wrapped in fastmcp's `jsonSchemaAdapter` — fastmcp rejects
  a raw JSON Schema and the server would not start) and the annotations its class implies;
  an upstream error reaches the caller bounded, with the credential scrubbed; calls go through
  `src/rest.ts` — pinned to `baseUrl`, allowlisted arguments only, no redirects, auth and
  hop-by-hop headers never settable by an argument. **Hand-written tools (branch B)** follow
  `src/tools/example.ts`: a zod schema validated before the handler runs, honest annotations.
- **One secret variable**, `<SERVER>_TOKEN` (the bearer token, API key, basic password or
  OAuth2 client secret, as `auth.scheme` says). Every non-secret parameter — scheme, header,
  basic user, token URL, scopes, client id, base URL, rate limit — is committed in
  `mcp-server.config.json`. A missing secret fails at startup naming the variable. One
  variable is the contract because crew's broker and registry inject exactly one.
- **A query-parameter API key** (an OpenAPI `apiKey` scheme with `in: query`) is config, not a
  hand extension: `"auth": {"scheme": "api-key", "queryParam": "<name>", ...}`. The server adds
  it to the URL after the boundary check, no argument can set it, and it is scrubbed (raw and
  URL-encoded) from upstream error bodies exactly like a header credential — every credential
  the server sends goes through one carrier, `upstreamCredentials`.
- **Logging goes to stderr only** (loglayer; the console transport is bound to stderr),
  with trace ids stamped by the OpenTelemetry plugin and secrets redacted by name.
- **Telemetry is off by default:** the SDK arms its OTLP exporters only when
  `OTEL_EXPORTER_OTLP_ENDPOINT` is set.
- httpStream (`MCP_TRANSPORT=httpStream`) requires `MCP_SERVER_BEARER`; a request without it
  is refused with 401.
- Copy `test/contract/example.test.ts` once per tool; `npm test` runs them plus
  `test/conformance.test.ts`.

**Node/Python one-file servers:** each tool is one entry in the `TOOLS` table:
`description`, `inputSchema` (JSON Schema, `type: object`), `annotations` and a `handler`. A
handler returns text; a bad call raises `ToolError`, which comes back as `isError`.

**Every template — the rules the broker relies on:**

**The broker derives each tool's class from its annotations** (an operator override in the
registry wins), and the class decides its posture:

| Annotations | Class |
|---|---|
| `readOnlyHint: true` | read |
| an `annotations` object with `readOnlyHint` false or absent and `destructiveHint` true or absent | destructive |
| an `annotations` object with `readOnlyHint: false` and `destructiveHint: false` | write |
| no `annotations` object at all | **write** |

- Set `readOnlyHint: true` only when the tool changes nothing anywhere: no files, no
  remote state, no sent messages. The operator sees these annotations in the preview and
  can override a class; a false read claim is found at review, not hidden by it.
- Set `destructiveHint: false` only when the tool cannot delete or overwrite anything.
- Set `idempotentHint: true` only when repeating a call is harmless, and
  `openWorldHint: true` when the tool reaches a system outside the server.
- Tool names: letters, digits, `_` and `-`. No `/` (it splits the subject) and no `__`.
- Keep schemas stable. **A changed tool schema puts that tool back to unregistered** until
  the operator previews and approves it again; a renamed tool is a new tool.

**Secrets.** Read a credential from an environment variable (for example
`ACME_API_TOKEN`). At registration the operator stores the value in the broker, which injects
it into the server's environment at call time and nowhere else. Never log a secret, never
return it in a result, never accept it as a tool argument, and never write it into the repo
or a config file.

**stdout carries protocol frames only.** Log to stderr (the template's `log()`); one stray
`print` on stdout breaks the session.
