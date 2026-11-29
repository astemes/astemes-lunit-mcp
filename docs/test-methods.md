# Test methods

Spike 02, WP 2. How a test method gets from an idea to a finished class
member, plain or parameterized.

```
lunit_test_method_skeleton ──AIXML──▶ agent fills the body ──▶ provider generates the VI
        (this MCP)                                              (codegen-provider.md)
                                                                        │
lunit_run_tests ◀── lunit_add_test_method (Finish Test Method.vi) ◀─────┘
```

## `lunit_test_method_skeleton(test_class, method_name, description)`

Returns the target VI path (the class folder) and an AIXML document:

| Element | uid | Notes |
| --- | --- | --- |
| `Test Case In`, conIdx 11, required | 4100 | stand-in for the class |
| `error in (no error)`, conIdx 8 | 4101 | |
| `Unbundle By Name` (parameterized only) | 4110 | every top-level field of `Parameters.ctl` as `Parameters.<field>`; nets `4110.Parameters.<field>` |
| `Description` constant | 4120 | to be replaced: what is checked and the source of the expected value |
| `Pass If Equal.vim` | 4190 | `Expected` and `Actual` left for the agent |
| `Test Case Out`, conIdx 3 | 4191 | stand-in for the class |
| `error out`, conIdx 0 | 4192 | |

- The method name must start with `test` (LUnit's discovery: `^_*test`,
  case-insensitive).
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
2. `LVClass.Open`, `AddItemFromMemory` (error 1004, already a member, is
   cleared).
3. `Save.Instrument` on the VI, then `Save` on the class. Membership before
   the VI save, or the library breaks.
4. `FP.Open` (not activated), then `Text-Based VI Icon.lvlib:Set Icon.vi`
   (Quick Drop Ctrl+K). The banner comes from the owning class, which is why
   this is after step 3.
5. `Arrange VIWin - Arrange FP.vi` (Quick Drop Ctrl+F on the panel).
6. `Save.Instrument`, `FP.Close`.
7. Report `retyped N`, `icon <message>`, `state S` (`Execution:State`; 0 is
   broken).

The Python tool warns when fewer than two terminals were retyped and says
"BROKEN" when the state is 0.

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

## Open

- A broken VI is reported as broken without LabVIEW's reasons. The error
  list is not reachable from VI Server (only `VI Linker Errors`); for now the
  agent opens the VI or exports it and compares wire types.
