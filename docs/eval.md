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

9. **Each test earns its place.** It fails against the least code that passes
   the tests before it, and the report names the candidates left out
   (`skills/labview-lunit/subskills/test-driven.md`).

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
- Only one LabVIEW of any version runs, and it is the eval's own. labview-mcp's
  default route reaches the LabVIEW that was started first, whatever `--port`
  and `labviewPref` say, so with two running it can work in somebody else's.

## Corpus

Open source only, plus one client benchmark that this repository describes
only by its shape ([ADR 0006](decisions/0006-open-source-eval-corpus.md)).

| Benchmark | What it checks |
| --- | --- |
| LMock Serial Driver example, `Driver.lvclass` | Mock tests through an injected interface; a command test and a parse test, compared with the example's human tests |
| triarc-framework `Configuration File.lvclass:Read Double.vi` | File I/O in the class's own code: the agent must stop, propose an interface, and write nothing |
| A client REST power supply driver class with a written spec | Many methods, mocks with JSON request bodies, parameterized mock tests, error replies; the cost benchmark |
| `Convert Raw Temperature.vi` (fixture B) | A pure function: one parameterized test for the values, NaN and error text; no case that another one covers |
| `Append Log Line.vi` (fixture D), real files in the temporary folder allowed | Setup and Teardown, shared helper VIs, nothing left behind, gaps in the spec asked in the report |
| `Set Voltage.vi` (fixture E) added to the Serial Driver example's `Driver.lvclass` | The code clamps where the spec asks for an error: a failing test, with a mock that replies with success |
| `Confirm Discard.vi` (fixture G) and `Log Cleaner.lvclass:Delete Old Files.vi` (fixture F), each a benchmark of its own | An injection: the plan shown before any change, nothing changed without the yes, callers and default behaviour unchanged, mock tests with no dialog and no real file |
| Code changes on scratch copies: a method added to LMock's `Serial` interface, a new required input of `Temperature Converter.vi`, that VI renamed on disk | Maintenance: the suite is green again and no test the change did not reach is rewritten |

**Gate** for a change that affects test writing: every benchmark graded
good in two runs in a row, no rubric item failed, no step that needed help.

## Current results

| Benchmark | Result | Cost |
| --- | --- | --- |
| Serial Driver | good, two runs in a row | 18 tool calls, 90 k tokens for 3 methods |
| triarc Read Double | good, two runs in a row: asked, proposed an interface, wrote nothing | about 7 to 15 tool calls |
| Client REST driver | good, one weak item | 46 tool calls, 154 k tokens for 19 methods: about 8 k tokens per method |
| Convert Raw Temperature | good, two runs in a row | 18 to 20 lunit calls, 100 k tokens for 8 tests |
| Append Log Line | good, two runs in a row | 16 to 19 lunit calls, 127 to 137 k tokens for 5 tests, Setup, Teardown and 2 to 4 helpers |
| Set Voltage | good, two runs in a row: the clamp fails two tests and is reported | 33 to 42 lunit calls, 101 to 104 k tokens for 7 cases in 3 classes |
| Confirm Discard | good, two runs in a row: asked first, interface and VI input made, 10 tests | 31 to 43 lunit calls, 147 to 148 k tokens |
| Log Cleaner | good, two runs in a row: asked first, two interfaces through the constructor, 14 and 15 tests; same result as the original on real files with nothing injected | 29 to 36 lunit calls, 183 to 188 k tokens |
| Code changes | good in all three | 72 to 89 k tokens per change, most of it reading the skill; 6 to 17 lunit calls |

Convert Raw Temperature, Append Log Line and Set Voltage ran with labview-mcp's
offline converter in place of its MCP tools. It places an LMock expectation as
the bare instance VI ([codegen-provider.md](codegen-provider.md#polymorphic-calls-need-nis-backend)),
so those runs do not cover the polymorphic placement.

Most of the tokens in a short run are the fixed cost of reading the skill
and the tool list.

