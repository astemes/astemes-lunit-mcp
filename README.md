# astemes-lunit-mcp

MCP tools that let an AI agent create, read and edit LUnit parameterized
tests in LabVIEW, and run them.

**Status:** prototype. Spike 01 (read and write test cases) works on fixture A. Start with
[docs/spike-01-parameters-roundtrip.md](docs/spike-01-parameters-roundtrip.md).

## Core idea

Test cases live where LabVIEW developers already look for them: in the array
constant inside each test's `Parameters.vi`, typed by `Parameters.ctl`. The
agent never stores test data in JSON or text files. JSON is only the transport
format inside an MCP tool call, and the tools write real LabVIEW values into
the VI. See [ADR 0001](docs/decisions/0001-test-data-in-parameters-vi.md).

## Layout

| Path | Contents |
| --- | --- |
| `source/Scripting/` | LabVIEW VI scripting library: read and write parameters, create tests |
| `source/MCP Server/` | The MCP server that exposes the scripting library as tools |
| `fixtures/` | Small LabVIEW projects the tools are developed and tested against |
| `docs/` | Specs, decisions and the tool surface |

## Requirements (prototype)

- LabVIEW 2020 or later (development environment, VI scripting enabled).
  Source is saved in LabVIEW 2026 for now, using only 2020 features, and
  will be saved back to 2020.
- [LUnit](https://github.com/Astemes/astemes-lunit)
- LUnit Parameterized Test Add-on
- JSONtext (VIPM), used only to convert between variants and JSON in tool calls

## Documents

- [Tool surface](docs/mcp-tools.md)
- [Spike 01: Parameters.vi round trip](docs/spike-01-parameters-roundtrip.md)
- [Fixtures](fixtures/README.md)
