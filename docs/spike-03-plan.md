# Spike 03 plan: fewer tokens per test

Status: complete, 2026-11-29.

One main reason for this MCP to exist is to keep the tokens an agent spends
per test low. Spike 02 made a fresh agent write tests that pass review; it
did not try to make that cheap. Gate run 7 (a REST power supply driver, 11 plain
tests) used about 240 k subagent tokens, 69 tool calls and 13 minutes. Spike
03 keeps the quality from spike 02 and cuts that cost. Run 8, the same
benchmark after Anton's review, is the baseline: 212 k tokens, 71 tool
calls, 16 minutes for 9 methods (23 tests), about 24 k tokens per method.

The spike runs in the same agent loop as spike 02: each work package has a
"done when" line, and the eval in WP 9 measures every change.

## Where the tokens go (run 7, from its report and field log)

| Cost | Why |
| --- | --- |
| Generate answers | Each `lvai_generate_vi` answers with a long "not executable / Unsupported SubVI" report for every method, expected because the class terminals are stand-ins. 11 methods plus 3 regenerations were the bulk of the context. |
| Terminal lookups | One provider call per callee (mock methods, `When` VIs, driver methods, assertions) before any AIXML can be written. |
| AIXML authoring | The agent writes every element, uid and net by hand (run 7 wrote its own generator script to cope). |
| Reading the skill | SKILL.md and four references are read in full every run. |
| Per-method round trips | skeleton, load, generate, add: four calls per method, plus a regenerate cycle (remove, close, reopen, generate, add) for each fix. |

## Work packages

Status 2026-11-29 (details in [method-spec.md](method-spec.md)):

- **WP 0: done.** A new parameterized class's `Parameters.vi` has no free
  label left.
- **WP 3 and WP 4: done.** The tools are `lunit_terminals` and
  `lunit_write_test_methods`.
- **WP 2: covered by WP 4.** The spec includes the mock.
- **WP 5: done.** AIXML from WP 4 goes through the short convert. All 6
  measured methods were executable on the first try.
- **WP 6: done.** `lunit_write_test_methods` and `lunit_add_test_methods`
  each take a list; adding also runs the class.
- **WP 8: done.** SKILL.md is a core of 920 words with subskills
  (dependencies, mock tests, parameterized tests, hand-written AIXML).
- **WP 1: done.** The harness reports tokens per subagent, and docs/eval.md
  records them from run 8 on.
- **WP 7: done.** A BROKEN answer lists each broken wire with the terminal
  names it joins (`Broken Wires.vi`, docs/test-methods.md). Adding the
  node names waits for a LabVIEW restart.
- **WP 9: done.** Runs 11 and 12 cost 8.3 k and 8.1 k tokens per method
  (target under 12 k, run 8 was 24 k), with one weak rubric item in run 12,
  as in run 8.

Spike 03 is complete (2026-11-29). Its open points go to the next spike:
- case fields inside a `{"json"}` body (run 12 wrote patterns by hand);
- an assertion on an array's size (the screenshot size test);
- node names in the BROKEN report (needs a LabVIEW restart first);
- the voltage clamp question for the developer (runs 10 to 12).

### WP 0. No template free label in Parameters.vi

The parameterized template's `Parameters.vi` carries a free label from the
framework. Anton (2026-11-29): delete it when the MCP creates the class.
`lunit_create_test` removes every free label from the new class's
`Parameters.vi` diagram (scripting, in the project's context) before it
saves. Done when a new parameterized class has no free label there and its
cases still round-trip.

### WP 1. Measure tokens in every eval run

Add tokens and tool calls to the eval table, per run, and split them by
tool where the harness allows. Done when docs/eval.md has a baseline for
the power-supply benchmark and the Serial Driver benchmark.

### WP 2. A mock-aware skeleton

`lunit_test_method_skeleton` gets the mock and the method under test:
`mock`, `expect` (the mocked method and the expectation, e.g. `One Identical
Inputs`) and `when` (methods that need a reply). The tool reads the mock's
terminal names itself (VI Server, in the project's context) and returns
AIXML with `Create`, the expectation, the expected call, the `When` calls,
the constructor and `Verify.vi` already wired; the agent fills in
constants only. Done when a Verify test needs no terminal lookups and no
hand-written nets for the mock steps.

### WP 3. Terminal names from our server

`lunit_terminals(vis[])`: the terminal names, types and pane indices of
several VIs in one call, short (one line per terminal), read in the
project's context. This replaces one provider call per callee and is the
base of WP 2 and WP 4. Done when a test method needs at most one terminal
call.

### WP 4. Compact method spec

`lunit_write_test_method(test_class, name, spec)`: the agent gives a small
JSON spec (the calls in order with their constant inputs, the assertion,
the Description, the case fields it reads) and gets back complete AIXML
with resolved terminal names, uids and nets. The provider still generates
the VI (decision D-B in spike 02 stands); our tool only writes the text.
Done when a typical test method is one spec of under 30 lines and the
generated VI is executable on the first try in 9 of 10 methods.

### WP 5. Shorter generate path

Measure `lvai_convert_aixml_to_vi` (a short answer, no validation) against
`lvai_generate_vi` (validates, long answer) for AIXML that WP 4 wrote. If
WP 4's AIXML is reliable, the skill uses convert and checks the result with
`lunit_add_test_method`, which already answers `executable` or BROKEN. Done
when the generate step costs under 1 k tokens per method.

### WP 6. Batch tools

`lunit_add_test_methods(test_class, vi_paths[])` and one run at the end.
Done when adding N methods is one call.

### WP 7. Why a VI is broken

When `lunit_add_test_method` answers BROKEN it lists the reasons (VI Server
error list or linker errors, one line each). Today the agent exports the VI
and compares wires by hand, which is the most expensive failure path. Done
when a broken method's report names the wire or terminal at fault.

### WP 8. A smaller skill

Split SKILL.md into a short core that every run reads (rules, workflow) and
references that are read only when needed. Remove text that the tools now
do (WP 2 to WP 6). Done when the core is under 2 k tokens and runs 7 to 9
quality holds.

### WP 9. Eval

The power-supply benchmark (a client project, kept out of this repo) and
the open-source corpus from spike 02. Grade with the spike 02 rubric plus
Anton's review points, and record tokens (WP 1). Done when the cost per
test is half of the run 8 baseline (under 12 k tokens per method) with no
rubric item worse.

## Carried over from spike 02

- `lunit_remove_test_class`: run 8 left three empty classes in the project
  that only a hand task can remove.
- Screenshot and health-check tests on the benchmark (not covered in run 8).
- `lmock_update_mock` (regenerate a mock after the interface changes).
- Wiring by connector index (spike 02 WP 3), only if WP 4 needs it.
- A second model in the eval (decision D-A).
- A fresh-agent run on a pure function with a parameterized test.
- The field-log folder for agents in restricted runs (Anton decides).
- Anton's own review of run 8.
- Agents derive AIXML with inline Bash scripts and lose backslashes (`\3A`);
  WP 4 removes the need, until then the skill says to write such scripts
  with the editor tool.

## Review points from Anton (2026-11-29), already in the skill

- No free labels on the diagram; the assertion's Description is the
  explanation, written for the failure report.
- One assertion per test method in most cases; never mix `Verify.vi` with
  other assertions.
- LMock mocks and parameterized tests together when cases differ only in
  data.
