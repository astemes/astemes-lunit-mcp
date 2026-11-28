# Fixtures

Three small LabVIEW projects the tools are developed against.

## Fixture A: Temperature Converter (shipped example)

The add-on's own example, used unchanged as the baseline for spike 01.

Done on 2026-11-28 (step 2 is still to do by hand):

1. Copy `Temperature Converter` from the add-on examples
   (`<LabVIEW>\examples\Astemes\LUnit Parameterized\Temperature Converter`
   when installed via VIPM) to `fixtures/Temperature Converter/`.
2. Open the project, confirm the parent class resolves to the installed
   `Parameterized Test Case.lvclass` in vi.lib, and save.
3. Record the fields of `Parameters.ctl` and the cases in `Parameters.vi`
   in the table below, so the spike can check its read output against them.

Read from the LabVIEW 2020 install on 2026-11-28. Check them again after
step 2.

`Parameters.ctl` (typedef, cluster `Parameters`):

| Field | Type |
| --- | --- |
| In | DBL |
| Expected Out | DBL |
| Direction | U16 enum: `F to C`, `C to F` |

The array constant is in `Parameters.vi`. Its element is
`cluster{string Scenario, Parameters.ctl Parameters}` (shape B in spike 01),
so the scenario names are typed by hand. Tests created from the add-on
template use shape A instead (see fixture B).

| Index | Scenario | In | Expected Out | Direction |
| --- | --- | --- | --- | --- |
| 0 | Freezing | 32 | 0 | F to C |
| 1 | 68 F | 68 | 20 | F to C |
| 2 | 100 F | 100 | 37.78 | F to C |
| 3 | Boiling | 100 | 212 | C to F |
| 4 | 10 C | 10 | 50 | C to F |

Case 2 is stored as `37.780000000000001`. The exact value is 37.777..., so
the case passes only because `Test Convert.vi` compares with a tolerance of
±0.005 (seen in the LUnit report).

## Fixture B: Raw Temperature (type coverage)

Adds the types fixture A does not exercise: U16, an enum typedef and an
expected error. Build it after spike 01 works on fixture A.

### Status (2026-11-28)

Generated in LabVIEW 2026 (save back to 2020 with the rest):

- `Temperature Unit.ctl`: typedef enum `uint16{Celsius,Fahrenheit}`.
- `Convert Raw Temperature.vi`, from `aixml/Convert Raw Temperature.xml`.
  Checked against the specification: 0x313E Celsius gives
  24.99968749999999, 0x7D00 Fahrenheit 257, 0x7D01 error 5100 and NaN.

Hand tasks for Anton:

1. Create `Raw Temperature.lvproj` in `fixtures/Raw Temperature/` and add
   the VI and the typedef.
2. In `Convert Raw Temperature.vi`, replace the `Unit` control with
   `Temperature Unit.ctl` (right-click » Replace » Select a Control). A
   generated VI cannot carry a typedef on its own panel. Keep it on the same
   connector pane terminal.
3. Create the parameterized test as below, with **Tools » LUnit » New
   Parameterized Test...**, and fill `Parameters.ctl` and the test method.
   The six cases can then be written with `lunit_add_test_case` or
   `lunit_set_test_cases`: that is the fixture B test of the MCP tools.

### Code under test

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

The template creates shape A (spike 01): the constant is an array of
`Parameters.ctl`, and `Build Parameters.vi` names each scenario from the
template's `Input` field. Replace the template's `Input` and `Output` fields
with the fields below. Then change `Build Parameters.vi` to name scenarios
from `Raw` and `Unit`, for example `0x7D00 Celsius`.

`Parameters.ctl` fields:

| Field | Type |
| --- | --- |
| Raw | U16 |
| Unit | `Temperature Unit.ctl` |
| Expected Temperature | DBL |
| Expected Error Code | I32 (0 = no error) |

Test method: call the VI, assert the error code, and when no error is
expected assert the temperature within 0.001.

Fill `Parameters.vi` with these six cases:

| Raw | Unit | Expected Temperature | Expected Error Code |
| --- | --- | --- | --- |
| 0x0000 | Celsius | -40.0 | 0 |
| 0x7D00 | Celsius | 125.0 | 0 |
| 0x313E | Celsius | 25.0 | 0 |
| 0x7D00 | Fahrenheit | 257.0 | 0 |
| 0x7D01 | Celsius | NaN | 5100 |
| 0xFFFF | Celsius | NaN | 5100 |

All values follow from the specification above. 0x313E (12606) gives
24.99969 °C, so that case relies on the 0.001 tolerance. 0x7D01 is the first
raw value out of range.

