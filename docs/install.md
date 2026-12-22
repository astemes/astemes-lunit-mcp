# Install, update and configure

The short version is in the [README](../README.md). This page has the rest.

## Requirements in detail

- Each release saves the scripting VIs for LabVIEW 2020
  ([save-for-previous.md](save-for-previous.md)). The LabVIEW MCP plugin,
  which writes the test methods, still needs LabVIEW 2026.
- VI Server TCP/IP must be on because LabVIEWCLI uses it to start the server
  VI. **LabVIEW CLI** is installed with LabVIEW.
- 32-bit and 64-bit LabVIEW both work. The server uses the 32-bit
  LabVIEW 2026 if it is installed, else the 64-bit one; set
  `LUNIT_MCP_LABVIEW` to choose (see [Configuration](#configuration)).
  Install the VIPM packages into the LabVIEW the server uses.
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

## Setup check

`lunit_setup_check` (read-only) reports the LabVIEW 2026 the server uses,
whether VI Server TCP/IP and VI Scripting are on, the VIPM CLI, and the
installed version of LUnit, the LUnit Parameterized Test add-on, LMock and
JSONtext against the newest on the VIPM feeds. It ends with a plan: what to
install or upgrade. `lunit_setup_install(confirm=True)` carries out the plan
with the VIPM CLI (`vipm install --upgrade`); the agent calls it only after
you said yes. VIPM installs into that LabVIEW for every project on it and
restarts LabVIEW, so save open work first. A package newer than the feed's
(a pre-release build) is never downgraded. The tool needs VIPM 2026 or later,
whose CLI is `vipm.exe`; set `LUNIT_MCP_VIPM` if it is not on `PATH` or in
`C:\Program Files\JKI\VI Package Manager\support`.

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
| `LUNIT_MCP_PORT` | `58431` | TCP port between the MCP server and LabVIEW. Docker Desktop, WSL and Hyper-V can reserve port ranges that include it; the start then stops and says so. `netsh int ipv4 show excludedportrange protocol=tcp` lists them; pick a port below 49152. |
| `LUNIT_MCP_IDLE_STOP_S` | `300` | Seconds without a call after which the server VI stops and lets go of the project; the next call starts it again. `0` keeps it running |
| `LUNIT_MCP_LABVIEW` | LabVIEW 2026 32-bit if installed, else 64-bit | A different LabVIEW |
| `LUNIT_MCP_VIPM` | `vipm` on `PATH`, else `C:\Program Files\JKI\VI Package Manager\support\vipm.exe` | The VIPM CLI for `lunit_setup_install` |
| `LUNIT_MCP_LABVIEWCLI` | `C:\Program Files (x86)\National Instruments\Shared\LabVIEW CLI\LabVIEWCLI.exe` | A different LabVIEWCLI |
| `LUNIT_MCP_VISERVER_PORT` | `server.tcp.port` from `LabVIEW.ini`, otherwise `3363` | VI Server port for LabVIEWCLI |
| `LUNIT_MCP_KEEP_REPORTS` | off | `1` keeps each JUnit report and names it in the result |
| `LUNIT_MCP_START_VI` | `source\Scripting\Start LUnit MCP Server.vi` of this repository or plugin | Another copy of the scripting VIs, to try a change on scratch copies |
| `LUNIT_MCP_FIELD_LOG` | `%LOCALAPPDATA%\astemes-lunit-mcp\field-log` (`field-log/` in a git checkout of this repository) | Where agents write field-log notes |

## Other MCP clients

Register the server as described in [server/README.md](../server/README.md).
Then give the agent the skill:
[skills/labview-lunit/SKILL.md](../skills/labview-lunit/SKILL.md) with its
`subskills/` and `references/` folders. The server's MCP instructions also
point to the skill. A harness that reads `AGENTS.md` needs only a one-line
pointer to that file.
