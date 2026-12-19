# Test methods

Spike 02, WP 2. How a test method gets from an idea to a finished class
member, plain or parameterized.

```
lunit_test_method_skeleton ──AIXML──▶ agent fills the body ──▶ provider generates the VI
        (this MCP)                                              (codegen-provider.md)
                                                                        │
lunit_run_tests ◀── lunit_add_test_method (Finish Test Method.vi) ◀─────┘
```

## `lunit_test_method_skeleton(test_class, method_name, description, assertion)`

Returns the target VI path (the class folder) and an AIXML document:

| Element | uid | Notes |
| --- | --- | --- |
| `Test Case In`, conIdx 11, required | 4100 | stand-in for the class |
| `Unbundle By Name` (parameterized only) | 4110 | every top-level field of `Parameters.ctl` as `Parameters.<field>`; nets `4110.Parameters.<field>` |
| `Description` constant | 4120 | to be replaced: what is checked and the source of the expected value |
| the one assertion | 4190 | `assertion`: `equal` = `Pass If Equal.vim` (`Expected`, `Actual`, `Delta` left for the agent), `error` = `Pass If Specific Error.vi` (`Assert error`, `Error Codes`), `verify` = LMock `Verify.vi` (`Mock`). The skeleton places one assertion; skill rule 3 says when a method holds more; the Description placeholder says what to write, for the run report. Measured 2026-11-29: an `error` skeleton generated, added (`executable`) and passed. |
| `Test Case Out`, conIdx 3 | 4191 | stand-in for the class |
| `error out`, conIdx 0 | 4192 | a plain error cluster; `lunit_add_test_method` replaces it with LabVIEW's native error out |

- **Pane 4815.** The document ends with `<?lvmcp pane="4815"?>` after
  `</VI>`, LUnit's own test method pattern; conIdx 11, 3 and 0 are slots of
  it. Without the trailer the plugin's composer uses the station's default
  pattern (4833), where the same numbers put error out top left and Test
  Case In bottom left. `lunit_write_test_methods` writes the same trailer.
  Measured 2026-12-10: a probe converted with the short convert came out on
  4815 with Test Case In top left, Test Case Out top right, error out bottom
  right. NI's gRPC service ignores the trailer.
- The method name must start with `test` (LUnit's discovery: `^_*test`,
  case-insensitive).
- **No `error in`.** A test method has no `error in` control. The error
  chain starts unwired at the first call and ends in `error out`. Nothing
  outside the test can hand it an error, and a test that started from one
  would only report that error.
- **Stand-in types.** Plain test: `path`. Parameterized test: a cluster that
  mirrors the private data, `cluster{<Parameters.ctl>.Parameters}`, built
  from `Describe Parameters.vi` (shape A: all fields; shape B: the fields
  under `Parameters`). A field whose name holds a comma or a brace, or a
  type without an AIXML spelling (timestamp, variant, refnum), is refused.
- The skeleton reads the case with `Unbundle By Name` on the class wire, not
  with `Read Parameters.vi` (Anton, 2026-11-29). A method is a class member,
  so it may unbundle the private data.

## `lunit_add_test_method(test_class, vi_path, icon_text)` → `finish_method`

`Finish Test Method.vi` (Class Path, VI Path, Icon Text → Report):

1. Open the VI. For each front panel control whose terminal is named
   `Test Case In` or `Test Case Out`: `Control.Replace` with the class path.
   For the one named `error out`: `Control.Replace` with LabVIEW's native
   error out, `<vi.lib>\errclust.llb\Error Out 3D.ctl` (`VI Library` +
   `Build Path`), the control the Modern palette places. The AIXML
   indicator is a plain cluster of the error type, and AIXML cannot name a
   custom control in a provider-neutral way
   ([codegen-provider.md](codegen-provider.md)); `Replace` keeps the label,
   type, connector pane slot and wire. Measured 2026-12-07 on a scratch
   copy of the Temperature Converter fixture: report `retyped 2`,
   `error out 1`, state 1; the saved panel's error out has the object
   structure of `Error Out 3D.ctl`, which the plain cluster does not.
