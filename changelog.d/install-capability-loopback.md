category: security
The editor and MCP server install scripts talk to the daemon directly: a configured HTTP proxy is not used and a redirect is refused. This holds for an install by hand too. When the script holds a unit's capability, it stops before anything is sent unless the daemon's address is a loopback one (`localhost`, `127.x.x.x` or `[::1]`). (Fixes #1711)
