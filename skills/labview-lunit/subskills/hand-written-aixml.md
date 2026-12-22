# A test method in hand-written AIXML

Use this only for a method that a spec cannot express, such as one with a
loop or a case structure. Everything else goes through
`lunit_write_test_methods`.

1. Get the skeleton:
   `lunit_test_method_skeleton(test_class, method_name, description, assertion)`.
   - `assertion` is `equal`, `error` or `verify`.
   - The tool returns the target VI path and the AIXML, with the one
     assertion already placed.
2. Get the terminal names of each VI you call with `lunit_terminals(vi)`.
   Never guess them.
3. Write the body into the AIXML, following the rules below.
4. Load the project and the callees. Then use the provider's *generate*
   (not convert), because it validates hand-written AIXML. It reports the
   new VI as broken until step 5; that is expected.
5. `lunit_add_test_methods(test_class, [vi_path])`.

## Rules for the AIXML

- **Keep the skeleton's elements and uids (4100-4192).**
  - These are `Test Case In`, the case's `Unbundle By Name`,
    `Description`, the assertion, `Test Case Out` and `error out`.
  - A test method has no `error in` control. Do not add one.
  - Their `path` and cluster types are stand-ins for the class. Do not change
    them.
  - Use uids 1000-3999 for your own elements.
- **Wires.**
  - Leave the first call's `error in` unwired, then thread the error wire
    through every call, in order, to `error out`.
  - Run the class wire from `Test Case In` through the assertion to
    `Test Case Out`.
- **Parameterized.** Read the fields from the `Unbundle By Name` outputs
  (`4110.Parameters.<field>`).
- **Constants of a typedef.** AIXML has no typedef for a constant, and `Pass
  If Equal.vim` compares types. Take the expected value from a case field of
  that typedef.
- **Text files.** `Write to Text File` with a path wired in closes the file
  itself: leave its `refnum out` unwired. With a refnum from
  `Open/Create/Replace File`, wire it on to `Close File`.
- **No `FreeLabel` elements.**
- **Escapes.** `\3A` is `:` in a `target`, `\2C` is `,` and `\0A` is a line
  break. Write files with a file tool, not a shell heredoc, because the
  shell eats the backslashes.
- **Assertions.** The terminal names are in
  [../references/lunit-api.md](../references/lunit-api.md). A second
  assertion of the same behaviour (SKILL.md rule 3) goes after the first:
  run the class wire and the error wire through both, in order.

## A helper VI that several methods share

When two or more methods need the same steps, and those steps are neither the
behaviour under test nor a precondition for `Setup`, put them in a helper.

1. Write its AIXML by hand: a VI with `error in (no error)` (`conIdx` 8),
   `error out` (0), its own inputs and outputs, and
   `<?lvmcp pane="4815"?>` after `</VI>`. Name it for what it does; the name
   must not start with `Test`.
2. Generate it into the test class's folder.
3. `lunit_add_test_methods(test_class, [helper], run=False)` makes it a
   private member.
4. Write the methods after that, with the helper's path as a step's `"vi"`.
   In hand-written AIXML its target is `<class>.lvclass\3A<helper>.vi`.

Keep the assertion in the test method, so that a failure names the test.

## LMock calls in AIXML

```xml
<Call target="Mock Serial.lvclass\3ACreate.vi" inputs="error in (no error):" outputs="Mock Class Generator out:1100.m,error out:1100.e" uid="1100" uid_parent="root"/>
<Call adapt="true" target="LMock.lvlib\3AOne.vi" instance="LMock One.lvlib\3AOne Identical Inputs.vi" inputs="Mock in:1100.m,error in (no error):1100.e" outputs="Mock out:1110.m,error out:1110.e" uid="1110" uid_parent="root"/>
<Call target="Mock Serial.lvclass\3AWrite.vi" inputs="Serial in:1110.m,write buffer:1001.value,error in (no error):1110.e" outputs="Serial out:1120.m,return count:,error out:1120.e" uid="1120" uid_parent="root"/>
```

- The expectation (`One`, `Exactly`, ...) comes before the expected call.
- A When VI has no error chain. Its input `error out` is the error that the
  mocked call will return.
- The mock wire out of the last mock step goes to `Verify.vi`'s `Mock`
  input.
