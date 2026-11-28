# MCP tool surface (prototype)

Every tool identifies a parameterized test by the path to its test class
(`.lvclass`). Cases are exchanged as JSON objects keyed by the field labels of
the array constant's element, but they are stored only in `Parameters.vi`.

The element is either `Parameters.ctl` itself (shape A, from the add-on
template) or a cluster of a `Scenario` string and `Parameters.ctl` (shape B,
as in the Temperature Converter example). See spike 01, "Findings so far".
Tools take and return cases in the native shape. Reads also return `index`
and the scenario `name` LUnit will show. In shape A, `Build Parameters.vi`
generates the name and the agent cannot set it.

## Phase A: work with an existing parameterized test

Built directly on the spike 01 VIs. All built (2026-11-28), see
[server.md](server.md). `lunit_run_tests` takes one target instead of a
project plus a filter: a class path is the filter. Cases are passed flat.

| Tool | Inputs | Returns |
| --- | --- | --- |
| `lunit_describe_parameters` | test class | Fields of `Parameters.ctl`: label, type, enum items |
| `lunit_get_test_cases` | test class | All cases, each with its index |
| `lunit_add_test_case` | test class, case, optional `insert_at` (default: end) | The full case list after the write |
| `lunit_update_test_case` | test class, index, fields to change | The full case list after the write |
| `lunit_remove_test_case` | test class, index | The full case list after the write |
| `lunit_run_tests` | one target: `.lvproj`, `.lvlib` or `.lvclass` | Counts, then per failed scenario: index, name, the case's parameters, assertion messages |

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
astemes-lunit-parameterized-test, installed as
`<LabVIEW>\project\LUnit\New Parameterized Test Case.vi`), not a copy of it.
That VI opens a file dialog, so the add-on needs to split out a
non-interactive core. Spike 01 lists what that core does.

Parameter tools edit the `Parameters.ctl` typedef. Existing case values are
kept by reading all cases, changing the type, and writing them back mapped by
field label. A new field gets its default value in every existing case.

## Rules for every tool

- Validate against the constant's own type first; on any error save nothing.
  Spike 01 does this by writing in memory, reading back and comparing (see
  `Write Parameters.vi`).
- Return the resulting state after every write, so the agent can confirm it.
- Add, update and remove are read-modify-write of the whole array on top of
  `Read Parameters.vi` and `Write Parameters.vi`. Decided 2026-11-28: they
  live in the Python server, because they only reshape JSON; every value is
  still validated and saved by `Write Parameters.vi`.
- Numbers travel as JSON numbers. NaN and infinities use JSONtext's bare
  `NaN`, `Infinity` and `-Infinity`; tell the agent so in the tool
  description. DBLs are read and written exactly (spike 01).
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

Decided: B, in Python, over TCP to a server VI. See [server.md](server.md).
