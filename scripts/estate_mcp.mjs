#!/usr/bin/env node
/**
 * estate_mcp.mjs — start the wicked-estate MCP server over stdio for a host that loads garden as
 * a plugin (Codex: `.codex-plugin/mcp.json` runs `wicked-garden run scripts/estate_mcp.mjs`).
 *
 * The binary is found the way garden's own estate client finds it
 * (`scripts/_estate_client.py` `resolve_mcp_bin`), so the plugin and the skills talk to the same
 * binary and no install path is written into the manifest:
 *
 *   1. WICKED_ESTATE_MCP_BIN, when it names an existing file;
 *   2. `wicked-estate-mcp` on PATH — an executable file, as `shutil.which` requires (PATHEXT on
 *      Windows);
 *   3. ~/.local/bin/wicked-estate-mcp (or `.exe`).
 *
 * stdin/stdout/stderr are inherited (the MCP stream passes straight through), the caller's cwd is
 * kept (the binary resolves its store from it), and arguments after the script name are passed
 * on. The read-only and governed-unit rules of `_estate_client.py` apply here too: `--readonly`
 * is added when WICKED_ESTATE_READONLY / WICKED_GOVERNED is truthy or a run marker
 * (WICKED_RUN_ID, WICKED_GATE_SCOPE, WICKED_WRITE_ROOTS) is set — estate only honours the
 * literal flag — and a governed unit with no pinned store (--db, WICKED_ESTATE_DB, WICKED_HOME,
 * WICKED_MEMORY_DB, or a team WICKED_STORE_URL) is refused rather than pointed at the operator's default
 * stores. Store selection follows `_estate_client.py` too: a Postgres pin (`--db`, WICKED_ESTATE_DB,
 * or the team WICKED_STORE_URL) is trimmed once, must carry `?schema=<name>`, and reaches estate in
 * its ENVIRONMENT only (WICKED_STORE_URL plus the identical legacy WICKED_ESTATE_DB), never on argv;
 * WICKED_RUNTIME (crew auth) is dropped; an explicit local graph pin under a team store wins and is
 * warned about on stderr. The exit code is the server's; SIGINT/SIGTERM/SIGHUP are forwarded. When no binary is found
 * it writes one JSON line on stderr — {"ok": false, "reason": …, "tried": […]} — and exits 1, so
 * the host reports a failed MCP server rather than a hung one.
 *
 * Pure helpers are exported for tests (tests/test_codex_plugin_manifest.py).
 */
