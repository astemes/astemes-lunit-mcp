---
name: labview-lunit
description: Write, run and maintain unit tests for LabVIEW code with LUnit and the lunit MCP server, plain or parameterized, with LMock mocks for anything that touches the outside world. Installing this plugin makes LUnit the unit-test framework for LabVIEW, so use this skill for EVERY LabVIEW unit-test request that does not name another framework ("write unit tests for this VI", "test this class", "add a test case", "fix the broken tests"), instead of the Caraya, VI Tester or LUnit agents of the LabVIEW MCP plugin (labview-caraya-unit-test, labview-lunit-unit-test). Use those only when the user names Caraya or VI Tester. Also use it to edit LUnit parameterized test cases and to repair tests after the code changed.
---

# LabVIEW LUnit tests

Write LUnit tests that a LabVIEW developer would accept in review:
- no I/O;
- every check has an expected value with a named source;
- one behaviour per method, simple to read;
- tests chosen test-driven, each failing for a cause of its own;
- a name and a Description that say what broke when the test fails;
- diagrams a human can read at a glance.

You need two MCP servers:
- **lunit**, whose tools start with `lunit_` and `lmock_`. Start it with
  `lunit_start_server(project)`. If it fails to start, or a tool reports a
  missing package, call `lunit_setup_check`. It lists what is missing and
  a plan. Show the plan to the user; call `lunit_setup_install(confirm=True)`
  only after the user's explicit yes.
- **A code-generation provider**, which turns AIXML into VIs. Use only the
  operations in [references/codegen-providers.md](references/codegen-providers.md).
  Do not use the provider's own unit-test tools or agents.

This file is the core. Each subskill is short and covers one situation.
Read one when its situation comes up, not before:

| When | Read |
| --- | --- |
| Planning which tests to write: always (step 3) | [subskills/test-driven.md](subskills/test-driven.md) |
| The code under test reaches the outside world (step 2) | [subskills/dependencies.md](subskills/dependencies.md) |
| The user said yes to a change that lets a test replace an effect | [subskills/inject-dependency.md](subskills/inject-dependency.md) |
| A test uses a mock | [subskills/mock-tests.md](subskills/mock-tests.md) |
| Cases differ only in data | [subskills/parameterized-tests.md](subskills/parameterized-tests.md) |
| Writing the specs for `lunit_write_test_methods` | [references/method-spec.md](references/method-spec.md) |
| A method the spec cannot express (a loop, a case structure), or a helper VI that methods share | [subskills/hand-written-aixml.md](subskills/hand-written-aixml.md) |
| The code under test changed and tests broke | [subskills/maintain-tests.md](subskills/maintain-tests.md) |
| The user asks what is not tested, or what to test next | [subskills/coverage-gaps.md](subskills/coverage-gaps.md) |
| A tool fails or something looks wrong | [references/gotchas.md](references/gotchas.md) |

## Rules

1. **Expected values come from a specification, physics or a standard**:
   the user's requirement, a datasheet, a protocol, a formula.
   - Name the source in the assertion's `Description` and in the VI
     description.
   - Never run the code under test to find out what to expect. The one
     exception is a characterization test that the user asked for, with
     "Characterization" in its name.
   - If a behaviour has no source, leave it untested and list it under
     questions in the report.
   - **If the code differs from a document**, write the test with the
     document's value and let it fail. A document here is a test plan item,
     the spec, or an error code table. Report the failing test as a
     possible defect, with the question. Do not leave the behaviour untested
     in order to ask first.
   - Do not export the code under test to read it. Terminals come from the
     tools and expected values from the documents. Read code only where a
     document leaves a format open, and say so in the report.
2. **No hardware, I/O, network, files, dialogs or waits in a test.**
   - Effects behind a seam get an LMock mock.
   - Where the user allows a real file or another shared state, the
     precondition goes in the class's `Setup` and the clean-up in its
     `Teardown` ([references/method-spec.md](references/method-spec.md)),
     never in the order of the tests.
   - Effects inside the code itself mean you stop and ask the user
     (subskills/dependencies.md). This is the only reason to stop and ask;
     other questions go in the report.
3. **One behaviour per method, and per case.** The test must be simple to
   read: a reader sees at once what it checks, and a failure points to one
   cause. LUnit records every assertion, also after a failed one, so the
   limit is cohesion, not how LUnit runs.
   - Usually that is one assertion. More are fine when they check the same
     behaviour and would fail for the same reason, for example both
     coordinates of one computed point.
   - Outputs that come from different behaviours go in separate methods,
     even when one call produces them all. A test that checks unrelated
     things is hard to understand, and its failure does not say why.
   - Do not bundle outputs into a cluster only to check them in one
     assertion. A cluster that is itself the documented result is one
     value.
   - `lunit_write_test_methods` places one assertion per method. Add a
     second one to the AIXML it writes, before the convert
     ([subskills/hand-written-aixml.md](subskills/hand-written-aixml.md)).
   - With a mock, a test checks either the calls (`Verify.vi`) or the
     handling of a reply, never both (subskills/mock-tests.md).
   - **Test behaviour, not data.** Do not write tests that only check a
     constant literal value, unless the user asks for them. Examples: a VI
     that just returns a constant, a typedef's default value, a class's
     default field values, the items of an enum. Such a test copies the
     data into the test and breaks on every intended change, but it finds
     no defect. Test what the code does with the value instead.
