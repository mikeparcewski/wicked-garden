category: security
The editor and MCP server install steps send their unit's capability only to a daemon on this machine, directly: a configured HTTP proxy is not used, a redirect is refused, and any other address stops the install before anything is sent. (Fixes #1711)
