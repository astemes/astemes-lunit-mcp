# Fixtures

Two small LabVIEW projects the tools are developed against.

## Fixture A: Temperature Converter (shipped example)

The add-on's own example, used unchanged as the baseline for spike 01.

By hand:

1. Copy `Temperature Converter` from the add-on examples
   (`<LabVIEW>\examples\Astemes\LUnit Parameterized\Temperature Converter`
   when installed via VIPM) to `fixtures/Temperature Converter/`.
2. Open the project, confirm the parent class resolves to the installed
   `Parameterized Test Case.lvclass` in vi.lib, and save.
3. Record the fields of `Parameters.ctl` and the cases in `Parameters.vi`
   in the table below, so the spike can check its read output against them.

| Field | Type |
| --- | --- |
| (fill in) | |

The test class contains `Parameters.ctl`, `Parameters.vi`,
`Build Parameters.vi` and a test method. `Parameters.vi` calls
`Build Parameters.vi`; spike 01 confirms which of the two holds the array
constant.

## Fixture B: Raw Temperature (type coverage)

Adds the types fixture A does not exercise: U16, an enum typedef and an
expected error. Build it after spike 01 works on fixture A.

### Code under test (by hand)

`fixtures/Raw Temperature/Convert Raw Temperature.vi`

| Terminal | Type | Notes |
| --- | --- | --- |
| Raw | U16 | ADC value |
| Unit | Enum `Temperature Unit.ctl` (typedef): Celsius, Fahrenheit | Output unit |
| error in / error out | error cluster | |
| Temperature | DBL | NaN when an error is returned |

Specification:

- Valid range is 0x0000 to 0x7D00 (0 to 32000).
- Celsius = -40.0 + Raw × 165 / 32000.
- Fahrenheit = Celsius × 9 / 5 + 32.
- Raw above 0x7D00 returns error code 5100, "Raw temperature out of range".

### Parameterized test (by hand)

Create `fixtures/Raw Temperature/Convert Raw Temperature Test.lvclass` with
**Tools » LUnit » New Parameterized Test...**.

`Parameters.ctl` fields (keep any fields the template already has):

| Field | Type |
| --- | --- |
| Raw | U16 |
| Unit | `Temperature Unit.ctl` |
| Expected Temperature | DBL |
| Expected Error Code | I32 (0 = no error) |

Test method: call the VI, assert the error code, and when no error is
expected assert the temperature within 0.001.

Fill `Parameters.vi` with these five cases:

| Raw | Unit | Expected Temperature | Expected Error Code |
| --- | --- | --- | --- |
| 0x0000 | Celsius | -40.0 | 0 |
| 0x7D00 | Celsius | 125.0 | 0 |
| 0x313E | Celsius | 25.0 | 0 |
| 0x7D00 | Fahrenheit | 257.0 | 0 |
| 0xFFFF | Celsius | NaN | 5100 |

Keep the code under test correct. Spike 01 and later tests plant bugs in
copies, not in this fixture.
