# LUnit API for test methods

Every assertion takes the class wire in (`LUnit Test Case In`) and gives it
out (`LUnit Test Case Out`). A test method has one (SKILL.md rule 3). Terminal names are exact; check any
other VI with the provider's terminal-names operation.

| Call target | Inputs | Use |
| --- | --- | --- |
| `Test Case.lvclass\3APass If Equal.vim` | `LUnit Test Case In`, `Expected`, `Actual`, `Description`, `Delta`, `error in (no error)` | equal values; `Delta` for floating point (a tolerance from the spec or the data type, not from the result) |
| `Test Case.lvclass\3AFail If Equal.vim` | as above | must differ |
| `Test Case.lvclass\3APass If.vi` | `LUnit Test Case In`, `Pass?`, `Description`, `Message`, `error in (no error)` | a boolean condition |
| `Test Case.lvclass\3APass If Error.vi` | `LUnit Test Case In`, `Assert error`, `Description`, `error in (no error)` | the error path: wire the code's `error out` to `Assert error`, not to `error in` |
| `Test Case.lvclass\3AFail If Error.vi` | same as Pass If Error | the call must not give an error |
| `LUnit Advanced Assertions.lvlib\3APass If Specific Error.vi` | `LUnit Test Case In`, `Assert error`, `Error Codes`, `Description`, `error in (no error)` | the error path with the spec's error code(s), in one assertion |
| `LMock.lvlib\3ALMock Verifier.lvclass\3AVerify.vi` | `LUnit Test Case In`, `Mock`, `Description`, `error in (no error)` | all expectations set on a mock were met ([lmock.md](lmock.md)) |

`\3A` is the AIXML escape for `:` in a `target`.

## Error path test, the pattern

1. Arrange the input that the spec says is invalid (label it, with the
   spec reference).
2. Call the VI under test with a clean `error in`.
3. `Pass If Specific Error.vi` with `Assert error` = the VI's `error out`,
   `Error Codes` = the spec's code(s), and a `Description` that names the
   expected error and its source. `Pass If Error.vi` only when the spec
   gives no code.
4. The method's own `error out` comes from the assertion chain, not from the
   expected error, so the test itself does not end in error.

The skeleton's `assertion="error"` places `Pass If Specific Error.vi`;
`Error Codes` is an `array{int32}` constant.

With a mock: an error test sets the error reply with `When ...` and has only
this assertion; it sets no expectation and calls no `Verify.vi`. A test of
the calls gives the mock a success reply, so no error reaches `Verify.vi`
(an error there makes LUnit report ERROR instead of an assertion result).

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
