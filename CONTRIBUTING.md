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
| `skills/labview-lunit/` | The agent skill. A short core (rules, workflow); subskills read when their situation comes up (test-driven order, parameterized tests, dependencies, hand-written AIXML); references (method specs, LUnit API, provider table, gotchas) |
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

CI runs the same tests on Linux in Docker (`.github/workflows/tests.yml`)
on every push to any branch and every pull request. To run them that way
locally, with Docker on its Linux engine:

```
docker build -t lunit-mcp-tests server
docker run --rm lunit-mcp-tests
```

## Releases

Claude Code sees a new release only when the `version` in
`.claude-plugin/plugin.json` changes. Do not bump it by hand: tag a commit
on `main` and push the tag.

```
git tag v1.2.3
git push origin v1.2.3
```

The release workflow (`.github/workflows/release.yml`) runs the tests,
writes the version into `.claude-plugin/plugin.json`,
`server/pyproject.toml`, `server/uv.lock` and the README status line
(`.github/scripts/set_version.py`), saves the VIs in `source/Scripting/`
for LabVIEW 2020 in a LabVIEW 2026 container and checks their saved
version ([docs/save-for-previous.md](docs/save-for-previous.md)), commits
"Release v1.2.3" to `main`, moves the tag to that commit and creates a
GitHub release with generated notes. Pull `main` afterwards. The tag must be on `main` and look like
`v1.2.3`. The version of the LabVIEW server VI (answered by `ping`) is set
in the VI and is not changed by the workflow.
