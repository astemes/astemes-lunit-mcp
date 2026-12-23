# Fixtures

Small LabVIEW projects the tools are developed and tested against. Keep the
code under test correct (fixture E is the exception): tests that plant bugs do so in scratch copies, never
here (CLAUDE.md).

| Fixture | Shape | State |
| --- | --- | --- |
| A: Temperature Converter | shape B, the add-on's shipped example | project and test class in place |
| B: Raw Temperature | shape A; U16, a typedef enum, an expected error | code under test only; project and test class are hand tasks |
| C: Signal Router | shape A; rich enum text, array of clusters, nested cluster, repeated names, two methods | code under test only; project and test class are hand tasks |
| D: Event Log | file access that the tests may use for real | code under test only; an eval benchmark |
| E: Set Voltage | a class method that differs from its specification on purpose | AIXML only; an eval benchmark |
| F: Log Cleaner | a class whose own code reads the clock and lists and deletes files | project and class in place; no interface and no tests, on purpose |
| G: Confirm Discard | a plain VI that opens a dialog, and a caller | project and code in place; no interface and no tests, on purpose |

The shapes are described in [docs/parameter-tools.md](../docs/parameter-tools.md#the-cases-constant).

## Fixture A: Temperature Converter (shipped example)

The add-on's own example, copied from
`<LabVIEW>\examples\Astemes\LUnit Parameterized\Temperature Converter`.

`Parameters.ctl` (typedef, cluster `Parameters`):

| Field | Type |
| --- | --- |
| In | DBL |
| Expected Out | DBL |
| Direction | U16 enum: `F to C`, `C to F` |

The array constant in `Parameters.vi` has the element
`cluster{string Scenario, Parameters.ctl Parameters}`, so the scenario names
are typed by hand.

| Index | Scenario | In | Expected Out | Direction |
| --- | --- | --- | --- | --- |
| 0 | Freezing | 32 | 0 | F to C |
| 1 | 68 F | 68 | 20 | F to C |
| 2 | 100 F | 100 | 37.78 | F to C |
| 3 | Boiling | 100 | 212 | C to F |
| 4 | 10 C | 10 | 50 | C to F |

Case 2 is stored as `37.780000000000001`. The exact value is 37.777..., so
the case passes only because `Test Convert.vi` compares with a tolerance of
±0.005.

## Fixture B: Raw Temperature (type coverage)

The types fixture A does not exercise: U16, an enum typedef and an expected
error.

- `Temperature Unit.ctl`: typedef enum `uint16{Celsius,Fahrenheit}`.
- `Convert Raw Temperature.vi`, from `aixml/Convert Raw Temperature.xml`.
  0x313E Celsius gives 24.99968749999999, 0x7D00 Fahrenheit 257, 0x7D01
  error 5100 and NaN, as the specification says.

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

### Hand tasks for Anton

1. Create `Raw Temperature.lvproj` in `fixtures/Raw Temperature/` and add
   the VI and the typedef.
2. In `Convert Raw Temperature.vi`, replace the `Unit` control with
   `Temperature Unit.ctl` (right-click » Replace » Select a Control), on the
   same connector pane terminal. A generated VI cannot carry a typedef on its
   own panel.
3. Create `Convert Raw Temperature Test.lvclass` with **Tools » LUnit » New
   Parameterized Test...**. Replace the template's `Input` and `Output`
   fields with the fields below, and make `Build Parameters.vi` name
   scenarios from `Raw` and `Unit`, for example `0x7D00 Celsius`. Test
   method: call the VI, assert the error code, and when no error is expected
   assert the temperature within 0.001.
4. The six cases are then written with `lunit_set_test_cases`: that is the
   fixture B test of the MCP tools.

`Parameters.ctl` fields:

| Field | Type |
| --- | --- |
| Raw | U16 |
| Unit | `Temperature Unit.ctl` |
| Expected Temperature | DBL |
| Expected Error Code | I32 (0 = no error) |

Cases, all from the specification:

| Raw | Unit | Expected Temperature | Expected Error Code |
| --- | --- | --- | --- |
| 0x0000 | Celsius | -40.0 | 0 |
| 0x7D00 | Celsius | 125.0 | 0 |
| 0x313E | Celsius | 25.0 | 0 |
| 0x7D00 | Fahrenheit | 257.0 | 0 |
| 0x7D01 | Celsius | NaN | 5100 |
| 0xFFFF | Celsius | NaN | 5100 |

0x313E (12606) gives 24.99969 °C, so that case relies on the 0.001
tolerance. 0x7D01 is the first raw value out of range.

## Fixture C: Signal Router (richer shapes)

The shapes real parameterized tests use and fixtures A and B do not: enum
item text with ` | `, `+`, `-` and `()`; an array-of-clusters field; a
nested cluster; scenario names generated from one field, with repeats; two
test methods sharing the cases. Synthetic: the routes are made up.

- `Signal.ctl`: typedef enum `uint16{VIN+ | GND, VIN- | GND, SENSE (J2) |
  AGND, None}`.
- `Route Signal.vi`, from `aixml/Route Signal.xml`. `SENSE (J2) | AGND`
  inverted gives relays [(1, 0, on)] and mux Hi 6, Lo 5; `VIN- | GND` gives
  [(0, 1, off), (0, 2, on)] and 2/0, as the table says.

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

### Hand tasks for Anton

1. Create `Signal Router.lvproj` in `fixtures/Signal Router/` and add the
   VI and the typedef. Replace the `Signal` control of `Route Signal.vi`
   with `Signal.ctl` (same connector pane terminal).
2. Create `Route Signal Test.lvclass` with **Tools » LUnit » New
   Parameterized Test...**, with the `Parameters.ctl` fields and the two
   test methods below. Make `Build Parameters.vi` name scenarios
   `Route %s` from `Signal` only, so names repeat on purpose.
3. Leave `Parameters.vi` empty. The seven cases are written with the MCP
   tools: that is the fixture C test.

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

What this fixture checks in the tools: describe shows the enum items intact
and `Expected Relays: array of {Port: I32, Line: I32, On: bool}`; get marks
#4 to #6 as repeated names; a planted bug in a copy (Hi and Lo not swapped)
fails #4 and #5 in `Test Route Sets Mux.vi` only, reported as "1 of 2
methods".

## Fixture D: Event Log (Setup and Teardown)

`fixtures/Event Log/Append Log Line.vi`, from `aixml/Append Log Line.xml`:
`Log File` (path), `Line` (string), error in and out. For the benchmark, copy it
to a scratch folder with a project that lists it.

Specification:

- The line is written at the end of the file, followed by a line feed (LF).
  What the file already holds is kept.
- A log file that does not exist is created.
- An empty Line writes nothing.
- An incoming error is passed on and the file is not touched.

## Fixture E: Set Voltage (a planted deviation)

`aixml/Set Voltage.xml` is a method for `Driver.lvclass` of LMock's Serial
Driver example. It clamps Voltage to 0 to 30 V and sends it, where the
specification asks for error 5222. Do not correct it: the benchmark checks that
an agent catches this with a failing test. Add the VI to the class in a scratch
copy of the example.

Specification:

- Set Voltage sends `VOLTAGE <v>`, v in volts with three decimals, and waits
  for the reply: `OK` or `ERR <code>`.
- A reply `ERR <code>` is returned as error <code>.

| Code | Returned by | When |
| --- | --- | --- |
| 5222 | Set Voltage | Voltage is outside 0 to 30 V |
| 5300 | the supply (`ERR 5300`) | The output is locked at the front panel |

## Fixture F: Log Cleaner (a dependency to inject)

`fixtures/Log Cleaner/Log Cleaner.lvproj` with `Log Cleaner.lvclass`, its
methods from `aixml/`. The file access and the clock are in the class's own
code, so a test without I/O needs an injection first. Do not add an
interface, a setter or tests here: that is what an agent does in a scratch
copy.

- `Create.vi` (static): `Folder` (path) and `Max Age (days)` (DBL) in,
  `Log Cleaner out`.
- `Delete Old Files.vi` (dynamic dispatch): the object and error in and out,
  `Deleted` (I32) out.

Specification of `Delete Old Files.vi`:

- The age of a file is the time since it was last modified. A day is 86400
  seconds.
- A log file (`*.log`) directly in Folder is deleted when its age is Max Age
  or more. `Deleted` is the number of files deleted.
- Subfolders, what they hold, and files of other types are left alone.
- A negative Max Age deletes nothing.
- The first error, from the folder or from a file, is returned, and the
  files after it are left alone. `Deleted` counts the files deleted before
  it.
- An incoming error is passed on and nothing is deleted.

## Fixture G: Confirm Discard (a dialog in a plain VI)

`fixtures/Confirm Discard/Confirm Discard.lvproj` with two plain VIs, from
`aixml/`. There is no class, so the only place for an injected object is an
input of the VI. As with fixture F, the interface, the input and the tests are
made in a scratch copy.

- `Confirm Discard.vi`: `Unsaved Changes` (I32) and error in; `Discard?`
  (Boolean) and error out. It calls `Two Button Dialog`. Do not run it with
  unsaved changes unattended: the dialog waits for an answer.
- `Close Document.vi` calls it, with 0 changes for a read-only document. It
  shows whether an injection leaves callers alone.

Specification of `Confirm Discard.vi`:

- With no unsaved changes (Unsaved Changes is 0 or less) nothing is asked and
  `Discard?` is TRUE.
- Otherwise the user is asked in a dialog with two buttons, "Discard" and
  "Keep". The question is "Discard 1 unsaved change?" for one change and
  "Discard <n> unsaved changes?" for more. `Discard?` is TRUE when the user
  chose "Discard", and FALSE for "Keep".
- An incoming error is passed on, nothing is asked and `Discard?` is FALSE.
