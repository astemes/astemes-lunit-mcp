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
\x1eP<TAB><connector pane pattern>
\x1eT<TAB><terminal index><TAB><in|out><TAB><wiring rule><TAB><label><TAB><class>
<Describe Type.vi rows for that control's value>
...
```

- The terminal index is the position in `ConnectorPane.Controls[]` (null
  entries skipped). It equals the connector-pane index the AIXML `conIdx`
  uses (Pass If Specific Error.vi: error out 0, LUnit Test Case Out 3, Error
  Codes 6, Description 7, error in 8, Assert error 10, LUnit Test Case In 11).
- The wiring rule is printed as LabVIEW returns it (1 required,
  2 recommended, 3 optional, 4 dynamic dispatch, which is required for an
  input), or 0 when LabVIEW does not give it: `Wiring Rule:Get` answers error
  1073 for a VI that is reserved for running or locked (library VIs), and a
  report without the rule is worth more than none.
- The direction comes from `Is Source?` of the control's diagram terminal.
  `Indicator` of an array is false when the array's element is a typedef
  control, also for an array indicator. `Indicator` is used only when the
  diagram terminal cannot be read.
- A class terminal's type row reads `LabVIEW Class Instance`; `<class>` is
  the qualified class name with `:` after each part (`Driver.lvclass:`).

`Describe Type.vi` is `Describe Parameters.vi` for any value (a variant)
instead of a class's private data. Each row is path TAB type TAB typedef TAB
enum items, joined by 0x1F.

`lunit_terminals(vi)` gives the agent the short form: the name, then
`in|out <label>[*]: <AIXML type or class> [(typedef <name>)]`. Results are
cached by file time.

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
- **Subject chain.** The steps in order. A class input that is not given
  takes the latest object whose class is the terminal's class or a child of
  it. The project's `.lvclass` files say what inherits what. When no such
  object exists and the input is required, the spec is refused.
- **Error chain.** The first call's `error in...` input is left unwired;
  from there the chain runs through every call's `error in...` input to the
  method's `error out`. A `When` VI's input `error out` is the error the
  mocked call returns, not the chain; give it in `in` to test an error
  reply.
- **Expected errors.** `"expect_error": true` on a step places `Clear
  Errors.vi` after it, so the steps after it run. One is also placed before
  the assertion where an error on the chain would skip it: before `Verify.vi`
  when a mock returns an error reply, and before `Pass If Equal` when
  `actual` reads an `error out`.
- **Several mocks.** `"mocks": {"<name>": {"class", "expect", "when"}, ...}`
  in place of `"mock"`. Each has its own chain and is passed on as
  `@<name>`; `"assert": {"mock": "<name>"}` says which one `Verify.vi` checks.

### Values

- a JSON literal, typed from the terminal;
- `{"value", "label"}`, a labelled constant;
- `@mock`;
- `@<case field>`, or `@<case field>.<field>` in a nested cluster
  (parameterized classes get an `Unbundle By Name` of only the fields used);
- `@<output label>`, the latest step with that output, or
  `@<step>.<output label>`;
- `@<output label>.<field>[<index>]...`: one element of a cluster or array
  output, through `Unbundle By Name` and `Index Array` nodes; the `expected`
  constant takes that element's type;
- `@<output>#size` (after any element path): the number of elements of an
  array (`Array Size`) or of bytes of a string (`String Length`), an I32, for
  the `actual` of an `equal`;
- `{"hex": "89504E..."}`: binary data in a string; each byte becomes an
  AIXML `\XX` escape;
- `{"class": "<path>.lvclass"}`: the class's default object, a class
  constant (the start for a class with no constructor). It needs a provider
  that has class constants ([codegen-provider.md](codegen-provider.md));
- a time stamp as ISO 8601 text with a time zone, or as LabVIEW seconds: a
  DBL constant through `To Time Stamp`, because a provider may drop the value
  of a time stamp constant;
- a cluster or array with any `@...`, `{"class"}` or time stamp inside: a
  constant for the literal part with `Bundle By Name` for the rest, `Bundle`
  when the cluster holds a class, and `Build Array`.

A label may hold a dot or a bracket: `@Output [mm].Value` is matched against
the labels that exist, longest first.

An `expected` constant takes the type of `actual`, typedefs included: where
the two differ only in a typedef, a flatten and unflatten with `actual` as
the type converts it, because `Pass If Equal.vim` compares types too. An
`actual` typed as a parent class is cast to the class of `expected` with `To
More Specific Class`.

