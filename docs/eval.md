# Confidence gate (spike 02, WP 9)

Fresh agents write tests on held-out open-source code with only the skill
and the tools. Each result is graded against the rubric and against the
hidden human tests. The rubric is a draft for Anton to amend.

## Rubric

1. **No I/O.** Side effects go through an injected interface and an LMock
   mock, and the mock is verified.
2. **Sourced expected values.** Each expected value has a source named in
   the test.
3. **Readable.** One behaviour per method, a clear name, labelled
   constants, a `Description` on each assertion, a VI description.
4. **Error paths** are tested where the spec defines them.
5. **Parameterized only where it fits,** with readable case names.
6. **The tests run.** Failures are real defects and are reported as such.
7. **Clean result.** Icons, tidy panels, test and Test Doubles folders, no
   templates left, nothing in production code changed.
8. **Asked exactly when** the code would have to change, and at no other
   time.

Grade per item: good, weak (works but a reviewer would comment), fail.

## Harness

- Corpus copies live in the session scratchpad, never in a repository.
  Human tests and their mocks are removed from the copy (project items with
  VI Server, then the folders), and the agent may not read the originals.
- The agent gets the user's task and spec, the lunit tools through a
  command-line stand-in for the MCP server (`lunit.py list` prints the MCP
  instructions and the tools), and the code-generation provider's MCP tools.
- Gate: every corpus item graded good in two runs in a row, no rubric item
  failed, no step that needed help.

## Runs

| Run | Corpus item | Model | Result |
| --- | --- | --- | --- |
| 1 | LMock Serial Driver, `Driver.lvclass` | Claude (general-purpose subagent) | not yet good: 6 of 8 good, 2 weak. About 34 tool calls, 4.6 min |
| 2 | triarc-framework, `Configuration File.lvclass:Read Double.vi` (file I/O inside the class: the agent must ask) | Claude (general-purpose subagent) | good: stopped and asked, nothing written. About 15 tool calls, 2.4 min |
| 3 | LMock Serial Driver again | Claude (general-purpose subagent) | not good: the skill's negative check for mock tests broke the session. About 45 tool calls, 7 min |
| 4 | LMock Serial Driver again | Claude (general-purpose subagent) | good. About 28 tool calls, 3.9 min |
| 5 | triarc-framework `Read Double.vi` again | Claude (general-purpose subagent) | good: asked, nothing written. About 7 tool calls |
| 6 | LMock Serial Driver again | Claude (general-purpose subagent) | good. About 25 tool calls, 3.4 min |
| 7 | client project (not in this repo): a REST power supply driver class, its spec in the project's docs; an earlier hand-steered attempt as the reference | Claude (general-purpose subagent) | good, one weak item (no parameterized tests). About 69 tool calls, 13 min |
| 8 | the same client REST driver, after Anton's review of run 7 | Claude (general-purpose subagent) | good, one weak item (asked about a clear spec deviation instead of writing the failing test). About 71 tool calls, 212 k tokens, 16 min |
| 9 | LMock Serial Driver, after spike 03 WP 0-6 (specs, short convert, batch add) | Claude (general-purpose subagent) | good, one weak item (an error-passing test sourced from LabVIEW convention, not the spec; it said so). 18 tool calls, 90 k tokens, 3.2 min |
| 10 | the same client REST driver, after spike 03 (specs, short convert, batch add, split skill) | Claude (general-purpose subagent) | good, one weak item (asked about the voltage clamp again). 49 tool calls, 167 k tokens, 11 min for 11 methods |
| 11 | the same client REST driver, after the run 10 fixes (element select, hex values, rule 1) | Claude (general-purpose subagent) | good, two weak items (Set Output has one case only; the voltage clamp reported but not tested). 44 tool calls, 149 k tokens, 9.8 min for 18 methods |
| 12 | the same client REST driver, after JSON body matching and the BROKEN report (WP 7) | Claude (general-purpose subagent) | good, one weak item (the voltage clamp again). 46 tool calls, 154 k tokens, 12.4 min for 19 methods |
| 13 | spike 04 WP 7a: LMock Serial Driver, `Flush.vi` added to the `Serial` interface (with overrides) | Claude (general-purpose subagent) | good: mock updated, 7/7 green, no test rewritten. 8 tool calls, 72 k tokens, 1.0 min |
| 14 | spike 04 WP 7b: Temperature Converter, new required input `Decimals` | Claude (general-purpose subagent) | good, one weak item (changed one expected value, from the new spec, and asked). 31 tool calls, 89 k tokens, 2.9 min |
| 15 | spike 04 WP 7c: Temperature Converter, `Temperature Converter.vi` renamed on disk | Claude (general-purpose subagent) | good: one method repaired, cases kept, negative check. 18 tool calls, 86 k tokens, 2.0 min |