Keep the code under test correct. Spike 01 and later tests plant bugs in
copies, not in this fixture.

## Fixture C: Signal Router (richer shapes)

Covers shapes that parameterized tests commonly use and fixtures A and B do not (see
"Typical parameterized tests" in `docs/mcp-tools.md`): enum item text
with ` | `, `+`, `-` and `()`; an array-of-clusters field; a nested
cluster; scenario names generated from one field, with repeats; two test
methods sharing the cases. Synthetic: the routes below are made up for the
fixture.

### Status (2026-11-28)

Generated in LabVIEW 2026:

- `Signal.ctl`: typedef enum `uint16{VIN+ | GND, VIN- | GND, SENSE (J2) |
  AGND, None}`.
- `Route Signal.vi`, from `aixml/Route Signal.xml`. Checked against the
  table: `SENSE (J2) | AGND` inverted gives relays [(1, 0, on)] and mux
  Hi 6, Lo 5; `VIN- | GND` gives [(0, 1, off), (0, 2, on)] and 2/0.

Hand tasks for Anton:

1. Create `Signal Router.lvproj` in `fixtures/Signal Router/` and add the
   VI and the typedef. Replace the `Signal` control of `Route Signal.vi`
   with `Signal.ctl` (same connector pane terminal).
2. Create `Route Signal Test.lvclass` with **Tools » LUnit » New
   Parameterized Test...**, with the `Parameters.ctl` fields and the two
   test methods below. Change `Build Parameters.vi` to name scenarios
   `Route %s` from `Signal` only, so names repeat on purpose.
3. Leave `Parameters.vi` empty. The seven cases are written with the MCP
   tools: that is the fixture C test.

### Code under test

`fixtures/Signal Router/Route Signal.vi`

| Terminal | Type | Notes |
| --- | --- | --- |
| Signal | `Signal.ctl` | Route to set up |
| Inverted | bool | Swap the multiplexer's Hi and Lo |
| error in / error out | error cluster | Passed through |
| Relays | array of cluster {I32 Port, I32 Line, bool On} | Relays to set, in order |
| Mux | cluster {U32 Hi, U32 Lo} | Multiplexer channels |

Specification (route table):

| Signal | Relays (Port, Line, On) | Mux Hi, Lo |
| --- | --- | --- |
| `VIN+ \| GND` | (0, 1, on), (0, 2, off) | 1, 0 |
| `VIN- \| GND` | (0, 1, off), (0, 2, on) | 2, 0 |
| `SENSE (J2) \| AGND` | (1, 0, on) | 5, 6 |
| `None` | none | 0, 0 |

Inverted swaps Hi and Lo and leaves the relays as they are.

### Parameterized test (by hand)

`Parameters.ctl` fields:

| Field | Type |
| --- | --- |
| Signal | `Signal.ctl` |
| Inverted | bool |
| Expected Relays | array of cluster {I32 Port, I32 Line, bool On} |
| Expected Mux | cluster {U32 Hi, U32 Lo} |

Test methods: `Test Route Sets Relays.vi` asserts `Relays` equals
`Expected Relays`; `Test Route Sets Mux.vi` asserts `Mux` equals
`Expected Mux`.

Cases, all from the table above (names as `Build Parameters.vi` makes them):

| # | Name | Signal | Inverted | Expected Relays | Expected Mux |
| --- | --- | --- | --- | --- | --- |
| 0 | Route VIN+ \| GND | VIN+ \| GND | false | (0,1,on), (0,2,off) | 1, 0 |
| 1 | Route VIN- \| GND | VIN- \| GND | false | (0,1,off), (0,2,on) | 2, 0 |
| 2 | Route SENSE (J2) \| AGND | SENSE (J2) \| AGND | false | (1,0,on) | 5, 6 |
| 3 | Route None | None | false | none | 0, 0 |
| 4 | Route VIN+ \| GND | VIN+ \| GND | true | (0,1,on), (0,2,off) | 0, 1 |
| 5 | Route SENSE (J2) \| AGND | SENSE (J2) \| AGND | true | (1,0,on) | 6, 5 |
| 6 | Route None | None | true | none | 0, 0 |

Tool checks this fixture is for: describe shows the enum items intact and
`Expected Relays: array of {Port: I32, Line: I32, On: bool}`; get marks
#4 to #6 as repeated names; a planted bug in a copy (for example Hi and Lo
not swapped) fails #4 and #5 in `Test Route Sets Mux.vi` only, reported as
"1 of 2 methods".
