# MCP server

A Python MCP server (stdio) talks to a small command server VI running inside
LabVIEW, over a local TCP connection ([ADR 0002](decisions/0002-thin-python-server.md)).
The tools it offers are listed in [mcp-tools.md](mcp-tools.md).

```
agent ──stdio/MCP──▶ Python server ──TCP 127.0.0.1──▶ LUnit MCP Server.vi ──▶ scripting VIs
                     (server/)                         (in the project's
                                                        application instance)
```

## `LUnit MCP Server.vi`

- Front panel: `Port` (default 58431), `Idle Stop (ms)` (default 0, off),
  `Stop`. `Idle Stop` ends the VI after that long without a connection. The
  Python server sets it from `LUNIT_MCP_IDLE_STOP_S` (300 s): a server that
  nobody calls lets go of the project and of every VI it has loaded, and the
  next tool call starts it again (about 5 s).
- `Project Path`: set by `Start LUnit MCP Server.vi` to the project it
  opened. The `project` command returns it, and the Python server refuses
  every command when it differs from the project of the call: the scripting
  would edit in the wrong application instance (LabVIEW answers error 1051,
  a class of that name is already loaded).
- When `Project Path` is not empty, the server opens its own reference to
  that project with `Project:Open` before it listens, and holds it until it
  stops (then it closes the reference, never the project). This keeps a
  project that only the start VI opened, with no Project Explorer window,
  alive after the start VI has returned. Empty (run by hand from the IDE),
  it opens nothing.
- `Ready`: TRUE once the project reference is held and the listener is
  created. `Start LUnit MCP Server.vi` waits for it.
- Listens on `127.0.0.1:Port`, one connection at a time, many requests per
  connection. Stops on `Stop` or on the `shutdown` command. A client that
  keeps its connection open locks every other client out, so the Python
  client opens one connection per call (about 13 ms per call with the
  project check) and several clients take turns.
- Paths are passed with backslashes. `String To Path` does not take
  `C:/...` (error 7); the Python tools pass resolved paths.
- Do not open the LMock source project (`astemes-lmock/source/LMock.lvproj`)
  in the LabVIEW that runs the server: its `Mock.lvclass` has the same name
  as vi.lib's, and tests then break without a broken wire.

