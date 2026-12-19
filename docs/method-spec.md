# Test methods from a short spec

The agent describes a test method in a short JSON spec, and the server writes
the whole AIXML: terminal names, types, constants, uids and wires. A typical
method is a spec of 10 to 15 lines and one short convert answer, about 8 k
tokens per method for an agent (see [eval.md](eval.md)). How an agent writes
specs: `skills/labview-lunit/references/method-spec.md`.

## `Read Terminals.vi` (command `terminals`)

Input: `VI Path`. Output: `Report`. It opens the VI in the calling
application instance (the project's context), reads only, and closes the
reference.

```
<qualified VI name, e.g. Driver.lvclass:Read Voltage.vi>
\x1eT<TAB><terminal index><TAB><in|out><TAB><wiring rule><TAB><label>
<Describe Type.vi rows for that control's value>
...
```

- The terminal index is the position in `ConnectorPane.Controls[]` (null
  entries skipped). It equals the connector-pane index the AIXML `conIdx`
  uses (Pass If Specific Error.vi: error out 0, LUnit Test Case Out 3, Error
  Codes 6, Description 7, error in 8, Assert error 10, LUnit Test Case In 11).
- The wiring rule is printed as LabVIEW returns it (1 required,
  2 recommended, 3 optional).
- A class terminal's type row reads `LabVIEW Class Instance`.

`Describe Type.vi` is `Describe Parameters.vi` for any value (a variant)
instead of a class's private data. Each row is path TAB type TAB typedef TAB
enum items, joined by 0x1F.

`lunit_terminals(vi)` gives the agent the short form: the name, then
`in|out <label>[*]: <AIXML type>`. Results are cached by file time.

## `lunit_write_test_methods(test_class, specs)`

The builder is `server/src/lunit_mcp/spec.py`. It needs no LabVIEW apart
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

### Wiring

- **Mock chain.** `<mock>/Create.vi`, then the expectation
  (`LMock.lvlib:<times>.vi`, instance `LMock <times>.lvlib:<times> <match>.vi`,
  `adapt="true"`), then the expected call, then each `When` VI. The class
  wire runs through all of them.
- **Subject chain.** The steps in order. The class output of each step feeds
  the class input of the next one that is not given.
- **Error chain.** The first call's `error in...` input is left unwired;
  from there the chain runs through every call's `error in...` input to the
  method's `error out`. A `When` VI's input `error out` is the error the
  mocked call returns, not the chain; give it in `in` to test an error
  reply.

### Values

- a JSON literal, typed from the terminal;
- `{"value", "label"}`, a labelled constant;
- `@mock`;
- `@<case field>` (parameterized classes get an `Unbundle By Name` of only
  the fields used);
- `@<output label>`, the latest step with that output, or
  `@<step>.<output label>`;
- `@<output label>.<field>[<index>]...`: one element of a cluster or array
  output, through `Unbundle By Name` and `Index Array` nodes; the `expected`
  constant takes that element's type;
- `@<output>#size` (after any element path): the number of elements of an
  array (`Array Size`) or of bytes of a string (`String Length`), an I32, for
  the `actual` of an `equal`;
- `{"hex": "89504E..."}`: binary data in a string; each byte becomes an
  AIXML `\XX` escape.

### JSON bodies

`{"json": {...}}` in `expect.in` makes the expectation `Matching String
Inputs`. LMock's comparator matches each string input with LabVIEW's Match
Pattern (expected is the pattern) and compares other inputs with Equal.

- The JSON becomes an anchored pattern. It allows whitespace between tokens,
  and a number `2` also matches `2.000`.
- The other string inputs of the call become exact, escaped, anchored
  patterns.
- A case field (`"@<field>"`) can be a value inside the body, or another
  string input of the call. The pattern is then built at run time
  (`Concatenate Strings`): a String field is escaped for Match Pattern with
  one `Search and Replace String` per special character (the backslash
  first) and put in quotes in a body; a number field is formatted with
  `%.;%#.12f` (`%d` for integers), escaped and followed by `\.?0*`; a Boolean
  field selects `true` or `false`. Other field types are refused. In a plain
  class, `"@..."` text in a body is literal.

### Assertions

One per spec:

- `verify`: `Verify.vi` on the mock wire.
- `equal`: Pass If Equal. `actual` is a step output; the `expected` constant
  is typed from it; `delta` is optional.
- `error`: Pass If Specific Error, placed after the last step that is not
  Destroy or Close, or after step `after`. The steps after it take its error
  out.

A second assertion of the same behaviour is added to the written AIXML by
hand (`skills/labview-lunit/subskills/hand-written-aixml.md`).

### Refusals before writing

An unknown input; a constant on a class input; a missing required input; an
unknown case field; no assertion description; a name that does not start
with Test; a method that already exists; a path that is too long.

### Answer and next steps

It checks every spec before it writes any, and writes each AIXML to
`%TEMP%\lunit-mcp\methods\<method>.xml`. It replies with one line per method
(`<AIXML> -> <VI path>`) and one VI per project class to load first: the
provider resolves project VIs only when they are loaded
([codegen-provider.md](codegen-provider.md)).

Then the agent converts each file with the provider's short convert (about
150 tokens per answer) and finishes them all with `lunit_add_test_methods`,
which also runs the class. Per class of N methods that is 3 + N calls:
write, load, N converts, add.

## Spec from AIXML

`lunit_spec_from_aixml(aixml)` turns a test method's exported AIXML back
into a spec, the inverse of the builder, to repair a method after the code
under test changed ([ADR 0008](decisions/0008-repair-from-exported-aixml.md)).
The server must be started.

1. Export the broken method with the provider.
2. `lunit_spec_from_aixml(<path of the AIXML>)`.
3. Change what the code change needs (a new input, a renamed output). Keep
   the name, the Description and the expected values.
4. `lunit_write_test_methods` with the spec; only after a good answer,
   `lunit_remove_test_method` of the old one.

What it reads:

- The object chain (class outputs to class inputs) is dropped; the builder
  wires it again. It is found from the callee's terminals.
- Mock calls: `Create.vi` is the mock, `When X.vi` gives `when`, an LMock
  expectation (`One Identical Inputs.vi` ...) plus the next mock call gives
  `expect` with `times` and `match`.
- Steps are resolved to paths from the project's classes and loose VIs.
- Constants become JSON values; a constant whose label differs from the
  terminal keeps it as `{"value", "label"}`. A When VI's `error out` default
  (no error) is left out.
- Unbundle of the case cluster gives `@Field`; Unbundle By Name, Index
  Array, Array Size and String Length after a step output give
  `@Out.a[1].b` and `#size`.
- Assertions: Pass If Equal (actual, expected, delta), Pass If Specific
  Error (codes, after), Verify. A missing Description gives a note: write
  one.

What it refuses: a structure or any other node (a pattern built at run time
for a JSON field, a loop, a case structure) gives no spec and a note: edit
the AIXML instead. A call that is not in the project gives a note and keeps
the qualified name. When the called VI was renamed, it does not suggest the
new name; `lunit_find_affected` lists the missing callee.

Offline round trips spec → AIXML → spec are in `server/tests/test_respec.py`.
