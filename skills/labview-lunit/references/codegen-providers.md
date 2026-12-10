# Code-generation providers

The lunit tools take and return VI paths and files only. A provider does the
operations below. Find which provider is installed (look at the MCP tools you
have) and use its column. Use nothing else from the provider for LUnit work:
not its LUnit or unit-test tools, not its subagents, not its placeholder or
stub tools.

| Operation | labview-mcp (Zühlke, on NI's LabVIEW AI service) | Emerson (official) |
| --- | --- | --- |
| Load a project and VIs, so a `Call` to project code resolves | `lvai_open_file(projectPath, projectName, viPaths)`: the `.lvproj`, its file name, and one absolute VI path per line (every class member or project VI the test calls, at least one per class) | to be added when released |
| Convert AIXML that `lunit_write_test_methods` wrote (short answer, no validation) | `lvai_convert_aixml_to_vi(aiXmlFilePath, viPath, backend="grpc")` | |
| Generate a VI from hand-written AIXML (skeleton) | `lvai_generate_vi(aiXmlFilePath, viPath, backend="grpc")`: validates first; long answer | |
| Export a VI to AIXML | `lvai_convert_vi_to_aixml(viPath)` | |
| Close the project, to generate a path again | `lvai_close_active_project`, then load again with `lvai_open_file(projectPath, projectName, viPaths)` | |
| Is a VI executable? | `lvai_exec_state(viPath)` (`lunit_add_test_method` also reports it) | |
| AIXML syntax and node terminal names | `lvai_aixml_reference(node=...)` | |

## labview-mcp notes

- **Always `backend="grpc"` for test methods.** NI's converter places an
  LMock expectation as the polymorphic palette VI (`One.vi`, `Exactly.vi`,
  ...) with the comparator instance selected. labview-mcp's default
  pylabview backend places the bare instance VI (`One Matching String
  Inputs.vi`) instead.
  - If a tool answers `grpcDisabled`, stop and ask the user to create
    `%USERPROFILE%\.labviewmcp\settings.json` with
    `{ "gRPC_enabled": true }`. Only the user may write that file; do not
    fall back to pylabview for a method with a mock.

- **Server-written AIXML.** `lunit_write_test_methods` writes it, so convert
  it with `lvai_convert_aixml_to_vi`. Its names and types come from the VIs
  themselves.
- **Hand-written AIXML.** Use `lvai_generate_vi`, which validates first.
  Converting AIXML with an invalid property name has crashed LabVIEW.
- **A fresh test method is not executable until `lunit_add_test_methods`.**
  The stand-in class terminals are fixed in that step.
  - "Unsupported SubVI" and "not executable" from `lvai_generate_vi` are
    expected before it.
  - Any other error line is real, for example "Object terminal not found" or
    a type clash between two non-class wires.
- **Load project VIs first.** Every project VI the test calls must be
  loaded with `lvai_open_file` and the project pair. The lunit server
  having the project open is not enough; the convert answers error 53.
- **Error 53 although everything is loaded:** a VI of the same name is
  loaded in another project. Close that project or restart LabVIEW.
- **Error 1357 when generating a method again.** The generate-again steps
  in SKILL.md fix it.
  - Do not open project VIs loose (without the project pair) to get around
    it. That breaks `lunit_add_test_method` (error 56002) and
    `lunit_run_tests` (error 1003) until LabVIEW restarts: ask the user to
    restart it, and say so in the field log.
- **Error 1051 "already exists in memory" after a failed attempt:** a failed
  validation or convert keeps that `_name` in memory until LabVIEW
  restarts. Generate under a new name, or ask for a restart.
- **Library VIs in an `.llb`** (DAQmx and others) have no readable
  terminals. Export a shipped example that calls them and copy its `Call`.
