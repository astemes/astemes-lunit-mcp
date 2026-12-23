# Test methods

How a test method gets from an idea to a finished class member, plain or
parameterized. The usual route writes the AIXML from a short spec
([method-spec.md](method-spec.md)); a skeleton is the start for a body
written by hand.

```
lunit_write_test_methods ─┐
  (or lunit_test_method_   ├─AIXML─▶ provider converts it to a VI ─▶ lunit_add_test_methods
   skeleton + hand edits) ─┘          (codegen-provider.md)            (Finish Test Method.vi, then a run)
```

## The method's shape

Every generated method, from a spec or a skeleton, has:

- **Pane 4815**, LUnit's own test method pattern: `Test Case In` on conIdx 11
  (required), `Test Case Out` on 3, `error out` on 0. The AIXML ends with
  `<?lvmcp pane="4815"?>` after `</VI>`. Without that trailer labview-mcp's
  composer uses the station's default pattern (4833), where the same numbers
  put the terminals in the wrong places. NI's gRPC service ignores the
  trailer and places them right.
- **No `error in`.** The error chain starts unwired at the first call and
  ends in `error out`. Nothing outside the test can hand it an error, and a
  test that started from one would only report that error.
- **Stand-in class terminals.** AIXML has no class type. Plain test: `path`.
  Parameterized test: a cluster that mirrors the private data,
  `cluster{<Parameters.ctl>.Parameters}`, built from `Describe
  Parameters.vi`, so `Unbundle By Name` can be authored. A field whose name
  holds a comma or a brace, or a type without an AIXML spelling (variant,
  refnum), is refused. `lunit_add_test_method` retypes the
  stand-ins to the class.
- **The case is read with `Unbundle By Name` on the class wire**, not with
  `Read Parameters.vi`: a method is a class member, so it may unbundle the
  private data.
- The name starts with `test` (LUnit's discovery: `^_*test`,
  case-insensitive).

## `lunit_test_method_skeleton(test_class, method_name, description, assertion)`

Returns the target VI path (the class folder) and an AIXML document:

| Element | uid | Notes |
| --- | --- | --- |
| `Test Case In`, conIdx 11, required | 4100 | stand-in for the class |
| `Unbundle By Name` (parameterized only) | 4110 | every top-level field of `Parameters.ctl` as `Parameters.<field>`; nets `4110.Parameters.<field>` |
| `Description` constant | 4120 | to be replaced: what is checked and the source of the expected value |
| the assertion | 4190 | `assertion`: `equal` = `Pass If Equal.vim` (`Expected`, `Actual`, `Delta` left for the agent), `error` = `Pass If Specific Error.vi` (`Assert error`, `Error Codes`), `verify` = LMock `Verify.vi` (`Mock`). The skill's rule 3 says when a method holds a second assertion |
| `Test Case Out`, conIdx 3 | 4191 | stand-in for the class |
| `error out`, conIdx 0 | 4192 | a plain error cluster; `lunit_add_test_method` replaces it with LabVIEW's native error out |

## `lunit_add_test_methods(test_class, vi_paths, run)`

Calls `finish_method` (`Finish Test Method.vi`) for each VI, then runs the
class (`run=True`). One line per VI.

`Finish Test Method.vi` (Class Path, VI Path, Icon Text → Report):

1. Open the VI. For each front panel control whose terminal is named
   `Test Case In` or `Test Case Out`: `Control.Replace` with the class path.
   For the one named `error out`: `Control.Replace` with LabVIEW's native
   error out, `<vi.lib>\errclust.llb\Error Out 3D.ctl`, the control the
   Modern palette places. AIXML cannot name a custom control in a
   provider-neutral way; `Replace` keeps the label, type, connector pane slot
   and wire.
