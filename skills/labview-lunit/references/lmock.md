# LMock

LMock (lmock.astemes.com) makes a mock class from a class or interface. The
mock inherits it, so the code under test accepts it wherever it accepts the
real object. Make it with `lmock_create_mock(project, interface)`; it adds
`Create.vi`, one override per dynamic dispatch method, and one
`When <method>.vi` per method that has outputs.

## The pattern (from LMock's Serial Driver example)

Test that a call happens with the right inputs:

```
1. Mock Serial.lvclass:Create.vi                     -> the mock
2. LMock.lvlib:One.vi (instance One Identical Inputs) -> "expect exactly one call ..."
3. Mock Serial.lvclass:Write.vi (write buffer = "MEASURE:VOLTAGE?")
                                                     -> "... of Write with these inputs"
4. Driver.lvclass:Create.vi (Serial = the mock), Read Voltage.vi, Destroy.vi
5. LMock Verifier.lvclass:Verify.vi (Mock = the mock from step 3, Description)
```

Test what the code does with an answer:

```
1. Mock Serial.lvclass:Create.vi
2. Mock Serial.lvclass:When Read.vi (read buffer = "+0.1234V")  -> canned output
3. Driver.lvclass:Create.vi (Serial = the mock), Read Voltage.vi -> Voltage, Destroy.vi
4. Pass If Equal.vim (Expected 0.1234, Actual Voltage, Description)
```

Order: the expectation (`One`, `Exactly`, ...) is set **before** the
expected call; `When` VIs set outputs for later calls; then inject, act,
verify. Pass the same mock wire on through every step; the mock out of the
last step goes to `Verify.vi`.

AIXML for steps 1-3 of the first pattern (terminal names from LMock's
generated mocks; check yours with the provider's terminal-names operation,
because the names follow the interface):

```xml
<Call target="Mock Serial.lvclass\3ACreate.vi" inputs="error in (no error):4101.value" outputs="Mock Class Generator out:1100.m,error out:1100.e" uid="1100" uid_parent="root"/>
<Call adapt="true" target="LMock.lvlib\3AOne.vi" instance="LMock One.lvlib\3AOne Identical Inputs.vi" inputs="Mock in:1100.m,error in (no error):1100.e" outputs="Mock out:1110.m,error out:1110.e" uid="1110" uid_parent="root"/>
<Call target="Mock Serial.lvclass\3AWrite.vi" inputs="Serial in:1110.m,write buffer:1001.value,error in (no error):1110.e" outputs="Serial out:1120.m,return count:,error out:1120.e" uid="1120" uid_parent="root"/>
```

LMock is installed in `<LabVIEW>\vi.lib\Astemes\LMock\` (for example
`...\vi.lib\Astemes\LMock\Verify.vi`); read terminal names there with the
provider's terminal-names operation.

A mock's `Create.vi` output is named `Mock Class Generator out`, and a
`When` VI's error input is named `error out` (it is the error the mocked
call will return).

## Expectations

Each is a polymorphic VI in `LMock.lvlib`; the instance chooses how the
inputs of the expected call are compared.

| Wrapper | Meaning | Extra input |
| --- | --- | --- |
| `One.vi` | exactly one call | |
| `Exactly.vi` | exactly N calls | `Expected Number of Calls` |
| `At Least.vi` | at least N calls | |
| `One or More.vi` | one or more | |
| `Never.vi` | no call | |

Instances: `<Wrapper> Identical Inputs.vi` (inputs equal), `... Ignore
Inputs.vi` (any inputs), `... Matching String Inputs.vi` (string pattern),
`... Tolerant Inputs.vi` (numbers within `Tolerance`). The instance library
is `LMock <Wrapper>.lvlib`, for example
`instance="LMock Exactly.lvlib\3AExactly Tolerant Inputs.vi"`.

Choose the loosest comparison that still tests the behaviour: identical for
commands and protocol strings, tolerant for measured numbers, ignore when
only the count matters.

## When you cannot mock

LMock mocks what the code receives. If the effect is created inside the code
(a file opened by path, a VISA session opened inside a VI), there is nothing
to inject: stop and ask the user (SKILL.md, rule 2).
