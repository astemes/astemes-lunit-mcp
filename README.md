# astemes-lunit-mcp

MCP tools and an agent skill for writing, running and maintaining LUnit
tests in LabVIEW: plain or parameterized test classes, LMock mocks, test
methods, test cases, runs, and a side-effect check that keeps I/O out of the
tests.

**Status:** preview, version 0.2.0. Tool names and behavior can still change
between versions. [Roadmap](docs/roadmap.md).

## Requirements

- Windows with **LabVIEW 2026, 32-bit**. The scripting VIs are saved in
  LabVIEW 2026 for now. They use only LabVIEW 2020 features and will be saved
  back to 2020 in a later release.
- In LabVIEW, under **Tools > Options**:
  - **VI Server:** enable TCP/IP. LabVIEWCLI uses it to start the server VI.
  - **VI Scripting:** enable *Show VI Scripting functions, properties and
    methods*.
- **LabVIEW CLI**, which is installed with LabVIEW.
- These VIPM packages: **LUnit**, the **LUnit Parameterized Test** add-on,
  **LMock** (1.4.15 or later, for `lmock_update_mock`) and **JSONtext**.
  Installing or updating a package with VIPM (also its CLI) closes and
  restarts that LabVIEW without asking: save open work first.
- [uv](https://docs.astral.sh/uv/getting-started/installation/). uv brings
  Python 3.10 or later and the server's dependencies on first start.
- A LabVIEW code-generation MCP. The agent uses it to write block diagrams.
  Today that is the LabVIEW MCP plugin (`labview-mcp`) on LabVIEW 2026. See
  [docs/codegen-provider.md](docs/codegen-provider.md).

## Install in Claude Code

This repository is both the plugin and its marketplace (`astemes`). In
Claude Code:

```
/plugin marketplace add astemes/astemes-lunit-mcp
/plugin install labview-lunit@astemes
```

Claude Code 2.1.275 or later can do both in one step:

```
/plugin install labview-lunit --marketplace astemes/astemes-lunit-mcp
```

Then run `/reload-plugins` or restart Claude Code. The plugin adds the `lunit`
MCP server and the `labview-lunit` skill. To check that they loaded, run
`/mcp` and look for `lunit`.

To share the install with a team, add `--scope project` to the shell commands
(`claude plugin marketplace add …` and `claude plugin install …`). This
records the plugin in the project's `.claude/settings.json`.

### Next to the LabVIEW MCP plugin

The LabVIEW MCP plugin has its own test agents and says Caraya is its
default. This plugin's skill and server tell the agent that LUnit is the
framework for LabVIEW unit tests unless the user names another one. To
settle it for a project, also add this line to the project's `CLAUDE.md`:

```
Unit tests for LabVIEW code are LUnit tests, written with the labview-lunit
skill and the lunit MCP server, not with the LabVIEW MCP plugin's test agents.
```

## Updates

Releases are pushed to this repository. Claude Code sees a new release when
the `version` in `.claude-plugin/plugin.json` changes. It does not see other
commits.

Third-party marketplaces do not auto-update by default. Either:

- turn on auto-update for `astemes` under `/plugin` > Marketplaces, or
- update by hand:

  ```
  /plugin marketplace update astemes
  ```

Then run `/reload-plugins` or restart Claude Code. The LabVIEW scripting VIs
are part of the plugin, so they update with it. Stop the LabVIEW side of the
server before you reload: ask the agent to call `lunit_stop_server`.
Otherwise the old VIs, still running from the old plugin folder, keep
answering on the port.

## First use

1. Open Claude Code in the folder that holds your LabVIEW project.
2. Ask for tests, for example *"Write LUnit tests for Temperature
   Converter.lvclass"*.
3. The agent starts the server in your project with
   `lunit_start_server(<project.lvproj>)`. This opens LabVIEW if it is not
   running already. The first start can take up to a minute.

To skip step 3, set `LUNIT_MCP_PROJECT` to the absolute path of your
`.lvproj`. You can set it in your shell or in the `env` block of
`.claude/settings.json`. The server then starts on the first tool call.

## Configuration

Set these environment variables only when a default does not fit:

| Variable | Default | Use |
| --- | --- | --- |
| `LUNIT_MCP_PROJECT` | none | Start the server in this project on the first call |
| `LUNIT_MCP_PORT` | `58431` | TCP port between the MCP server and LabVIEW |
| `LUNIT_MCP_LABVIEW` | `C:\Program Files (x86)\National Instruments\LabVIEW 2026\LabVIEW.exe` | A different LabVIEW |
| `LUNIT_MCP_LABVIEWCLI` | `C:\Program Files (x86)\National Instruments\Shared\LabVIEW CLI\LabVIEWCLI.exe` | A different LabVIEWCLI |
| `LUNIT_MCP_VISERVER_PORT` | `server.tcp.port` from `LabVIEW.ini`, otherwise `3363` | VI Server port for LabVIEWCLI |
| `LUNIT_MCP_KEEP_REPORTS` | off | `1` keeps each JUnit report and names it in the result |
| `LUNIT_MCP_FIELD_LOG` | `%LOCALAPPDATA%\astemes-lunit-mcp\field-log` (`field-log/` in a git checkout of this repository) | Where agents write field-log notes |

## Other MCP clients

Register the server as described in [server/README.md](server/README.md).
Then give the agent the skill:
[skills/labview-lunit/SKILL.md](skills/labview-lunit/SKILL.md) with its
`subskills/` and `references/` folders. The server's MCP instructions also
point to the skill. A harness that reads `AGENTS.md` needs only a one-line
pointer to that file.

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

## Layout

| Path | Contents |
| --- | --- |
| `.claude-plugin/` | Plugin manifest (`plugin.json`) and marketplace catalog (`marketplace.json`) |
| `skills/labview-lunit/` | The agent skill. A short core (rules, workflow); subskills read when their situation comes up (mocks, parameterized tests, dependencies, hand-written AIXML); references (method specs, LUnit API, provider table, gotchas) |
| `server/` | The MCP server (Python, stdio). It is thin and calls the LabVIEW server VI |
| `source/Scripting/` | LabVIEW VI scripting library, generated from `aixml/` |
| `fixtures/` | Small LabVIEW projects that the tools are tested against |
| `docs/` | Specs, decisions and the tool surface ([tools](docs/mcp-tools.md), [server](docs/server.md), [field log format](docs/field-log.md)) |

## License

MIT. See [LICENSE](LICENSE).
