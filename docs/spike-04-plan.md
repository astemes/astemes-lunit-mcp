# Spike 04 plan: keep tests alive as the code changes

Status: done 2026-12-01 (WP 8 item 3 closed with LMock 1.4.17 and server 0.9). From [roadmap.md](roadmap.md).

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
- **WP 2: done** 2026-11-30, `lmock_update_mock` ([mocks.md](mocks.md)),
  route b: a non-interactive `Update Mock Class In Project.vi` in LMock
  (branch `non-interactive-update`, released locally as 1.4.16.17; spec
  [lmock-update-in-project.md](lmock-update-in-project.md)). The project
  check it lacked came with WP 8 item 1 (server 0.8).
- **WP 8: done** 2026-12-01 (item 3 on 2026-12-01). Server 0.8 reports its project
  and the tools refuse another one; one connection per call; overrides
  missing after an interface change are named by `lunit_find_affected` and
  by `lunit_run_tests` on BROKEN tests; LMock 1.4.15 released by Anton
  (item 5); notes in docs/server.md and the README. Item 3: LMock 1.4.17
  keeps the mock in its folder, the MCP's workaround is gone (below).
- **WP 3: done** 2026-11-30, `lunit_spec_from_aixml` (docs/respec.md); Anton chose rebuilding the spec from the exported AIXML.
- **WP 6: done** (subskill `maintain-tests.md`; the BROKEN node names wait
  for the same restart as WP 5).
- **WP 4: done** 2026-11-30: skill rules in maintain-tests.md; measured
  `lunit_rename_parameter` on a copy of the String Parser example (field
  `Raw String` to `Sensor Reading`: 4 cases kept value for value, 4 passed).
  Renaming the input of `String Parser.vi` itself was not measured: the
  provider's convert answered 53 on its exported AIXML in a fresh LabVIEW.
- **WP 7: done** 2026-11-30 (docs/eval.md runs 13-15): interface method,
  new required input and renamed VI, each green again by a fresh agent at
  72-89 k tokens; findings fixed.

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

### WP 8. Gaps and findings from WP 2

Found while measuring `lmock_update_mock` (2026-11-30, field log
`2026-11-30 2140 Serial Driver lmock update.md`). In order of value:

1. **The server's project is not checked.** A server still running in
   another project answers every tool, and LabVIEW then fails late (error
   1051, a class of that name is already loaded) or, worse, edits in the
   wrong application instance. `ping` returns the project path, and every
   tool refuses when it differs from `project`. Done when a call against a
   server in another project is refused before anything is written.
2. **One client at a time.** The server VI serves one connection until it
   closes, and the MCP keeps its socket open, so a second client (a
   script, CI, a second agent) waits forever. Either the client closes
   the socket after each call or the server accepts the next connection;
   docs/server.md says which. Done when two clients can call in turn.
