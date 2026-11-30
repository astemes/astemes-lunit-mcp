# Remove a test class

Spike 04, WP 5. `lunit_remove_test_class(project, test_class)`. Carried
since spike 02: an agent that starts a class again, or a run that stops
half way, leaves classes that only a hand task could remove.

## Tool

`lunit_remove_test_class(project, test_class)`.

**Checks before anything is written** (all in Python, from the files):

- `test_class` is a `.lvclass` that inherits from `Test Case.lvclass` or
  `Parameterized Test Case.lvclass` (through any project classes). Code
  under test, mocks and other classes are refused.
- The class is listed in the project under My Computer; its virtual folder
  is read from the `.lvproj`.
- No other class in the project inherits from it.
- The server runs in that project.

**Then:**

1. `Remove Item From Project.vi` (command `remove_item`) removes the class from
   the project and saves the project.
2. Python deletes the files: the class folder when it holds only this
   class (the layout `lunit_create_test` makes, `<folder>/<Class>/`),
   otherwise the `.lvclass` and its member files only. A folder that holds
   another `.lvclass`, `.lvlib` or `.lvproj` is never deleted.

**Answer:** the removed class, its project folder, and the deleted files or
folder.

## `Remove Item From Project.vi`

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

An item that is not in the folder gives an invalid reference, and Delete
answers with an error; nothing is saved then.

## Status (2026-11-30)

- `Remove Item From Project.vi` is generated (pane per NI's style guide).
  The first name, `Remove Project Item.vi`, was burned in LabVIEW's memory
  by a failed convert (1051) and is not used.
- The `remove_item` case is in `LUnit MCP Server.xml` (version 0.6), but
  `LUnit MCP Server.vi` is **not regenerated yet**: every convert with a
  Call to a scripting VI answered error 53 in this LabVIEW session, even
  with the callees opened loose (a one-Call probe too). Until it is, the
  tool's checks run and the call answers with an unknown-command error, and
  nothing is deleted. Next: restart LabVIEW, open the callees, convert.
- Python checks measured offline (tests/test_impact.py) and on a copy of
  the Serial Driver example (`Driver.lvclass` refused).

## Known limits

- The class can stay in LabVIEW's memory until the project is closed.
  Creating a class with the same name again in the same session may need a
  LabVIEW restart (error 1357 or 1051).
