# Gotchas

Measured on LabVIEW 2026 with labview-mcp 1.8.5; provider-specific ones are
in [codegen-providers.md](codegen-providers.md).

| Symptom | Cause and fix |
| --- | --- |
| `lunit_add_test_method(s)` says BROKEN | The report lists each broken wire as `source -> sinks` (terminal names). Fix the spec value or reference that feeds that terminal, remove the method and write it again. Only when the report says no wire is broken, open the callees the write step listed and convert again. For hand-written AIXML, compare each `Call` with the callee's terminal names and types. Common: a class wire into a non-class terminal, a missing required input, a polymorphic VI without `instance` and `adapt="true"`. |
| It retyped fewer than 2 terminals | The class terminals must be named exactly `Test Case In` and `Test Case Out`. Keep the skeleton's names. |
| The new method does not show up in the run | The name must start with `Test`; it must be a class member (`lunit_add_test_method` does that). |
| A tool says "the server runs in <project>" | The lunit server serves one project at a time. `lunit_stop_server`, then go on. |
| A tool seems to hang | LabVIEW may show a dialog (an error inside a library VI with automatic error handling). Ask the user to look at the LabVIEW screen and close it, and log it in the field log. |
| `lmock_create_mock` refuses an existing folder | The mock's folder must not exist (LMock's generator stops with a dialog otherwise). Give another `mock_name` or `folder`. |
| Parameterized run names the cases `1.000000`, `2.000000` | The class was made without `lunit_create_test` (from the bare template): its `Build Parameters.vi` names each case by formatting the field `Input`. Keep `Input` (removing it breaks the class; the tool refuses) and give each case its row number there. Classes made by `lunit_create_test` have a `Scenario` field for the name. |
| A case shows up as a node with a child in the LUnit result tree | Its `Scenario` has a `:`. LUnit splits the name there. Use `,` or `-`; the case tools refuse `:`. |
| Expected value does not match and you are sure of the source | Report a defect. Do not change the expected value. |
| You need to change production code to inject a dependency | Stop and ask the user (SKILL.md rule 2). |
| Generating a method again answers 1357 | See codegen-providers.md: remove the method, close and reload the project, generate. For a negative check, use a temporary copy under a new name instead. |
| `Pass If Equal` fails on two clusters that print the same values | The actual cluster comes from a typedef, the expected constant is a plain cluster: the types differ. Compare each field as a scalar (unbundle both). |
| `lunit_create_test` or the skeleton says "path too long" | Windows and LabVIEW stop at 259 characters, and the class needs room for its method names. Use a shorter class name (`<Short name> <Behaviour> Test`); the tools refuse before they write anything. |
| A derived AIXML still calls the old VI, or a target lost its `\3A` | A shell heredoc ate a backslash. Write scripts that derive AIXML with your file-writing tool, not inline in the shell, and check the targets before generating. |
| A boolean constant is false although you wrote `TRUE` | AIXML takes `true` and `false` in lower case only; other spellings become false silently. |
| Validation answers -2628 "missing required attribute 'outputs'" | Every `Control` and `Constant` needs `outputs`, even when nothing reads it. |
| Generate answers 1051 "already exists in memory" after a failed attempt | A failed validation or convert keeps that `_name` in memory until LabVIEW restarts. Generate under a new name, or ask for a restart. |
| Exporting a VI to AIXML answers error 7 | The target folder does not exist. Create it first. |
| `lunit_add_test_method` 56002 or `lunit_run_tests` 1003 after a workaround | Project VIs were loaded outside their project. Ask the user to restart LabVIEW; say so in the field log. |
