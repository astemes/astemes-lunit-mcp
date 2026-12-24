# MCP tools

Every tool the `lunit` server offers, grouped by task, with the page that
describes how it works. How the server is built: [server.md](server.md). How
an agent uses the tools: the skill, `skills/labview-lunit/SKILL.md`.

## Rules for every tool

- Check the input against the files and the target's own types first, and
  write nothing on any error. Cases are validated by writing them in memory,
  reading them back and comparing (`Write Parameters.vi`).
- Refuse when the server runs in another project than the call's.
- Refuse to write to a VI or control with unsaved changes.
- Refuse a VI, class or typedef that the test class may not use (private,
  protected, community without a friend).
- Return the resulting state after every write, short: a one-line summary,
  the changed case, or the lines that matter.
- Paths are absolute: `.lvproj`, `.lvlib`, `.lvclass` or `.vi`.

## Server

| Tool | Does |
| --- | --- |
| `lunit_start_server(project)` | Starts the server VI in a project through LabVIEWCLI, and LabVIEW if needed ([server.md](server.md)) |
| `lunit_stop_server()` | Stops it |
| `lunit_ping()` | Checks that the server VI runs, and in which project |
| `lunit_setup_check()` | Read-only: LabVIEW, VI Server, VI Scripting, VIPM CLI, and the installed versions of LUnit, the Parameterized Test add-on, LMock and JSONtext against the newest; ends with a plan ([install.md](install.md#setup-check)) |
| `lunit_setup_install(confirm)` | Carries out that plan with the VIPM CLI, only after the user's yes |

## Test classes

| Tool | Does |
| --- | --- |
| `lunit_create_test(project, class_name, folder, parameterized, fields, project_folder)` | New plain or parameterized test class from LUnit's template, without the `.vit` templates, added to a project folder ([create-test.md](create-test.md)) |
| `lunit_remove_test_class(project, test_class)` | Removes a test class from the project and deletes its files ([create-test.md](create-test.md#remove-a-test-class)) |
| `lunit_list_parameterized_tests(project, count_cases)` | Parameterized test classes in a project: methods, cases, editable or computed |

## Test methods

| Tool | Does |
| --- | --- |
| `lunit_terminals(vi)` | A VI's connector pane, one line per terminal: direction, label (`*` required), AIXML type or class, typedef ([method-spec.md](method-spec.md)) |
| `lunit_write_test_methods(test_class, specs)` | Whole AIXML of one or more test methods, or of a class's Setup and Teardown, from short JSON specs; nothing written if one is wrong ([method-spec.md](method-spec.md)) |
| `lunit_test_method_skeleton(test_class, method_name, description, assertion)` | The AIXML start of a method for hand-written bodies ([test-methods.md](test-methods.md)) |
| `lunit_add_test_methods(test_class, vi_paths, run)` | Finishes generated methods and private helper VIs (class terminals, native error out, membership, icon, panel) and runs the class ([test-methods.md](test-methods.md)) |
| `lunit_add_test_method(test_class, vi_path, icon_text)` | The same for one VI |
| `lunit_remove_test_method(test_class, method)` | Removes a test method or private helper, or a list of them, from the class and deletes the files |
| `lunit_spec_from_aixml(aixml)` | The method spec back from a method's exported AIXML, to repair it ([method-spec.md](method-spec.md#spec-from-aixml)) |

## Test cases and fields (parameterized)

All in [parameter-tools.md](parameter-tools.md).

| Tool | Does |
| --- | --- |
| `lunit_describe_parameters(test_class)` | Fields: name, type, enum items, shape |
| `lunit_get_test_cases(test_class)` | One line per case: `#i "name": field=value, ...`, the name as LUnit shows it, repeats marked |
| `lunit_add_test_case(test_class, case, insert_at)` | Adds a flat case (`{"Scenario": .., "<field>": ..}`) |
| `lunit_update_test_case(test_class, index, fields)` | Changes named fields of one case, of a list of cases or of `"all"` |
| `lunit_remove_test_case(test_class, index)` | Removes one case |
| `lunit_set_test_cases(test_class, cases)` | Replaces all cases |
| `lunit_set_case_source(test_class, vi, output)` | `Parameters.vi` calls a VI that makes the cases when the test runs, in place of an empty constant ([parameter-tools.md](parameter-tools.md#cases-computed-at-run-time)) |
| `lunit_add_parameter(test_class, label, type, default, items)` | Adds a field to `Parameters.ctl` (basic type, enum, `.ctl` typedef, `like:<field>`); cases keep their values, the new field gets a default |
| `lunit_remove_parameter(test_class, label)` | Removes a field from `Parameters.ctl` and every case; lists the member VIs it breaks |
| `lunit_rename_parameter(test_class, old_label, new_label)` | Renames a field; values kept |

## Mocks and dependencies

| Tool | Does |
| --- | --- |
| `lunit_check_side_effects(vi, limit)` | The side effects a VI under test reaches, and the seams where a mock can go ([side-effects.md](side-effects.md)) |
| `lunit_propose_injection(project, vi, limit)` | Read-only proposal for an interface, where to inject it and its default implementation ([side-effects.md](side-effects.md#propose-an-injection)) |
| `lmock_create_mock(project, interface, mock_name, folder, project_folder)` | LMock mock of an interface, added to the project ([mocks.md](mocks.md)) |
| `lmock_update_mock(project, mock)` | Regenerates a mock after its interface changed, in place ([mocks.md](mocks.md)) |

## Runs and changes

| Tool | Does |
| --- | --- |
| `lunit_run_tests(target)` | Runs a `.lvproj`, `.lvlib` or `.lvclass`; counts, then one block per failed case ([server.md](server.md#run-results)) |
| `lunit_find_affected(project, changed, transitive)` | The mocks to regenerate, the child classes and the test methods a change reaches, with the call path ([impact.md](impact.md)) |
| `lunit_find_gaps(project, target)` | The public VIs no test reaches, those that only run below other code and those a test calls, with facts for ranking ([coverage-gaps.md](coverage-gaps.md)) |
