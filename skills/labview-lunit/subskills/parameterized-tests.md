# Parameterized tests

Use a parameterized test when cases differ only in data. Typical cases:
- a conversion table;
- limits and boundaries;
- every value of an enum input;
- every documented command, each with its expected request;
- every documented reply, each with its expected value.

Cover every documented value. Behaviours that differ in their steps get
plain methods.

- **Fields.** The fields are a case's inputs and its expected outputs.
  - Give them at `lunit_create_test(..., fields=[{"label": "Reply", "type":
    "string"}, {"label": "Expected Voltage (V)", "type": "DBL"}])`.
  - Name each field for what it holds, with the unit.
  - Types: `DBL`, `SGL`, `I32`, `U16`, ..., `bool`, `string`, `path`, `enum`
    (with `items`), a `.ctl` typedef path.
  - A field that no method uses should not exist.
- **`Scenario`.** Every parameterized class has a string field `Scenario`
  first. It is the case's name in the run report. Say what the case is and
  where its values come from: `"Negative reply, spec example"`. Never use
  `:` in it: LUnit shows the text after a `:` as a child node in the result
  tree, which breaks the UI. The case tools refuse it; use `,` or `-`.
- **Using fields.** In specs, read a field with `"@<field>"`: in step inputs,
  mock inputs, or `expected`.
- **Cases.** Add them with `lunit_set_test_cases(test_class, cases)` or
  `lunit_add_test_case`.
  - Each case gives every field.
  - A case's values come from the spec, like any expected value. A value
    built from the spec's format (not an example in it) says so in its
    `Scenario`.
- **Fields after creation.** Change them with `lunit_add_parameter`,
  `lunit_remove_parameter` and `lunit_rename_parameter`. Read them with
  `lunit_describe_parameters`.
- **Negative check.** Change one case's expected value, run, see that case
  fail with your Description, then put the value back.
