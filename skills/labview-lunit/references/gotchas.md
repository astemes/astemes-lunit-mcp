# Gotchas

Measured on LabVIEW 2026 with labview-mcp 1.8.5; provider-specific ones are
in [codegen-providers.md](codegen-providers.md).

| Symptom | Cause and fix |
| --- | --- |
| `lunit_add_test_method(s)` says BROKEN | The report lists each broken wire as `source -> sinks` (terminal names). Fix the spec value or reference that feeds that terminal, remove the method and write it again. When no wire is broken, the report lists the broken VIs in memory with LabVIEW's reason: a callee that is broken itself is a question for the user, and a missing one was not open when the method was converted (open the callees the write step listed and convert again). For hand-written AIXML, compare each `Call` with the callee's terminal names and types. Common: a class wire into a non-class terminal, a missing required input, a polymorphic VI without `instance` and `adapt="true"`. |
| It retyped fewer than 2 terminals | The class terminals must be named exactly `Test Case In` and `Test Case Out`. Keep the skeleton's names. |
| It warns that the native error out was not placed | The test method's error indicator must be named exactly `error out` (one of them). `lunit_add_test_method` replaces it with LabVIEW's native error out. Keep the skeleton's name. |
| The new method does not show up in the run | The name must start with `Test`; it must be a class member (`lunit_add_test_method` does that). |
| A tool says "the server runs in <project>" | The lunit server serves one project at a time. `lunit_stop_server`, then go on. |
| A tool seems to hang | LabVIEW may show a dialog (an error inside a library VI with automatic error handling). Ask the user to look at the LabVIEW screen and close it, and log it in the field log. |
| `lmock_create_mock` refuses an existing folder | The mock's folder must not exist (LMock's generator stops with a dialog otherwise). Give another `mock_name` or `folder`. |
| Parameterized run names the cases `1.000000`, `2.000000` | The class was made without `lunit_create_test` (from the bare template): its `Build Parameters.vi` names each case by formatting the field `Input`. Keep `Input` (removing it breaks the class; the tool refuses) and give each case its row number there. Classes made by `lunit_create_test` have a `Scenario` field for the name. |
| A case shows up as a node with a child in the LUnit result tree | Its `Scenario` has a `:`. LUnit splits the name there. Use `,` or `-`; the case tools refuse `:`. |
| Generating a method again answers 1357 | Follow the generate-again steps in SKILL.md. For a negative check, use a temporary copy under a new name instead. |
| `Pass If Equal` fails on two clusters or arrays that print the same values | In hand-written AIXML: the actual value comes from a typedef, the expected constant is plain, and the types differ. `lunit_write_test_methods` converts the constant; use a spec. |
| A tool says a VI or typedef is private, protected or community scope | The test class may not call it, and LabVIEW would only show a broken VI. Test it through a public VI, or ask the user to change the scope. |
| Nothing runs, although the class under test is fine | One broken member of any loaded test class stops LUnit for the whole project. The answer lists the broken VIs: repair or remove those first. |
| `lmock_create_mock` refuses a class | LMock mocks interfaces only. Mock an interface that the class implements, or ask the user (subskills/dependencies.md). |
| The user cannot edit a VI that a test called (it shows as locked) | The server holds the tested VIs while it runs. It stops by itself after some idle minutes; `lunit_stop_server` does it now. |
| A port error at the start | Windows or another program holds the port. The message names it; the user sets `LUNIT_MCP_PORT`. |
| A removed method's file is back after Save All | The project was open in the IDE, so LabVIEW still had the VI. The remove tool says so; close and load the project before anything is saved. |
| `lunit_create_test` or the skeleton says "path too long" | Windows and LabVIEW stop at 259 characters, and the class needs room for its method names. Use a shorter class name (`<Short name> <Behaviour> Test`); the tools refuse before they write anything. |
| A derived AIXML still calls the old VI, or a target lost its `\3A` | A shell heredoc ate a backslash. Write scripts that derive AIXML with your file-writing tool, not inline in the shell, and check the targets before generating. |
| A boolean constant is false although you wrote `TRUE` | AIXML takes `true` and `false` in lower case only; other spellings become false silently. |
| Validation answers -2628 "missing required attribute 'outputs'" | Every `Control` and `Constant` needs `outputs`, even when nothing reads it. |
| Exporting a VI to AIXML answers error 7 | The target folder does not exist. Create it first. |
