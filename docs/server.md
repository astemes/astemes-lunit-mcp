# MCP server design

Decided 2026-11-28: a Python MCP server (stdio) that talks to a small command
server VI running inside LabVIEW, over a local TCP connection. This replaces
the "Server implementation" options in [mcp-tools.md](mcp-tools.md).

```
agent ──stdio/MCP──▶ Python server ──TCP 127.0.0.1──▶ LUnit MCP Server.vi ──▶ scripting VIs
                     (server/)                         (in the project's
                                                        application instance)
```

## Why this shape

- **Fast.** LabVIEW stays loaded and the VIs stay in memory. A call costs one
  local TCP round trip plus the VI's own work. Starting LabVIEWCLI per call
  costs seconds.
- **Right application instance.** The command server VI is started from the
  project that holds the test classes, so every scripting VI it calls opens
  `Parameters.vi` in that instance (CLAUDE.md, design rules).
- **Thin server.** LabVIEW does everything that touches LabVIEW files. Python
  does MCP, JSON reshaping and making results short.

## `LUnit MCP Server.vi`

- Front panel: `Port` (default 58431), `Idle Stop (ms)` (default 0, off),
  `Stop`. `Idle Stop` ends the VI after that long without a connection; it
  is for automated tests, which cannot press `Stop`.
- Front panel `Project Path`: set by `Start LUnit MCP Server.vi` to the
  project it opened. The `project` command returns it (0.8), and the Python
  server refuses every command when it differs from the project of the
  call, because the scripting would edit in the wrong application
  instance (measured 2026-11-30: error 1051, a class of that name is
  already loaded).
- When `Project Path` is not empty, the server opens its own reference to
  that project with `Project:Open` before it listens, and holds it until it
  stops (then it closes the reference, never the project). This keeps a
  project that only the start VI opened, with no Project Explorer window,
  alive after the start VI has returned. Empty (run by hand from the IDE),
  it opens nothing.
- Front panel indicator `Ready`: TRUE once the project reference is held
  and the listener is created. `Start LUnit MCP Server.vi` waits for it.
- Listens on `127.0.0.1:Port`, one connection at a time, many requests per
  connection. Stops on `Stop` or on the `shutdown` command. A client that
  keeps its connection open locks every other client out, so the Python
  client opens one connection per call (13 ms per call with the project
  check, measured 2026-11-30) and two clients take turns.
- Paths are passed with backslashes. `String To Path` does not take
  `C:/...` (error 7); the Python tools pass resolved paths.
- Do not open the LMock source project (`astemes-lmock/source/LMock.lvproj`)
  in the LabVIEW that runs the server: its `Mock.lvclass` has the same name
  as vi.lib's, and tests then broke without a broken wire.
- **Framing.** Each message is a 4-byte big-endian length followed by a
  LabVIEW flattened 1D string array (I32 count, then I32 length + bytes per
  string). This is exactly what `Flatten To String` / `Unflatten From String`
  of an `array of string` give, so LabVIEW needs no parser, and any byte
  (newline, tab) is safe.
- **Request:** `[command, arg1, arg2, ...]`.
- **Reply:** `[code, payload]`. `code` is `"0"` on success, otherwise the
  LabVIEW error code; then `payload` is the error source text.

| Command | Args | Payload on success | Calls |
| --- | --- | --- | --- |
| `ping` | | `LUnit MCP <version>` | |
| `project` | | the project path the server was started in | |
| `read_cases` | class path | cases JSON | `Read Parameters.vi` |
| `write_cases` | class path, cases JSON | written JSON | `Write Parameters.vi` |
| `describe` | class path | one line per field: path, type, typedef, items (each after 0x1F) | `Describe Parameters.vi` |
| `names` | class path | the scenario names LUnit shows, one per line, from running `Parameters.vi` | `Scenario Names.vi` |
| `run_tests` | target path, report path | `true`/`false` (all passed) | `Run Tests.vi` |
| `edit_field` | class path, operation (0 add, 1 remove, 2 rename), field, argument, enum items... | `ok` | `Edit Parameters Field.vi` |
| `create_test` | project path, folder, class name, plain (`1`/`0`), project folder | the new class path | `Create Test Class.vi` (docs/create-test.md) |
| `create_mock` | interface path, mock class path, project path, project folder | created files, one per line | `Create Mock.vi` (docs/mocks.md) |
| `update_mock` | project path, mock class path (0.9; 0.8 also took a project folder) | the mock class name | `Update Mock.vi` (docs/mocks.md) |
| `nodes` | VI path | one line per diagram node, nested ones too: class, label, callee path | `Read Diagram Nodes.vi` (docs/side-effects.md) |
| `remove_members` | class path, pattern | removed file names | `Remove Class Members.vi` |
| `name_by` | class path, field | the unbundled names in `Build Parameters.vi` after the change | `Name Scenarios By Field.vi` (docs/create-test.md) |
| `broken` | VI path | one line per broken wire: its terminal names, the source marked `>` | `Broken Wires.vi` (docs/test-methods.md) |
| `remove_labels` | VI path | one line per free label: class, deleted or kept | `Remove Free Labels.vi` (docs/create-test.md) |
| `terminals` | VI path | the VI's qualified name, then per connector pane terminal a 0x1E-led line `T idx in/out rule label` and its Describe Type rows | `Read Terminals.vi` (docs/method-spec.md) |
| `unsaved` | VI or control paths... | names with unsaved changes, one per line | `Unsaved VIs.vi` |
| `save_changed` | class path, member VI paths... | one line per VI: name, saved/unchanged, execution state | `Save Changed VIs.vi` |
| `finish_method` | class path, VI path, icon text | `retyped N`, `error out N`, `icon <msg>`, `state S`, one per line | `Finish Test Method.vi` (docs/test-methods.md) |
| `shutdown` | | `bye` | |

