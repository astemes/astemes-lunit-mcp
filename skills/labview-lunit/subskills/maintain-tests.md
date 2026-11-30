# Maintain tests after the code changed

Read this when the code under test changed (a VI renamed, an input added,
a method added to an interface) and tests broke or may have broken.

## Order

1. **Find what the change reaches.** One call:
   `lunit_find_affected(project, changed=[...])`. Give every changed `.vi`
   and `.lvclass`. For a renamed or deleted VI give its **old** path. The
   answer lists:
   - mocks to regenerate, first;
   - other classes that inherit the changed class (check their overrides);
   - each affected test method, with the call path to the change.
     `(missing)` means LabVIEW cannot find that subVI any more.
2. **Mocks first.** A mock that lags its interface breaks every test that
   uses it. Regenerate it before you touch a test. (`lmock_update_mock` is
   not built yet: ask the user.)
3. **Run the affected classes** with `lunit_run_tests`. Repair only what
   fails or is broken. A method that the change reaches and that still
   passes stays as it is.
4. **Repair a method.** Export it with the provider's export, get its spec
   with `lunit_spec_from_aixml`, change only what the code change needs,
   then remove it (`lunit_remove_test_method`) and write it again
   (`lunit_write_test_methods`). If the answer is "not expressible", edit
   the exported AIXML instead (hand-written-aixml.md).
   Keep the method's name, its Description and its expected values: the
   change in the code does not change the specification, unless the user
   says that the behaviour changed on purpose.
5. **Parameterized classes.**
   - **Renamed input:** the test still runs (LabVIEW wires by connector
     pane). Rename the field to match with `lunit_rename_parameter`: the
     cases keep their values and the methods' Unbundle By Name follow.
   - **New input that the cases must vary** (the spec gives it different
     values per case): a field, `lunit_add_parameter`, then each case's
     value from the specification with `lunit_update_test_case`, never
     from running the code. Then repair the methods that call the VI: the
     spec from `lunit_spec_from_aixml`, add `"<input>": "@<Field>"`, write
     it again.
   - **New input with one value for every case:** no field; a constant in
     the method's spec, labelled with its source.
   - Ask the user only when the specification gives no value for a case.
6. **Run again** until the classes are green.

## Do not

- Do not rewrite a test the change did not reach.
- Do not change an expected value to make a test pass. A failing assertion
  after a change is a question for the user: did the behaviour change on
  purpose?
- Do not remove a test class to start again unless the user agrees; then
  `lunit_remove_test_class`.