### Protocol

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
| `set_case_source` | class path, case source path, its output's label | a report line | `Set Case Source.vi` ([parameter-tools.md](parameter-tools.md#cases-computed-at-run-time)) |
| `describe` | class path | one line per field: path, type, typedef, items (each after 0x1F) | `Describe Parameters.vi` |
| `names` | class path | the scenario names LUnit shows, one per line, from running `Parameters.vi` | `Scenario Names.vi` |
| `run_tests` | target path, report path | `true`/`false` (all passed) | `Run Tests.vi` |
| `edit_field` | class path, operation (0 add, 1 remove, 2 rename), field, argument, enum items... | `ok` | `Edit Parameters Field.vi` |
| `create_test` | project path, folder, class name, plain (`1`/`0`), project folder | the new class path | `Create Test Class.vi` ([create-test.md](create-test.md)) |
| `remove_item` | project path, project folder, item path | the item name | `Remove Item From Project.vi` ([create-test.md](create-test.md)) |
| `create_mock` | interface path, mock class path, project path, project folder | created files, one per line | `Create Mock.vi` ([mocks.md](mocks.md)) |
| `update_mock` | project path, mock class path | the mock class name | `Update Mock.vi` ([mocks.md](mocks.md)) |
| `nodes` | VI path | one line per diagram node, nested ones too: class, label, callee path | `Read Diagram Nodes.vi` ([side-effects.md](side-effects.md)) |
| `remove_members` | class path, pattern | removed file names | `Remove Class Members.vi` |
| `name_by` | class path, field | the unbundled names in `Build Parameters.vi` after the change | `Name Scenarios By Field.vi` ([create-test.md](create-test.md)) |
| `broken` | VI path | the execution state, one line per broken wire, and every broken VI in memory with its errors | `Broken Wires.vi` ([test-methods.md](test-methods.md#why-a-method-is-broken-broken-wiresvi)) |
| `remove_labels` | VI path | one line per free label: class, deleted or kept | `Remove Free Labels.vi` ([create-test.md](create-test.md)) |
| `terminals` | VI path | the VI's qualified name, its pane pattern, then per connector pane terminal a 0x1E-led line `T idx in/out rule label class` and its Describe Type rows | `Read Terminals.vi` ([method-spec.md](method-spec.md)) |
| `unsaved` | VI or control paths... | names with unsaved changes, one per line | `Unsaved VIs.vi` |
| `save_changed` | class path, member VI paths... | one line per VI: name, saved/unchanged, execution state | `Save Changed VIs.vi` |
| `finish_method` | class path, VI path, icon text | `retyped N`, `error out N`, `icon <msg>`, `state S`, one per line | `Finish Test Method.vi` ([test-methods.md](test-methods.md)) |
| `shutdown` | | `bye` | |

An unknown command is error 5310.

**`run_tests` calls `Run Tests.vi` dynamically** (Open VI Reference, Ctrl
Val.Set, Run VI, Ctrl Val.Get, Close Reference), never as a static subVI.
With a static call, LUnit is part of the server VI's running hierarchy,
which reserves the test classes, and every `write_cases` then fails with
error 1073 on the constant's `Value` property, even before any test has
run.

## Starting the server without the IDE

`Start LUnit MCP Server.vi` is a LabVIEWCLI `RunVI` entry point. Its
connector pane is pattern 4815 (`<?lvmcp pane="4815"?>` in its AIXML) with
`Command Line Arguments` in at conIdx 11, `Return Code` and `Output` out at
conIdx 3 and 2: RunVI opens it with a strict type and answers error 1031 on
any other pane. Arguments: project path, port (default 58431), idle stop ms
(default 0).

1. Open the project with `Project:Open`, and `LUnit MCP Server.vi` in the
   project's application instance.
2. Set `Port`, `Idle Stop (ms)` and `Project Path`, and run it with
   `Run VI` (Wait until done FALSE, Auto Dispose Ref TRUE, so the server
   owns that reference and keeps running after the start VI is gone).
3. Open a second reference to the server VI and read `Ready` every 100 ms
   until it is TRUE or 30 s have passed (error 5320). Close that reference
   and return.

It never calls the project's `Close` method, which would close a project the
user has open.

**Why it returns at once.** Every LabVIEWCLI operation runs inside the CLI's
`ExecuteOperation.vi`, which sets `Application:Unattended Mode` to TRUE and
turns on automatic answers to "Save changes?" prompts
(`ExecuteSetSaveChangesAutoSelection.vi`) for the whole LabVIEW, and puts
both back only when the operation ends. A start VI that waited for the
server would suppress every IDE dialog for as long as the server runs. The
operation ends seconds after the start, and the server keeps the project
open with its own reference.

Before it starts LabVIEWCLI, the Python launcher binds the port once itself.
If that fails, it names the cause (another program, or a range Windows has
reserved) and `LUNIT_MCP_PORT`, and starts nothing.

A start error inside the server VI (project not opened) stops it before
`Ready`; the start VI then returns error 5320 after 30 s, and the Python
launcher reports the exit code with the CLI log.

Python starts it detached and polls `ping` (`server/src/lunit_mcp/launcher.py`):

```
LabVIEWCLI -OperationName RunVI -VIPath "<repo>/source/Scripting/Start LUnit MCP Server.vi"
           -LabVIEWPath <LabVIEW 2026> -PortNumber <VI Server port> <project> <port> <idle ms>
```

The VI Server port comes from `server.tcp.port` in the LabVIEW.ini next to
LabVIEW.exe, else 3363. LabVIEWCLI launches LabVIEW if it is not running. A
start takes about 2 s with LabVIEW running and about 20 s from cold.
LabVIEWCLI exits with code 0 as soon as the start VI returns; the launcher
then keeps polling `ping`, and fails on a non-zero exit code.

Ways to start it:
- `lunit-mcp-server start <project.lvproj>` / `stop` / `status` (command line).
- MCP tool `lunit_start_server(project)`; `lunit_stop_server()`.
- Auto-start: if nothing answers and `LUNIT_MCP_PROJECT` is set (or
  `lunit_start_server` was called before), the next tool call starts it.

The environment variables that override the defaults are in
[install.md](install.md#configuration).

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
  listens, the tool error says how to start it.
- When the connection breaks during a write of cases, it reads the cases
  back and answers from what `Parameters.vi` holds: written, or not written.
- Checks everything it can from the files (`.lvproj`, `.lvlib`, `.lvclass`
  XML) before it sends a command that writes.
- Add, update and remove of single cases are read-modify-write on top of
  `read_cases` and `write_cases`. Python only reshapes JSON; validation and
  saving stay in `Write Parameters.vi`.
- Cases are flat for the agent (`{"Scenario": .., "<field>": ..}`); Python
  maps them onto the native shape ([parameter-tools.md](parameter-tools.md)).

### Run results

LUnit adds one summary testcase per parameterized method (named after the
method, `Number of Parameters: n`). The report parser drops it, because its
scenarios are reported on their own. LUnit writes the bytes of a compared
string into the report as they are, also those XML does not allow; the
parser shows them as `\XX`. `LUNIT_MCP_KEEP_REPORTS=1` keeps each
report and names its path in the result.

Before a run, `lunit_run_tests` waits until the second of the test class's
last save is over (at most 1 s). LUnit keeps an index of test classes and
sees their file times in whole seconds: a class saved, run and saved again
within one second would run with its old cases.

`lunit_run_tests` returns counts and only the failures. Each failed case is
listed once, with the methods it failed in (`FAIL Driver Test #3 'Net X' in
Test A.vi, Test B.vi (2 of 3 methods)`), its parameters, and each assertion's expected and actual
text and Description from the report, so the agent can tell whether the
expected value or the code is wrong without opening files. When a broken
method keeps LUnit from loading a class, it says so, lists the broken VIs in
memory with their errors, and names overrides that are missing after an
interface change.

### Low token use

- Results are compact text, not echoed JSON, unless asked.
- Writes return a one-line summary (`5 cases; added #5 "0 C"`), not the full
  list. `get_test_cases` returns one line per case.
- Tool descriptions are short; field types come from `describe` only when
  needed.
