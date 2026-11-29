# Code-generation providers

The lunit tools take and return VI paths and files only. A provider does the
operations below. Find which provider is installed (look at the MCP tools you
have) and use its column. Use nothing else from the provider for LUnit work:
not its LUnit or unit-test tools, not its subagents, not its placeholder or
stub tools.

| Operation | labview-mcp (Zühlke, on NI's LabVIEW AI service) | Emerson (official) |
| --- | --- | --- |
| Load a project and VIs, so a `Call` to project code resolves | `lvai_open_file(projectPath, projectName, viPaths)`: the `.lvproj`, its file name, and one absolute VI path per line (every class member or project VI the test calls, at least one per class) | to be added when released |
| Convert AIXML that `lunit_write_test_methods` wrote (short answer, no validation) | `lvai_convert_aixml_to_vi(aiXmlFilePath, viPath)` | |
| Generate a VI from hand-written AIXML (skeleton) | `lvai_generate_vi(aiXmlFilePath, viPath)`: validates first; long answer | |
| Validate AIXML | `lvai_validate_aixml` (`lvai_generate_vi` validates too) | |
| Terminal names of a VI to call | `lvai_vi_terminals(viPath)`: gives a ready `Call` element; for a polymorphic VI it lists each instance | |
| Export a VI to AIXML | `lvai_convert_vi_to_aixml(viPath)` | |
| Close the project, to generate a path again | `lvai_close_active_project`, then load again with `lvai_open_file(projectPath, projectName, viPaths)` | |
| Is a VI executable? | `lvai_exec_state(viPath)` (`lunit_add_test_method` also reports it) | |
| AIXML syntax and node terminal names | `lvai_aixml_reference(node=...)` | |

## labview-mcp notes

- `lvai_generate_vi` on a fresh test method answers `ok: false` with
  "Unsupported SubVI" lines and "not executable". That is expected: the
  file is written, and the stand-in class terminals are fixed by
  `lunit_add_test_method`. Any **other** error line (a misspelt terminal,
  "Object terminal not found", a type clash between two non-class wires) is
  real: fix the AIXML.
- A method that calls only LUnit VIs (a pure function under test, or a
  vi.lib call) can be refused at validation with **nothing written**:
  "Pass If Equal.vim: Bad linkage", "unsupported data type", "source is Test
  Case.lvclass, sink is file path" (or a cluster). That is the same stand-in
  class wire. If every error line is about the class wire into an assertion,
  convert without validation, `lvai_convert_aixml_to_vi(aiXmlFilePath,
  viPath)`, to the skeleton's path, then `lunit_add_test_method`. Any other
  error line: fix the AIXML first.
- Every project VI the test calls must be loaded first with
  `lvai_open_file` and the project pair; the lunit server having the project
  open is not enough (the convert answers error 53).
- Error 53 although everything is loaded: a VI of the same name is loaded in
  another project. Close that project or restart LabVIEW.
- Error 1357 ("already in memory") when generating a method again: the
  first generate left the VI in memory, and removing it from the class does
  not unload it. `lunit_remove_test_method`, `lvai_close_active_project`,
  `lvai_open_file` with the project pair and the callees, then generate.
  Measured 2026-11-29. Do not open project VIs loose (without the project
  pair) to get around it: afterwards `lunit_add_test_method` fails with
  56002 and `lunit_run_tests` with 1003 until LabVIEW restarts (gate run 3).
- Error 1051 after a failed attempt: the VI name is burned until LabVIEW
  restarts. Regenerate under the same path after a restart.
- Always generate through `lvai_generate_vi` (it validates first). Converting
  AIXML with an invalid property name has crashed LabVIEW.
- Library VIs in an `.llb` (DAQmx and others) have no readable terminals;
  export a shipped example that calls them and copy its `Call`.
- String constants: write a tab as `\09` and a line feed as `\0A`; double
  every other backslash.
- `lvai_run_vi_and_read_values` refuses an input with an empty value: leave
  it out instead.
