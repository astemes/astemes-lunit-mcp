# Parameterized test cases and fields

How the tools read and write the cases in a test's `Parameters.vi` and the
fields of its `Parameters.ctl` ([ADR 0001](decisions/0001-test-data-in-parameters-vi.md)).
The tools are listed in [mcp-tools.md](mcp-tools.md#test-cases-and-fields-parameterized).

## The cases constant

The cases are the array constant on the top-level diagram of `Parameters.vi`.
`Build Parameters.vi` only turns that array into the `Parameter` objects
LUnit runs. The element has one of two shapes:

| Shape | Where | Element type | Scenario name |
| --- | --- | --- | --- |
| A | The add-on template, so every test made with **New Parameterized Test...** and every class `lunit_create_test` makes | `Parameters.ctl` | Made by `Build Parameters.vi` from one field |
| B | The add-on's Temperature Converter example (fixture A) | `cluster{string Scenario, Parameters.ctl Parameters}` | Typed into the constant |

A class is shape B only when its element has exactly these two fields and
`Parameters` is a cluster. The field tools refuse a new field labelled
`Parameters`.

Tools take and return cases flat (`{"Scenario": .., "<field>": ..}`);
Python maps them onto the native shape. Classes made by `lunit_create_test`
are shape A with a first field `Scenario` that `Build Parameters.vi` uses as
the name ([create-test.md](create-test.md#scenario-names)).

What real projects that use the add-on look like, and what the tools
handle:

- Names come from one field and repeat: `Build Parameters.vi` formats one
  enum into the name (`"Net %s"`) and several cases share that value. Cases
  are addressed by index; `lunit_get_test_cases` marks repeated names.
- Rich fields: U16 enums with many items whose text holds ` | `, `+`, `-`,
  `(` and spaces; arrays of clusters; nested clusters; typedef enums inside a
  cluster.
- Several test methods share the cases, so one bad case fails in many
  methods. `lunit_run_tests` lists each failed case once with its methods.
- More than one constant on the diagram: loose constants of a field's type
  next to the cases, and a label that is not always `Parameters`.
- Cases computed by code (a loop over an enum, no array constant):
  [below](#cases-computed-at-run-time).

## Scripting VIs

All take the test class path and open its `Parameters.vi` themselves, in
the caller's application instance; no caller holds a VI reference.

### `Find Parameters Constant.vi`

- **In:** Test Class Path, error in. **Out:** VI Reference, Parameters
  Constant (`{LV.Constant}`), Array Constants Found, error out.
- Walks `Block Diagram` → `All Objects[]` for constants whose `Value` is an
  array (`VariantType.lvlib:GetTypeInfo.vi`). The cases constant is the one
  array constant whose terminal has a wire; loose array constants are
  ignored. If none or several are wired, it falls back to the only array
  constant.
- Otherwise error **5300**, which also names the case of cases computed in
  code. The caller closes VI Reference, also on error.

### `Read Parameters.vi`

- **In:** Test Class Path, error in. **Out:** Cases JSON, error out.
- `Constant.Value` → `Variant to Exact JSON.vi`. Reads only. Fixture A gives
  `[{"Scenario":"Freezing","Parameters":{"In":32,"Expected Out":0,"Direction":"F to C"}},...]`.

### `Write Parameters.vi`

- **In:** Test Class Path, Cases JSON, error in. **Out:** Written JSON,
  error out.
  1. Refuse with error **5301** if `Modifications:User Changes` is true.
     Nothing is touched.
  2. JSONtext `JSON text to Variant`, with the constant's current value as
     the type.
  3. Set `Constant.Value` in memory, read it back, convert to JSON with
     `Variant to Exact JSON.vi`.
  4. Compare with the input using JSONtext `Not Equivalent`. On any
     difference, put the old value back, do not save, and return error
     **5302** with the JSON LabVIEW actually stored.
  5. `Show All Cases.vi`, then `Save.Instrument`.
- The read-back in step 3 is needed: `JSON text to Variant` returns a variant
  without cluster labels, so its output cannot be compared with the input
  directly. Writing it into the constant restores the labels.
- JSONtext ignores unknown fields and fills missing ones with defaults; the
  read-back comparison catches both (5302). An unknown enum item is JSONtext
  error 402844 (`Unknown Enum element "K to C" for 'Direction'`).
- After a 5302 the VI's content is unchanged, but LabVIEW marks it as
  modified in memory until it is unloaded; a developer who has it open sees
  an unsaved change.
- Only `Parameters.vi` changes on disk.

### `Show All Cases.vi`

In: Parameters Constant (`{LV.Constant}`), Cases JSON, error in. Sets the
array constant's visible size to the number of cases (at least 1):
`{LV.ArrayConstant}` `Number of Columns` when the constant is one row with
several columns, otherwise `Number of Rows`. Changes no data and does not
save.

### `Variant to Exact JSON.vi` and `JSON Number Items.vi`

- JSONtext `Variant to JSON Text` writes DBLs with 15 significant digits, so
  `0.30000000000000004` would become `0.3`, a write of a value that needs 17
  digits would be refused, and a read-modify-write would change untouched
  cases. `Variant to Exact JSON.vi` fixes the numbers that lost precision
  and leaves the rest of the text as JSONtext wrote it.
- `JSON Number Items.vi` lists every number with a decimal point or an
  exponent, with its byte offset (JSONtext `Find Multiple Items`, `$.*` and
  `$[*]`).
- For each listed number, in text order, `Variant to Exact JSON.vi` searches
  the variant's flattened data, from where the previous number was found,
  for the next 8 bytes whose DBL value is within 1e-14 (relative) of the
  text. If the exact value differs from the text, the number is written with
  16 significant digits, or 17 if 16 do not convert back exactly. JSONtext
  `Replace Multiple Items at Offsets` puts the new texts in.
- NaN, +Inf and -Inf travel as the bare tokens `NaN`, `Infinity` and
  `-Infinity` (a JSONtext extension, not standard JSON). The strings
  `"NaN"` etc. are refused.
- SGL, EXT and complex values are left as JSONtext writes them.

### `Describe Parameters.vi`

In: Test Class Path. Out: Fields, error out. Takes the constant's element
type (`VariantType.lvlib:GetArrayInfo.vi`) and walks it depth first
(`GetClusterInfo`, `GetTypeInfo`, `GetNumericInfo` for enum names). One line
per leaf field: `path TAB type TAB typedef TAB items LF`, each enum item
preceded by 0x1F (item text can contain `|`). An array gives its own line
(type `Array`) and then its element as `path[].<element label>`, which
Python drops: `Channels[].Ch.Port`. Only the first dimension is described.
Fixture A (0x1F shown as `<US>`):

```
Scenario	String
Parameters.In	Double Float
Parameters.Expected Out	Double Float
Parameters.Direction	Enum U16		<US>F to C<US>C to F
```

### `Scenario Names.vi`

In: Test Class Path, error in. Out: Names, Names Text (LF-joined), error
out. Runs the sibling `Parameters.vi` (Run VI, wait), reads its `Parameters`
output with Ctrl Val.Get into `array of {Name, LabVIEW class}` and keeps the
names. Running it between writes does not reserve the class.

### `Round Trip Check.vi`

Reads the cases, writes them back ten times (saving
each time), reads again. **Out:** Stable (nothing failed and the last read
equals the first), First JSON, Last JSON. Run it only on a scratch copy of a
fixture; it saves `Parameters.vi`.

### Error codes

| Code | VI | Meaning |
| --- | --- | --- |
| 5300 | Find Parameters Constant | Not exactly one array constant in `Parameters.vi` (or the cases are computed) |
| 5301 | Write Parameters | `Parameters.vi` has unsaved changes; nothing touched |
| 5302 | Write Parameters | JSON does not match the type; nothing saved |
| 5303 | Set Case Source | `Parameters.vi` would be broken: the output does not match the cases, or the class may not call the VI; nothing saved |
| 402844 | JSONtext | Parse or conversion error (wrong type, unknown enum item); passed through |

## Case tools

`lunit_add_test_case`, `lunit_update_test_case`, `lunit_remove_test_case`
and `lunit_set_test_cases` read all cases, change them in Python and write
them all back with `Write Parameters.vi`, which validates and saves.

- Before the write, Python compares the cases with the fields and names every
  missing or unknown field with its path (`#3: missing State.Power; unknown
  State.Powr`).
- `lunit_update_test_case` changes one case, a list of cases or `"all"`. A
  nested cluster may be given in part; its other fields keep their values.
- A string that is binary data goes in as `{"hex": "89504E47"}`. JSONtext
  converts JSON text (UTF-8) to the system's code page, one byte per
  character, so each byte is sent as the character that code page gives it.
- `\u` escapes are sent with uppercase hex digits; JSONtext does not read
  lowercase ones.
- Inserting or removing a case shifts the index prefix of later scenario
  names; the result says so.
- A new `Scenario` with `:` is refused: LUnit makes the part after it a child
  node in the result tree. A name that is stored already does not block an
  edit of other cases.
- Results show the changed case with the name LUnit will show (from
  `Scenario Names.vi`), not the whole list, and the stored `Scenario` too
  when `Build Parameters.vi` names the case from another field.

## Cases computed at run time

A test that must cover what exists when it runs (every file in a folder,
every child of a class) gets its cases from a VI, the *case source*, that
`Parameters.vi` calls in place of the constant.

`lunit_set_case_source(test_class, vi, output)` makes that call. Before it
changes anything it checks that:

- `vi` is a member of the test class (`lunit_add_test_methods` makes a
  generated VI a private helper);
- it has `error in (no error)` and `error out` and no other required input;
- it has one array output, or `output` names the one with the cases;
- the constant is empty, so that no case is lost;
- `Parameters.vi` has no unsaved changes.

Then `set_case_source` → `Set Case Source.vi`, the project is reloaded (also
after an error, which drops the changed VI from memory), and the result
lists the cases the source makes. No case is a warning.

The array's element is the constant's: for a class of `lunit_create_test`, a
cluster with the fields of `Parameters.ctl` in order.

For a class with computed cases, made by this tool or by hand:

- `lunit_list_parameterized_tests` and `lunit_get_test_cases` give the
  number and the names from `Scenario Names.vi`, not the values.
- The case tools refuse an edit (5300), and the field tools too: the source
  makes the fields as they are, so a changed field breaks it.
- `lunit_describe_parameters` and `lunit_write_test_methods` read the fields
  from the array input of `Build Parameters.vi` (`Read Terminals.vi`).
- LUnit runs no test and reports no failure when `Parameters.vi` returns an
  error or no case. `lunit_run_tests` therefore names every parameterized
  class with methods that ran nothing, and why.

### `Set Case Source.vi`

- **In:** Test Class Path, Case Source, Cases Output, error in. **Out:**
  Report, error out.
- Finds the constant (`Find Parameters Constant.vi`), puts the case source
  at its place, wires `Cases Output` to what the constant fed, leads the
  error wire of `Parameters.vi` through the case source, and deletes the
  constant.
- Saves only if `Parameters.vi` is then executable; otherwise error
  **5303**, and nothing is saved.

## Field tools

`lunit_add_parameter`, `lunit_remove_parameter` and `lunit_rename_parameter`
change the top-level fields of `Parameters.ctl` and keep every case. Each
edit takes about 4 s, most of it the project reload.

### Steps

The Python server (`server.py`, `params.py`):

1. **Check everything before touching anything.** The label (not empty, no
   dots, tabs or line breaks), whether the field exists or is a duplicate,
   the type, the enum items, the default against the type, and whether the
   test class may use a typedef (its access scope). Only
   top-level fields can be edited. In shape B, `Scenario` is not a
   parameter. The last field cannot be removed, nor the field that names
   the cases (`Scenario`, or `Input` in a class without it). A field edit
   needs a project to reload (step 4), so a server not started by this MCP
   server is refused. Then `unsaved` → `Unsaved VIs.vi` on `Parameters.ctl`
   and the member VIs: if any has unsaved changes, refuse, because a field
   edit saves the members and may revert the control.
2. **Read the cases** (remove and rename only).
3. **`edit_field`** → `Edit Parameters Field.vi` changes `Parameters.ctl` and
   saves it. On any error it reverts the control and saves nothing.
4. **`save_changed`** → `Save Changed VIs.vi`, then **reload the project**:
   stop the server VI, which closes its project, and start it again.
5. **Check that the field is there**, then **write the cases**, remapped by
   label. Add: the new field gets the
   default value (for a typedef or `like:` field, the default LabVIEW gave
   it). Remove and rename: from the cases read in step 2. `Write
   Parameters.vi` validates them as always.
6. **`save_changed`** again, and report the fields, the VIs saved, and the
   member VIs that are now broken (for example a test method that unbundles
   a removed field).

If step 5 fails, the control is already changed. The error says so and
points to `lunit_set_test_cases`.

### `Edit Parameters Field.vi`

Inputs: `Test Class Path`, `Operation` (Add, Remove, Rename), `Field`,
`Argument`, `Enum Items`. It opens `<class dir>/Parameters.ctl` through VI
Server and finds the parameters cluster (the control's only cluster in
shape A, or its first control), then `Field` by label.

- **Add.** Duplicates a source control into the cluster below the last field
  (`Move` with duplicate) and labels it `Field`. `Argument` names the source:
  - `carrier:<T>`: an element of `Field Types.ctl` (DBL, SGL, I8 … U64,
    bool, string, path, enum). For an enum, `Strings []` is set to
    `Enum Items`.
  - `field:<label>`: an existing field (`like:` in the tool).
  - `typedef:<path>`: the carrier DBL, then `Replace` with the `.ctl`. The
    typedef link is kept.
- **Remove.** `Delete`.
- **Rename.** `Label.Text` = `Argument`.

On success it saves the control (`Save.Instrument`); on error it runs
`Revert VI`.

### `Save Changed VIs.vi`

Inputs: `Class Path`, `VI Paths` (the member VIs, from the `.lvclass` XML).

1. `Update Parameters Typedef.vi`: `Update Typedef` on the constant's
   element if it is the typedef (shape A), else on each typedef element of
   the element cluster (shape B), then save `Parameters.vi`.
2. Save the class (`LVClass.Open` → `{LV.LVClassLibrary}` `Save`). The
   class's private data holds `Parameters.ctl`; until the class is saved,
   `Parameters.vi` reads as broken and running it is error 1003.
3. Save every VI in `VI Paths` that has front panel or block diagram changes.

`Report`: one line per VI, `name TAB saved|unchanged TAB execution state`
(0 is broken).

### Why the reload

- Without `Update Parameters Typedef.vi`, the in-memory `Parameters.vi` can
  keep an intermediate type from the second edit in one LabVIEW session on
  (the carrier DBL instead of the typedef, or the enum's default item list
  `["Item"]`), although the `.ctl` file is right.
- Running `Parameters.vi` after an edit can crash LabVIEW, even with the
  update and the class save (seen in `names` and `run_tests` after a
  typedef add, and after an enum add on a class edited before). After a
  reload from disk the same files run correctly.
- `Revert VI` on member VIs crashes LabVIEW, so reverting is not a way to
  reload.

So the server restarts after each saved change, and the cases are written
to a freshly loaded class.

## Known limits

- A new field cannot be an array of a basic type. Make a `.ctl` that holds
  the array and give its path as the field type.
- An agent sends every new or replaced case in the call. There is no input
  from a file, because test cases live only in `Parameters.vi`
  ([ADR 0001](decisions/0001-test-data-in-parameters-vi.md)); for the same
  change in many cases use `lunit_update_test_case` with a list or `"all"`.
- An edit while the developer has `Parameters.vi` open with unsaved changes
  is refused (5301); an edit while it is open without changes is untested.
- No tool puts the constant back after `lunit_set_case_source`; make a new
  class instead. No tool changes the fields of a class with computed cases.
- The check for a wrong type is LabVIEW's: numbers of another
  representation are coerced (an I32 field into a DBL one), not refused.
- Whether LVCompare shows a write as a change to the constant only, and
  whether a write enters LabVIEW's undo history, is untested.
