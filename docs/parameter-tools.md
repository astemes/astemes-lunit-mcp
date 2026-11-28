# Parameter tools: add, remove, rename a field

`lunit_add_parameter`, `lunit_remove_parameter` and `lunit_rename_parameter`
change the top-level fields of a test's `Parameters.ctl` and keep every case.
Measured end to end on a copy of fixture A, 2026-11-28: three adds (DBL, enum,
typedef), a rename and two removes, then `lunit_run_tests`, all in one MCP
session. Each edit takes about 4 s, most of it the project reload.

## Steps

The Python server (`server/src/lunit_mcp/server.py`, `params.py`) does:

1. **Check everything before touching anything** (`params.py`). It checks the
   label (not empty, no dots, tabs or line breaks), whether the field exists
   or is a duplicate, the type, the enum items and the default against the
   type. Only top-level fields of the parameters cluster can be edited. In
   shape B, `Scenario` is not a parameter. The last field cannot be removed.
   A field edit also needs a project to reload (step 4), so a server not
   started by this MCP server is refused here too.
   Then `unsaved` → `Unsaved VIs.vi` on `Parameters.ctl` and the member VIs:
   if any has unsaved changes, refuse. A field edit saves the members and
   may revert the control, which would take someone else's edits with it.
   (The refusal path is not measured yet: it needs a VI edited in the IDE.)
2. **Read the cases** (remove and rename only).
3. **`edit_field`** → `Edit Parameters Field.vi` changes `Parameters.ctl` and
   saves it. On any error it reverts the control and saves nothing.
4. **`save_changed`** → `Save Changed VIs.vi`, then **reload the project**:
   stop the server VI, which closes its project, and start it again.
5. **Write the cases**: read them, then remap them by label. Add: the new
   field gets the default value (for a typedef or `like:` field, the default
   LabVIEW gave it). Remove and rename: from the cases read in step 2. Then
   write them with `Write Parameters.vi`, which validates them as always.
6. **`save_changed`** again, and report the fields, the VIs saved, and the
   member VIs that are now broken (for example, a test method that unbundles
   a removed field).

If step 5 fails, the control is already changed. The error says so and
points to `lunit_set_test_cases`.

## `Edit Parameters Field.vi`

Inputs:

- `Test Class Path`
- `Operation`: Add, Remove or Rename
- `Field`
- `Argument`
- `Enum Items`

It opens `<class dir>/Parameters.ctl` through VI Server and finds the
parameters cluster. This is the control's only cluster in shape A, or its
first control. Then it finds `Field` by label.

- **Add.** The VI duplicates a source control into the cluster below the
  last field (`Move` with duplicate), then labels it `Field`. The
  `Argument` names the source:
  - `carrier:<T>` is an element of `Field Types.ctl` (DBL, SGL, I8 … U64,
    bool, string, path, enum). For an enum, `Strings []` is set to
    `Enum Items`.
  - `field:<label>` is an existing field (`like:` in the tool).
  - `typedef:<path>` is the carrier DBL, then `Replace` with the `.ctl`.
    The typedef link is kept.
- **Remove.** `Delete`.
- **Rename.** Write `Label.Text` = `Argument`.

On success it saves the control (`Save.Instrument`). On error it runs
`Revert VI`.

## `Save Changed VIs.vi`

Inputs:

- `Class Path`
- `VI Paths`: the member VIs, from the `.lvclass` XML

In order:

1. `Update Parameters Typedef.vi`.
2. Save the class (`LVClass.Open` → `{LV.LVClassLibrary}` `Save`). The
   class's private data holds `Parameters.ctl`. Until the class is saved,
   `Parameters.vi` reads as broken (Execution State 0) and running it is
   error 1003.
3. Save every VI in `VI Paths` that has front panel or block diagram changes.

`Report` has one line per VI: `name TAB saved|unchanged TAB execution state`,
where 0 means broken.

## `Update Parameters Typedef.vi`

This VI makes the cases constant in `Parameters.vi` follow `Parameters.ctl`
as saved, then saves `Parameters.vi`. It calls `Update Typedef` on the
constant's element if the element is the typedef (shape A). Otherwise it
calls it on each typedef element of the element cluster (shape B).

## Why the reload

These were measured with the fixtures, LabVIEW 2026, 2026-11-28.

- **Without the update step, a VI in memory can keep the wrong type.** The
  ctl file was correct, but the in-memory `Parameters.vi` kept an
  intermediate state, for example. Two cases:
  - After a typedef add, it had the carrier's `DBL` field instead of the
    typedef.
  - After an enum add, it had the default item list `["Item"]`.

  This happened from the second edit in one LabVIEW session. The first edit
  was always right.
- **Running `Parameters.vi` after an edit can crash LabVIEW.** This was seen
  even with the update step and the class save. The crash was in
  `names`/`run_tests` after a typedef add, and after an enum add on a class
  that had been edited before. LabVIEW wrote only a sentry event, with no
  call chain. After a reload from disk the same files ran correctly.
- **`Revert VI` on member VIs crashed LabVIEW**, so reverting to reload is
  not used.

So the server is restarted after each saved change, and the cases are
written to a freshly loaded class. Opening `Parameters.vi` in the IDE during
an edit was not tested.

## Hand tasks

- Add `Edit Parameters Field.vi`, `Save Changed VIs.vi`,
  `Update Parameters Typedef.vi`, `Unsaved VIs.vi` and `Field Types.ctl` to the scripting
  library when the project is created.
