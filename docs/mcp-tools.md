# MCP tool surface (prototype)

Every tool identifies a parameterized test by the path to its test class
(`.lvclass`). Cases are exchanged as JSON objects keyed by the field labels in
`Parameters.ctl`, but they are stored only in `Parameters.vi`.

## Phase A: work with an existing parameterized test

Built directly on the spike 01 VIs.

| Tool | Inputs | Returns |
| --- | --- | --- |
| `lunit_describe_parameters` | test class | Fields of `Parameters.ctl`: label, type, enum items |
| `lunit_get_test_cases` | test class | All cases, each with its index |
| `lunit_add_test_case` | test class, case, optional `insert_at` (default: end) | The full case list after the write |
| `lunit_update_test_case` | test class, index, fields to change | The full case list after the write |
| `lunit_remove_test_case` | test class, index | The full case list after the write |
| `lunit_run_tests` | project, optional test class filter | Per scenario: index, name, pass/fail, assertion messages, error |

## Phase B: create tests and edit parameters

| Tool | Inputs | Returns |
| --- | --- | --- |
| `lunit_list_parameterized_tests` | project | Test classes built on the Parameterized Test Case, with case counts |
| `lunit_create_parameterized_test` | project, class name, folder, field list | Paths of the new class, `Parameters.ctl` and `Parameters.vi` |
| `lunit_add_parameter` | test class, label, type, default value | The new field list |
| `lunit_remove_parameter` | test class, label | The new field list |
| `lunit_rename_parameter` | test class, old label, new label | The new field list |

`lunit_create_parameterized_test` should reuse the add-on's own
**Tools » LUnit » New Parameterized Test...** code path
(`source/Menu/New Parameterized Test Case.vi` in
astemes-lunit-parameterized-test), not a copy of it. If that VI prompts the user,
it may need a non-interactive core split out in the add-on.

Parameter tools edit the `Parameters.ctl` typedef. Existing case values are
kept by reading all cases, changing the type, and writing them back mapped by
field label. A new field gets its default value in every existing case.

## Rules for every tool

- Validate against the `Parameters.ctl` type first; on any error write nothing.
- Return the resulting state after every write, so the agent can confirm it.
- Inserting or removing a case shifts the index prefix of later scenario names.
  Say so in the tool result.
- Refuse to write to a VI with unsaved changes made by someone else.

## Server implementation (decide after spike 01)

- **Option A, LabVIEW-native server.** Tools are VIs calling the scripting
  library directly, in the project's application instance. One runtime.
  Candidate to evaluate: JanGoebel's LabVIEW MCP Server Toolkit.
- **Option B, thin external server** (Python or .NET, stdio) calling into a
  running LabVIEW through VI Server. Faster to iterate on the MCP side, but a
  second runtime and an extra connection to keep alive.

Current preference: A.
