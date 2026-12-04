# Install, update and configure

The short version is in the [README](../README.md). This page has the rest.

## Requirements in detail

- The scripting VIs are saved in LabVIEW 2026 for now. They use only
  LabVIEW 2020 features and will be saved back to 2020 in a later release.
- VI Server TCP/IP must be on because LabVIEWCLI uses it to start the server
  VI. **LabVIEW CLI** is installed with LabVIEW.
- `lmock_update_mock` refuses LMock before 1.4.18.
- Installing or updating a package with VIPM (also its CLI) closes and
  restarts that LabVIEW without asking.
- uv brings Python 3.10 or later.

## Install in Claude Code

Claude Code 2.1.275 or later can add the marketplace and install in one
step:

```
/plugin install labview-lunit --marketplace astemes/astemes-lunit-mcp
```

To share the install with a team, add `--scope project` to the shell commands
(`claude plugin marketplace add …` and `claude plugin install …`). This
records the plugin in the project's `.claude/settings.json`.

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

## Starting the server

The agent starts the server in your project with
`lunit_start_server(<project.lvproj>)`. This opens LabVIEW if it is not
running already. The first start can take up to a minute.

To skip that step, set `LUNIT_MCP_PROJECT` to the absolute path of your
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

Register the server as described in [server/README.md](../server/README.md).
Then give the agent the skill:
[skills/labview-lunit/SKILL.md](../skills/labview-lunit/SKILL.md) with its
`subskills/` and `references/` folders. The server's MCP instructions also
point to the skill. A harness that reads `AGENTS.md` needs only a one-line
pointer to that file.
