# Creating a test class

`lunit_create_test(project, class_name, folder, parameterized, fields,
project_folder)` makes a new test class from LUnit's own template in
`<folder>/<class_name>/` and adds it to the project.

- `parameterized=True` (default): the LUnit Parameterized add-on's template
  (`Parameterized Test Case`). `fields` then sets the parameter fields.
- `parameterized=False`: LUnit's plain template (`Test Case`), for tests that
  need no table of cases, for example tests with an LMock mock.

Spike 02, WP 4 (2026-11-29) replaced `Create Parameterized Test.vi` and the
tool `lunit_create_parameterized_test` with this one.

## `Create Test Class.vi`

It does what **Tools » LUnit » New Test...** and **New Parameterized
Test...** do, without the dialogs, and then tidies the result.

Inputs: `Project Path`, `Folder` (the class folder), `Class Name` (without
`.lvclass`), `Plain?`, `Project Folder`, `error in`.
Outputs: `Class Path`, `error out`.

1. Parameterized only: `Create Folder` `<Folder>\Private` (the template keeps
   `Build Parameters.vi` there).
2. `LVClass.Open` the template in `<vi.lib>\..\resource\Astemes\LUnit\Templates\`:
   `Test Case\Template Test Case.lvclass` or
   `Parameterized Test Case\Template Parameterized Test Case.lvclass`.
3. `Save a Copy` (Path = `Folder`, New Name = `<Class Name>.lvclass`).
4. `Remove Template Methods.vi` on the new class: the template's test method
   templates (`Test Dynamic Test Method.vit`, `Test Static Test Method.vit`)
   are deleted from the class and from the disk (Anton, spike 02).
5. `Project:Open`, `Find Project Folder.vi` (`Project Folder`), `AddItem`
   (Type `LVClass`) on that folder item, `{LV.Project} Save`.
6. Close every reference.

### `Remove Template Methods.vi`

`Get All Descendents` (Type `VI`) of the class; for each item whose name ends
in `.vit`: `{LV.ProjectItem} Delete`. Then `Save` on the class, and `Delete`
of each file. Report: one removed name per line. Measured 2026-11-29 on a
copy of LMock's Serial Driver example: both `.vit` removed from the class XML
and the folder.

### `Find Project Folder.vi`

The project item of a virtual folder under My Computer, given as names
separated by `/` (`Tests/Unit`). Each level is looked up in `Owned Items[]`
by `Name`, and created with `AddItem` (Type `Folder`) if it is missing. An
empty folder gives My Computer.

## The tool (Python)

**Checks before anything is written:** `project` is a `.lvproj`; the class
name is a valid file name; `<folder>\<class_name>\` does not exist or is
empty; the server is not running in another project; `fields` only with
`parameterized`; each field is valid, as for `lunit_add_parameter`; the
project folder has no empty names. `<folder>\<class_name>\` leaves at least 70 of the
259 characters Windows and LabVIEW allow for method file names (eval run 8
made a 266-character class path; the skeleton could not read it). The
skeleton refuses a method path over 259 characters.

**Default project folder:** the virtual folder that holds most of the
project's test classes (classes whose parent is `Test Case.lvclass` or
`Parameterized Test Case.lvclass`, read from the `.lvproj` and `.lvclass`
XML), else `Tests`.

**Steps (parameterized):** `create_test`; `edit_field` adds a string field
`Scenario`; `name_by` (`Name Scenarios By Field.vi`) sets the
`Unbundle By Name` in `Build Parameters.vi` from `Input` to `Scenario` and
saves that VI; `edit_field` for each new field; remove the template's
`Input` and `Output` if `fields` were given and do not list them;
`remove_labels` (`Remove Free Labels.vi`) on `Parameters.vi`, which deletes
the template's explanatory free label (objects of class `Text` on the block
diagram, nothing else) and saves the VI; then `save_changed`, reload, `save_changed` again for the report (see
parameter-tools.md).

**Scenario names.** The template (shape A, `Input` and `Output`, DBL) names
each case by formatting `Input`, so every case of a test without a numeric
first field was named `0.000000` (field log, 2026-11-28; gate run 1). The
class stays shape A, the case cluster is `Parameters.ctl`, and its first
field is the name: `Format Into String` passes a string through, so
`Build Parameters.vi` keeps its own diagram and only its unbundled field
changes. The agent writes the name in each case. The skeleton does not
unbundle `Scenario`; `lunit_remove_parameter` refuses to remove it (or
`Input`, in a class without `Scenario`).

`Name Scenarios By Field.vi` finds the node with LabVIEW's
`TRef Traverse for References.vi` (class `NamedUnbundler`), because
`{LV.Diagram} All Objects[]` lists only the top level and the node is in a
For Loop. `{LV.NamedUnbundler} Element Names[]` is writable.

**Result:** the class path, the project folder, the fields (parameterized)
and the next step, `lunit_test_method_skeleton`.

## Measured (2026-11-29)

- Parameterized class with `Reply` and `Expected (V)` in a copy of the
  Serial Driver example: two cases named "Positive reply, spec example"
  and "Negative reply, spec example"; a probe method failing one case was
  reported as `#1 'Negative reply, spec example'`.

- Plain class into `Tests` of a copy of the Temperature Converter fixture and
  of LMock's Serial Driver example: no `.vit` left, class in the right
  virtual folder. In the Serial Driver copy a test method built on it with a
  generated mock ran and passed, next to the seven human tests.
- The `.lvproj` changes beyond the new item: LabVIEW 2026 adds
  `NI.LV.All.SaveVersion` and saves `Dependencies` empty when the project
  was opened by VI Server without loading its members. LabVIEW fills the
  dependencies again on the next open in the IDE. Not byte-identical, but
  harmless.
