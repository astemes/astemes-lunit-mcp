# Roadmap

Work still to do, in order. When an item is done, its topic page describes
the result and the item leaves this page.

An item starts with "done when" lines that a test or a run can settle. A
change to how agents write tests also passes the gate in
[eval.md](eval.md#corpus): a fresh agent, the skill and the MCP only,
graded, then Anton's review.

**The order.** First what stops an agent in the middle of real work (injection,
run-time cases), then what widens the use. An item that waits
for someone else stands last, whatever its value.

| Item | Size | Needs |
| --- | --- | --- |
| 1. Dependency injection | medium | Anton's choice of the design for the interface case |
| 2. Cases computed at run time | medium | |
| 3. Coverage gaps | medium | Anton's ranking of the benchmark |
| 4. Tests before the code | medium | item 1's route for making VIs |
| 5. Characterization tests | small | |
| 6. Two providers, two models | medium | Emerson's MCP is released |

## 1. Dependency injection

`lunit_propose_injection` proposes the change
([side-effects.md](side-effects.md#propose-an-injection)), and the skill
makes it after the user's yes
([side-effects.md](side-effects.md#make-the-injection)). Open:

1. **A class whose code sits in an interface.** Benchmark: a scratch copy of
   triarc-framework, `Configuration File.lvclass:Read Double.vi`. The class
   is an interface, so a `Set Config Store.vi` has no private data to write
   to, and `Read Double.vi` is a dynamic dispatch method with a version in
   `Configuration.lvclass`. Anton chooses the design:
   - the field and its accessors on `Base.lvclass`, where the config refnum
     already is, reached the same way as the refnum. The calls to
     `config.llb` in `Read Double.vi`, `Write Double.vi`, `Open Config.vi`
     and `Close Config.vi` are replaced; the refnum goes through the methods
     as today;
   - no change to the framework: the tests use a class that implements the
     interface and overrides `Open Config.vi` and `Write Double.vi`. The call
     to `Read Key (Double).vi` stays in the code, so this cannot test a key
     that is found.

   Done when the copy has no broken VI, the VIs the plan did not name are
   unchanged (exported AIXML compared), and the mock tests of `Read
   Double.vi` pass with no file touched: a key that is found returns its
   value; a missing key returns the default and writes it; an invalid refnum
   opens the file.
2. **Eval** with fresh agents: a plain VI with one dialog, a class with a
   setter, and the case above. Graded with the rubric plus: the plan shown
   before any change, nothing changed without the yes, callers unchanged,
   mock tests green.

## 2. Cases computed at run time

A test that must cover what exists when it runs (every child of a class,
every file of a protocol) needs cases from a VI, not from the constant.
Wanted: a named "case source" VI, a member of the test class that returns the
array of cases, that `Parameters.vi` calls in place of the constant. The case
tools then list the cases (`Scenario Names.vi` runs `Parameters.vi`) and
refuse to edit them (5300). Done when such a class is made and run without a
hand step.

## 3. Coverage gaps

- A tool that lists a class's (or library's) public methods and, for each,
  the tests that reach it. `impact.py` already walks from every test to what
  it calls ([impact.md](impact.md)); this is the same walk, read the other
  way.
- The agent proposes what to test next, ranked: untested public methods,
  error paths with no test, documented values not covered by a
  parameterized case.

Done when the agent's proposal on the benchmark matches what Anton would
pick first.

## 4. Tests before the code

Write tests from a spec before the code exists: the agent makes the missing
VIs as placeholders with the right connector panes (in the class under test,
with the user's approval), writes the tests against them, and the tests fail
until the code is written. The skill's test-driven loop then runs one test
at a time against code the developer writes.

Done when a small class can be developed test-first with the agent writing
the tests and the developer the code.

## 5. Characterization tests

A mode the user turns on explicitly: record what the code does today, before
a refactoring. The expected values come from running the code, so every such
test and case says "Characterization" in its name (the one exception to
rule 1). They are replaced by spec-based tests once the behaviour is
understood.

Done when a refactoring of a legacy VI is covered by characterization tests
that catch a deliberate behaviour change.

## 6. Two providers, two models

- Support Emerson's official code-generation MCP next to labview-mcp when it
  is released: a second column in the skill's provider table and an eval run
  on each ([ADR 0003](decisions/0003-codegen-provider.md)).
- A second agent model in the eval, with its MCP client
  ([ADR 0004](decisions/0004-model-agnostic.md)).

Done when the benchmarks pass with both providers and both models.

## Smaller items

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