3. **LMock: the update leaves the mock unsaved and moves it.** Checked by
   Anton in the IDE, 2026-12-01: after Update Mock and Save All the member
   URLs are right and no test VI has `lvtemporary_` (Save All saves the
   class, so "unsaved" only hits a scripted caller), but the mock is moved
   to the project's top level, and the tree shows `old_` VIs that are not
   on disk (gone after reloading the project). Reproduced with the server
   (`update_mock` with no folder): the item leaves `Tests/Test Doubles` and
   is listed under My Computer. Cause: `Add New to Project(In Project).vi`
   adds a class that has no owning library to My Computer. Fix on the
   LMock branch `update-keeps-folder` (commit 29599f2, AIXML in
   `source/LMock/aixml/`): `Update Mock Class(In Project).vi` reads the
   mock's project item's `Owner` before the update, and new private
   members `Add Back to Project(In Project).vi` add it there (input
   `Folder`); the old `Add New to Project` VIs are no longer called.
   Generated in LabVIEW 2026, all four executable, the right-click
   `Item_OnCommand.vi` still executable. Could not be measured from source: the
   source updater cannot run from outside the project's instance (1696,
   as before), and the package does not build in LabVIEW 2026 (the
   provider needs an icon editor file only 2020 has). Anton saved them back to
   2020 (f3fb654), merged the branch to LMock `main` (a12251e) together with
   a new vi.lib path method that works under VIPM (17904e1) and a cleanup
   (b6bdc33), and pushed, 2026-12-01. LMock's CI builds the release as
   1.4.17, the new minimum for the MCP. No local build.
   1. Done 2026-12-01: 1.4.17.15 installed with the VIPM CLI into LabVIEW
      2026 and 2020 (32-bit).
   2. Done 2026-12-01: on a fresh copy of the Serial Driver example (x86
      tree), `update_mock` with no folder keeps Mock Serial under
      `Tests/Test Doubles`; member URLs into `Mock Serial/`.
   3. Done 2026-12-01: folder move and `Project Folder` input dropped from
      `Update Mock.vi` (class save kept); `LUnit MCP Server.vi` 0.9 calls
      it with two arguments; Python sends two and checks for LMock 1.4.17
      (`LMock Add Back to Project In Project.vi`); README, docs/mocks.md,
      server.md, lmock-update-in-project.md updated; offline tests pass.
      The server VI regenerated after a LabVIEW restart with its 18
      callees opened loose (a failed convert first burned the name: 1051).
   4. Done 2026-12-01: `lmock_update_mock` end to end on a fresh copy of
      the example: folder `Tests/Test Doubles` kept, 7 of 7 tests pass.
      Still seen: 11 VIs hold `lvtemporary_` as text (mocks.md, not a
      fault so far).

   The `old_` items are not addressed. Original notes:
   Running LMock's `Update Mock Class.vi` from outside the project's
   application instance is no substitute for the menu (error 1696 in
   `Replace Item With`, 2026-11-30), so this needs Anton: on a copy of the
   Serial Driver example (from the 32-bit tree, `Program Files (x86)`, which
   has LMock 1.4.15; the 64-bit tree's copy has the June LMock, and opening
   it in the 32-bit IDE loads a mix of both vi.libs with "expected at ...
   was loaded from ..." warnings), right-click Mock Serial > Update Mock, Save All,
   then check (a) the `.lvclass` member URLs point into `Mock Serial/`,
   (b) the mock is still in `Tests/Test Doubles`, (c) whether the test VIs
   contain `lvtemporary_` (they do after the server's update, and still
   load and pass). `Move
   VIs.vi` saves the new VIs out of the temporary folder but not the
   `.lvclass`, and Disconnect/Add New put the mock under My Computer. This
   is LMock's own behaviour, so it should also hit the right-click update
   in the IDE: check that first. Fix it in LMock (save the class, re-add
   the mock in the folder it came from), then drop the workaround in
   `Update Mock.vi`.
4. **An interface change breaks the implementers.** Adding `Flush.vi` to
   `Serial.lvclass` broke `Simulated Serial` and `Serial Logging
   Decorator` (they must override it), and with them every test. The
   updated mock was fine. `lunit_find_affected` names the classes that
   inherit a changed interface and the methods they now lack, and
   maintain-tests.md says that this is the code's change, to be done (or
   asked about) before the mocks and tests are repaired. Part of WP 7's
   "add a method to the interface" case.
5. **Release the LMock branch.** Commit the branch `non-interactive-update`
   (the five VIs, the moved dialogs, the version), let CI build it, and
   state the LMock version the MCP needs (1.4.16 or later) in the README
   and in `lmock_update_mock`, which should say so when the installed LMock
   is older.
6. **Small ones.**
   - Never load the LMock source project in the LabVIEW instance the
     server runs in: its `Mock.lvclass` has the same name as vi.lib's, and
     the tests then broke without a broken wire. Say so in docs/server.md.
   - The server's `String To Path` takes only backslash paths (error 7 on
     `C:/...`). The MCP tools pass resolved paths; normalize in the server
     too, or document it for direct callers.
   - The VIPM install into LabVIEW 2020 restarts that IDE without asking.
     A release checklist says to save open work first.
   - `lunit_run_tests` reports BROKEN with LUnit's error 1003 call chain
     only. Name the broken VI's first broken dependency, as `broken` does
     for wires, so an agent sees "Simulated Serial lacks Flush.vi" instead.

## Questions for Anton

Answered 2026-11-30: WP 2 route (b), an LMock entry; WP 3 rebuilds the
spec from the exported AIXML; spike 04 before spike 08. WP 8 item 3 IDE
check done by Anton 2026-12-01; the CI release is LMock 1.4.17.