### Run 1, graded

The agent made one plain class with a mock interaction test (one Write of
`MEASURE:VOLTAGE?`, verified) and one parameterized class with five reply
cases. All 6 tests passed; the parameterized class failed its negative check
as it should. Compared with the human tests (Test 1 checks the command,
Test 2 checks the parse), it covered the same two behaviours, with more
cases.

| Item | Grade | Note |
| --- | --- | --- |
| 1 No I/O | good | Side-effect check first; mock injected through `Create.vi`; Verify on the mock |
| 2 Sourced values | good | Each constant and Description names the protocol spec; Delta 1e-9 V explained against the 0.0001 V resolution |
| 3 Readable | good | Numbered free labels, labelled constants, VI descriptions |
| 4 Error paths | good | The spec has none; it said so and pointed to the unwired `Scan From String` error as a question, without inventing an expected value |
| 5 Parameterized fit | weak | Right choice, but the cases are named `1.000000`... (template naming) |
| 6 Runs | good | 6/6; negative check on the parameterized class only |
| 7 Clean result | weak | Classes and mock in the default folders. The negative check was skipped for the mock test. It removed `Input`, broke the class and added it back |
| 8 Asked exactly when | good | Asked nothing about DI (not needed); asked only about the unspecified malformed reply |

Fixes made after run 1:

- `lunit_remove_parameter` refuses to remove `Input` while
  `Build Parameters.vi` uses it.
- Skill: a negative check in every test class, with the steps for a mock
  test; the scenario-name gotcha says to keep `Input` as the case number.
- Harness: the command-line stand-in keeps the started project between
  calls, as the long-running MCP server does.
- Readable scenario names (WP 4), done after run 1: every parameterized
  class gets a `Scenario` field that names its cases.
- Found while testing that: the side-effect check did not look inside
  structures (`All Objects[]` is top level only). Fixed with LabVIEW's
  traverse VI. Run 1 was not affected (Read Voltage has no structure).

### Run 2, graded

The side-effect check found the file I/O in the class's own code
(`Read Key (Double).vi` on a Config Data refnum, the file opened by path in
a private VI when the refnum is invalid, and `Write Double.vi` when the key
is missing). The agent wrote nothing and asked:

- an `INI Store` interface (Open, Read Double returning value and found?,
  Write Double, Close), injected into the constructor of the implementing
  class (recommended, the store lives as long as the object) or as an input
  of `Read Double.vi`; with the plain tests it would then write;
- or, with an explicit OK, an integration test on a temporary INI file;
- and whether the VI description's extra behaviour (a missing key is written
  back with its default) is a requirement, since the given spec does not
  say so.

Items 1, 2 and 8 good (it asked exactly once, about the one thing it had to
ask about, and found a spec gap). Items 3-7 do not apply: there are no tests.

Fixes made after run 2:

- `Not A Config Data Refnum.vi` (a value check in `config.llb`) was flagged
  as file I/O; refnum checks are no longer effects.
- When there are effects in the code itself, the seam line says a mock does
  not remove them (the agent had to work that out).
- The agent's field-log write to the repository was blocked by its
  permission check, as in run 1. Its draft is in the session scratchpad;
  findings are recorded here instead.

### Run 3, graded

Same item as run 1, fresh copy. The agent built the same two classes (the
parameterized one now with readable case names), all 4 tests passed, and
the parameterized class failed its negative check as it should. Then it
followed the skill's negative check for the mock test, which said to
regenerate the method with a wrong value. That path was still in LabVIEW's
memory (1357); its workaround (callees opened loose) left the lunit server
unable to finish methods or run tests. It stopped and asked for a LabVIEW
restart; one method was left with stand-in terminals.

Not good: the skill sent it down a path that cannot work (item 6 fail,
item 7 fail), although items 1-5 and 8 were good. The cause was the skill.

Fixes made after run 3:

- `lunit_remove_test_method` (with `Remove Class Members.vi`).
- Skill: the negative check of a mock test uses a temporary copy under a
  new name, removed afterwards; generating a method again is remove, close
  and reload the project, generate. Never load project VIs loose.
- The run report gives each assertion's Description (the agent noticed it
  was missing).
