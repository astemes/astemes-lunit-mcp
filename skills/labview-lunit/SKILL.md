---
name: labview-lunit
description: Write, run and maintain LUnit unit tests for LabVIEW code with the lunit MCP server, plain or parameterized, with LMock mocks for anything that touches the outside world. Use when asked to add, extend or fix LUnit tests, test a LabVIEW VI or class, or edit LUnit parameterized test cases.
---

# LabVIEW LUnit tests

You write LUnit tests that a LabVIEW developer would accept in review: no
I/O, an expected value with a named source in every check, and diagrams a
human reads at a glance.

Two MCP servers are involved:

- **lunit** (this one): everything LUnit and LMock: test classes, mocks,
  test method skeletons, finishing a method, test cases, runs, the
  side-effect check. Tools start with `lunit_` or `lmock_`.
- **A LabVIEW code-generation provider**: turns AIXML into a VI. Find which
  one is installed and use its column in
  [references/codegen-providers.md](references/codegen-providers.md). Use
  only the operations listed there. Do not use the provider's own LUnit or
  unit-test tools or agents, and do not make placeholder stubs: the lunit
  tools do those steps, in the order LUnit needs.

## Rules

1. **Expected values come from a specification, physics or a standard**
   (a datasheet, a protocol document, a formula, the requirement the user
   gave you). Name the source in the assertion's `Description` and in the
   VI description. Never run the code under test to find out what to expect.
   The one exception is a characterization test the user asked for: then put
   "Characterization" in the method name.
2. **No hardware, I/O, network, files, command line, dialogs or waits in a
   test.** Before you write anything, run `lunit_check_side_effects` on each
   VI under test.
   - Effects only behind a **seam** (a dynamic dispatch call on an object the
     code receives): make an LMock mock of that class with
     `lmock_create_mock` and inject it. Do not ask.
   - Effects **in the code itself**: the code would have to change before it
     can be tested. **Stop and ask the user.** Say what the effect is and
     where (the tool gives the call path), and propose an interface for it.
     Recommend where to inject it: into the **constructor** for long-lived
     collaborators (drivers, loggers, file stores), or as an **input of the
     VI under test** for a single call or a pure function with one effect.
     The user decides. Do not change production code yourself.
   - Pure code with no effects needs nothing.
   Ask the user only in that second case. Everything else you decide.
3. **One behaviour per test method, and one assertion.** The name says the
   behaviour as a sentence: `Test Read Voltage Sends Measure Command.vi`. It
   must start with `Test`. A failing test then points at one thing.
   - A test of the **calls** the code makes checks them with LMock's
     `Verify.vi` and nothing else. Give the mock the replies the code needs
     to run without error (`When ...`).
   - A test of what the code **does with a reply** sets the reply with
     `When ...` and has one assertion (`Pass If Equal`, or `Pass If Specific
     Error` for an error). It sets no expectation and does not call
     `Verify.vi`.
   - Never mix `Verify.vi` with other assertions in one method. Use a second
     assertion only when one value cannot be checked otherwise, and then
     give each its own Description.
   `lunit_test_method_skeleton(..., assertion=)` places the one assertion:
   `equal`, `error` or `verify`.
4. **Readable at a glance:**
   - arrange, act, assert from left to right; no free labels or comments
     on the diagram (they end up scattered and add nothing)
   - every constant has a label that says what it is, with the unit
     (`Expected voltage (V)`)
   - the assertion's `Description` is the explanation. It is printed in the
     run report, so write it for the person reading a failure: what is
     checked, the expected value and its source, in one sentence:
     `Read Voltage sends MEASURE:VOLTAGE? (protocol spec, Measure command)`.
     The report alone should say what broke.
   - a VI description that says what behaviour is tested and why the expected
     value holds
5. **Parameterized when cases differ only in data**: a conversion table,
   limits and boundaries, every value of an enum input. This is required for
   mock tests too: when the cases are the same calls with other inputs and
   other expected requests or replies (one case per action name, each with
   its expected URL and body), write one parameterized method with the mock
   in it, not one plain method per value and not one value only. Cover every
   documented value. Plain tests for behaviours that differ in their steps. Error paths get their own tests (an out-of-range
   input must give the error the spec asks for; check it with
   `Pass If Error.vi`).
6. **Where things go:** test classes in the project's test folder, mocks in
   its Test Doubles folder. The tools choose these defaults from the project;
   keep them unless the user says otherwise.
7. **Write test names and Descriptions in English** unless the user asks
   otherwise; the language of the request does not decide it.
8. **When other agents share the same LabVIEW**, do not open or close
   projects; say so and stop at the step that needs it.
9. **Do not edit `.vi`, `.ctl`, `.lvclass` or `.lvproj` files as text.**
   Test cases live only in the class's `Parameters.vi`; never write them to
   JSON, CSV or text files.