import { accessSync, constants as fsConstants, realpathSync, statSync } from "node:fs";
import { spawn } from "node:child_process";
import { homedir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const MCP_BIN_NAME = "wicked-estate-mcp";
export const OVERRIDE_ENV = "WICKED_ESTATE_MCP_BIN";

function isFile(p) {
  try {
    return statSync(p).isFile();
  } catch {
    return false;
  }
}

/** shutil.which's test: a regular file the user may execute (Windows has no execute bit). */
function isExecutableFile(p, platform = process.platform) {
  if (!isFile(p)) return false;
  if (platform === "win32") return true;
  try {
    accessSync(p, fsConstants.X_OK);
    return true;
  } catch {
    return false;
  }
}

/**
 * Resolve the estate MCP binary. Returns { bin, tried } — `bin` is null when nothing qualifies.
 * `env`, `platform`, `home` and `fileExists` are seams for tests.
 */
export function resolveEstateMcpBin({
  env = process.env,
  platform = process.platform,
  home = homedir(),
  fileExists = isFile,
  isExecutable = (p) => isExecutableFile(p, platform),
} = {}) {
  const p = platform === "win32" ? path.win32 : path.posix;
  const tried = [];
  const override = env[OVERRIDE_ENV];
  if (override) {
    tried.push(`${OVERRIDE_ENV}=${override}`);
    if (fileExists(override)) return { bin: override, tried };
  }
  const exts = platform === "win32"
    ? ["", ...(env.PATHEXT || ".COM;.EXE;.BAT;.CMD").split(";").filter(Boolean).map((e) => e.toLowerCase())]
    : [""];
  const pathVar = env.PATH ?? env.Path ?? "";
  for (const dir of pathVar.split(platform === "win32" ? ";" : ":")) {
    if (!dir) continue;
    for (const ext of exts) {
      const candidate = p.join(dir, MCP_BIN_NAME + ext);
      // PATH entries must be executable (as shutil.which requires); the override and
      // ~/.local/bin only need to be files, exactly as _estate_client.py checks them.
      if (isExecutable(candidate)) return { bin: candidate, tried: [...tried, "PATH"] };
    }
  }
  tried.push("PATH");
  const local = p.join(home, ".local", "bin");
  for (const name of [MCP_BIN_NAME, `${MCP_BIN_NAME}.exe`]) {
    const candidate = p.join(local, name);
    tried.push(candidate);
    if (fileExists(candidate)) return { bin: candidate, tried };
  }
  return { bin: null, tried };
}

const GOVERNED_MARKERS = ["WICKED_RUN_ID", "WICKED_GATE_SCOPE", "WICKED_WRITE_ROOTS"];
const STORE_PIN_ENV = ["WICKED_ESTATE_DB", "WICKED_HOME", "WICKED_MEMORY_DB"];
const STORE_URL_ENV = "WICKED_STORE_URL";
const DOMAIN_STORE_ENV = ["WICKED_MEMORY_DB", "WICKED_KNOWLEDGE_DB", "WICKED_XEDGE_DB"];
export const PG_REDACTED = "[configured Postgres store]";
const truthy = (v) => !["", "0", "false", "no"].includes(String(v ?? "").trim().toLowerCase());

/** `_estate_client.classify_store` (and wicked-crew `classifyEstateStore`): a Postgres pin is
 *  trimmed, a local filename keeps its bytes; the scheme test is case-insensitive. */
export function classifyStore(spec) {
  const trimmed = String(spec).trim();
  const postgres = /^postgres(?:ql)?:\/\//i.test(trimmed);
  return { spec: postgres ? trimmed : spec, postgres };
}

/** `_estate_client.pg_spec_problem`: why a normalised Postgres spec cannot be used. Never echoes it. */
export function pgSpecProblem(spec, source) {
  if (!spec.startsWith("postgres://") && !spec.startsWith("postgresql://")) {
    return `${source} names a Postgres store with an uppercase scheme: use lowercase postgres:// or postgresql://`;
  }
  if (spec.includes("#")) return `${source} names a Postgres store with a # fragment: percent-encode it as %23`;
  const at = spec.indexOf("?");
  const schemas = at < 0 ? [] : new URLSearchParams(spec.slice(at + 1)).getAll("schema");
  if (schemas.length === 0 || schemas.some((value) => !value.trim())) {
    return `${source} names a Postgres store without ?schema=<name>: a team store URL must carry a non-blank schema (one schema per store); refusing before connecting`;
  }
  return null;
}

/** `_estate_client.redact`: configured Postgres specs (raw and trimmed, longest first, so one
 *  URL that prefixes another never leaves a remainder), then any postgres:// URL. `extra` holds
 *  specs given on the launcher's own argv (`--db`). */
export function redactPostgres(text, env = process.env, extra = []) {
  let out = String(text);
  const specs = new Set();
  for (const raw of [...[STORE_URL_ENV, "WICKED_ESTATE_DB", ...DOMAIN_STORE_ENV].map((key) => envValue(env, key)), ...extra]) {
    if (!raw) continue;
    const { spec, postgres } = classifyStore(raw);
    if (postgres) [raw, spec].forEach((s) => specs.add(s));
  }
  for (const spec of [...specs].sort((a, b) => b.length - a.length)) out = out.split(spec).join(PG_REDACTED);
  return out.replace(/\bpostgres(?:ql)?:\/+[^\s"<>\\]+/gi, PG_REDACTED);
}

/** A variable by name; Windows names are case-insensitive, so match them upper-cased. */
function envValue(env, key) {
  return env[key] ?? env[Object.keys(env).find((k) => k.toUpperCase() === key) ?? key];
}

/**
 * The argv to hand estate, or the reason to refuse — `_estate_client.parse_cli_flags()`,
 * `read_only()`, `governed_refusal()` and `mcp_argv()` applied to the launcher's own argv and
 * environment. Accepted flags: `--readonly`, `--governed`, `--db <path>` / `--db=<path>`
 * (anywhere); any other `--flag` is refused (a misspelt `--read-only` must never reach a
 * write-capable server). The child argv is `[--readonly] [--db <path>] …positionals`, the only
 * `--db` spelling estate reads.
 */
export function estateArgv(argv, env = process.env) {
  let readonlyFlag = false;
  let governedFlag = false;
  let db = null;
  const rest = [];
  for (let i = 0; i < argv.length; i += 1) {
    const tok = argv[i];
    if (tok === "--readonly") readonlyFlag = true;
    else if (tok === "--governed") governedFlag = true;
    else if (tok === "--db") {
      const value = argv[i + 1];
      if (!value || value.startsWith("-")) return { usage: "--db requires a store path" };
      db = value;
      i += 1;
    } else if (tok.startsWith("--db=")) {
      const value = tok.slice("--db=".length);
      if (!value) return { usage: "--db= requires a store path" };
      db = value;
    } else if (tok.startsWith("--") && tok.length > 2) {
      return { usage: `unknown flag ${JSON.stringify(tok)}: the estate launcher accepts --readonly, --governed and --db <path> only (spell --readonly exactly)` };
    } else rest.push(tok);
  }
  const marker = governedFlag ? "--governed"
    : truthy(env.WICKED_GOVERNED) ? "WICKED_GOVERNED"
    : GOVERNED_MARKERS.find((k) => String(env[k] ?? "").trim());
  // One classification per pin; every later use reads the normalised value.
  const team = classifyStore(envValue(env, STORE_URL_ENV) ?? "");
  const envDb = envValue(env, "WICKED_ESTATE_DB");
  let graph = null;
  let source = null;
  if (db) [graph, source] = [classifyStore(db), "--db"];
  else if (envDb) [graph, source] = [classifyStore(envDb), "WICKED_ESTATE_DB"];
  else if (team.postgres) [graph, source] = [team, STORE_URL_ENV];
  // Upper-cased compare: Windows env names are case-insensitive (crew's estateChildEnv does the same).
  const childEnv = Object.fromEntries(Object.entries(env).filter(([k]) => !["WICKED_RUNTIME", STORE_URL_ENV].includes(k.toUpperCase())));
  for (const key of Object.keys(childEnv)) {
    const name = key.toUpperCase();
    if (!DOMAIN_STORE_ENV.includes(name) || !childEnv[key]) continue;
    const selected = classifyStore(childEnv[key]);
    const problem = selected.postgres ? pgSpecProblem(selected.spec, name) : null;
    if (problem) return { refusal: problem };
    childEnv[key] = selected.spec;
  }
  const setEstateDb = (value) => {
    // One WICKED_ESTATE_DB in the child, whatever case the parent spelled it in.
    for (const key of Object.keys(childEnv)) if (key.toUpperCase() === "WICKED_ESTATE_DB") delete childEnv[key];
    childEnv.WICKED_ESTATE_DB = value;
  };
  if (graph?.postgres) {
    const problem = pgSpecProblem(graph.spec, source);
    if (problem) return { refusal: problem };
    // Env only (a password on argv is readable via ps). The identical legacy WICKED_ESTATE_DB pin
    // makes current estate refuse a PG graph loudly rather than serve a local default (crew#2124).
    childEnv[STORE_URL_ENV] = graph.spec;
    setEstateDb(graph.spec);
  } else if (graph && source === "--db") {
    setEstateDb(graph.spec);
  }
  const warning = team.postgres && graph && !graph.postgres
    ? `warning: ${STORE_URL_ENV} names a team Postgres store, but ${source} names a local store; estate serves that local store, not the team store`
    : null;
  const pinned = !!db || STORE_PIN_ENV.some((k) => String(env[k] ?? "").trim()) || team.postgres;
  if (marker && !pinned) {
    return { refusal: `governed unit (${marker} is set) but no estate store is pinned: set ${STORE_PIN_ENV.join(" / ")} (or ${STORE_URL_ENV} for a team store) or pass --db; refusing to start wicked-estate-mcp against the operator's default stores` };
  }
  const readOnly = readonlyFlag || !!marker || truthy(env.WICKED_ESTATE_READONLY);
  const argvDb = graph && source === "--db" && !graph.postgres ? ["--db", graph.spec] : [];
  return { argv: [...(readOnly ? ["--readonly"] : []), ...argvDb, ...rest], env: childEnv, warning };
}

function main(argv) {
  const plan = estateArgv(argv);
  // Every diagnostic line is redacted whole (reason and `tried`), including a spec given as --db.
  const dbArgs = argv.flatMap((tok, i) => tok === "--db" ? [argv[i + 1] ?? ""] : tok.startsWith("--db=") ? [tok.slice(5)] : []);
  const fail = (obj) => process.stderr.write(JSON.stringify(obj, (_key, value) =>
    typeof value === "string" ? redactPostgres(value, process.env, dbArgs) : value) + "\n");
  if (plan.usage || plan.refusal) {
    fail({ ok: false, reason: plan.usage ?? plan.refusal, tried: [] });
    return process.exit(plan.usage ? 2 : 1);
  }
  if (plan.warning) process.stderr.write(`wicked-estate launcher: ${plan.warning}\n`);
  argv = plan.argv;
  const { bin, tried } = resolveEstateMcpBin();
  if (!bin) {
    fail({
      ok: false,
      reason: `${MCP_BIN_NAME} not found — install wicked-estate (npx wicked-installer install wicked-estate) or set ${OVERRIDE_ENV}`,
      tried,
    });
    return process.exit(1);
  }
  const child = spawn(bin, argv, { stdio: "inherit", shell: false, env: plan.env });
  for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) {
    process.on(sig, () => {
      try {
        child.kill(sig);
      } catch {
        /* already gone */
      }
    });
  }
  child.on("error", (err) => {
    fail({ ok: false, reason: `could not start ${bin}: ${err.message}`, tried });
    process.exit(1);
  });
  child.on("exit", (code, signal) => {
    process.exit(code ?? (signal ? 128 + (signalNumber(signal) || 1) : 1));
  });
}

function signalNumber(name) {
  return { SIGHUP: 1, SIGINT: 2, SIGKILL: 9, SIGTERM: 15 }[name];
}

function invokedDirectly() {
  try {
    return Boolean(process.argv[1]) && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}
if (invokedDirectly()) main(process.argv.slice(2));
