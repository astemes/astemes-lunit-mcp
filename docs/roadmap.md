# Roadmap

Work still to do, in order. When an item is done, its topic page describes
the result and the item leaves this page.

An item starts with "done when" lines that a test or a run can settle. A
change to how agents write tests also passes the gate in
[eval.md](eval.md#corpus): a fresh agent, the skill and the MCP only,
graded, then Anton's review.

**The order.** First what guards every later change (the release check, the
eval gaps), then what stops an agent in the middle of real work (injection,
helper VIs, run-time cases), then what widens the use. An item that waits
for someone else stands last, whatever its value.

| Item | Size | Needs |
| --- | --- | --- |
| 1. LabVIEW check in the release | small | Docker, or a run on GitHub |
| 2. Eval gaps | small | fresh agents, Anton's review |
| 3. Dependency injection | large | the provider in LabVIEW 2026, with no other project open |
| 4. Helper VIs of a test class | small | |
| 5. Cases computed at run time | medium | |
| 6. Coverage gaps | medium | Anton's ranking of the benchmark |
| 7. Tests before the code | medium | item 3's route for making VIs |
| 8. Characterization tests | small | |
| 9. Two providers, two models | medium | Emerson's MCP is released |

## 1. LabVIEW check in the release

The release saves the VIs for LabVIEW 2020 in a container and checks only
their version number ([save-for-previous.md](save-for-previous.md)). A VI that
is broken would ship. The container holds LabVIEW 2026, so a check there finds
a broken VI, but not a feature that LabVIEW 2020 lacks; that part stays a run in
LabVIEW 2020 by hand.

1. Find out whether LUnit, LMock and JSONtext can be installed in the Linux
   container without a person. If not, this check stays a hand step before
   the tag, written in CONTRIBUTING.md.
2. After the save: start the server on fixture A, `ping`, read its cases, run
   its tests.

Done when a release with a deliberately broken scripting VI stops before the
tag moves.

## 2. Eval gaps

- **A clear spec deviation must be tested, not asked about.** On the client
  driver the code clamps a value before it sends it, so the error the spec
  documents for an out-of-range value never happens. The agent reports it,
  but its test lets the mock answer with the error and passes whether or not
  the code clamps. `mock-tests.md` says that a mock may not supply the
  behaviour under test; a run has to show that agents follow it.
- **Benchmarks to add:** a pure function with a parameterized test (fixture
  B's specification); a class whose tests need a Setup and Teardown.
- **A rubric item for the choice of tests:** each test fails against the
  least code that passes the ones before it
  (`skills/labview-lunit/subskills/test-driven.md`).

Done when each new benchmark is graded good in two runs in a row and the
clamp is caught by a failing test.

## 3. Dependency injection

`lunit_propose_injection` proposes an interface, where to inject it and its
default implementation ([side-effects.md](side-effects.md#propose-an-injection)).
After the user's yes the agent should also make the change, with the
provider's tools only, then test it with a mock. Production code is never
changed without that yes.

Benchmark: a scratch copy of triarc-framework (saved in LabVIEW 2020 SP1,
so never in place), `Configuration File.lvclass:Read Double.vi`, with a
setter `Set Config Store.vi`; and a small plain VI with one effect (a dialog
or a wait), injected as a VI input.

1. **The route, measured by hand first:** the interface
   (`lvai_create_interface`) and its methods with connector panes
   (`lvai_add_class_method`); the default class that wraps today's calls; a
   private data field of the interface type and the setter, constructor
   input or VI input; the effect calls replaced by dynamic dispatch calls on
   the field (`lvai_swap_subvis` where it keeps the rest of the diagram, else
   a regeneration from exported AIXML, which is lossy); the callers. Record
   the cost and what broke at each step, and add each step to the provider
   table. Done when the copy loads with no broken VI and the VIs the plan did
   not name are unchanged (exported AIXML compared).
2. **Behaviour unchanged:** no VI in the project broken; the VIs the plan
   did not name unchanged; the default implementation calls the same
   library VIs with the same wiring as the old diagram. One tool or a short
   documented sequence. No characterization tests unless the user asks.
3. **The tests:** the mock of the new interface and plain tests of `Read
   Double.vi` from its VI description (key found returns the value; key
   missing returns the default and calls Write with it; refnum invalid calls
   Open). Done when they pass on the copy with no file touched.
4. **The subskill** `subskills/inject-dependency.md`, reached from
   `dependencies.md`: propose and ask (the user may change names or the
   injection point); on yes make it, check it, report; then the mock and the
   tests. One yes for the plan, a second one if the plan has to change on
   the way.
5. **Eval** on both cases, graded with the rubric plus: the plan shown before
   any change, nothing changed without the yes, callers unchanged,
   mock-based tests green.

Defaults until Anton decides otherwise: the default implementation is a new
class that wraps today's calls; new files go next to the class under test,
in its library, the interface and the default class in their own folders.

Step 1 decides the rest: if the route needs more than a regeneration of the
VIs the plan names, stop there, and let the subskill give the plan to the
developer instead of making the change.

## 4. Helper VIs of a test class

A step that several methods share becomes a VI. A loose helper lands in the
project root. Wanted: `lunit_add_test_methods` takes a helper VI too and makes
it a private member of the class, without LUnit running it as a test. Done
when two methods call one private helper and the project root is unchanged.

## 5. Cases computed at run time

A test that must cover what exists when it runs (every child of a class,
every file of a protocol) needs cases from a VI, not from the constant.
Wanted: a named "case source" VI, a member of the test class that returns the
array of cases, that `Parameters.vi` calls in place of the constant. The case
tools then list the cases (`Scenario Names.vi` runs `Parameters.vi`) and
refuse to edit them (5300). Done when such a class is made and run without a
hand step.

## 6. Coverage gaps

- A tool that lists a class's (or library's) public methods and, for each,
  the tests that reach it. `impact.py` already walks from every test to what
  it calls ([impact.md](impact.md)); this is the same walk, read the other
  way.
- The agent proposes what to test next, ranked: untested public methods,
  error paths with no test, documented values not covered by a
  parameterized case.

Done when the agent's proposal on the benchmark matches what Anton would
pick first.

## 7. Tests before the code

Write tests from a spec before the code exists: the agent makes the missing
VIs as placeholders with the right connector panes (in the class under test,
with the user's approval), writes the tests against them, and the tests fail
until the code is written. The skill's test-driven loop then runs one test
at a time against code the developer writes.

Done when a small class can be developed test-first with the agent writing
the tests and the developer the code.

## 8. Characterization tests

A mode the user turns on explicitly: record what the code does today, before
a refactoring. The expected values come from running the code, so every such
test and case says "Characterization" in its name (the one exception to
rule 1). They are replaced by spec-based tests once the behaviour is
understood.

Done when a refactoring of a legacy VI is covered by characterization tests
that catch a deliberate behaviour change.

## 9. Two providers, two models

- Support Emerson's official code-generation MCP next to labview-mcp when it
  is released: a second column in the skill's provider table and an eval run
  on each ([ADR 0003](decisions/0003-codegen-provider.md)).
- A second agent model in the eval, with its MCP client
  ([ADR 0004](decisions/0004-model-agnostic.md)).

Done when the benchmarks pass with both providers and both models.

## Smaller items

- The BROKEN report: name the node each broken wire's terminals belong to
  (per terminal `Owner`, cast to `SubVI`, `VI Name`).
- Array field types (`DBL[]`) in `lunit_create_test` and
  `lunit_add_parameter`, from carriers in `Field Types.ctl`.
- The scripting VIs move into a `LUnit MCP Scripting.lvlib`.
- Fixtures B and C need their projects and test classes
  ([fixtures/README.md](../fixtures/README.md)).
- The add-on's **New Parameterized Test...** could split out a
  non-interactive core that `Create Test Class.vi` calls instead of
  repeating its steps (astemes-lunit-parameterized-test).
- JSONtext could be replaced ([ADR 0007](decisions/0007-jsontext.md)).
