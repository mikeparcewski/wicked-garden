# Inspect an MCP server in Studio

This pack supplies a viewer for an `mcp-server` artifact. It can list tools, resources
and prompts and display JSON-RPC traffic. Studio hosts the connection. A call made
through the inspector can affect the connected system. Start with a server and data
you control.

Read [the manifest](wicked-pack.json). It names the entry, its digest, the supported
protocols, surfaces and permissions. The editor requests `artifact.read`, `mcp.session`
and `ui.fullscreen`. Inspect the [HTML entry](editors/garden-mcp-inspector/index.html)
before granting those permissions.

## Check, preview and install

Use a Garden source checkout. From this directory, first check the pack with Python
3.10 or later. Export `WICKED_CREW_URL` with the origin of your own Crew instance for
the preview and host checks.

```sh
python3 ../../scripts/pack/check.py .
python3 ../../scripts/editor/install.py --dir . --dry-run
```

Read the proposed paths and permissions. The preview writes no editor registration.
The conformance check needs a compatible host, Python Playwright, Chromium and permission to listen on
loopback. It opens the editor and checks its handshake, sizes, grant handling,
keyboard behavior and surfaces.

```sh
python3 ../../scripts/editor/conformance.py --pack . --host-url "$WICKED_CREW_URL" --json
```

Run the manual install and removal commands on the Crew host. They send no
personal Crew token. If Crew requires sign-in, a preview can succeed while
registration and removal fail. A governed Crew job must use its own approved
installation step. To remove an installed third-party editor in Studio, open
**Plugins**, select the editor and confirm **Remove**.

For a local manual installation, run the installer without the preview flag.

```sh
python3 ../../scripts/editor/install.py --dir .
```

The installer copies the pack under the configured editor root and registers it with
Crew. The default root is `~/.wicked/editors`. Check `WICKED_EDITOR_INSTALL_ROOT`
and `WICKED_HOME` if you use another location. Reload Studio and check the list
of installed plugins. To remove this pack from that instance, use the same settings.

```sh
python3 ../../scripts/editor/install.py --uninstall garden-mcp-inspector
```

If you change the example, review the entry before running
`python3 ../../scripts/editor/pin.py .` and repeat the check. Updating a digest
records the new bytes. It does not review their behavior.