An unknown command is error 5310.

**`run_tests` calls `Run Tests.vi` dynamically** (Open VI Reference, Ctrl
Val.Set, Run VI, Ctrl Val.Get, Close Reference), never as a static subVI.
Measured 2026-11-28: with a static call, LUnit is part of the server VI's
running hierarchy, which reserves the test classes, and every
`write_cases` then fails with error 1073 on the constant's `Value` property,
even before any test has run. With the dynamic call, writes work before and
after a run.

## Starting the server without the IDE

`Start LUnit MCP Server.vi` is a LabVIEWCLI `RunVI` entry point
(connector pane: `Command Line Arguments` in at conIdx 11, `Return Code`
and `Output` out at conIdx 3 and 2, as RunVI's strict type wants). Arguments:
project path, port (default 58431), idle stop ms (default 0). It opens the
project with `Project:Open`, opens `LUnit MCP Server.vi` in the project's
application instance, sets `Port`, `Idle Stop (ms)` and `Project Path`, and
runs it with `Run VI` (Wait until done FALSE, Auto Dispose Ref TRUE, so the
server owns that reference and keeps running after the start VI is gone).
Then it opens a second reference to the server VI, reads its `Ready`
indicator every 100 ms until it is TRUE or 30 s have passed (error 5320),
closes that reference and returns. It never calls the project's `Close` method, which would close a
project the user has open.

**Why it must return.** Every LabVIEWCLI operation runs inside the CLI's
`ExecuteOperation.vi`, which sets `Application:Unattended Mode` to TRUE and
turns on automatic answers to "Save changes?" prompts
(`ExecuteSetSaveChangesAutoSelection.vi`) for the whole LabVIEW, and puts
both back only when the operation ends. Measured 2026-12-10: while the start
VI waited for the server to stop, IDE dialogs did not open at all (Rename in
the Project Explorer showed nothing) for as long as the server ran. Now the
operation ends seconds after the start, and the server keeps the project
open with its own reference (`Ready` above) instead of the start VI's.

A start error inside the server VI (port in use, project not opened) stops
it before `Ready`; the start VI then returns error 5320 after 30 s, and the
Python launcher reports the exit code with the CLI log.

Python starts it detached and polls `ping` (`server/src/lunit_mcp/launcher.py`):

```
LabVIEWCLI -OperationName RunVI -VIPath "<repo>/source/Scripting/Start LUnit MCP Server.vi"
           -LabVIEWPath <LabVIEW 2026> -PortNumber <VI Server port> <project> <port> <idle ms>
```

The VI Server port comes from `server.tcp.port` in the LabVIEW.ini next to
LabVIEW.exe (3366 on this machine), else 3363. LabVIEWCLI launches LabVIEW
if it is not running. Measured 2026-11-28: 2 s with LabVIEW running, 19 s
from cold. LabVIEWCLI exits as soon as the start VI returns, with code 0;
the launcher then keeps polling `ping`, and fails on a non-zero exit code.
Measured 2026-12-10 on a client project: started in 3 s, LabVIEWCLI gone,
`Application:Unattended Mode` FALSE while the server ran. Both VIs keep
connector pane pattern 4815 (`<?lvmcp pane="4815"?>` in their AIXML):
RunVI opens the start VI with a strict type and answers error 1031 on any
other pattern.

Ways to start it:
- `lunit-mcp-server start <project.lvproj>` / `stop` / `status` (command line).
- MCP tool `lunit_start_server(project)`; `lunit_stop_server()`.
- Auto-start: if nothing answers and `LUNIT_MCP_PROJECT` is set (or
  `lunit_start_server` was called before), the next tool call starts it.

Environment overrides: `LUNIT_MCP_LABVIEW`, `LUNIT_MCP_LABVIEWCLI`,
`LUNIT_MCP_VISERVER_PORT`, `LUNIT_MCP_START_VI`.

## `Run Tests.vi`

- In: Target Path (`.lvproj`, `.lvlib` or `.lvclass`), Report Path (`.xml`),
  error in. Out: All Passed?, Output, error out.
- Calls `LUnit Execution API.lvclass:LUnit Run Tests.vi`, single thread
  (deterministic order). The report format follows the extension; `.xml` is
  JUnit-style.
- LUnit never overwrites a report; it writes `name (1).xml` next to it. The
  caller passes a new path per run (the Python server uses a fresh temp file).

## Python server (`server/`)

- Python 3.10+, the `mcp` package (FastMCP), stdio transport. No other
  runtime dependency.
- Opens one connection per call and does not retry (a failure mid-call
  means the server stopped, and a mutating command must not run twice).
  Checks first that the server runs in the call's project. If nothing
  listens, the tool error says: open the project and run
  `LUnit MCP Server.vi`.
- Add, update and remove are read-modify-write in Python on top of
  `read_cases` and `write_cases`. They only reshape JSON; validation and
  saving stay in `Write Parameters.vi`. (This changes the rule in
  mcp-tools.md, which planned them as scripting VIs.)

### Tools

The parameter tools reload the project after each change, see
[parameter-tools.md](parameter-tools.md).


| Tool | Does |
| --- | --- |
| `lunit_list_parameterized_tests` | Parameterized test classes in a project: methods, cases, editable or computed |
| `lunit_describe_parameters` | Fields: name, type, enum items, shape |
| `lunit_get_test_cases` | One line per case: `#i "name": field=value, ...`, name as LUnit shows it, repeats marked |
| `lunit_add_test_case` | Add a flat case (`{"Scenario": .., "<field>": ..}`), optional `insert_at` |
| `lunit_update_test_case` | Change named fields of one case |
| `lunit_remove_test_case` | Remove one case |
| `lunit_set_test_cases` | Replace all cases |
| `lunit_run_tests` | Run a `.lvproj`, `.lvlib` or `.lvclass`; counts, then one block per failed case: the methods it failed in, its parameters, the messages |
| `lunit_create_test` | New plain or parameterized test class from LUnit's template in `<folder>/<class_name>/`, without the `.vit` templates, added to a project folder ([create-test.md](create-test.md)) |
| `lunit_terminals` | A VI's connector pane, one line per terminal: direction, label (`*` required), type ([method-spec.md](method-spec.md)) |
| `lunit_write_test_methods` | Whole AIXML of one or more test methods from short JSON specs; nothing written if one is wrong; replies one line per method (AIXML -> VI) and the VIs to open first ([method-spec.md](method-spec.md)) |
| `lunit_add_test_methods` | `lunit_add_test_method` for several VIs, then runs the class (`run=True`); one line per VI |
| `lunit_remove_test_method` | Remove a test method (temporary negative-check copy, or to generate it again) |
| `lmock_create_mock` | LMock mock of a class or interface, added to the project ([mocks.md](mocks.md)) |
| `lunit_check_side_effects` | Side effects of a VI under test and the seams where a mock can go ([side-effects.md](side-effects.md)) |
| `lunit_add_parameter` | Add a field to `Parameters.ctl` (basic type, enum, `.ctl` typedef, `like:<field>`); cases keep their values, the new field gets a default |
| `lunit_remove_parameter` | Remove a field from `Parameters.ctl` and every case; lists member VIs it breaks |
| `lunit_rename_parameter` | Rename a field; values kept |
| `lunit_start_server` | Start the server VI in a project via LabVIEWCLI |
| `lunit_stop_server` | Stop it |
| `lunit_ping` | Check that the server VI runs |

Cases are flat for the agent; Python maps them onto the native shape A or B.

LUnit adds one summary testcase per parameterized method (named after the
method, `Number of Parameters: n`). The report parser drops it, because its
scenarios are reported on their own. `LUNIT_MCP_KEEP_REPORTS=1` keeps each
report and names its path in the result.

### Low token use

- Results are compact text, not echoed JSON blobs, unless asked.
- Writes return a one-line summary (`5 cases; added #5 "0 C"`), not the full
  list. `get_test_cases` returns one line per case.
- Tool descriptions are short; field types come from `describe` only when
  needed.
- `run_tests` returns counts and only the failures. Each failure has the
  scenario index and name, the case's parameters, and the assertion's
  expected/actual text from the report, so the agent can tell whether the
  expected value or the code is wrong without opening files.
