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

## Typical parameterized tests

Patterns to expect in test projects that use the add-on, where
parameterized test classes sit next to plain test classes that use mock
objects.

- **Shape A is the common case.** Tests made with the add-on use the template layout: the constant
  is `array of Parameters.ctl`, and `Build Parameters.vi` makes the names.
  Shape B is only in the shipped example. Shape A is the main target and
  fixture B is the main fixture.
- **Names come from one field and are not unique.** `Build Parameters.vi`
  formats one enum field into the name (for example `"Net %s"`). Several
  cases share that enum value and differ in the other fields, so the names
  repeat. Cases must be addressed by index only, and a name can only be known
  by running the code that makes it.
- **The fields are richer than the fixtures.** U16 enums with many
  items whose text contains ` | `, `+`, `-`, `(` and spaces; arrays of
  clusters (channel lists); nested clusters; I32, U32, DBL; a typedef enum
  inside a cluster. From one to dozens of cases per test.
- **Several test methods share the cases.** Many methods in one class
  can run every case, so one bad case fails in many methods.
- **More than one constant on the diagram.** Besides the array constant,
  `Parameters.vi` often holds loose constants of one field's type (an enum,
  a DBL) that are not wired. The array constant's label is not always
  `Parameters` (for example `Parameters 2`).
- **Cases computed by code.** A test may have no array constant: it
  loops over all items of an enum and picks the expected value in a Case
  structure. Our tools cannot edit that, and must say so plainly.
- **Expected values come from a specification** (channel maps,
  scale factors), which fits the rule that expected values never come from
  running the code under test.

### Changes to the plan from these patterns

1. **Done 2026-11-28.** **Fix `Describe Parameters.vi`'s item separator** (bug). It joins enum
   items with `|`, which item text can contain. Use a control character
   (0x1F) and split on it in Python.
2. **Done 2026-11-28.** **Describe arrays.** Recurse into array elements (`Channels[]: cluster
   {Port: I32, Channel: I32}`). Today an array is a leaf with no element
   type. Keep big enums on one line; they are the values the agent picks
   from, so do not truncate them.
3. **Done 2026-11-28** (`Scenario Names.vi`; writes show the changed case only, to save tokens). **Show the names LUnit will show.** `lunit_get_test_cases` and every
   write result list `#index "name"`. Get the names by running `Parameters.vi`
   itself (dynamically, in the project's application instance): its
   `Parameters` output is `array of {Name, Parameters}`. Mark repeated names.
   After a write, run it again so the agent sees the new names.
4. **Done 2026-11-28, simpler:** the one array constant whose terminal has a wire, else the only array constant; the wire is not followed to `Build Parameters.vi`. **Find the constant by its wire.** Take the array constant wired into
   the `Parameters` input of the `Build Parameters.vi` call; fall back to
   "the only array constant". Never go by label.
5. **Done 2026-11-28** (for writes and reads of cases). **Refuse computed cases clearly.** No array constant: error 5300 with
   "the cases in Parameters.vi are computed by code, not stored in a
   constant; edit Parameters.vi by hand". Reads may still list the names by
   running `Parameters.vi`.
6. **Done 2026-11-28.** **Group run results by case.** `lunit_run_tests` lists each failed case
   once, with the methods it failed in (`#3 "Net X": failed in Test A, Test
   B (2 of 3)`), then the assertion messages. Cheaper and easier to act on
   than one line per method per case.
7. **Code under test and spec done 2026-11-28** (`fixtures/README.md`); the test class is a hand task. **Fixture C** (synthetic, written from our own specification): shape A,
   one enum with item text containing ` | `, `+` and `()`, an array of
   clusters field, a nested cluster, and two test methods. Name format from
   the enum, with deliberate repeats.
8. **Done 2026-11-28**, early, from files plus one read per class. **`lunit_list_parameterized_tests`** (phase B) also reports per class:
   method count, case count, and whether the cases are editable (constant)
   or computed.

## Phase A: work with an existing parameterized test

Built directly on the spike 01 VIs. All built (2026-11-28), see
[server.md](server.md). `lunit_run_tests` takes one target instead of a
project plus a filter: a class path is the filter. Cases are passed flat.

| Tool | Inputs | Returns |
| --- | --- | --- |
| `lunit_describe_parameters` | test class | Fields of `Parameters.ctl`: label, type, enum items |
| `lunit_get_test_cases` | test class | All cases, each with its index and the name LUnit shows |
| `lunit_add_test_case` | test class, case, optional `insert_at` (default: end) | The full case list after the write |
| `lunit_update_test_case` | test class, index, fields to change | The full case list after the write |
| `lunit_remove_test_case` | test class, index | The full case list after the write |
| `lunit_run_tests` | one target: `.lvproj`, `.lvlib` or `.lvclass` | Counts, then per failed scenario: index, name, the case's parameters, assertion messages |

## Phase B: create tests and edit parameters

| Tool | Inputs | Returns |
| --- | --- | --- |
| `lunit_list_parameterized_tests` | project, `count_cases` | Built: test classes that override `Parameters.vi` (from the `.lvproj`/`.lvlib` XML), method count, case count or "computed" |
| `lunit_create_test` | project, class name, folder, parameterized, field list, project folder | Built: the new class path, its folder and fields ([create-test.md](create-test.md)) |
| `lunit_remove_test_method` | test class, method name | Built: removes a test method from the class and deletes the file ([test-methods.md](test-methods.md)) |
| `lmock_create_mock` | project, interface, mock name, folder, project folder | Built: the mock class and its files ([mocks.md](mocks.md)) |
| `lmock_update_mock` | project, mock class | Measured: regenerates the mock from its interface, keeps its project folder ([mocks.md](mocks.md)) |
| `lunit_add_parameter` | test class, label, type, default value | Built: the new field list, saved and broken VIs |
| `lunit_remove_parameter` | test class, label | Built: the new field list, saved and broken VIs |
| `lunit_rename_parameter` | test class, old label, new label | Built: the new field list, saved and broken VIs |
| `lunit_spec_from_aixml` | exported AIXML of a method | Built: the method spec back, to repair a method ([respec.md](respec.md)) |
| `lunit_remove_test_class` | project, test class | Built: removes a test class from the project and deletes its files ([remove-test-class.md](remove-test-class.md)) |
| `lunit_find_affected` | project, changed `.vi`/`.lvclass` paths, transitive | Built: mocks to regenerate, child classes, and the test methods the change reaches with the call path ([impact.md](impact.md)) |

`lunit_create_test` should reuse the add-on's own
**Tools » LUnit » New Parameterized Test...** code path
(`source/Menu/New Parameterized Test Case.vi` in
astemes-lunit-parameterized-test, installed as
`<LabVIEW>\project\LUnit\New Parameterized Test Case.vi`), not a copy of it.
That VI opens a file dialog, so the add-on needs to split out a
non-interactive core. Until it does, `Create Test Class.vi` in this
library repeats the menu VI's five steps (docs/create-test.md).

Parameter tools edit the `Parameters.ctl` typedef (built 2026-11-28, see
[parameter-tools.md](parameter-tools.md)). Existing case values are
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
