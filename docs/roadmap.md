# Roadmap after spike 03

Status: draft for review, 2026-11-29. We work through these in order, one
spike each, after spike 03 (fewer tokens per test). Each spike gets its own
plan with work packages and "done when" lines, and the same eval loop as
spikes 02 and 03: a fresh agent, the skill and the MCP only, graded, then
Anton's review.

Not on the list: running tests in CI. The tests the MCP writes are plain
LUnit tests, and CI runs them with LUnit's own tooling; that is not a job
for an MCP that helps an agent write tests. The scripting library stays
callable from LabVIEW (design rule), but no CI work is planned.

## Spike 04. Keep tests alive as the code changes

Real projects spend more time on tests that broke than on new ones.

- Find what a change broke: the test methods and mocks that depend on a
  changed VI, class or interface (a changed connector pane, a renamed
  method, a new dynamic dispatch method), in one call.
- `lmock_update_mock`: regenerate a mock after its interface changed,
  keeping the mock's place in the project and the tests that use it.
- Repair a broken test method: why it is broken (spike 03 WP 7), then
  regenerate it from its AIXML with the new terminals. Keep each method's
  AIXML next to the test (or rebuild it by export), so a repair does not
  start from nothing.
- Parameterized tests: a new or renamed field in the code under test
  becomes a field change in `Parameters.ctl` with the cases kept.
- `lunit_remove_test_class`.

Done when an agent brings a test suite back to green after a set of typical
changes to the code under test (rename, new input, interface method added),
without rewriting tests that did not need it.

## Spike 05. Help with dependency injection

Plan: [spike-05-plan.md](spike-05-plan.md) (started 2026-12-01; spike 04
done the same day).

Today the agent stops and asks when an effect is in the code itself
(decision D-D). The answer it gets is often "yes, add the interface". Then
it should be able to do that, with the user's approval at each step:

