# LUnit MCP server (Python)

MCP server (stdio) for parameterized LUnit tests. It talks over local TCP to
`source/Scripting/LUnit MCP Server.vi`, which does all LabVIEW work. Design:
[docs/server.md](../docs/server.md).

## Use

1. In LabVIEW 2026, open the project that holds your test classes and run
   `LUnit MCP Server.vi` from it (so it runs in that application instance).
   Leave it running.
2. Register the server with your MCP client, for example in `.mcp.json`:

   ```json
   {
     "mcpServers": {
       "lunit": {
         "command": "uv",
         "args": ["run", "--directory", "C:/git/astemes-lunit-mcp/server", "lunit-mcp"]
       }
     }
   }
   ```

   Environment: `LUNIT_MCP_PORT` (default 58431) must match the VI's `Port`.
   `LUNIT_MCP_KEEP_REPORTS=1` keeps the JUnit reports of `lunit_run_tests`.

Paths passed to tools are absolute paths to `.lvclass`, `.lvlib` or
`.lvproj` files.

## Develop

```
uv run --with pytest pytest -q tests     # no LabVIEW needed
```

Requires Python 3.10+ and `mcp` 1.10+ (1.x `FastMCP` and 2.x `MCPServer`
both work).
