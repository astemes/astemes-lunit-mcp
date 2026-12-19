# Parameterized tests

Use a parameterized test when cases differ only in data. Typical cases:
- a conversion table;
- limits and boundaries;
- every value of an enum input;
- every documented command, each with its expected request;
- every documented reply, each with its expected value.

Choose the cases test-driven: a case goes in only when it fails against
the code the earlier cases need ([test-driven.md](test-driven.md)).
Behaviours that differ in their steps get plain methods.

- **Fields.** The fields are a case's inputs and its expected outputs.
  - Give them at `lunit_create_test(..., fields=[{"label": "Reply", "type":
    "string"}, {"label": "Expected Voltage (V)", "type": "DBL"}])`.
  - Name each field for what it holds, with the unit.
  - Types: `DBL`, `SGL`, `I32`, `U16`, ..., `bool`, `string`, `path`, `enum`
    (with `items`), a `.ctl` typedef path.
  - A field that no method uses should not exist.
- **`Scenario`.** Every parameterized class has a string field `Scenario`
  first. It is the case's name in the run report, so a failing case must
  say on its own what broke. Name what sets the case apart from the others
  and where its values come from: `"Negative reply, spec example"`,
  `"Upper limit 10 V, datasheet table 3"`. Not `"Case 1"`.
  - Never use `:`: LUnit shows the text after it as a child node in the
    result tree. The case tools refuse it; use `,` or `-`.
- **Using fields.** In specs, read a field with `"@<field>"`: in step inputs,
  mock inputs, or `expected`.
- **Cases.** Add them with `lunit_set_test_cases(test_class, cases)` or
  `lunit_add_test_case`.
  - Each case gives every field.
  - One case tests one condition. Two conditions are two cases.
  - A case's values come from the spec, like any expected value. A value
    built from the spec's format (not an example in it) says so in its
    `Scenario`.
- **Fields after creation.** Change them with `lunit_add_parameter`,
  `lunit_remove_parameter` and `lunit_rename_parameter`. Read them with
  `lunit_describe_parameters`.
