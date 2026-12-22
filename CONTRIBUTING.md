# Contributing

AI agents working in this repository follow [CLAUDE.md](CLAUDE.md). Read it
too: it has the rules for LabVIEW files, AIXML, test data and the
documentation, and says which page owns which topic.

## Core ideas

Each is an ADR in `docs/decisions/`:

- Test cases live in each test's `Parameters.vi`; JSON is only the transport
  inside a tool call ([0001](docs/decisions/0001-test-data-in-parameters-vi.md)).
- A thin Python server; all logic in the LabVIEW scripting library, in the
  project's application instance ([0002](docs/decisions/0002-thin-python-server.md)).
- A separate code-generation MCP draws the block diagrams
  ([0003](docs/decisions/0003-codegen-provider.md)).
- Any MCP client, any model ([0004](docs/decisions/0004-model-agnostic.md)).
- No I/O in a test; the agent asks only when the code must change
  ([0005](docs/decisions/0005-no-io-in-tests.md)).
- Expected values come from a specification, physics or a standard
  (CLAUDE.md).

## Layout

| Path | Contents |
| --- | --- |
| `.claude-plugin/` | Plugin manifest (`plugin.json`) and marketplace catalog (`marketplace.json`) |
| `skills/labview-lunit/` | The agent skill. A short core (rules, workflow); subskills read when their situation comes up (test-driven order, parameterized tests, dependencies, hand-written AIXML); references (method specs, LUnit API, provider table, gotchas) |
| `server/` | The MCP server (Python, stdio). It is thin and calls the LabVIEW server VI |
| `source/Scripting/` | LabVIEW VI scripting library, generated from `aixml/` |
| `fixtures/` | Small LabVIEW projects that the tools are tested against |
| `field-log/` | Notes agents write when a tool failed or misled them ([format](docs/field-log.md)) |
| `source/LMock/aixml/` | AIXML of LMock's non-interactive mock update ([spec](docs/lmock-update-in-project.md)) |
| `source/Release/` | The release step that saves the VIs for LabVIEW 2020 |
| `docs/` | How the tools work, one page per topic ([tools](docs/mcp-tools.md), [server](docs/server.md)); decisions in `docs/decisions/`; [roadmap](docs/roadmap.md); [eval](docs/eval.md) |

## Develop the server

See [server/README.md](server/README.md). The Python tests need no LabVIEW:

```
cd server
uv run --with pytest pytest -q tests
uvx ruff check ..
```

CI runs the same checks on Linux in Docker (`.github/workflows/tests.yml`)
on every push to any branch and every pull request. To run them that way
locally, with Docker on its Linux engine:

```
docker build -t lunit-mcp-tests server
docker run --rm -v "${PWD}:/repo:ro" -e LUNIT_MCP_REPO=/repo lunit-mcp-tests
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
for LabVIEW 2020 in a LabVIEW 2026 container, checks their saved version
and runs them ([docs/save-for-previous.md](docs/save-for-previous.md)), commits
"Release v1.2.3" to `main`, moves the tag to that commit and creates a
GitHub release with generated notes. Pull `main` afterwards. The tag must
be on `main` and look like `v1.2.3`. The version of the LabVIEW server VI (answered by `ping`) is set
in the VI and is not changed by the workflow.
