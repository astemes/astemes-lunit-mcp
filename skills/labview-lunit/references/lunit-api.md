# LUnit API for test methods

Every assertion takes the class wire in (`LUnit Test Case In`) and gives it
out (`LUnit Test Case Out`); chain them. Terminal names are exact; check any
other VI with the provider's terminal-names operation.

| Call target | Inputs | Use |
| --- | --- | --- |
| `Test Case.lvclass\3APass If Equal.vim` | `LUnit Test Case In`, `Expected`, `Actual`, `Description`, `Delta`, `error in (no error)` | equal values; `Delta` for floating point (a tolerance from the spec or the data type, not from the result) |
| `Test Case.lvclass\3AFail If Equal.vim` | as above | must differ |
| `Test Case.lvclass\3APass If.vi` | `LUnit Test Case In`, `Pass?`, `Description`, `Message`, `error in (no error)` | a boolean condition |
| `Test Case.lvclass\3APass If Error.vi` | `LUnit Test Case In`, `Assert error`, `Description`, `error in (no error)` | the error path: wire the code's `error out` to `Assert error`, not to `error in` |
| `Test Case.lvclass\3AFail If Error.vi` | same as Pass If Error | the call must not give an error |
| `LMock.lvlib\3ALMock Verifier.lvclass\3AVerify.vi` | `LUnit Test Case In`, `Mock`, `Description`, `error in (no error)` | all expectations set on a mock were met ([lmock.md](lmock.md)) |

`\3A` is the AIXML escape for `:` in a `target`.

## Error path test, the pattern

1. Arrange the input that the spec says is invalid (label it, with the
   spec reference).
2. Call the VI under test with a clean `error in`.
3. `Pass If Error.vi` with `Assert error` = the VI's `error out`, and a
   `Description` that names the expected error. If the spec gives a code,
   also unbundle `code` and check it with `Pass If Equal.vim`.
4. The method's own `error out` comes from the assertion chain, not from the
   expected error, so the test itself does not end in error.

With a mock (the expected call **and** the expected error, for example a
mocked error reply): put `Pass If Error.vi` right after the call under
test, and wire the error out of that assertion, not the code's, on to
`Destroy` and `Verify.vi`. Otherwise the expected error reaches `Verify.vi`
and LUnit reports the test as ERROR instead of an assertion result.

## Parameterized tests

- Fields are the inputs and the expected outputs of one case. Name them for
  what they are (`Temperature (°C)`, `Expected Output (°F)`).
- The skeleton unbundles every field but `Scenario`. Use them; a field you
  do not use should not exist.
- Each case is one row in `Parameters.vi`, added with `lunit_add_test_case`.
  A case's values come from the spec, like any expected value.
- Every class made by `lunit_create_test` has a string field `Scenario`
  first: the case's name in the run report. The skeleton does not unbundle
  it; the test does not use it.
- The run reports each case by its scenario name; failing cases are grouped.
