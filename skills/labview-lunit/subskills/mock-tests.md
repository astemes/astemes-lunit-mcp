# Tests with an LMock mock

LMock (lmock.astemes.com) makes a mock class from an interface. The
mock inherits from it, so the code under test accepts it. A class that is
not an interface cannot be mocked.
`lmock_create_mock` adds three kinds of VI:
- `Create.vi`;
- one override per dynamic dispatch method, which records the call;
- one `When <method>.vi` per method that has outputs, which sets the
  outputs the next call returns.

## Two kinds of test, never both in one method

**A call test.** It checks that the code makes the call with the right
inputs. Its only assertion is `Verify.vi`.

```json
"mock": {"class": ".../Mock Serial.lvclass",
         "expect": {"vi": "Write.vi", "in": {"write buffer": "MEASURE:VOLTAGE?"}},
         "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
"assert": {"kind": "verify", "description": "..."}
```

Give `when` replies for the calls the code needs to finish without error. A
success reply keeps the code on its normal path. With an error reply the
server clears the error before `Verify.vi`, so "logs the failed call" is a
call test like any other.

**A reply test.** It checks what the code does with a reply. It sets no
`expect` and calls no `Verify.vi`. Its one assertion is one of:
- `equal`, on the output, or on one element of it
  (`"actual": "@Status.channels[1].output.voltage"`). A binary reply, such as a
  PNG, is given as `{"hex": "89504E..."}`;
- `error`, with the spec's code. For this, set the error reply with the
  When VI's input `error out`:
  `"in": {"error out": {"status": true, "code": 56, "source": "timeout"}}`.

**A mock supplies only what the other side does, never the behaviour under
test.** When the specification says the *code* rejects a value (a limit, a
wrong state), do not let the mock answer with that error: the test would pass
whether or not the code checks anything. Let the mock reply with success and
expect the documented error from the code. If the code sends the value or
clamps it instead, the test fails, and that is the finding to report. A mock
answers with an error only when the document says that the *device* sends it.

## Expectations

| `times` | Meaning |
| --- | --- |
| `One` (default) | exactly one call that matches |
| `Exactly` | exactly N; give `"args": {"Expected Number of Calls": N}` |
| `At Least` | at least N; give `"args"` as for `Exactly` |
| `One or More` | one or more |
| `Never` | no call; without `in` whatever its inputs are, with `in` no call with those inputs |

| `match` | Compares inputs |
| --- | --- |
| `Identical Inputs` (default) | equal; use for commands and protocol strings |
| `Tolerant Inputs` | numbers within a tolerance; use for measured values |
| `Matching String Inputs` | a string pattern |
| `Ignore Inputs` | not at all; use when only the count matters. Leave `in` out |

Choose the loosest comparison that still tests the behaviour.

An expectation counts only the calls that match. `One` with `Identical
Inputs` passes when the code also makes a second call with other inputs. To
claim "and no other call", test the number of calls with `Ignore Inputs` too.

A JSON request body goes in as `{"json": {...}}` in `expect.in`. It is
matched by content: any spacing, and numbers in any decimal form. The tool
switches the expectation to `Matching String Inputs` by itself.

## Inject

Pass the mock into the code under test where the code receives the
collaborator. Usually that is the constructor:
`{"vi": ".../Create.vi", "in": {"Serial": "@mock"}}`.

The mock wire runs through every mock step to `Verify.vi` by itself. Code
that takes two collaborators gets two mocks with `"mocks"`
([../references/method-spec.md](../references/method-spec.md)).

## Mocks and cases

When the cases are the same calls with other data, make the class
parameterized and put `"@<field>"` in the mock inputs. Examples:
- one case per command, with its expected bytes;
- one case per reply, with its expected value.

One method then covers every case
([parameterized-tests.md](parameterized-tests.md)).