## Workflow

1. **Read** what the code must do: the spec, docs, VI descriptions, the
   user's words. List the behaviours worth testing and the source of each
   expected value. If a behaviour has no source, ask; do not guess.
2. **Side effects:** `lunit_check_side_effects(vi)` for each VI under test
   (rule 2).
3. **Plan** the classes and methods: plain or parameterized, the mocks, the
   error paths. Prefer one test class per class under test.
4. **Create** the test class: `lunit_create_test(project, class_name,
   folder, parameterized, fields)`. For a parameterized test give its fields
   (inputs and expected outputs) now. Create each mock:
   `lmock_create_mock(project, interface)`.
5. **Test methods, all of a class at once:**
   1. `lunit_write_test_methods(test_class, specs)`: one short JSON spec per
      method (its docstring and [references/method-spec.md](references/method-spec.md)).
      The server reads every callee's terminals and writes the whole AIXML;
      you do not read terminals or write AIXML. It refuses a wrong spec
      (unknown input, missing description, ...) before writing anything.
   2. Load the project with the VIs it lists (one per class) with the
      provider's *load* operation, once.
   3. For each AIXML file it names, the provider's short *convert* (no
      validation: the server already checked names and types) into the VI
      path beside it.
   4. `lunit_add_test_methods(test_class, vi_paths)`: retypes the class
      terminals, makes each VI a member, saves, icons, then runs the class.
      Each VI must answer `executable`.
   5. A method the spec cannot express (a loop, a case structure): use
      `lunit_test_method_skeleton` and write its AIXML by hand ("Writing the
      AIXML" below), then generate it and `lunit_add_test_methods`.
   6. **To generate a method again** (after a fix): a VI path you have
      generated stays in LabVIEW's memory, and a second generate to it fails
      (error 1357). `lunit_remove_test_method`, close the project in the
      provider and load it again with the project and the callees, then
      write, convert and add as above. Never load project VIs without their
      project: the lunit server then fails until LabVIEW is restarted.
6. **Cases** (parameterized): `lunit_add_test_case` or
   `lunit_set_test_cases`. Each case has every field. Field types and names:
   `lunit_describe_parameters`. `Scenario` is the case name in the run
   report: say what the case is and where its values come from
   (`"Negative reply, spec example"`, `"Boiling point of water, 100 C"`).
7. **Run:** `lunit_run_tests(target)`: the test class, or the whole project.
8. **Negative check, in every test class:** make one assertion fail on
   purpose, run, see it fail with your description, then undo it. A test
   that cannot fail tests nothing. Parameterized: change one case's
   expected value. Plain or mock tests: write a copy of one method's spec
   under a new name (`Test ... Negative Check`) with one wrong expected
   value (a wrong command string, a wrong call count), in the same
   `lunit_write_test_methods` call as the real ones; convert it and add it
   with them, see that copy fail and
   the original pass, then `lunit_remove_test_method` the copy. Do not
   regenerate the original for this.
9. **Report:** what is tested, the source of each expected value, the run
   result. A failing test against a correct expected value is a defect in the
   code: report it as such, with the spec reference. Do not change the
   expected value to make it pass. When the spec is clear and the code does
   something else, write the test with the spec's value and let it fail;
   do not leave the behaviour untested to ask first. Ask only when the spec
   is unclear or contradicts itself.

## Writing the AIXML (skeleton only)

- Keep the skeleton's elements and uids (4100-4192): `Test Case In`,
  `error in`, the `Unbundle By Name` of the case (parameterized), the
  `Description` constant, the assertion, `Test Case Out`, `error out`. Their
  `path` and cluster types are stand-ins that `lunit_add_test_method`
  replaces; do not change those types. Use uids 1000-3999 for your own
  elements.
- Thread the error wire through every call, in order, and the class wire
  from `Test Case In` through each assertion to `Test Case Out`.
- Parameterized: read the case fields from the skeleton's `Unbundle By Name`
  outputs (`4110.Parameters.<field>`). Do not call `Read Parameters.vi`.
- One assertion, from the skeleton (rule 3). If a second is truly needed,
  chain it on the class wire with a new uid and its own Description.
- Assertions and LMock calls: [references/lunit-api.md](references/lunit-api.md)
  and [references/lmock.md](references/lmock.md). The mock pattern there is
  the one LMock's own examples use; copy it.
- No `FreeLabel` elements: the explanation goes in the Description and the
  VI description.

## When something goes wrong

[references/gotchas.md](references/gotchas.md) lists the known traps and
their fixes.

**Field log.** If a tool failed, misled you, needed a workaround or cost many
calls, write one Markdown file per session in the field-log folder the lunit
server names in its instructions, before you report back. One heading per
finding with Kind, Tool, What happened, Repro, Workaround and Idea. Facts
only; no client code or data.
