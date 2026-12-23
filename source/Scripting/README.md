# Scripting library

The LabVIEW VI scripting behind the MCP tools. `LUnit MCP Server.vi` calls
the others ([docs/server.md](../../docs/server.md)). Each VI is described on
the docs page named in its row; the case VIs in
[docs/parameter-tools.md](../../docs/parameter-tools.md).

| VI | Purpose |
| --- | --- |
| `Find Parameters Constant.vi` | Open `Parameters.vi` of a test class and find its array constant |
| `Read Parameters.vi` | Test cases as JSON |
| `Set Case Source.vi` | `Parameters.vi` calls a VI for its cases in place of the constant |
| `Scenario Names.vi` | Runs `Parameters.vi` and returns the scenario names LUnit shows |
| `Describe Parameters.vi` | Field paths, types, typedef names and enum items of the cases |
| `Show All Cases.vi` | Sizes the array constant so every case is visible (called by Write Parameters) |
| `Write Parameters.vi` | Validate JSON against the constant's type, write and save |
| `Variant to Exact JSON.vi` | Like JSONtext `Variant to JSON Text`, but DBLs keep full precision |
| `JSON Number Items.vi` | Offsets and texts of the decimal numbers in a JSON text |
| `Edit Parameters Field.vi` | Add, remove or rename a top-level field of `Parameters.ctl` and save it (docs/parameter-tools.md) |
| `Field Types.ctl` | Typedef with one element per basic type; the source an added field is copied from |
| `Update Parameters Typedef.vi` | `Update Typedef` on the cases constant in `Parameters.vi`, then save it |
| `Unsaved VIs.vi` | Names of the given VIs and controls that have unsaved changes |
| `Save Changed VIs.vi` | After a field edit: update the constant, save the class and the changed members, report broken ones |
| `Create Test Class.vi` | New plain or parameterized test class from LUnit's template, `.vit` removed, added to a project folder (docs/create-test.md) |
| `Remove Template Methods.vi` | Deletes the template `.vit` methods from a class and the disk (docs/create-test.md) |
| `Find Project Folder.vi` | Project item of a virtual folder, created if missing (docs/create-test.md) |
| `Create Mock.vi` | LMock mock of an interface, added to a project folder (docs/mocks.md) |
| `Update Mock.vi` | Regenerates a mock in a project from its interface with the installed LMock, and saves both (docs/mocks.md) |
| `Read Diagram Nodes.vi` | Class, label and callee of each block diagram node, inside structures too (docs/side-effects.md) |
| `Remove Item From Project.vi` | Removes an item (a test class) from a project folder and saves the project; the files stay (docs/create-test.md) |
| `Remove Class Members.vi` | Deletes the class members whose name matches a pattern, saves the class, deletes the files |
| `Broken Wires.vi` | Execution state and broken wires of a VI (the terminal names each joins, the source marked `>`), and the broken VIs in memory with their errors; used for the BROKEN report (docs/test-methods.md) |
| `Remove Free Labels.vi` | Deletes the free labels (class `Text`) on a VI's block diagram and saves it; used on a new class's `Parameters.vi` (docs/create-test.md) |
| `Describe Type.vi` | One line per element of a value's type: path, type, typedef, enum items (docs/method-spec.md) |
| `Read Terminals.vi` | Connector pane of a VI: qualified name and pattern, then per terminal index, direction, wiring rule, label, class and type (docs/method-spec.md) |
| `Name Scenarios By Field.vi` | Points a parameterized class's `Build Parameters.vi` at the field that names each case (docs/create-test.md) |
| `Finish Test Method.vi` | Retype a generated test method's class stand-ins, make it a member (Setup and Teardown as overrides, helpers private), save, icon, arrange (docs/test-methods.md) |
| `Run Tests.vi` | Run LUnit tests on a project, library or class; writes a JUnit report |
| `LUnit MCP Server.vi` | TCP command server for the Python MCP server (docs/server.md); run it from the project |
| `Start LUnit MCP Server.vi` | LabVIEWCLI RunVI entry: open a project and run the server VI in it |
| `Round Trip Check.vi` | Ten read/write cycles of a test's cases; run only on a scratch copy |

Each VI is generated from the AIXML file of the same name in `aixml/`. Edit
the AIXML and regenerate; do not edit the VI by hand. A VI that calls another
VI here can only be generated while the callee is loaded in LabVIEW.

The VIs are loose, in no library.