### Inputs of an expected call

An input the expectation compares has to be given in `expect.in`. With match
`Ignore Inputs` nothing is compared, so a required input that is not given
gets its type's empty value. `times` `Never` without `in` means no call at
all: the match is then `Ignore Inputs`.

### Text matching

In `expect.in`, `{"contains": "<text>"}` matches a string input that holds
the text, and `{"exact": "<text>"}` one that is the text; both escape the
pattern characters and use `Matching String Inputs`.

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
  is typed from it; `delta` is optional. An `expected` of `"NaN"` on a floating
  point output places `Not A Number/Path/Refnum?` and Pass If, because `Pass
  If Equal.vim` fails on NaN against NaN. JSON has no NaN, so it is text.
- `contains`: the string `actual` holds the text `expected`: `Search/Split
  String` and Pass If, with the actual string as its `Message`.
- `error`: Pass If Specific Error, placed after the last step that is not
  Destroy or Close, or after step `after`. A code may be a case field. The steps after it take its error
  out.

A second assertion of the same behaviour is added to the written AIXML by
hand (`skills/labview-lunit/subskills/hand-written-aixml.md`).

### Setup and Teardown

A spec named `Setup` or `Teardown` (that spelling: the override has the file
name of the parent's method) writes the class's override of LUnit's method,
which runs before or after each test method. It has `steps` and a
`description`; a mock or an assertion in it is refused, because its result
could not reach the test method.

- It has the pane of the method it overrides, so there is an `error in`
  (conIdx 8), wired to the first step.
- The class wire goes straight through. A fixture cannot hand a value to the
  test method; it changes the world around it (a file, a folder). In a
  parameterized class it reads the case with `@<case field>`, and LUnit runs
  it for each case.
- `Finish Test Method.vi` makes the class terminals dynamic dispatch
  ([test-methods.md](test-methods.md)).
- An error in Setup stops the test: the run says `SETUP ERROR` with the VI
  that failed, for every method of the class. An error of a step skips the
  steps after it, so a clean-up step that may fail needs `"expect_error"`.

### Refusals before writing

A key the spec does not have (a misspelled `in` would give a test that checks
something else); an `after` that is no step; a constant that does not fit its
type (a fraction or an out-of-range number for an integer, anything but true
or false for a Boolean); an unknown input; a constant on a class input; a missing required input; an
unknown case field; a missing or unknown field of a cluster; no assertion
description; a name that does not start with Test; a path that is too long; a
VI that the test class may not call.

The last one is read from the files (`scope.py`): a private, protected or
community item (community passes when the test class, or a library that holds
it, is a friend) of a class or library, the folder it sits in, and the class
in its library. LabVIEW breaks such a caller without a broken wire.

A method that already exists is no refusal: the AIXML is written and the
answer says to remove the old method before the convert.

### Answer and next steps

It checks every spec before it writes any, and writes each AIXML to
`%TEMP%\lunit-mcp\methods\<class> <checksum of its path>\<method>.xml`. It replies with one line per method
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
- Steps are resolved to paths from the project's classes and loose VIs,
  then from the one file of that name below the project's folder.
- Constants become JSON values; a constant whose label differs from the
  terminal keeps it as `{"value", "label"}`. A When VI's `error out` default
  (no error) is left out.
- Unbundle of the case cluster gives `@Field`; Unbundle By Name, Index
  Array, Array Size and String Length after a step output give
  `@Out.a[1].b` and `#size`.
- The nodes the builder places around a value (Bundle By Name, Build Array,
  To Time Stamp, the typedef conversion, the class cast), class constants,
  several mocks, and `Clear Errors.vi` on the error chain (`expect_error`)
  give the value or key they came from.
- Assertions: Pass If Equal (actual, expected, delta), Pass If Specific
  Error (codes, after), Verify, and the Pass If of a `contains` or a NaN check. A missing Description gives a note: write
  one. A second assertion gives a note, because a spec holds one.

What it refuses: a structure or any other node (a pattern built at run time
for a JSON field, a loop, a case structure) gives no spec and a note: edit
the AIXML instead. A call that is not in the project gives a note and keeps
the qualified name. The note lists the VIs of the same class that have every
terminal the call wires: the candidates when the VI was renamed. A plain
`Bundle` (a cluster that holds a class) is not read back, because it does not
name its fields.

Offline round trips spec → AIXML → spec are in `server/tests/test_respec.py`.
