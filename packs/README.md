# Garden editor packs

[The MCP inspector](garden-mcp-inspector/README.md) is a working example of a Studio
editor pack. Its [manifest](garden-mcp-inspector/wicked-pack.json) uses specification 2.
The editor opens an `mcp-server` artifact. Studio hosts the interface and mediates the
connection to the selected server.

## Check a pack without starting Studio

From the Garden source root, with Node and Python installed, run the bundled checker.

```sh
node install.mjs pack check packs/garden-mcp-inspector
```

Look for the error and warning counts. Exit 0 means no errors were found. Check the
requested permissions before deciding whether to install anything. This check does
not start an MCP server or exercise the editor in a browser.

## Build an editor of your own

Use [the scaffold](../scripts/editor/scaffold.py) with your own vendor, editor ID,
artifact kinds, permissions and surface definitions. The `wicked` prefix is reserved.
[The scaffold test](../tests/editor/test_garden_packs.py) compares the shipped example
with the generated structure. After reviewing any changes to your entry, use
[the pinning tool](../scripts/editor/pin.py) to update its digest and check again.

For written instructions that agents can share, start with the
[skill pack guide](../docs/extending.md). The Garden catalog and Crew’s editor
registry are separate installation targets.