2. `LVClass.Open`, `AddItemFromMemory` (error 1004, already a member, is
   cleared).
3. `Save.Instrument` on the VI, then `Save` on the class. Membership before
   the VI save, or the library breaks.
4. `FP.Open` (not activated), then `Text-Based VI Icon.lvlib:Set Icon.vi`
   (Quick Drop Ctrl+K). The banner comes from the owning class, which is why
   this is after step 3.
5. `Arrange VIWin - Arrange FP.vi` (Quick Drop Ctrl+F on the panel).
6. `Save.Instrument`, `FP.Close`.
7. Report `retyped N` (class terminals), `error out N` (native error out
   placed), `icon <message>`, `state S` (`Execution:State`; 0 is broken).

The Python tool warns when fewer than two terminals were retyped or the
error out was not replaced, and says "BROKEN" when the state is 0.

### Why a method is broken (`Broken Wires.vi`)

On BROKEN the tool calls `Broken Wires.vi` (server command `broken`) and
adds one line per broken wire, `broken wire: <source> -> <sinks>`, with the
names of the terminals the wire joins (at most 10 lines).

1. `TRef Traverse for References.vi` finds every object of class `Wire` on
   the block diagram, nested structures included.
2. Each reference goes through `To More Specific Class` (`Wire`), then
   `Is Broken?`.
3. For a broken wire, `Terminals[]` gives each terminal's `Name` and
   `Is Source?`. The source is marked with a leading `>`.
4. Reads only; nothing is saved.

When no wire is broken, the report says a subVI is missing or broken
(most often a callee that was not open when the VI was converted).

Measured 2026-11-29:
- A VI with a string constant wired into `Add` answered `>text; x;`.
- A server-written test method with the error cluster wired into the
  driver's `Serial` input answered
  `broken wire: error out -> error in (no error), Serial`.

Open: the terminal names do not say which node they belong to (`error out`
of which call). Next step: per terminal read `Owner`, cast it to `SubVI`
and read `VI Name`. Not done yet, because regenerating a callee of the
loaded server VI needs a LabVIEW restart (error 1357).

Both Quick Drop VIs exist in LabVIEW 2020 at the same paths
(`resource\dialog\QuickDrop\plugins\_Arrange VIWin SubVIs\` and
`vi.lib\LabVIEW Icon API\Set Text Icon\`), checked 2026-11-29.

## Measured

- 2026-11-29, Serial Driver example (plain, LMock): generated, finished, ran
  and passed. Temperature Converter fixture (parameterized, shape A):
  generated from the skeleton, finished through the MCP server, 5 of 5
  passed, `.lvproj` byte-identical.
- Running `Finish Test Method.vi` outside the server, in the main
  application instance, the parameterized run listed an extra unnumbered
  row (`Test Convert Probe.vi`, 0 assertions). Through the server, in the
  project's instance, it did not. Keep to the server.

## `lunit_remove_test_method(test_class, method)` → `remove_members`

`Remove Class Members.vi` (Class Path, Pattern) deletes each class member
whose item name matches the pattern, saves the class and deletes the
files. The tool passes `^<name>$` with Match Pattern's special characters
escaped, and only for names starting with `Test`.

Measured 2026-11-29 on a copy of the Serial Driver example:

- With the project not open in the IDE: remove, generate the same path,
  add, run: works.
- With the project open in the IDE (as for any method that calls project
  code): the second generate to a removed path answers 1357, because the
  first generate left the VI in memory. `lvai_close_active_project`, then
  `lvai_open_file` with the project pair, then generate: works, and the
  server keeps working. The `.lvproj` gained no items.
- Opening the callees loose instead (gate run 3) left the server unable to
  finish methods (56002) or run tests (1003) until LabVIEW restarted.

The run report now gives each assertion's Description after expected and
actual: LUnit writes them to the failure's `message` and text.

## Open

- A broken VI is reported as broken without LabVIEW's reasons. The error
  list is not reachable from VI Server (only `VI Linker Errors`); for now the
  agent opens the VI or exports it and compares wire types.
