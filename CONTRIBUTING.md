# Contributing

AI agents working in this repository follow [CLAUDE.md](CLAUDE.md). Read it
too: it has the rules for LabVIEW files, AIXML and test data.

## Core ideas

- Test cases live where LabVIEW developers already look for them: in the
  array constant inside each test's `Parameters.vi`, typed by
  `Parameters.ctl`. JSON is only the transport inside a tool call. See
  [ADR 0001](docs/decisions/0001-test-data-in-parameters-vi.md).
- Expected values come from a specification, physics or a standard.
- No hardware or I/O in a test. What the code receives is mocked with LMock.
  What the code creates itself is a question for the user.
- A separate LabVIEW code-generation MCP (the provider) generates the block
  diagrams. This MCP does the LUnit and LMock steps around it.
- The MCP server is thin. All logic lives in the LabVIEW scripting library, so
  it can also be called from CI and from LabVIEW.

## Layout

| Path | Contents |
| --- | --- |
| `.claude-plugin/` | Plugin manifest (`plugin.json`) and marketplace catalog (`marketplace.json`) |
| `skills/labview-lunit/` | The agent skill. A short core (rules, workflow); subskills read when their situation comes up (mocks, parameterized tests, dependencies, hand-written AIXML); references (method specs, LUnit API, provider table, gotchas) |
| `server/` | The MCP server (Python, stdio). It is thin and calls the LabVIEW server VI |
| `source/Scripting/` | LabVIEW VI scripting library, generated from `aixml/` |
| `fixtures/` | Small LabVIEW projects that the tools are tested against |
| `field-log/` | Notes agents write when a tool failed or misled them ([format](docs/field-log.md)) |
| `docs/` | Specs, decisions and the tool surface ([tools](docs/mcp-tools.md), [server](docs/server.md)) |

## Develop the server

See [server/README.md](server/README.md). The Python tests need no LabVIEW:

```
cd server
uv run --with pytest pytest -q tests
```

## Releases

Claude Code sees a new release only when the `version` in
`.claude-plugin/plugin.json` changes. Bump it for every release.
