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
| Create an interface | `lvai_create_interface(interfaceName, directory)`, without `projectPath` | |
| Add a method to a class or interface (an interface method, a setter) | `lvai_generate_vi(aiXmlFilePath, viPath, projectPath, panePattern=4815)` with the project closed, the VI in the class's folder. See "A class method in AIXML" below | |
| Add a private data field of an interface type | `lvai_add_class_field(lvclassPath, classFieldsJson, projectPath)` | |
| Change an existing VI | export it, edit the AIXML, `lvai_generate_vi(aiXmlFilePath, viPath, projectPath)` with the default backend: it keeps the connector pane, the icon and the class membership | |
| AIXML syntax and node terminal names | `lvai_aixml_reference(node=...)` | |

## labview-mcp notes

- **`backend="grpc"` for test methods.** NI's converter places an
  LMock expectation as the polymorphic palette VI (`One.vi`, `Exactly.vi`,
  ...) with the comparator instance selected. labview-mcp's default
  pylabview backend places the bare instance VI (`One Matching String
  Inputs.vi`) instead.
  - If a tool answers `grpcDisabled`, stop and ask the user to create
    `%USERPROFILE%\.labviewmcp\settings.json` with
    `{ "gRPC_enabled": true }`. Only the user may write that file; do not
    fall back to pylabview for a method with a mock.
  - **Exception: a spec with `{"class": "<path>.lvclass"}`** (the default
    object of a class, for example before a setter). NI's converter refuses
    the class constant with error -2628. Convert that method with the default
    backend and `projectPath`. It runs the same; only the expectation is a
    bare instance VI.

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
- **Open the project with the default backend** (no `backend` argument), and
  go on only when the answer says `projectBecameActive: true`. Without an
  active project, opens and grpc converts can load the VIs outside it, and
  `lunit_add_test_methods` then fails with error 1562. Those copies stay
  until LabVIEW restarts: ask the user to restart it.
- **`projectPath` on `lvai_create_interface` and `lvai_create_class` breaks
  a project that has classes in folders.** The tool lists those classes a
  second time at the top level, and the project then answers error 74 when
  it opens. Leave `projectPath` out. The interface works without an entry
  (LabVIEW shows it under Dependencies); ask the user to place it.
- **A class method in AIXML** (default backend only). `lvai_generate_vi`
  lists the VI in the `.lvclass` itself; `classMembership` in the answer says
  so.
  - The VI's `_name` is `<Class>.lvclass\3A<Method>.vi`.
  - Each class terminal has `type="ref{UDClassInst}"` and
    `class="<Class>.lvclass"`. Class in is `conIdx="11"`, class out
    `conIdx="3"`.
  - `connection="dynamic"` on both makes a dynamic dispatch method. A static
    method (a setter) has `required` in and `recommended` out.
  - Private data: `Unbundle By Name` and `Bundle By Name` on the class wire.
  - A new VI whose only inputs are the object and `error in` is refused with
    `noRequiredInput`. Generate it once with `error in` `required`, then
    again at the same path with `recommended`. A method with no error
    terminals gets a temporary `required` one for the first pass.
- **`lvVersionUnknown`** from `lvai_create_interface` or
  `lvai_create_class`: two LabVIEW versions are running. Ask the user to
  close the other one, or to set `LABVIEWMCP_LVVERSION=<year>` for the
  provider's server.
- **`saveVersionCheck`** in an answer names files saved in a newer LabVIEW
  version than the project's. Close the project and save them back with
  `lvai_save_for_previous`, or the user's LabVIEW cannot open them.
- **A class input on an ordinary VI in AIXML:** type `ref{UDClassInst}` and,
  after `</VI>`, `<?lvmcp classes uid="<uid>" names="<Interface>.lvclass"?>`.
  Default backend only.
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
