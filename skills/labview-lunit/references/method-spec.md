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

- `times`: `One` (the default), `Exactly`, `At Least`, `One or More`,
  `Never`.
  - `Exactly` and `At Least` take their count in `expect.args`, for example
    `{"Expected Number of Calls": 2}`.
- `match`: `Identical Inputs` (the default), `Ignore Inputs`,
  `Matching String Inputs`, `Tolerant Inputs`.
- `when` sets the replies that the code needs in order to finish.

## A value test (mock reply, one Pass If Equal)

```json
{"name": "Test Reply Is Parsed", "description": "...",
 "mock": {"class": ".../Mock Serial.lvclass",
          "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
 "steps": [{"vi": ".../Create.vi", "in": {"Serial": "@mock"}},
           {"vi": ".../Read Voltage.vi"}, {"vi": ".../Destroy.vi"}],
 "assert": {"kind": "equal", "actual": "@Voltage",
            "expected": {"value": 0.1234, "label": "Expected voltage (V)"},
            "delta": 1e-9, "description": "+0.1234V reads as 0.1234 V (manual 4.2)"}}
```

## An error test (mock error reply, one Pass If Specific Error)

```json
"mock": {"class": "...", "when": [{"vi": "Read.vi",
         "in": {"error out": {"status": true, "code": 56, "source": "timeout"}}}]},
"assert": {"kind": "error", "codes": [56], "description": "..."}
```

The check goes after the last step that is not Destroy or Close. To place
it elsewhere, give `"after": <step index>`.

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

Class inputs that you do not give are filled from their chain: the object of
the code under test, or the mock. Error wires are threaded for you.

## Parameterized

Use `"@<field>"` anywhere: in mock inputs, step inputs, `expected`. The
server unbundles only the fields that are used. One method then covers
every case.