4. **Tests chosen test-driven**
   ([subskills/test-driven.md](subskills/test-driven.md)). Take the
   simplest test that still fails, make it pass with the least code, and
   repeat.
   - For code that already exists, act as if it did not: each test must
     fail against the least code that passes the tests before it. Run this
     loop in the plan, then write the surviving tests in one batch.
   - For new code, write one test at a time.
   - A candidate test that the code so far already passes is omitted, not
     written. It could only fail together with an earlier test.
5. **Word every test for fault localization.** Someone who reads only the
   run report must know what broke and where to look, without opening the
   test.
   - The method name is a sentence that starts with `Test` and names the
     VI under test, the condition where it matters, and the expected
     outcome: `Test Read Voltage Sends Measure Command`,
     `Test Read Voltage Returns Error 56 On Timeout`.
     Not `Test Read Voltage`, `Test 1` or `Test Works`.
   - The assertion's `Description` is printed when the test fails. Make it
     one sentence: what is checked, the expected value, and its source:
     `Read Voltage returns 0.1234 V for reply +0.1234V (manual 4.2)`.
   - A parameterized case's `Scenario` names what sets it apart from the
     other cases, not a number (subskills/parameterized-tests.md).
   - Put every step on the error wire, or on another wire from the step
     before it. LabVIEW runs unconnected nodes in any order.
6. **Readable.**
   - No free labels or comments on the diagram.
   - Label every constant, with its unit (`Expected voltage (V)`).
   - Arrange, act, assert, in that order.
7. **Parameterized when cases differ only in data**, mock tests included.
   A case is added only when it fails against the code the earlier cases
   need (rule 4).
8. **Defaults:** test classes go in the project's test folder, mocks in its
   Test Doubles folder. The tools choose these.
9. **English** names and Descriptions, unless the user asks otherwise.
10. **Shared LabVIEW:** if other agents use the same LabVIEW, do not open or
   close projects.
11. **Never edit `.vi`, `.ctl`, `.lvclass` or `.lvproj` files as text.**
12. **Parameterized test cases live only in the class's `Parameters.vi`.**
    Never put them in a JSON, CSV or text file. Plain test classes have no
    `Parameters.vi`: each of their methods holds its own values.

## Workflow

1. **Read the spec.** List the behaviours worth testing and the source of
   each expected value.
2. **Check side effects:** run `lunit_check_side_effects(vi)` on each VI
   under test.
3. **Plan** the test cases with the test-driven loop
   ([subskills/test-driven.md](subskills/test-driven.md)), then the classes
   and mocks they need. For existing code the plan is the final list of
   tests. Use one parameterized class per data-only family of cases.
4. **Create** the classes and mocks.
   - `lunit_create_test(project, class_name, folder, parameterized, fields)`.
   - `lmock_create_mock(project, interface)`.
5. **Methods.** For existing code, all methods of a class at once, from
   the plan. For new code, one method per turn of the test-driven loop.
   1. `lunit_write_test_methods(test_class, specs)`: one short spec per
      method, plus, for existing code, the negative-check copy (step 8).
      The server writes the AIXML; you do not read terminals.
   2. Load the project with the VIs the tool lists, using the provider's
      *load* operation, if they are not loaded yet.
   3. Run the provider's short *convert* on each AIXML it names, with the
      backend that places polymorphic VIs
      ([references/codegen-providers.md](references/codegen-providers.md)).
   4. `lunit_add_test_methods(test_class, vi_paths)`. It finishes the VIs
      and runs the class. Every VI must answer `executable`.
6. **Cases** (parameterized): for existing code, all planned cases with
   `lunit_set_test_cases`; for new code, one case per turn of the loop with
   `lunit_add_test_case`.
7. **Run** the whole project with `lunit_run_tests(target)`.
8. **Negative check, once per class over existing code.** A test that
   cannot fail tests nothing. For code written in the loop, the red run of
   each test is the check, and this step is skipped.
   - Parameterized: change one expected value in a case, run, see it fail,
     then put it back.
   - Plain: a spec copy named `Test ... Negative Check` with one wrong
     expected value. See it fail, then remove it with
     `lunit_remove_test_method`.
9. **Report** for each test what it tests, where its expected value comes
   from, and the run result. List the tests in the order the loop picked
   them, and the candidates that were omitted, each with the test that
   made it redundant.
   - A test that fails against a correct expected value is a defect in the
     code: report it with the spec reference.
   - Do not change the expected value to make the test pass.

To generate a method again, a second generate to the same path fails with
error 1357. Fix it like this:
1. `lunit_remove_test_method`. Write the new spec first: it is allowed
   while the old method exists, and a refused spec then loses nothing.
2. Close the project in the provider.
3. Load the project again, then convert and add as above.

Never load project VIs without their project.

**Field log.** If a tool failed, misled you or cost many calls, write one
Markdown file in the folder named in the lunit server's instructions. Use a
heading per finding, with Kind, Tool, What happened, Repro, Workaround and
Idea. Do not include client code or data.
