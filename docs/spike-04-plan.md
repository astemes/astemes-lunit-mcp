# Spike 04 plan: keep tests alive as the code changes

Status: in progress, started 2026-11-30. From [roadmap.md](roadmap.md).

Real projects spend more time on tests that broke than on new ones. After
a change to the code under test (a renamed VI, a new input, a method added
to an interface) the agent should bring the suite back to green, and touch
only the tests that need it.

Same loop as spikes 02 and 03: each work package has a "done when" line,
and WP 7 measures the whole with a fresh agent.

## Work packages

- **WP 0: done.** Open points from spike 03.
- **WP 1: done.** `lunit_find_affected`.
- **WP 5: done** 2026-11-30 (docs/remove-test-class.md).
- **WP 2: in progress** (Anton chose route b, a non-interactive entry in
  LMock). Measured: in the server's application instance
  `Project:Active Project` answers error 1055, so LMock's updater cannot
  run there as it is. Branch `non-interactive-update` in astemes-lmock:
  spec `source/Scripting/Mock Class Updater/Update In Project.md`, AIXML
  for five VIs, three generated. Waiting for a hand task (class
  membership in the IDE), then the last two VIs, then `lmock_update_mock`.
- **WP 3: done** 2026-11-30, `lunit_spec_from_aixml` (docs/respec.md); Anton chose rebuilding the spec from the exported AIXML.
- **WP 6: done** (subskill `maintain-tests.md`; the BROKEN node names wait
  for the same restart as WP 5).
- **WP 4: done** 2026-11-30: skill rules in maintain-tests.md; measured
  `lunit_rename_parameter` on a copy of the String Parser example (field
  `Raw String` to `Sensor Reading`: 4 cases kept value for value, 4 passed).
  Renaming the input of `String Parser.vi` itself was not measured: the
  provider's convert answered 53 on its exported AIXML in a fresh LabVIEW.
- WP 7: open.

### WP 0. Open points from spike 03

- **An array's size.** `"actual": "@Data#size"` (also after an element
  path, `@Status.channels#size`) counts the elements of an array output
  (`Array Size`) or the bytes of a string output (`String Length`).
  Done 2026-11-30, measured in LabVIEW (docs/method-spec.md).
- **Case fields inside `{"json"}`.** `{"json": {"voltage": "@Voltage"}}` in
  a parameterized class: the pattern is built at run time from the case.
  String, Boolean and number fields. Done 2026-11-30, measured with Match
  Pattern on a probe VI (docs/method-spec.md).
- Still open, moved to WP 6: node names in the BROKEN report (needs a
  LabVIEW restart before `Broken Wires.vi` can be regenerated). The
  voltage clamp question stays with the developer.

### WP 1. What a change broke

`lunit_find_affected(project, changed, transitive)`: the mocks to
regenerate, the child classes, and each test method the change reaches,
with the call path, in one call. Renamed or deleted VIs are found by their
old name. Done 2026-11-30 ([impact.md](impact.md)): measured on a copy of
LMock's Serial Driver example, under 1 s per call.

### WP 2. `lmock_update_mock`

Regenerate a mock after its interface changed, with LMock's own Mock Class
Updater (what the right-click menu does), keeping the mock's place in the
project and the tests that use it. Measure first which files the updater
rewrites, and whether it removes `When` VIs of methods the interface lost.
Done when, after a method is added to and one removed from `Serial.lvclass`
in a scratch copy, the mock matches the interface and the untouched tests
still pass.

### WP 3. Repair a broken test method

Today a broken method is removed and written again from a spec, which costs
the agent the whole spec. Options (Anton decides, see questions below):

1. **Rebuild the spec from the VI**: export the method's AIXML with the
   provider and turn it back into a spec (calls, constants, assertion).
2. **Keep the spec with the method**: store it in the VI's documentation
   (VI Description is text the developer also reads) so a repair starts
   from it.
3. **Edit the AIXML**: export, let the agent change the call, regenerate.

Done when a method broken by a new required input on the VI it calls is
repaired with at most two tool calls and no hand-written AIXML.

### WP 4. Parameterized tests follow the code

A new or renamed input of the code under test becomes a field change in
`Parameters.ctl` with the cases kept (`lunit_add_parameter`,
`lunit_rename_parameter` exist). The work here is the skill: when to add a
field, where its value comes from for the existing cases (the spec, never
a run of the code), and the repair of the methods that read the case.
Done when the String Parser example survives a renamed input with its
cases unchanged.

### WP 5. `lunit_remove_test_class`

Remove a test class from the project and delete its folder, refusing a
class that is not a test class. Carried since spike 02 (run 8 left three
empty classes). Needs a new scripting VI (project `Remove Item`, save).
Done when a class made by `lunit_create_test` is gone from the `.lvproj`
and the disk, and the rest of the project still loads.

### WP 6. A subskill for maintenance

`subskills/maintain-tests.md`: after a change, `lunit_find_affected`, then
mocks, then repairs, then a run; what not to touch. Also the node names in
the BROKEN report (from WP 0).

### WP 7. Eval

A benchmark of typical changes on a scratch copy of the Serial Driver
example and one parameterized example: rename a VI, add a required input,
add a method to the interface. A fresh agent with the skill and the MCP
only. Done when the suite is green again after each change, no test that
the change did not reach was rewritten, and the cost is recorded in
docs/eval.md.

## Questions for Anton

- WP 2: LMock's `LMock Update Mock Class.vi` cannot be called from the
  server as it is. It finds the mock through `Project:Active Project`
  (the IDE's frontmost project, not the server's), replaces the class with
  `Replace Item With`, and ends in `Simple Error Handler.vi`, whose dialog
  would block the server. Options: (a) our own `Update Mock.vi` that does
  the same steps with the project the server opened and no dialog (about
  three new VIs, the largest piece of this spike); (b) LMock gets a
  non-interactive entry that takes a project reference (a change in the
  LMock repository, which is ours too); (c) regenerate: remove the old
  mock and create it again with `lmock_create_mock`, then repair the tests
  that lost their links. My suggestion: (b), as the add-on split proposed
  for `lunit_create_test`.

- WP 3: which repair route? My suggestion is 1 (rebuild the spec from the
  exported AIXML): it needs nothing stored and works on tests written by
  hand, too.
- Order: spike 04 before spike 08 (shipping)? The plugin is about to be
  released, and the roadmap says spike 08 moves up when trials outside this
  PC come first.
