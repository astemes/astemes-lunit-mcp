# LUnit MCP server (Python)

MCP server (stdio) for LUnit tests. It talks over local TCP to
`source/Scripting/LUnit MCP Server.vi`, which does all LabVIEW work. Design:
[docs/server.md](../docs/server.md).

## Use

1. Register the server with your MCP client, for example in `.mcp.json`:

   ```json
   {
     "mcpServers": {
       "lunit": {
         "command": "uv",
         "args": ["run", "--directory", "C:/git/astemes-lunit-mcp/server", "lunit-mcp"],
         "env": { "LUNIT_MCP_PROJECT": "C:/path/to/Your Project.lvproj" }
       }
     }
   }
   ```

2. That's it. With `LUNIT_MCP_PROJECT` set, the first tool call starts
   `LUnit MCP Server.vi` in that project through LabVIEWCLI (and LabVIEW, if
   needed). Without it, the agent calls `lunit_start_server(project)`.
   By hand: `uv run lunit-mcp-server start <project.lvproj>` (`stop`,
   `status`). Running the VI from the open project in the IDE also works.

The environment variables are in
[docs/install.md](../docs/install.md#configuration).

Paths passed to tools are absolute paths to `.lvclass`, `.lvlib` or
`.lvproj` files.

## Develop

```
uv run --with pytest pytest -q tests     # no LabVIEW needed
uvx ruff check ..                        # lint rules: ruff.toml
```

`tests/test_repo.py` checks that the docs, the tools, the VIs and their AIXML
agree. After a change to `pyproject.toml`, uv installs the package again; that
fails while an MCP client runs this server, because Windows locks
`lunit-mcp.exe`. Close the clients first.

Requires Python 3.10+ and `mcp` 1.10+ (1.x `FastMCP` and 2.x `MCPServer`
both work).
