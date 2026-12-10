# Test methods from a short spec

Spike 03, WP 3 and WP 4. The goal is fewer tokens per test method: the agent
describes the test, and the server writes the AIXML.

Before this, an agent read each callee's terminals with the provider. That
output was long. It then wrote 30-60 lines of AIXML by hand, with uids,
nets and constants. Run 8 cost about 24k tokens per method, most of it
there.

## `Read Terminals.vi` (command `terminals`)

Input: `VI Path`. Output: `Report`. It opens the VI in the calling
application instance (the project's context), reads only, and closes the
reference.

Report:

```
<qualified VI name, e.g. Driver.lvclass:Read Voltage.vi>
\x1eT<TAB><terminal index><TAB><in|out><TAB><wiring rule><TAB><label>
<Describe Type.vi rows for that control's value>
...
```

- Terminal index comes from the position in `ConnectorPane.Controls[]`
  (null entries skipped). Measured 2026-11-29: it equals the connector-pane
  index the AIXML `conIdx` uses (Pass If Specific Error.vi: error out 0,
  LUnit Test Case Out 3, Error Codes 6, Description 7, error in 8, Assert
  error 10, LUnit Test Case In 11).
- The wiring rule is printed as LabVIEW returns it (1 required,
  2 recommended, 3 optional).
- A class terminal's type row reads `LabVIEW Class Instance`.

`Describe Type.vi` is `Describe Parameters.vi` for any value (a variant)
instead of a class's private data. Each row is path TAB type TAB typedef TAB
enum items, joined by 0x1F.

Measured 2026-11-29: a Call to `Describe Type.vi` converted only after the
active project was closed (`lvai_close_active_project`). Until then every
convert calling it answered error 53.

## `lunit_terminals(vi)`

Short form for an agent: the name, then `in|out <label>[*]: <AIXML type>`.
Results are cached by file time.

## `lunit_write_test_methods(test_class, specs)`

The builder is in `server/src/lunit_mcp/spec.py`. It needs no LabVIEW apart
from `terminals`.

```json
{"name": "Test Read Voltage Sends Measure Command",
 "description": "VI description",
 "mock": {"class": ".../Mock Serial.lvclass",
          "expect": {"vi": "Write.vi", "times": "One", "match": "Identical Inputs",
                     "in": {"write buffer": "MEASURE:VOLTAGE?"}},
          "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
 "steps": [{"vi": ".../Driver/Create.vi", "in": {"Serial": "@mock"}},
           {"vi": ".../Driver/Read Voltage.vi"},
           {"vi": ".../Driver/Destroy.vi"}],
 "assert": {"kind": "verify", "description": "..."}}
```

Wiring:

- **Mock chain.** `<mock>/Create.vi`, then the expectation
  (`LMock.lvlib:<times>.vi`, instance `LMock <times>.lvlib:<times> <match>.vi`),
  then the expected call, then each `When` VI. The class wire runs through
  all of them.
- **Subject chain.** The steps in order. The class output of each step feeds
  the class input of the next one that is not given.
- **Error chain.** The test method has no `error in`. The first call's
  `error in...` input is left unwired; from there the chain runs through
  every call's `error in...` input to the method's `error out`.
  - A `When` VI's input `error out` is the error the mocked call returns. It
    is not the chain. Give it in `in` to test an error reply.
- **Values.** A value can be:
  - a JSON literal, typed from the terminal;
  - `{"value", "label"}`, for a labelled constant;
  - `@mock`;
  - `@<case field>` (parameterized classes get an `Unbundle By Name` of only
    the fields used);
  - `@<output label>`, the latest step with that output;
  - `@<step>.<output label>`.
  - `@<output label>.<field>[<index>]...`: one element of a cluster or array
    output, through `Unbundle By Name` and `Index Array` nodes. The
    `expected` constant takes that element's type.
  - `@<output>#size` (after any element path): the number of elements of
    an array (`Array Size`) or of bytes of a string (`String Length`), an
    I32, for the `actual` of an `equal`. Measured 2026-11-30: both nodes
    from AIXML gave 5 for `abcde` and 3 for a 3-element array.
  - `{"hex": "89504E..."}` for binary data in a string. Each byte becomes an
    AIXML `\XX` escape. Measured 2026-11-29: `\FF\D8\00\2C\80` gives the
    bytes 255 216 0 44 128.
- **JSON bodies.** `{"json": {...}}` in `expect.in` makes the expectation
  `Matching String Inputs`. LMock's comparator matches each string input with
  LabVIEW's Match Pattern (expected is the pattern) and compares other
  inputs with Equal.
  - The JSON becomes an anchored pattern. It allows whitespace between
    tokens, and a number `2` also matches `2.000`.
  - The other string inputs of the call become exact, escaped, anchored
    patterns.
  - A case field (`"@<field>"`) can be a value inside the JSON body, or
    another string input of the call. The pattern is then built at run time
    (`Concatenate Strings`): a String field is escaped for Match Pattern
    with one `Search and Replace String` per special character (the
    backslash first) and put in quotes in a body; a number field is
    formatted with `%.;%#.12f` (`%d` for integers), escaped and followed by
    `\.?0*`; a Boolean field selects `true` or `false`. Other field types
    are refused. In a plain class, `"@..."` text in a body is literal.
  - Measured 2026-11-30 on a probe VI built from the builder's own AIXML,
    with LabVIEW's Match Pattern: case `{2.5, 3, true, "a.b*"}` matched
    `{"voltage": 2.50, "ch":3, "on": true, "name":"a.b*"}`; case
    `{0.1, -2, false, "x"}` matched `{"voltage":0.1000,"ch":-2,...}`;
    case `{2, 3, true, "a.b"}` did not match a body with name `"aXb"`.
    `%.;%#.12f` gave `2.5` for 2.5 and `2` for 2.0.
  - Measured 2026-11-29 with Match Pattern: the pattern for
    `{"action":"set","voltage":2,...}` matched the compact text and a spaced
    text with `2.000000`. It did not match `voltage":3` or text with a prefix.
  - End to end on the client driver, `Set Output` with voltage 2.5: the JSON test
    passed and a copy expecting voltage 3 failed.
- **Assertions** (one per method):
  - `verify`: `Verify.vi` on the mock wire.
  - `equal`: Pass If Equal. `actual` is a step output; the `expected`
    constant is typed from it; `delta` is optional.
  - `error`: Pass If Specific Error, placed after the last step that is not
    Destroy or Close, or after step `after`. The steps after it take its
    error out.
- **Refusals before writing:**
  - an unknown input;
  - a constant on a class input;
  - a missing required input;
  - an unknown case field;
  - no assertion description;
  - a name that does not start with Test;
  - a method that already exists;
  - a path that is too long.

It takes a list of specs and checks all of them before it writes any. It
writes each AIXML to `%TEMP%\lunit-mcp\methods\<method>.xml`. It replies
with one line per method (`<AIXML> -> <VI path>`) and one VI per project class
to open first. The provider resolves project VIs only when they are open
(codegen-provider.md, D1).

Then convert each file with the provider's short convert
(`lvai_convert_aixml_to_vi`, about 150 tokens per answer), not
`lvai_generate_vi`. Generate validates, cannot resolve the project's
classes, and answers about 3k tokens. Finish them all with
`lunit_add_test_methods(test_class, vi_paths)`, which also runs the class.

Per class of N methods, that is 3 + N calls: write, open, N converts, add.

## Measured (2026-11-29, LMock Serial Driver example, scratch copy)

- verify spec (Write with `MEASURE:VOLTAGE?`): generated, finished, passed.
- equal spec (reply `+0.1234V`, expected 0.1234, delta 1e-9): passed.
- Negative control (expect `MEASURE:CURRENT?`): failed with
  "Write.vi Expected Once but Never Called with Expected Inputs".
- error spec (When Read replies error 56, Pass If Specific Error 56): passed.
- Parameterized spec (`@Reply`, `@Expected Voltage`) on a new class from
  `lunit_create_test`: passed. `remove_labels` on its `Parameters.vi`
  afterwards found no free label left.
- Two specs in one `lunit_write_test_methods` call, two
  `lvai_convert_aixml_to_vi`, one `lunit_add_test_methods`: both executable,
  3 of 3 passed.
- The generator reports `ok: false` (not executable) before
  `lunit_add_test_method`, as for skeletons. That is expected.

## Not yet

- Converting from the server (as an MCP client of the provider) would save
  the N convert calls. That needs a provider adapter, decision D-B.
