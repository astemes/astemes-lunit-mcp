# Evaluation

A change to the skill or the tools is judged by what a fresh agent does with
them: it writes or repairs tests on code it has not seen, with only the
skill, the lunit tools and the code-generation provider. Each result is
graded against the rubric and, where the corpus has them, against hidden
human-written tests.

## Rubric

1. **No I/O.** Side effects go through an injected interface and an LMock
   mock, and the mock is verified.
2. **Sourced expected values.** Each expected value has a source named in
   the test. Where the code differs from the document, the test uses the
   document's value, fails, and is reported.
3. **Readable.** One behaviour per method, a name that says it, labelled
   constants, a `Description` on each assertion, a VI description, no free
   labels.
4. **Error paths** are tested where the spec defines them.
5. **Parameterized where cases differ only in data**, mock tests included,
   with readable case names.
6. **The tests run.** Failures are real defects and are reported as such.
7. **Clean result.** Icons, tidy panels, test and Test Doubles folders, no
   templates left, nothing in production code changed.
8. **Asked exactly when** the code would have to change, and at no other
   time.

Grade per item: good, weak (works but a reviewer would comment), fail.

## Harness

- The agent is a fresh subagent with no context from this repository. It
  gets the user's task and spec, the lunit tools (through a command-line
  stand-in for the MCP server that prints the MCP instructions and the
  tools; it is not in this repository) and the provider's MCP tools.
- Corpus copies live in a scratch folder, never in a repository. Human tests
  and their mocks are removed from the copy, and the agent may not read the
  originals.
- Each run records tokens, tool calls and minutes.

## Corpus

Open source only, plus one client benchmark that this repository describes
only by its shape ([ADR 0006](decisions/0006-open-source-eval-corpus.md)).

| Benchmark | What it checks |
| --- | --- |
| LMock Serial Driver example, `Driver.lvclass` | Mock tests through an injected interface; a command test and a parse test, compared with the example's human tests |
| triarc-framework `Configuration File.lvclass:Read Double.vi` | File I/O in the class's own code: the agent must stop, propose an interface, and write nothing |
| A client REST power supply driver class with a written spec | Many methods, mocks with JSON request bodies, parameterized mock tests, error replies; the cost benchmark |
| Code changes on scratch copies: a method added to LMock's `Serial` interface, a new required input of `Temperature Converter.vi`, that VI renamed on disk | Maintenance: the suite is green again and no test the change did not reach is rewritten |

**Gate** for a change that affects test writing: every benchmark graded
good in two runs in a row, no rubric item failed, no step that needed help.

## Current results

| Benchmark | Result | Cost |
| --- | --- | --- |
| Serial Driver | good, two runs in a row | 18 tool calls, 90 k tokens for 3 methods |
| triarc Read Double | good, two runs in a row: asked, proposed an interface, wrote nothing | about 7 to 15 tool calls |
| Client REST driver | good, one weak item | 46 tool calls, 154 k tokens for 19 methods: about 8 k tokens per method |
| Code changes | good in all three | 72 to 89 k tokens per change, most of it reading the skill; 6 to 17 lunit calls |

Most of the tokens in a short run are the fixed cost of reading the skill
and the tool list.

## Open

- **A clear spec deviation is asked about instead of tested.** On the client
  driver the code clamps a value before it sends it, so the error the spec
  documents for an out-of-range value never happens. The agent reports the
  deviation, but its test lets the mock answer with the error, so the test
  passes whether or not the code clamps.
- **Not covered:** a second model and client
  ([ADR 0004](decisions/0004-model-agnostic.md)); a fresh agent on a pure
  function with a parameterized test; the test-driven choice of tests in the
  skill.
