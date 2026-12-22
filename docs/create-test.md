# Test classes: create and remove

## Create a test class

`lunit_create_test(project, class_name, folder, parameterized, fields,
project_folder)` makes a new test class from LUnit's own template in
`<folder>/<class_name>/` and adds it to the project.

- `parameterized=True` (default): the LUnit Parameterized add-on's template
  (`Parameterized Test Case`). `fields` sets the parameter fields.
- `parameterized=False`: LUnit's plain template (`Test Case`), for tests that
  need no table of cases, for example tests with an LMock mock.

### Checks before anything is written

- `project` is a `.lvproj`; the class name is a valid file name;
  `<folder>\<class_name>\` does not exist or holds no file (empty folders in
  it are removed); the server is not
  running in another project; `fields` only with `parameterized`; each field
  is valid, as for `lunit_add_parameter`, and the new class may use its
  typedef; the project folder has no empty names.
- `<folder>\<class_name>\` leaves at least 70 of the 259 characters Windows
  and LabVIEW allow, for the method file names. The skeleton refuses a
  method path over 259 characters.

**Default project folder:** the virtual folder that holds most of the
project's test classes (classes whose parent is `Test Case.lvclass` or
`Parameterized Test Case.lvclass`, read from the `.lvproj` and `.lvclass`
XML), else `Tests`.

### Steps

1. `create_test` → `Create Test Class.vi`.
2. Parameterized only:
   1. `edit_field` adds a string field `Scenario`.
   2. `name_by` → `Name Scenarios By Field.vi` points `Build Parameters.vi`
      at `Scenario` and saves it.
   3. `edit_field` for each field in `fields`; the template's `Input` and
      `Output` are removed if `fields` does not list them.
   4. `remove_labels` → `Remove Free Labels.vi` on `Parameters.vi`: deletes
      the template's explanatory free label and saves the VI.
   5. `save_changed`, reload, `save_changed` again for the report
      ([parameter-tools.md](parameter-tools.md#field-tools)).

**Result:** the class path, the project folder, the fields (parameterized)
and the next step.

**On an error in any step** the half-made class is taken out of the project
and its folder is deleted, so the call can be repeated.

The `.lvproj` changes beyond the new item: LabVIEW 2026 adds
`NI.LV.All.SaveVersion` and saves `Dependencies` empty when the project was
opened by VI Server without loading its members. LabVIEW fills the
dependencies again on the next open in the IDE.

### Scenario names

The template names each case by formatting its `Input` field, so a test
without a numeric first field would name every case `0.000000`. A class
made by `lunit_create_test` stays shape A, and its first field `Scenario`
is the name: `Format Into String` passes a string through, so
`Build Parameters.vi` keeps its own diagram and only its unbundled field
changes. The agent writes the name in each case. `lunit_remove_parameter`
refuses to remove `Scenario` (or `Input`, in a class without `Scenario`).

### `Create Test Class.vi`

What **Tools » LUnit » New Test...** and **New Parameterized Test...** do,
without the dialogs, then tidied.

Inputs: `Project Path`, `Folder` (the class folder), `Class Name` (without
`.lvclass`), `Plain?`, `Project Folder`, `error in`.
Outputs: `Class Path`, `error out`.

1. `Project:Open` and `{LV.Project} Save`, before anything is written. A
   project that LabVIEW cannot save (error 1019: it holds a new VI that was
   never saved) stops the VI here.
2. Parameterized only: `Create Folder` `<Folder>\Private` (the template keeps
   `Build Parameters.vi` there).
3. `LVClass.Open` the template in `<vi.lib>\..\resource\Astemes\LUnit\Templates\`:
   `Test Case\Template Test Case.lvclass` or
   `Parameterized Test Case\Template Parameterized Test Case.lvclass`.
4. `Save a Copy` (Path = `Folder`, New Name = `<Class Name>.lvclass`).
5. `Remove Template Methods.vi`: the template's test method templates
   (`Test Dynamic Test Method.vit`, `Test Static Test Method.vit`) are
   deleted from the class and from the disk.
6. `Find Project Folder.vi` (`Project Folder`), `AddItem` (Type `LVClass`) on
   that folder item, `{LV.Project} Save`.
7. Close every reference.

The add-on's own **New Parameterized Test...** VI
(`<LabVIEW>\project\LUnit\New Parameterized Test Case.vi`) opens a file
dialog, so it cannot be called; `Create Test Class.vi` repeats its steps.

### `Remove Template Methods.vi`

`Get All Descendents` (Type `VI`) of the class; for each item whose name ends
in `.vit`: `{LV.ProjectItem} Delete`. Then `Save` on the class, and `Delete`
of each file. Report: one removed name per line.

### `Find Project Folder.vi`

The project item of a virtual folder under My Computer, given as names
separated by `/` (`Tests/Unit`). Each level is looked up in `Owned Items[]`
by `Name`, and created with `AddItem` (Type `Folder`) if it is missing. An
empty folder gives My Computer.

### `Name Scenarios By Field.vi`

Finds the `Unbundle By Name` in `Build Parameters.vi` with LabVIEW's
`TRef Traverse for References.vi` (class `NamedUnbundler`), because
`{LV.Diagram} All Objects[]` lists only the top level and the node is in a
For Loop, and writes `{LV.NamedUnbundler} Element Names[]`.

### `Remove Free Labels.vi`

Deletes the objects of class `Text` on a VI's block diagram, nothing else,
and saves the VI. Report: one line per free label, deleted or kept.

## Remove a test class

`lunit_remove_test_class(project, test_class)` removes a class that was
started again, or left empty by a run that stopped.

**Checks before anything is written** (in Python, from the files):

- `test_class` is a `.lvclass` that inherits from `Test Case.lvclass` or
  `Parameterized Test Case.lvclass` (through any project classes). Code
  under test, mocks and other classes are refused.
- The class is listed in the project under My Computer; its virtual folder
  is read from the `.lvproj`.
- No other class in the project inherits from it.
- The server runs in that project.

**Then:**

1. `remove_item` → `Remove Item From Project.vi` removes the class from the
   project and saves the project.
2. Python deletes the files: the class folder when it holds only this class
   (the layout `lunit_create_test` makes), otherwise the `.lvclass` and its
   member files only. A folder that holds another `.lvclass`, `.lvlib` or
   `.lvproj` is never deleted.
3. The server's project is reloaded, so that LabVIEW drops the class.

**Answer:** the removed class, its project folder, and the deleted files or
folder.

### `Remove Item From Project.vi`

Inputs: `Project Path`, `Folder` (the virtual folder, names joined by `/`,
empty for My Computer), `Item Path`, `error in`. Outputs: `Report` (the item
name), `error out`.

1. `Project:Open` (this application instance), then down the folder names
   from My Computer: `Owned Items[]`, `Name`, `Search 1D Array`, `Index
   Array` (inline; `Find Project Folder.vi` would create a missing folder).
2. `Owned Items[]` of the folder, their `Path`, `Search 1D Array` for
   `Item Path`, `Index Array`.
3. `{LV.ProjectItem} Delete` (removes the item from the project; the files
   stay), `{LV.Project} Save`, close the references.

An item that is not in the folder gives an invalid reference, Delete
answers with an error, and nothing is saved.

### Known limit

While the project is also open in the IDE, the class stays in LabVIEW's
memory until that project is closed. Creating a class with the same name
before that answers error 1357 or 1051.
