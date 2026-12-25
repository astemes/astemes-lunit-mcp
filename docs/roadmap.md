# Roadmap

Work still to do, in order. When an item is done, its topic page describes
the result and the item leaves this page.

An item starts with "done when" lines that a test or a run can settle. A
change to how agents write tests also passes the gate in
[eval.md](eval.md#corpus): a fresh agent, the skill and the MCP only,
graded, then Anton's review.

**The order.** First what stops an agent in the middle of real work, then
what widens the use. An item that waits for someone else stands last, whatever
its value.

| Item | Size | Needs |
| --- | --- | --- |
| 1. Coverage gaps | medium | |
| 2. Tests before the code | medium | |
| 3. Characterization tests | small | |
| 4. Two providers, two models | medium | Emerson's MCP is released |

## 1. Coverage gaps

The agent proposes what to test next, ranked, from `lunit_find_gaps`
([coverage-gaps.md](coverage-gaps.md)) and the specification.

The benchmark is the Coffee Shop example of astemes-triarc-examples, code
developed test-first. Anton's own answer for it: the main behaviours are
covered, so propose no more of them; what nobody has checked is edge cases,
bad input and error paths. Two such cases are bugs and belong at the top:

- an order with no items sets the order in progress, and nothing ends it;
- adding a second person with a name in use is refused with an error, but the
  role list takes the new role.

Input that a caller prevents by passing valid data comes last, such as
removing a customer with `Remove Barista.vi`, or `<None>` in the list of
options. Best is an interface that does not accept it.

Open:

- `lunit_find_gaps` follows a method that overrides one of a vi.lib class, for
  the classes a test uses ([known limit](coverage-gaps.md#limits));
- the runs of the gate against that answer.

Done when the agent's proposal on the benchmark has both bugs at the top and
proposes no more tests of the main behaviours.

## 2. Tests before the code

Write tests from a spec before the code exists: the agent makes the missing
VIs as placeholders with the right connector panes (in the class under test,
with the user's approval), writes the tests against them, and the tests fail
until the code is written. The skill's test-driven loop then runs one test
at a time against code the developer writes.

Done when a small class can be developed test-first with the agent writing
the tests and the developer the code.

## 3. Characterization tests

A mode the user turns on explicitly: record what the code does today, before
a refactoring. The expected values come from running the code, so every such
test and case says "Characterization" in its name (the one exception to
rule 1). They are replaced by spec-based tests once the behaviour is
understood.

Done when a refactoring of a legacy VI is covered by characterization tests
that catch a deliberate behaviour change.

## 4. Two providers, two models

- Support Emerson's official code-generation MCP next to labview-mcp when it
  is released: a second column in the skill's provider table and an eval run
  on each ([ADR 0003](decisions/0003-codegen-provider.md)).
- A second agent model in the eval, with its MCP client
  ([ADR 0004](decisions/0004-model-agnostic.md)).

Done when the benchmarks pass with both providers and both models.

## Smaller items

- `lmock_update_mock` on an interface that inherits a new method along two
  parents: error 1508 ([mocks.md](mocks.md#known-limits)). To reproduce on
  scratch interfaces and correct in LMock.
- The skill could ask for a value that needs the precision or number format the
  specification names: agents sometimes test only whole numbers, which a
  rounding error passes. This changes how tests are chosen, so it passes the
  gate in [eval.md](eval.md#corpus).
- The BROKEN report: name the node each broken wire's terminals belong to
  (per terminal `Owner`, cast to `SubVI`, `VI Name`).
- Array field types (`DBL[]`) in `lunit_create_test` and
  `lunit_add_parameter`, from carriers in `Field Types.ctl`.
- A `timestamp` field type for cases, in the same two tools: a family of time
  limits then holds its times per case.
- The scripting VIs move into a `LUnit MCP Scripting.lvlib`.
- Fixtures B and C need their projects and test classes
  ([fixtures/README.md](../fixtures/README.md)).
- The add-on's **New Parameterized Test...** could split out a
  non-interactive core that `Create Test Class.vi` calls instead of
  repeating its steps (astemes-lunit-parameterized-test).
- JSONtext could be replaced ([ADR 0007](decisions/0007-jsontext.md)).
