# LUnit MCP server (Python)

MCP server (stdio) for parameterized LUnit tests. It talks over local TCP to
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

Environment: `LUNIT_MCP_PORT` (default 58431), `LUNIT_MCP_KEEP_REPORTS=1`
keeps the JUnit reports, `LUNIT_MCP_LABVIEW` / `LUNIT_MCP_LABVIEWCLI` /
`LUNIT_MCP_VISERVER_PORT` override what the launcher finds.

Paths passed to tools are absolute paths to `.lvclass`, `.lvlib` or
`.lvproj` files.

## Develop

```
uv run --with pytest pytest -q tests     # no LabVIEW needed
```

Requires Python 3.10+ and `mcp` 1.10+ (1.x `FastMCP` and 2.x `MCPServer`
both work).
