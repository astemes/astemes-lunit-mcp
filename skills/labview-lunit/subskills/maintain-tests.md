# Maintain tests after the code changed

Read this when the code under test changed (a VI renamed, an input added,
a method added to an interface) and tests broke or may have broken.

## Order

1. **Find what the change reaches.** One call:
   `lunit_find_affected(project, changed=[...])`. Give every changed `.vi`
   and `.lvclass`. For a renamed or deleted VI give its **old** path. The
   answer lists:
   - mocks to regenerate, first;
   - other classes that inherit the changed class, with the methods they
     do not override. A method added to an interface breaks every class
     that must override it, and every test that loads that class, with no
     broken wire in the test. Adding those overrides is a change to the
     code under test: ask the user, do not write it as part of the tests;
   - each affected test method, with the call path to the change.
     `(missing)` means LabVIEW cannot find that subVI any more.
2. **Mocks first.** A mock that lags its interface breaks every test that
   uses it. Regenerate it with `lmock_update_mock(project, mock)` before you
   touch a test: it gets an override and a `When <method>` VI for each
   method the interface has now, and keeps its project folder. Tests that
   set expectations on a removed method are repaired in step 4.
3. **Run the affected classes** with `lunit_run_tests`. Repair only what
   fails or is broken. When tests are BROKEN, the answer also lists the
   classes that do not override a method of what they inherit: if one is
   listed, that is the cause, and the fix is in the code (step 1). A method
   that the change reaches and that still passes stays as it is.
4. **Repair a method.** Export it with the provider's export, get its spec
   with `lunit_spec_from_aixml`, change only what the code change needs,
   and write it with `lunit_write_test_methods`. Only when that answer is
   good, remove the old method (`lunit_remove_test_method`) and convert and
   add the new one: a refused write then leaves the class as it was. If the
   answer is "not expressible", edit the exported AIXML instead
   (hand-written-aixml.md).
   Keep the method's name, its Description and its expected values: the
   change in the code does not change the specification, unless the user
   says that the behaviour changed on purpose. An old method with no
   assertion Description gets one that names the source of its expected
   value (the write refuses an empty one); say so in your report.
   **A renamed or moved VI:** `lunit_spec_from_aixml` reports the old path
   as not found and lists the VIs of the same class with the same terminals.
   Point the call at the new VI; `lunit_find_affected` with the old path
   names every method to repair.
   **A changed expected value** is never part of a repair. If the new
   specification itself gives a different value (for example a new
   rounding), change it, name the sentence of the spec it comes from, and
   list it under questions in your report.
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
   - When the specification gives no value for a case, do not invent one:
     list it under questions in the report.
6. **Run again** until the classes are green.

## Do not

- Do not rewrite a test the change did not reach.
- Do not change an expected value to make a test pass. A failing assertion
  after a change is a question for the user: did the behaviour change on
  purpose?
- Do not remove a test class to start again unless the user agrees; then
  `lunit_remove_test_class`.
