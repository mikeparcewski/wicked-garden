// SPDX-License-Identifier: MIT
// SPDX-FileCopyrightText: __YEAR__ the __SERVER_NAME__ authors
import { FastMCP } from "fastmcp";
import { expect, it, vi } from "vitest";
import { z } from "zod";
import type { Session } from "../src/auth.js";
import { loadConfig } from "../src/config.js";
import { getLogger } from "../src/logging.js";
import { tracer } from "../src/telemetry.js";
import { defineTool } from "../src/tools/registry.js";

it("logs and traces the same per-call ID, keeping a supplied request ID", async () => {
  const config = loadConfig({});
  const server = new FastMCP<Session>({ name: config.key, version: "0.1.0" });
  const added = vi.spyOn(server, "addTool");
  const span = vi.spyOn(tracer, "startActiveSpan");
  const logged: unknown[] = [];
  try {
    defineTool(server, config, {
      name: "probe",
      description: "Check the request logger",
      parameters: z.object({}),
      execute: async () => {
        logged.push(getLogger().getContext().requestId);
        return "ok";
      },
    });
    const { execute } = added.mock.calls[0]![0];
    // An ordinary stdio call has a JSON-RPC ID but no optional _meta.requestId.
    for (const context of [{}, {}, { requestId: "" }, { requestId: "  " }, { requestId: "client-7" }]) {
      await execute({}, context as Parameters<typeof execute>[1]);
    }
    const generated = expect.stringMatching(/^call-[0-9a-f-]{36}$/);
    expect(logged).toEqual([generated, generated, generated, generated, "client-7"]);
    expect(new Set(logged).size).toBe(logged.length);
    logged.forEach((id, i) => {
      expect(span).toHaveBeenNthCalledWith(i + 1, "mcp.tool.call", expect.objectContaining({
        attributes: expect.objectContaining({ "mcp.request.id": id }),
      }), expect.any(Function));
    });
  } finally {
    span.mockRestore();
    added.mockRestore();
  }
});
