# Our LUnit skill and the Zühlke LUnit agent

`skills/labview-lunit/` with the lunit MCP server, compared with the
`labview-lunit-unit-test` agent in labview-mcp 1.8.5
(`agents/labview-lunit-unit-test.md`, its evidence file
`docs/labview-lunit-testing.md` and the templates in
`scripts/templates/lunit/`). The Zühlke column is as of that version.

## Form and size

| | Ours | Zühlke |
| --- | --- | --- |
| Form | a skill (SKILL.md, subskills and references read when needed), any MCP client | a Claude Code subagent definition (frontmatter with a tool list), Claude only |
| Size an agent reads | SKILL.md about 11 kB; about 47 kB with every subskill and reference | the agent 31 kB, plus the evidence file (85 kB) it must read first |
| Tools | the lunit MCP server plus the provider for AIXML conversion | labview-mcp's own `lvai_lunit_*` tools plus generic VI tools |
| Default framework | LUnit | Caraya; LUnit only when the user asks for it by name |

## What a test is

| | Ours | Zühlke |
| --- | --- | --- |
| Expected values | from a spec, physics or a standard, named in the Description; characterization only when asked | "from the code and what the user said"; for accessors, distinct values that are not type defaults (round trips) |
| Choice of tests | test-driven: a candidate that the code for the earlier tests already passes is omitted | per accessor: round trip, defaults, independence |
| I/O and hardware | forbidden; `lunit_check_side_effects` first; mock behind a seam, else ask the user and propose an injection | not addressed; the agent runs the code under test, so its side effects happen |
| Mocks | LMock: create, and update after an interface change; a test checks either the calls (Verify) or the handling of a reply | none |
| Parameterized tests | yes; cases live in `Parameters.vi`, edited with tools; `Scenario` names; field changes keep the cases | none |
| Assertions | one behaviour per method, usually one assertion; `Pass If Equal`, `Pass If Specific Error`, `Verify.vi` | `Pass If Equal`, `Pass If` |
| Explanation | the assertion's Description, written for the run report; no free labels | free labels allowed, under 45 characters; Descriptions say "what the assertion would catch" |
| Negative check | a wrong expected value, or a temporary copy of a mock test; for new code the red run | swap an accessor socket to the wrong field |

## How the VI gets built

| | Ours | Zühlke |
| --- | --- | --- |
| Test class | `lunit_create_test`: no LabVIEW restart, added in the project's test folder | `lvai_create_class`, then a LabVIEW restart (error 1562) before members |
| Method body | a short JSON spec per method; the server writes the AIXML (about 8 k tokens per method) | hand-written AIXML from templates |
| Calling the code under test | a direct `Call` with the project and callees loaded; no stubs | placeholder sockets plus `lvai_swap_subvis` |
| Finish methods | `lunit_add_test_methods`: retype, native error out, member, save, icon, panel tidy, run; many methods per call | `lvai_lunit_add_test_method`: convert without validating, pane 4815, retype, member; many methods per call |
| Project file | tools add entries through VI Server | entries written by hand while the project is closed (text edit) |
| Run | `lunit_run_tests`: counts and only the failures, with Descriptions | `lvai_run_lunit_tests`: counts and one entry per case |

## Keeping tests alive

Ours: `lunit_find_affected` lists the test methods and mocks a change
reaches; `lmock_update_mock` regenerates a mock in place;
`lunit_spec_from_aixml` rebuilds a broken method's spec from its exported
AIXML; `lunit_remove_test_method`, `lunit_remove_test_case` and
`lunit_remove_test_class` clean up. Zühlke: none of these.

## Worth taking from them

Scaffolding from a class's accessors, as a start for coverage gaps
([roadmap.md](roadmap.md)).
