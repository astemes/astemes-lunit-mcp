# Creating a parameterized test

`lunit_create_parameterized_test(project, class_name, folder, fields)` makes
a new test class from the add-on's template in `<folder>/<class_name>/` and adds
it to the project. Measured on a copy of fixture A, 2026-11-28: created with a
DBL, an enum and a typedef field, then a case added and listed (about 5 s).
A case must give every field; `Write Parameters.vi` refuses a missing one.

## `Create Parameterized Test.vi`

It does what the **Tools » LUnit » New Parameterized Test...** menu VI does,
without the file dialog.

Inputs:

- `Project Path`: an open `.lvproj` in this application instance
- `Folder`: the folder the class goes into
- `Class Name`: without `.lvclass`
- `error in`

Outputs: `Class Path`, `error out`.

Steps, as in the menu VI:

1. `Create Folder` `<Folder>\Private`.
2. `LVClass.Open` `<vi.lib>\..\resource\Astemes\LUnit\Templates\Parameterized Test Case\Template Parameterized Test Case.lvclass`.
3. `Save a Copy` (Path = `Folder`, New Name = `<Class Name>.lvclass`). This
   gives `New Lib Path`.
4. `Project:Open` `Project Path`. For a project that is already open, this
   returns that project. Then `My Computer` → `AddFile` (`New Lib Path`) and
   `{LV.Project}` `Save`.
5. Close every reference.

The add-on should get this core as its own VI and call it from the menu VI.
That is a hand task in the add-on repo. Until then, this library keeps its
own copy of the five steps.

## The tool (Python)

**Checks before anything is written:**

- `project` is a `.lvproj`.
- `class_name` is a valid file name.
- `<folder>\<class_name>\` does not exist or is empty.
- The server is not running in another project.
- Each field in `fields` is valid, as for `lunit_add_parameter`.

**Steps:**

1. `create_test`.
2. `edit_field` for each new field, then remove the template's `Output`
   field if `fields` were given and do not list it.
3. `save_changed`, reload the project, and `save_changed` again for the
   report, as in docs/parameter-tools.md. There are no cases yet, so none
   are written, and the edits need only one reload.

The template has shape A, with fields `Input` (DBL) and `Output` (DBL).
Its `Build Parameters.vi` names each scenario by formatting `Input`, so
`Input` is kept. The agent can rename it with `lunit_rename_parameter`, and
the result says whether anything broke.

**Result:** the class path, the field list, and the hand tasks. The template
has no test method, so one has to be added in the IDE from
`Test Method Template.vit`.