2. `LVClass.Open`, `AddItemFromMemory` (error 1004, already a member, is
   cleared).
   Then, for a VI named `Setup.vi` or `Teardown.vi`, `SetWireRule` 4 (dynamic
   dispatch) on the terminals with index 11 and 3. The rule is set after the
   VI is a member, and it makes the VI an override of LUnit's method
   ([method-spec.md](method-spec.md#setup-and-teardown)).
   Any other name that does not start with `test` is a
   [helper](#helper-vis): `Set Source Scope` 2 (private) on its class item.
3. `Save.Instrument` on the VI, then `Save` on the class. Membership comes
   before the VI save, or the library breaks.
4. `FP.Open` (not activated), then `Text-Based VI Icon.lvlib:Set Icon.vi`
   (Quick Drop Ctrl+K). The banner comes from the owning class, which is why
   this comes after step 3.
   An icon holds about three words and the names of a class's methods begin
   alike, so `lunit_add_test_methods` passes as Icon Text the words that tell
   the method from the others. A helper, Setup and Teardown show their name.
5. `Arrange VIWin - Arrange FP.vi` (Quick Drop Ctrl+F on the panel).
6. `Save.Instrument`, `FP.Close`.
7. Report `retyped N` (class terminals), `error out N` (native error out
   placed), `icon <message>`, `state S` (`Execution:State`; 0 is broken),
   `override N` (1 for Setup and Teardown), `helper N` (1 for a helper).

Both Quick Drop VIs exist in LabVIEW 2020 at the same paths
(`resource\dialog\QuickDrop\plugins\_Arrange VIWin SubVIs\` and
`vi.lib\LabVIEW Icon API\Set Text Icon\`).

The Python tool warns when fewer than two terminals were retyped or the
error out was not replaced, and says BROKEN when the state is 0. Run it
through the server, in the project's application instance: run in the main
instance, a parameterized class lists an extra unnumbered row for the new
method.

### Helper VIs

A VI that several test methods call is a private member of the test class. A
loose VI would land in the project's root when LabVIEW lists it, and other
code could come to depend on it. `lunit_add_test_methods` takes it like a
method and makes it private; LUnit does not run it, because its name does not
start with `test`.

- It has any connector pane and any terminals. A terminal named `Test Case
  In` or `Test Case Out` is retyped to the class, as in a method.
- It is saved next to the class file, because `Remove Class Members.vi`
  deletes files there.
- A name that LUnit's test case classes use (`Run.vi`, `Parameters.vi`, any
  other member of an ancestor, in vi.lib too) is refused: it would be an
  override. `Build Parameters.vi` is refused as well.
- It is added before the methods that call it are written, because their
  AIXML names it `<class>.lvclass:<helper>.vi`.
- `lunit_find_affected` looks through it.
- `lunit_remove_test_method` removes it, and names the members that still
  call it.

### Why a method is broken (`Broken Wires.vi`)

On BROKEN the tool calls `broken` → `Broken Wires.vi` and adds one line per
broken wire, `broken wire: <source> -> <sinks>`, with the names of the
terminals the wire joins (at most 10 lines). For example a test method with
the error cluster wired into the driver's `Serial` input answers
`broken wire: error out -> error in (no error), Serial`. When no wire is
broken, it lists the broken VIs in memory with LabVIEW's own error text, for
example a broken callee or one out of the test class's access scope.

`Report`:

```
state<TAB><Execution:State>
<one line per broken wire>
\x1e<VI name><TAB><error; error; ...>      one per broken VI in the application instance
```

1. `TRef Traverse for References.vi` finds every object of class `Wire` on
   the block diagram, nested structures included.
2. Each reference goes through `To More Specific Class` (`Wire`), then
   `Is Broken?`.
3. For a broken wire, `Terminals[]` gives each terminal's `Name` and
   `Is Source?`. The source is marked with a leading `>`.
4. `{LV.Application} Get Broken VI List` on the VI's own application
   instance, and `{LV.VI} Get Errors` on each VI in it.
5. Reads only; nothing is saved.

The terminal names do not say which node they belong to (`error out` of
which call).

`lunit_run_tests` uses the same list when LUnit writes no report or its
runner answers error 1003: one broken member of any loaded test class can
stop every run in the project.

## `lunit_remove_test_method(test_class, method)`

`remove_members` → `Remove Class Members.vi` (Class Path, Pattern) deletes
each class member whose item name matches the pattern, saves the class and
deletes the files. The tool passes `^<name>$` with Match Pattern's special
characters escaped, and only for names starting with `Test`, `Setup.vi`,
`Teardown.vi` and private helpers.

`method` may be a list. A file in the class folder that is no member of the
class is refused. After the removal the tool reloads the server's
project, so that LabVIEW drops the VI, then deletes a file that LabVIEW wrote
back, and warns when a file cannot be deleted. When the project is also open in the
IDE, the VI stays in memory, Save All would write it back to the class
folder, and generating it again at the same path answers 1357. The tool then
says so: close the project with the provider, load it again with the project
pair, then generate. Opening the callees loose instead leaves the server
unable to finish methods (56002) or run tests (1003) until LabVIEW restarts.
The skill gives these steps.
