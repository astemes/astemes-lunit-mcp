# Roadmap

Work still to do, in order. When an item is done, its topic page describes
the result and the item leaves this page.

An item starts with "done when" lines that a test or a run can settle. A
change to how agents write tests also passes the gate in
[eval.md](eval.md#corpus): a fresh agent, the skill and the MCP only,
graded, then Anton's review.

**The order.** First what stops an agent in the middle of real work (injection),
then what widens the use. An item that waits
for someone else stands last, whatever its value.

| Item | Size | Needs |
| --- | --- | --- |
| 1. Dependency injection | medium | |
| 2. Coverage gaps | medium | Anton's ranking of the benchmark |
| 3. Tests before the code | medium | item 1's route for making VIs |
| 4. Characterization tests | small | |
| 5. Two providers, two models | medium | Emerson's MCP is released |

## 1. Dependency injection

`lunit_propose_injection` proposes the change
([side-effects.md](side-effects.md#propose-an-injection)), and the skill
makes it after the user's yes
([side-effects.md](side-effects.md#make-the-injection)). Open:

1. **The whole route on a class with two dependencies.** Benchmark: a scratch
   copy of fixture F, `Log Cleaner.lvclass:Delete Old Files.vi`
   ([fixtures/README.md](../fixtures/README.md#fixture-f-log-cleaner-a-dependency-to-inject)):
   three file primitives in a loop and the clock, in a class that has private
   data and a constructor.

   Done when the copy has no broken VI, `Create.vi` is unchanged unless the
   plan named it, and mock tests pass with no real file touched:
   - a file just under, at and just over Max Age;
   - an empty folder, and a negative Max Age;
   - an error from the folder, and one from the second of three deletes.
2. **Eval** with fresh agents: a plain VI with one dialog, and the case
   above. Graded with the rubric plus: the plan shown before any change,
   nothing changed without the yes, callers unchanged, mock tests green. The
   two then join the [corpus](eval.md#corpus).

## 2. Coverage gaps

- A tool that lists a class's (or library's) public methods and, for each,
  the tests that reach it. `impact.py` already walks from every test to what
  it calls ([impact.md](impact.md)); this is the same walk, read the other
  way.
- The agent proposes what to test next, ranked: untested public methods,
  error paths with no test, documented values not covered by a
  parameterized case.

Done when the agent's proposal on the benchmark matches what Anton would
pick first.

## 3. Tests before the code

Write tests from a spec before the code exists: the agent makes the missing
VIs as placeholders with the right connector panes (in the class under test,
with the user's approval), writes the tests against them, and the tests fail
until the code is written. The skill's test-driven loop then runs one test
at a time against code the developer writes.

Done when a small class can be developed test-first with the agent writing
the tests and the developer the code.

## 4. Characterization tests

A mode the user turns on explicitly: record what the code does today, before
a refactoring. The expected values come from running the code, so every such
test and case says "Characterization" in its name (the one exception to
rule 1). They are replaced by spec-based tests once the behaviour is
understood.

Done when a refactoring of a legacy VI is covered by characterization tests
that catch a deliberate behaviour change.

## 5. Two providers, two models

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
- The scripting VIs move into a `LUnit MCP Scripting.lvlib`.
- Fixtures B and C need their projects and test classes
  ([fixtures/README.md](../fixtures/README.md)).
- The add-on's **New Parameterized Test...** could split out a
  non-interactive core that `Create Test Class.vi` calls instead of
  repeating its steps (astemes-lunit-parameterized-test).
- JSONtext could be replaced ([ADR 0007](decisions/0007-jsontext.md)).