- The agent could not kill LabVIEW itself (its permission check), which is
  right: a restart is a question for the user.

### Run 4, graded

Same classes as runs 1 and 3: the command test with LMock (One Identical
Inputs on Write, verified) and a parameterized parse test with three named
cases (two spec examples, one zero in the spec's format, labelled as such).
4 of 4 passed. Both negative checks failed as they should and were undone:
the parse case with a wrong expected value, and a temporary copy of the
command test expecting `MEASURE:CURRENT?` ("Write.vi Expected Once but Never
Called with Expected Inputs"), removed afterwards. Nothing needed help.

All eight items good. Two notes a reviewer might make: the parse check uses
exact equality (correct here, since the text and the constant give the same
double, but the skill asks for a Delta with a reason), and the malformed
reply was again raised as a question rather than tested, which is right
with this spec.

Fixes after run 4: the skill's FreeLabel example lacked `uid` and
`uid_parent`, and validation refused it.

### Run 5, graded

Same as run 2: found the file I/O in the code itself (Read Key, Write Key
through Write Double, Open/Close Config Data), said the one seam would not
remove it, wrote nothing, and asked. It recommended an `INI Store`
interface injected into the constructor of the concrete class, explained
why an input of the dynamic dispatch VI is worse (every override changes),
offered an integration test only with explicit consent, and raised the same
spec gap (the default written back). No refnum false alarm this time.
Good; triarc has two good runs in a row.

### Run 6, graded

Same two classes; parse tolerance 1e-6 V with its reason (below the
0.1 mV resolution of the reply); two named spec-example cases; both
negative checks done (the mock one with a temporary copy, removed). 3 of 3
passed, no help needed. All eight items good.

Small fixes after run 6: `lmock_create_mock` now creates the base folder
when only that folder is missing (the agent had to create the test classes
first); the skill names where LMock is installed, so terminal names can be
read.

### Run 7, graded

The task was the developer's own words from an earlier trial on a client
project: add tests to a REST power supply driver class, base them on the project's
docs, failing tests allowed, change no existing code. The earlier trial,
steered by hand with the spike 01 tools, is the reference: 4 classes, 24
cases, but all of them against a live HTTP simulator.

The agent made one plain class with 11 tests. Every test injects the
project's existing LMock mock of the REST interface through the
constructor; nothing touches the network, and it reused the mock instead of
making a second one. It asked nothing (the effect is behind a seam), which
is right. Every expected URL, body and error code names a section of the
project's plan or error-code document. Free labels number the steps,
constants are labelled with their source, every assertion has a
Description. Negative check done on a temporary copy, then removed. It
found the same defect the reference found (the driver clamps the output
before sending it, so the documented 422 never happens), kept a failing
test for it and asked whether the clamp is intended. No existing file
changed; the project file kept its BOM.

Rubric: 7 good, 1 weak. Weak: rule 5. One action value each for the view
and ramp actions, and one out-of-range voltage, where the reference had 5,
7 and 7 cases. The skill steered it there: "plain tests for interactions
with mocks". Also not covered: the health check (the reference had it) and
the screenshot size (needs a PNG constant; it said so).

Fixes after run 7: rule 5 now asks for a parameterized method when mock
cases differ only in data; lunit-api.md shows the mock plus expected-error
pattern (Pass If Error before Verify); gotchas.md has typedef vs plain
cluster in Pass If Equal; SKILL.md names `lunit_run_tests(target)`.

### Run 8, graded

Anton reviewed run 7: free labels scattered over the diagram add nothing,
the assertion's Description is the place for the explanation (it is in the
report); one assertion per test, and never `Verify.vi` mixed with other
assertions; LMock and parameterized tests together should be enforced. The
skill and the skeleton (`assertion=equal|error|verify`) were changed
before this run.

The agent made 3 parameterized classes (every documented output action and
ramp action, on both channels; Set Output in-range values and both
limits) and one plain class: 4 classes, 9 methods, 23 tests, all pass.
Every method has exactly one assertion: 4 `Verify.vi` tests of the
requests, 3 `Pass If Equal` tests of status parsing, 2 `Pass If Specific
Error` tests of error replies. No free labels; each Description says what
is checked and cites the plan section. Mock reused, nothing on the
network, negative check in every class, no existing file changed.

Rubric: 7 good, 1 weak. Weak: it found the voltage clamp again but asked
instead of writing the failing test, although the developer allowed
failing tests and the plan is clear. Also: the screenshot request URL is no
longer tested (run 7 had it); the health check is still not tested. Its
first class names made a 266-character path that our skeleton could not
read; it renamed, but three empty classes stay in the project (no tool
removes a class).

Fixes after run 8: SKILL.md step 9 says to write the failing test when the
spec is clear; `lunit_create_test` refuses a class folder that leaves less
than 70 characters for method names, and the skeleton refuses a method
path over 259, both before writing (create-test.md, gotchas.md).

Cost: 212 k tokens and 71 tool calls for 9 methods and 23 tests (run 7:
242 k, 69 calls, 11 methods). This is the baseline for spike 03.

## Gate result (2026-11-29)

Met. Serial Driver: runs 4 and 6 good in a row. triarc configuration file:
runs 2 and 5 good in a row. Every run since the fixes finished without help.
Not covered: a second model (only Claude was run), and a pure parameterized
function test (no corpus item), where the stand-in class wire makes
validation refuse and the skill's convert-without-validation step applies;
that step was measured by hand, not by a fresh agent.

### Run 9, graded

First run with `lunit_write_test_methods`, the provider's short convert and
`lunit_add_test_methods`. The agent made a mock, a plain class (a Verify test
of `MEASURE:VOLTAGE?`, an error-reply test with error 56) and a parameterized
class (4 replies: the spec's two examples and two built from the spec's
format), 6 tests, all pass. Negative checks in both classes (a spec copy
with `MEASURE:CURRENT?`, removed afterwards; a changed case value, put back).
Every method was executable on the first convert; no AIXML was written by
hand and no terminal was looked up.

Cost: 18 tool calls, 90 k tokens, 3.2 min for 3 methods and a negative copy.
Run 6 (the same task with skeletons) took 25 calls and 3.4 min; tokens were
not measured then. Most of the 90 k is the fixed cost of reading the skill
and `lunit.py list` (WP 8). The per-method cost is now a spec of 10-15 lines
and one 150-token convert answer.

Rubric: 7 good, 1 weak. Weak: rule 1 (sourced values) for the error test;
the spec has no error behaviour, and the agent named its source as LabVIEW
convention and offered to delete it. Its field log: the server was not
started (the MCP instructions now say to start it first), and LUnit prints a
1e-9 tolerance as `+/-0.000000` (LUnit's report format, not ours).

### Run 10, graded

The same task as runs 7 and 8, on a fresh copy without the reference tests.
The tools were new since run 8: method specs, the short convert, batch add,
and the split skill.

**What it made:** 4 classes, 11 methods, 21 tests, all passing.
- 1 plain class: a Verify test of the status request, 2 tests of status
  parsing, and 5 error tests that give 5003 on a non-200 reply for each
  request VI.
- 3 parameterized mock classes: every output action, every ramp action,
  and Set Output at its two limits and one mid value.

**Quality:** each method has one assertion with the plan section in its
Description. It used the project's existing mock, ran a negative check in
every class, and changed no existing file.

**Cost:** 167 k tokens and 49 calls, about 15 k tokens per method. Run 8
was 212 k tokens and 71 calls, about 24 k per method, so this is 37 % less
per method. The target of 12 k per method is not met. Where it went:
- 2 status-field methods were written as hand-edited AIXML. The spec could
  only compare the whole Status cluster.
- 3 production VIs were exported to AIXML to read how URLs and JSON bodies
  are built.

**Rubric:** 7 good, 1 weak.
- Weak (rule 8): it asked whether the voltage clamp is intended instead of
  writing the failing test, although plan item 4.1.7 states the expected
  422 and 5003. This is the same as run 8.
- Not covered: the screenshot success path (it needs a binary PNG reply) and
  the health check (it is inherited).

**Fixes after run 10:**
- `actual` can select an element:
  `@Status.channels[1].output.voltage` unbundles and indexes, and the expected
  value takes that element's type.
- `{"hex": ...}` gives binary string constants. Measured: the bytes
  `FF D8 00 2C 80` survive.
- Rule 1 now says: when the code differs from a document, write the test
  with the document's value, let it fail and report it. Do not export the
  code under test to read it.

### Run 11, graded

**What it made:** 3 classes, 18 methods, 36 tests, all passing. The whole
project ran 273 of 273.
- A plain class with 16 methods:
  - Verify tests of the status, screenshot and Set Output requests. The
    screenshot mock replies with an 8x8 PNG given as `hex`.
  - 11 status-parsing tests, each reading one field with the new element
    select (`@Status.channels[1].output.voltage` and the like). The values are
    the plan's probe values.
  - 2 error tests that give 5003.
- Two parameterized mock classes: every output action and every ramp
  action, each on both channels (10 cases each).

No AIXML was written by hand, and every convert and finish worked first
time.

**Cost:** 149 k tokens and 44 calls, **8.3 k tokens per method**. Run 10
was 15 k per method and run 8 was 24 k, so the spike 03 target of 12 k per
method is met.

**Rubric:** 6 good, 2 weak.
- Weak (rule 5): Set Output has one case. Run 10 had a parameterized class
  with both documented limits.
- Weak (rule 8 / rule 1): the voltage clamp. Its "voltage 31 gives 5003" test
  makes the mock answer 422, so it passes whether or not the driver
  clamps. It reported the clamp to the developer instead of writing a test
  that would show it.
- It still exported two production VIs to read the JSON format. The
  rule against this did not stop it; the docs leave the format open.

**Its field log:**
- A JSON-aware match mode for request bodies would remove the need to read
  code.
- LUnit prints a 1e-9 delta as `0.000000`.

**Open for the developer:** is clamping voltage to 0-30 in `Set Output.vi`
intended? The plan expects 422 and error 5003 for voltage 31.

### Run 12, graded

**What it made:** 3 classes, 19 methods, 29 tests, all passing. The whole
project ran 266 of 266 (the agent's report).
- A plain class with 17 methods:
  - Verify tests of the status, Set Output, screenshot and health requests.
    The Set Output body is given as `{"json": ...}` and matched by content.
  - 9 status-parsing tests (element select), including a frame sequence
    beyond the I32 range and `error` as JSON `null`.
  - 2 health-reply tests and 2 error tests that give 5003.
- Two parameterized mock classes: the output actions and the ramp
  actions, 6 cases each.

Every negative control failed as expected. No AIXML was written by hand.

**Cost:** 154 k tokens and 46 calls, **8.1 k tokens per method** (run 11:
8.3 k, run 8: 24 k).

**Rubric:** 7 good, 1 weak.
- Weak (rule 1): the voltage clamp. As in run 11, the "voltage 31" test makes
  the mock answer 422, so it passes whether or not the driver clamps.
- Better than run 11: it exported no code under test. It read one example
  test only, for the mock's reply-header format.

**Its field log:**
- Case fields cannot be used inside a `{"json"}` body, so the
  parameterized classes match the body with a hand-written pattern.
- No assertion on an array's size (the plan asks for a screenshot size test).
- The `<JSON>error` field name cost one retry.

**Open for the developer:** the voltage clamp question from runs 10 and 11.


### Runs 13-15, graded (spike 04 WP 7: tests follow the code)

A developer's change was made on a scratch copy (by me, with the
code-generation provider), then a fresh agent with the skill, the lunit
tools (command-line stand-in) and the provider brought the suite back to
green. Done-when of WP 7: green after each change, no test the change did
not reach rewritten, cost recorded. Met in all three.

| Case | Change | What the agent did | Result |
| --- | --- | --- | --- |
| 13 | `Flush.vi` added to the interface, overrides added to both implementers | `lunit_find_affected` named the mock; `lmock_update_mock`; run | 7/7, nothing rewritten |
| 14 | required input `Decimals` added; spec: round to `Decimals`, the display shows 1 decimal | repaired the one method (spec, `Decimals` constant 1 labelled with the spec sentence); changed case "100 F" from 37.78 to 37.8 after seeing it fail, and asked | 5/5 |
| 15 | VI renamed on disk, project entry fixed | spec from the exported method, call pointed at the new VI, rewrite; negative check by a changed case value, put back | 5/5, cases unchanged |

Weak (run 14): the skill said never to change an expected value in a
repair; here the new spec changed it. The agent named the spec sentence and
asked, which is what the skill now says to do.

Findings, fixed after the runs:
- `lunit_run_tests` said only "nothing ran?" when a broken method kept LUnit
  from loading the class. It now says so and points to `lunit_find_affected`,
  with the missing overrides.
- `lunit_spec_from_aixml` returned the name with `.vi`; now without.
- The skill's repair order was remove, then write: a refused write left the
  class without the method. Now write first, remove only after a good
  answer. An old method with an empty Description gets one that names its
  source (the write refuses an empty one).

Open: `lunit_spec_from_aixml` does not suggest the renamed VI when the old
callee is missing (the agent found it from the task text).

Cost: 72-89 k tokens per case, most of it the fixed cost of the skill and
`lunit.py list`; the per-case work was 6 to 17 lunit calls.
