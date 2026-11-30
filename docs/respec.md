# Spec from AIXML (spike 04, WP 3)

`lunit_spec_from_aixml(aixml)` turns the exported AIXML of a test method
back into a method spec ([method-spec.md](method-spec.md)), the inverse of
`spec.Builder`. Anton chose this route on 2026-11-30: nothing is stored
next to a test, and it also works on tests written by hand.

## Use

1. Export the broken method with the provider's export (`convert VI to AIXML`).
2. `lunit_spec_from_aixml(path of the AIXML)`; the server must be started.
3. Change what the code change needs (a new input, a renamed output). Keep
   the name, the Description and the expected values.
4. `lunit_remove_test_method`, then `lunit_write_test_methods` with the spec.

## What it reads

- The object chain (class outputs to class inputs) is dropped; the builder
  wires it again. It is found from the callee's terminals (Read Terminals.vi).
- Mock calls: `Create.vi` is the mock, `When X.vi` gives `when`, an LMock
  expectation (`One Identical Inputs.vi` ...) plus the next mock call gives
  `expect` with `times` and `match`.
- Steps are resolved to paths from the project's classes and loose VIs.
- Constants become JSON values; a constant whose label differs from the
  terminal keeps it as `{"value", "label"}`. A When VI's `error out`
  default (no error) is left out.
- Unbundle of the case cluster gives `@Field`; Unbundle By Name, Index
  Array, Array Size and String Length after a step output give
  `@Out.a[1].b` and `#size`.
- Assertions: Pass If Equal (actual, expected, delta), Pass If Specific
  Error (codes, after), Verify.

## What it refuses

A structure, any other node (a pattern built at run time for a JSON
field, a loop, a case structure) gives no spec and a note: edit the AIXML
instead (subskills/hand-written-aixml.md). A call that is not in the
project gives a note and keeps the qualified name.

## Measured

- Offline: round trips spec -> AIXML -> spec in tests/test_respec.py
  (verify with expect and when, equal with element, delta and `#size`,
  case fields, refusal of a run-time JSON pattern, constant values).
- The hand-made `Test 2 Parse Response When Measuring Voltage.vi` of the
  LMock Serial Driver example: mock with `when Read.vi` (labelled
  constant kept), steps Create, Read Voltage, Destroy, `equal` on
  `@Voltage` with 0.1234; one note: the assertion has no Description.
