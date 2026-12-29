# Wicked Garden documentation

Start with a task you can check. Garden supplies skill files for coding
agents and scripts for selected checks. Your host, installed tools and
workflow determine which steps actually run.

| I want to… | Start here |
|---|---|
| Install Garden and try a first question | [Getting started](getting-started.md) |
| Integrate with a build, a team or an Estate store | [Architecture and integration](architecture.md) |
| Check an editor or inspect a data format | [Editor packs](../packs/README.md) and [data contracts](../schemas/README.md) |
| Repeat a browser scenario in CI | [Browser runner](../scripts/qe/runner/README.md) and [workflow templates](examples/README.md) |
| Understand the checks, limits and release status | [What’s tested, and the limits](whats-tested.md) |
| Choose a skill or a way to approach a task | [Domains](domains.md) and [work plans](v11/archetypes.md) |
| Add a code map, memory, a browser or a test ledger | [Required and optional tools](required-peers.md) |
| Require the repository’s tests before a push or merge | [Compile a repository check](compiler.md) |
| Share a procedure or write a specialist | [Extending the catalog](extending.md) and [cross-CLI skill format](cross-cli-skill-format.md) |
| See what the Claude Code output hook checks | [Output governance](outgov-per-turn.md) |
| Integrate the optional Python HTTP server | [Daemon API](daemon-api.md) |
| Understand restrictions on a Crew worker | [Seat sandbox limits](seat-limits.md) |
| Read older content imported into Estate | [Historical chunk format](brain-chunk-format.md) |

## Quick start

In a terminal run `npx wicked-installer`. Choose **Custom selection**,
**Wicked Garden**, confirm the products and select your agent. In Claude
Code, start a fresh session and say `wicked-garden setup` first. Other
supported hosts use the skills without Garden’s Claude Code hooks.

Ask the agent to use `wicked-garden-core` for help or
`wicked-garden-build-guide` to identify the commands your project runs in
CI. The [field guide](https://wg.wickedagile.com/) has more example
questions.

[Back to Garden](../README.md)
