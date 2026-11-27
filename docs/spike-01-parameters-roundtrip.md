# Spike 01: Parameters.vi round trip

**Goal:** prove that a LabVIEW tool can read the test cases from a
`Parameters.vi` as JSON, and write JSON back as real LabVIEW values, without
corrupting the VI or losing type information. No MCP is involved yet.

This is the main technical risk of the project. Everything after it is wrapping.

## Setup (by hand)

1. Install LUnit, the LUnit Parameterized Test Add-on and JSONtext via VIPM.
2. Set up fixture A (the add-on's Temperature Converter example) as
   described in [fixtures/README.md](../fixtures/README.md).
3. Create `source/Scripting/LUnit MCP Scripting.lvlib` and a project
   `LUnit MCP.lvproj` at the repository root containing the library and the
   fixture project items, so scripting runs in the fixture's application
   instance.

## VIs to build in `LUnit MCP Scripting.lvlib`

### 1. `Open Parameters Constant.vi`

- **Inputs:** path to the test class (`.lvclass`) or directly to its
  `Parameters.vi`; error in.
- **Outputs:** VI reference to `Parameters.vi`, reference to the parameters
  array constant, error out.
- **Steps:**
    1. Resolve the path to `Parameters.vi` in the class. The template also
       has `Build Parameters.vi`, which `Parameters.vi` calls. If the array
       constant turns out to live there, target that VI instead and update
       this spec.
    2. Open VI Reference in this VI's own application instance.
    3. Get the block diagram (`VI.Block Diagram`) and find all constants with
       `TRAVERSE for GObjects.vi` (`vi.lib\Utility\traverseref.llb`), class
       name `Constant`.
    4. Keep the constants whose `Value` is an array of clusters. Return an
       error if there is not exactly one.
- **Check:** confirm which class name array constants report. If it is not
  `Constant`, record the right one here.

### 2. `Describe Parameters Type.vi`

- **Inputs:** constant reference.
- **Outputs:** JSON string describing the element cluster: for each field,
  its label, LabVIEW type and, for enums and rings, the item names.
- **Steps:** read `Value` as a variant, take the array element type, walk it
  with the Variant Data Type palette (Get Type Information, Get Cluster
  Information, Get Enum Information).
- This is what the agent reads before proposing cases.

### 3. `Read Parameters.vi`

- **Inputs:** constant reference.
- **Outputs:** JSON array, one object per case, keyed by field label.
- **Steps:** `Value` (variant) → JSONtext `To JSON`.

### 4. `Write Parameters.vi`

- **Inputs:** VI reference, constant reference, JSON array of cases.
- **Outputs:** error out, and a list of validation messages.
- **Steps:**
    1. Refuse if the VI has unsaved changes by someone else
       (`VI.Modifications` ≠ 0 before the write).
    2. Convert JSON to a variant with JSONtext `From JSON`, using the
       constant's current `Value` as the type. This works even when the array
       is empty.
    3. Reject unknown fields, missing fields and wrong types. Write nothing if
       anything is rejected.
    4. Set `Constant.Value`, then save with the `Save:Instrument` method.

### 5. `Spike 01 Round Trip.vi` (the spike's own test)

Reads fixture A's cases, appends one, modifies one, writes, reads back,
compares, and finally runs the fixture test through the LUnit API or CLI.

## Questions the spike must answer

Record each answer in this file when found.

- [ ] Which VI holds the array constant: `Parameters.vi` or
      `Build Parameters.vi`?

- [ ] Do enums go out and come back by item name in JSONtext?
- [ ] Can JSONtext be made strict about unknown and missing fields, or do we
      validate against `Describe Parameters Type.vi` ourselves?
- [ ] Do DBL values round-trip exactly, including NaN, +Inf and -Inf?
- [ ] Does LVCompare show the write as a change to the constant only?
- [ ] Can a script set how many elements the array constant shows, so every
      case is visible on the diagram after a write? Which property?
- [ ] What happens if the developer has `Parameters.vi` open, with or without
      unsaved edits?
- [ ] Does writing mark the class or other files as modified?
- [ ] Does the write appear in LabVIEW's undo history?

## Exit criteria

- [ ] Read returns all fixture A cases as JSON.
- [ ] On fixture B, enums are read and written by item name.
- [ ] Write of an appended and a modified case passes, and the VI runs.
- [ ] LUnit runs the fixture test with the new number of scenarios.
- [ ] Invalid input (unknown field, wrong type, bad enum name) is rejected
      and the VI is unchanged.
- [ ] Ten consecutive read-modify-write cycles leave the VI valid.