- Propose the change as a short plan: the interface (its methods from the
  calls the code makes), where to inject it (constructor or the VI's input),
  the default implementation that keeps today's behaviour.
- On approval, make it: the interface and the class that wraps today's code
  (with the code-generation provider's class tools), the new input, the
  callers updated so behaviour does not change.
- Then the mock and the tests, as today.

The rule stays: never change production code without the user's yes.
Done when the triarc `Read Double.vi` case (eval runs 2 and 5) ends with
an approved interface, unchanged behaviour for its callers, and mock-based
tests.

## From field use (2026-12-04)

Two items from Anton's review of a client project's test class
(field log of 2026-12-03). They
go into the next spike's plan, or a work package of their own before it.

- **No error in on generated test methods.** Test methods have no
  `error in` control; the first call's error in is left unwired. The
  skeleton and the method spec builder generate them that way (offline
  tests in `server/tests/test_spec.py`). Open: measure in LabVIEW that a
  method from `lunit_write_test_methods` and one from
  `lunit_test_method_skeleton` generate, get added and run.
- **A tool to generate Setup.vi and Teardown.vi.** Tests that need a
  precondition (a file deleted or written, a backup restored) must get it
  from the class fixture, not from the order of the tests or from steps in
  each method. Today no tool can make the overrides, so the agent puts the
  fixture in the methods. Wanted: a tool that creates the class's
  `Setup.vi` and/or `Teardown.vi` override (dynamic dispatch, class
  terminals, error wire) from a short spec of steps (no assertion), with
  every step on the error wire, and makes them class members. The skill
  then says when to use them (real I/O the user approved, shared state).
  Done when a test class with a file precondition is
  generated with its fixture in Setup/Teardown and the methods hold only
  the behaviour under test.

## Spike 06. Coverage gaps

- A tool that lists a class's (or library's) public methods and, for each,
  the tests that call it, from the project.
- The agent proposes what to test next, ranked: untested public methods,
  error paths with no test, documented values not covered by a
  parameterized case.

Done when the agent's proposal on the benchmark matches what Anton would
pick first.

## Spike 07. Two providers, two models

- Support Emerson's official code-generation MCP next to labview-mcp
  (decision D-B), when it is released: a second column in
  codegen-providers.md and an eval run on each.
- A second agent model in the eval (decision D-A), with its MCP client.

Done when the benchmark passes with both providers and both models.

## Spike 08. Shipping

The way Zühlke ships labview-mcp is a good model:

- A GitHub repository that is also a Claude Code plugin marketplace
  (`.claude-plugin/marketplace.json`). The plugin entry points at a release
  zip on GitHub Releases (`"source": "archive"`), so users install with two
  commands and get updates from new releases, with no clone and no build.
- The zip holds the server, the skill, any hooks (their read-only tool
  allow-list is a `PreToolUse` hook) and the docs.
- Other MCP clients (Codex, Copilot, local models) get a manual
  registration page: the server command and where the skill text is.

What is different for us, and my suggestions:

- **The Python server.** Zühlke ships one `.exe`. We need either `uv` on the
  user's machine (`uv run` from the plugin folder) or a frozen exe
  (PyInstaller). Suggestion: start with `uv` (one prerequisite, easy to
  debug), move to a frozen exe if users struggle.
- **The LabVIEW side** (our scripting VIs and `LUnit MCP Server.vi`).
  Zühlke ships AIXML and generates its helper VIs on the user's machine.
  We cannot rely on that, because our VIs must run in LabVIEW 2020 and the
  generator needs 2026. Suggestion: ship the VIs, saved for 2020, inside
  the release zip; the server loads them from the plugin folder. No VIPM
  package for the MCP.
- **LUnit and LMock** stay VIPM packages, as they are today. The server
  checks at start that they are installed (and which versions) and says
  what is missing.
- **WP: setup with no manual steps.** The user should not have to install
  anything by hand. A setup tool brings each LabVIEW-side dependency
  (LUnit, LMock, and whatever else the server needs) to its latest version
  with the VIPM command-line interface:
  1. `lunit_setup_check` (read-only): the LabVIEW versions on the PC, which
     one the server uses, VIPM and its CLI, and the installed version of
     each package against the latest.
  2. The plan, shown to the user before anything changes: each package,
     from which version to which, and that VIPM installs it **globally for
     that LabVIEW version** (every project on that LabVIEW gets it, and an
     upgrade can affect other projects that use an older version).
  3. Only on the user's explicit yes: install with the VIPM CLI, then check
     again and report. Nothing is installed without that yes, also when an
     agent runs setup on its own.
  The CLI's commands and options are measured first, not assumed; if VIPM
  or its CLI is missing, the tool says how to get it instead of failing
  later. Done when, on a PC with LabVIEW and VIPM only, setup brings LUnit
  and LMock to the latest versions after one confirmation, and the
  benchmark runs.
- **WP: explore dropping JSONtext.** JSONtext is the one LabVIEW-side
  dependency that is not ours. The scripting library uses it only to turn
  the `Parameters.vi` constant into JSON and back (`Read Parameters.vi`,
  `Write Parameters.vi`, `Variant to Exact JSON.vi`, `JSON Number
  Items.vi`, `Show All Cases.vi`; design in
  [spike-01-parameters-roundtrip.md](spike-01-parameters-roundtrip.md)).
  What it gives us, and what any replacement must keep: conversion to a
  type that is known only at run time (each test class's `Parameters.ctl`),
  enums by item name, NaN and infinities as bare tokens, and a parse error
  that names the field. Options to measure, not assume:
  1. **Our own variant-to-JSON VIs**, in the scripting library. Writing:
     walk the type with `VariantType.lvlib` (as `Describe Parameters.vi`
     already does) and print each value; DBLs could then be written exact
     at once, and the number-fixing pass in `Variant to Exact JSON.vi`
     goes away. Reading: build the flattened data from the JSON in the
     order the type gives, then `Unflatten From String` with the
     constant's value as the type. Question: how much of the type set do
     test cases need (numerics, booleans, strings, enums, clusters, 1D
     arrays, paths?), and what do we refuse with a clear error?
  2. **Do the conversion in Python.** LabVIEW sends the flattened data and
     the type string; the server decodes and encodes LabVIEW's flatten
     format. Smallest LabVIEW side, but it goes against the design rule
     that logic lives in the scripting library, so it needs Anton's call.
  3. **Keep JSONtext, but ship it.** Put the JSONtext VIs we call (and
     what they call) in the release zip, namespaced so they do not clash
     with a user's installed JSONtext, if its licence allows. Removes the
     install step, not the code.
  Ruled out: LabVIEW's built-in `Flatten To JSON` / `Unflatten From JSON`.
  They do not handle enums well (an enum is written as its number, not its
  item name), and they do not accept a variant (spike 01). Decided by
  Anton, 2026-12-04; do not re-explore.
  Measure each against the spike 01 checks (`Spike 01 Round Trip.vi`, the
  enum, NaN and precision cases, the 5302 read-back) and the size of what
  we would own. Done when there is a recommendation with these
  measurements, Anton has picked one (or chosen to keep JSONtext as a VIPM
  package installed by the setup WP above), and the README's prerequisite
  list matches.
  **Decided by Anton, 2026-12-05: keep JSONtext as a VIPM package for now;
  `lunit_setup_check` and `lunit_setup_install` handle it like LUnit and
  LMock.** The options above stay open for a later release.
- **Release build:** a script that back-saves the VIs, runs the offline
  tests and one smoke test in LabVIEW, and builds the zip.

Done when a colleague on another PC installs from the marketplace with two
commands and runs the Serial Driver benchmark.

Note: if trials outside this PC come before spike 08 is reached, this
spike should move up.

## Spike 09. Tests before the code (test-first)

Write tests from a spec before the code exists: the agent makes the
missing VIs as placeholders with the right connector panes (in the class
under test, with the user's approval), writes the tests against them, and
the tests fail until the code is written.

Done when a small class can be developed test-first with the agent writing
the tests and the developer the code.

## Spike 10. Characterization tests for legacy code

A mode the user turns on explicitly: record what the code does today,
before a refactoring. The expected values come from running the code, so
every such test and case says "Characterization" in its name (the one
exception to rule 1). They are replaced by spec-based tests once the
behaviour is understood.

Done when a refactoring of a legacy VI is covered by characterization
tests that catch a deliberate behaviour change.
