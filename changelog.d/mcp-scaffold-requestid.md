category: fixed
New TypeScript MCP servers now use the same request ID in logs and traces for each tool call. They keep the supplied ID or generate one when it is missing or blank.
