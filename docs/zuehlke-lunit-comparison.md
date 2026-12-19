# Our LUnit skill and the Zühlke LUnit agent

Compared 2026-11-29: `skills/labview-lunit/` (spike 02, after run 8) against
`labview-lunit-unit-test` in labview-mcp 1.8.5 (`agents/labview-lunit-unit-test.md`,
its evidence file `docs/labview-lunit-testing.md` and the templates in
`scripts/templates/lunit/`). Updated 2026-12-04 with what spikes 03 to 05
added on our side (see "Added since"); the Zühlke column was not checked
again.

## Form and size

| | Ours | Zühlke |
| --- | --- | --- |
| Form | a skill (SKILL.md plus four references), any MCP client | a Claude Code subagent definition (frontmatter with a tool list), Claude only |
| Size an agent reads | about 34 kB in all (SKILL.md 9 kB; references and subskills read when needed; 2026-12-04) | the agent 31 kB, plus the evidence file (85 kB) it must read in Phase 0 |
| Tools | our lunit MCP server (create, cases, methods, mocks, run, side effects) plus the provider for AIXML | labview-mcp's own `lvai_lunit_*` tools plus generic VI tools |
| Default framework | LUnit | Caraya; LUnit only when the user asks for it by name |

## What a test is

| | Ours | Zühlke |
| --- | --- | --- |
| Expected values | from a spec, physics or a standard, named in the Description; characterization only when asked | "from the code and what the user said"; for accessors, distinct values that are not type defaults (round trips) |
| I/O and hardware | forbidden; `lunit_check_side_effects` first; mock behind a seam, else ask the user and propose DI | not addressed; the agent "RUNS the code under test, so its side effects happen" |
| Mocks | LMock, `lmock_create_mock`, two test kinds (Verify only, or When plus one assertion) | none ("not established") |
| Parameterized tests | yes; cases live in `Parameters.vi`, edited with tools; `Scenario` names | none ("templates exist", not used) |
| Shapes covered | any behaviour: commands, parsing, error paths, data tables | accessor tests: round trip, defaults, independence (`lvai_lunit_scaffold_class_tests` writes them from the accessors) |
| Assertions | one behaviour per method, usually one assertion; `Pass If Equal`, `Pass If Specific Error`, `Verify.vi` | `Pass If Equal`, `Pass If` |
| Explanation | the assertion's Description, written for the report; no free labels | free labels allowed, under 45 characters; Descriptions say "what the assertion would catch" |
| Negative check | wrong expected value, or a temporary copy of a mock test | swap an accessor socket to the wrong field |

## How the VI gets built

| | Ours | Zühlke |
| --- | --- | --- |
| Test class | `lunit_create_test`: no LabVIEW restart, added in the project's test folder | `lvai_create_class`, then a LabVIEW restart (error 1562) before members |
| Calling the code under test | direct `Call` with the project and callees loaded; no stubs | placeholder sockets plus `lvai_swap_subvis`; the loaded route is "not measured" for LUnit methods |
| Finish a method | `lunit_add_test_method`: retype, member, save, icon, panel tidy | `lvai_lunit_add_test_method`: convert without validating, pane 4815, retype, member; takes a list of methods in one call |
| Project file | tools add entries through VI Server | "no tool lists your test VIs in the .lvproj: write the entries yourself, while the project is closed" (text edit) |
| Icons | set by `lunit_add_test_method` | `lvai_set_vi_icon` with three text lines, as the last step |
| Run | `lunit_run_tests`: counts and only the failures, with Descriptions | `lvai_run_lunit_tests`: counts and one entry per case |

## What they have that we should take

1. **One call finishes many methods** (`methodsJson`). Spike 03 WP 6.
2. **Keep each method's AIXML** to rebuild it later. Spike 04 (repair).
3. **AIXML facts for gotchas.md:** `type="bool" value="TRUE"` silently becomes
   false (lower case only); `outputs` is required on every Control and
   Constant (error -2628); `type="double" value=""` is refused (error 53); a
   failed validation burns the `_name` until LabVIEW restarts (1051).
4. **A diagram size budget** (`lvai_check_aixml` `diagramChain`, about 10
   stages). Our one-behaviour tests are small, but a mock test with several
   `When` calls can grow; check it in spike 03.
5. **Scaffolding from a class's accessors.** A start for spike 06 (coverage).
6. **Shared LabVIEW:** when several agents use one LabVIEW, do not open or
   close projects. Worth one line in the skill.
7. **English by default** in test names and Descriptions.

Status 2026-12-04: 1 done (spike 03, `lunit_add_test_methods`). 2 solved
differently in spike 04: the AIXML is not kept, the spec is rebuilt from
the method's exported AIXML (`lunit_spec_from_aixml`). 3, 6 and 7 are in
the skill. 4 not needed so far. 5 open, for
spike 06.

## Added since (spikes 03 to 05)

| | Ours, 2026-12-04 |
| --- | --- |
| Tokens per method | about 8 k (eval runs 11 and 12), from about 24 k: `lunit_test_method_skeleton`, `lunit_terminals`, `lunit_spec_from_aixml`, `lunit_write_test_methods` / `lunit_add_test_methods` (many methods in one call) |
| Code changes | `lunit_find_affected` lists the test methods and mocks a change broke; `lmock_update_mock` regenerates a mock in place; `lunit_spec_from_aixml` rebuilds a broken method's spec from the method's exported AIXML, so a repair does not start from nothing |
| Parameters | `lunit_add_parameter`, `lunit_rename_parameter`, `lunit_remove_parameter` change `Parameters.ctl` and keep the cases |
| Removing | `lunit_remove_test_method`, `lunit_remove_test_case`, `lunit_remove_test_class` |
| Dependency injection | `lunit_propose_injection` (read-only) lists where an effect could be injected (constructor, setter, VI input); the user chooses |
| Test choice | test behaviour, not data: no tests that only check a constant literal value unless the user asks |

## What we have that they do not

Expected values with a named source; no I/O with a side-effect check and a
DI rule; LMock, with mock update after an interface change; parameterized
tests with cases kept in `Parameters.vi` and field changes that keep the
cases; repair of tests after the code changed; project edits without text
tools; no LabVIEW restart; any MCP client and any model, not a Claude Code
subagent; about a third of the text to read. Their route was measured on
accessor round trips of new classes; ours on driver classes of existing
projects.
