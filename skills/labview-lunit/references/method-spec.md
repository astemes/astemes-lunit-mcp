# Method specs for `lunit_write_test_methods`

You describe each test method in JSON. The server reads the terminals of
every VI you name and writes the complete AIXML: constants, types, uids, and
the mock, object and error wires.

Use full paths for VIs. Mock VIs (`Create.vi`, the expected call, `When`
VIs) are named relative to the mock class folder.

## A call test (mock, Verify only)

```json
{"name": "Test Read Voltage Sends Measure Command",
 "description": "Read Voltage asks for the voltage with MEASURE:VOLTAGE? (manual 4.2).",
 "mock": {"class": "C:/p/Tests/Mock Serial/Mock Serial.lvclass",
          "expect": {"vi": "Write.vi", "times": "One", "match": "Identical Inputs",
                     "in": {"write buffer": "MEASURE:VOLTAGE?"}},
          "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
 "steps": [{"vi": "C:/p/Driver/Create.vi", "in": {"Serial": "@mock"}},
           {"vi": "C:/p/Driver/Read Voltage.vi"},
           {"vi": "C:/p/Driver/Destroy.vi"}],
 "assert": {"kind": "verify",
            "description": "Read Voltage writes MEASURE:VOLTAGE? once (manual 4.2)"}}
```

- `times` and `match`: the tables in
  [../subskills/mock-tests.md](../subskills/mock-tests.md).
- `when` sets the replies that the code needs in order to finish.

## A value test (mock reply, one Pass If Equal)

```json
{"name": "Test Read Voltage Returns Volts From Reply", "description": "...",
 "mock": {"class": ".../Mock Serial.lvclass",
          "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
 "steps": [{"vi": ".../Create.vi", "in": {"Serial": "@mock"}},
           {"vi": ".../Read Voltage.vi"}, {"vi": ".../Destroy.vi"}],
 "assert": {"kind": "equal", "actual": "@Voltage",
            "expected": {"value": 0.1234, "label": "Expected voltage (V)"},
            "delta": 1e-9, "description": "Read Voltage returns 0.1234 V for reply +0.1234V (manual 4.2)"}}
```

## An error test (mock error reply, one Pass If Specific Error)

```json
"mock": {"class": "...", "when": [{"vi": "Read.vi",
         "in": {"error out": {"status": true, "code": 56, "source": "timeout"}}}]},
"assert": {"kind": "error", "codes": [56], "description": "..."}
```

The check goes after the last step that is not Destroy or Close. To place
it elsewhere, give `"after": <step index>`.

In a parameterized class a code may be a case field:
`"codes": ["@Expected Error Code"]`.

## A text or NaN test (one Pass If)

- `{"kind": "contains", "actual": "@error out.source", "expected": "out of range"}`:
  the output text holds the expected text. Use it when the document gives
  the words but not the whole string.
- `{"kind": "equal", "actual": "@Temperature", "expected": "NaN"}`: the output is
  NaN. In a parameterized class give NaN its own method: a case field that
  holds NaN never equals an output.

## Setup and Teardown (steps only)

```json
{"name": "Setup", "description": "Writes the settings file that each test reads.",
 "steps": [{"vi": ".../Write Settings.vi", "in": {"Path": "C:/p/Tests/tmp/settings.ini"}}]}
```

LUnit runs `Setup` before and `Teardown` after **each** test method, and once
per case in a parameterized class (`"@<case field>"` works). Use them for a
precondition outside the code: a file the user allowed a test to touch, a
backup to restore. No mock, no assertion, and no value reaches the test
method: a mock or an object under test is made in the method itself. A
failed `Setup` fails every test of the class with `SETUP ERROR`. In a
`Teardown`, give `"expect_error": true` to a step that may fail, so that the
steps after it run. Write them, convert them and add them together with the
test methods.

## Values in `"in"`

| Write | Means |
| --- | --- |
| `"text"`, `1.5`, `true`, `[1,2]`, `{"field": ..}` | a constant, typed from the terminal (a cluster as an object, an enum by its item name) |
| `{"value": 0.1234, "label": "Expected voltage (V)"}` | a constant with a readable label |
| `"@mock"` | the mock object |
| `"@Reply"` | the case field `Reply` (parameterized class) |
| `"@Voltage"` | the latest step output labelled `Voltage` |
| `"@1.Voltage"` | output `Voltage` of step 1 (0-based) |
| `"@Status.channels[1].output.voltage"` | one element of a cluster or array output (unbundled and indexed for you); the `expected` constant takes that element's type |
| `"@Data#size"`, `"@Status.channels#size"` | the number of elements of an array output, or of bytes of a string output (for `actual`: "the PNG is not empty", "8 channels") |
| `{"hex": "89504E47"}` | binary data in a string (a PNG, a waveform), byte by byte |
| `{"json": {"action": "set", "voltage": 2}}` | in `expect.in` only: a JSON request body, matched by content (any spacing, `2` = `2.000`), not as exact text. The other string inputs of that call are still matched exactly. Use it when the documents give the fields but not the formatting; do not read the code to find the formatting |
| `{"json": {"voltage": "@Voltage"}}` | in a parameterized class: a case field's value inside the JSON body (a String, Boolean or number field), filled in at run time |
| `{"class": "C:/p/Driver/Driver.lvclass"}` | the class's default object: the start for a class with no constructor, or an expected object |
| `"2026-01-31T12:00:00Z"` | a time stamp, always with its time zone |
| `{"State": "@State", "Power": 1.5}` | a cluster with any of the values above in its fields; give every field. Arrays work the same way |
| `{"contains": "VOLT"}`, `{"exact": "MEAS?"}` | in `expect.in` only: the string input holds, or is, this text |

Class inputs that you do not give are filled with the latest object of
their class (or a child of it), or the mock. Error wires are threaded for
you.

- **Typedefs.** Terminals show their typedef. An `expected` value gets the
  type of `actual`, typedefs included, so whole clusters and enum arrays
  compare as they are.
- **Error input.** To start a step with an error, give its `error in` as a
  value: `{"status": true, "code": 7, "source": "test"}`. When the assertion
  is `verify` or `equal`, add `"expect_error": true` to that step: the code
  passes the error on, and it would skip the assertion.

## A step that is expected to fail

When a step returns an error by design and later steps must still run, add
`"expect_error": true` to it: the error is cleared after the step. Do not
leave the error terminals of a helper off to get around the error: without a
wire LabVIEW may run the helper before the steps it depends on. The same
goes for the last step when the assertion reads another output than its
error: without `"expect_error"` the error fails the test. A mock's
error reply and an assertion on `"@error out.code"` need nothing: the server
clears the error before the assertion.

## Several mocks

```json
"mocks": {"Port": {"class": ".../Mock Serial.lvclass", "when": [...]},
          "Log": {"class": ".../Mock Log.lvclass", "expect": {...}}},
"steps": [{"vi": ".../Create.vi", "in": {"Serial": "@Port", "Log": "@Log"}}, ...],
"assert": {"kind": "verify", "mock": "Log", "description": "..."}
```

## Parameterized

Use `"@<field>"` anywhere: in mock inputs, step inputs, `expected`. The
server unbundles only the fields that are used. One method then covers
every case.
