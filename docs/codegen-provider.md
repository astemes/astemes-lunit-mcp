# Code-generation provider boundary

Decided 2026-11-29 (spike 02, decision D-B). This MCP does not generate block
diagrams. A LabVIEW code-generation MCP (the "provider") does that, and is a
required dependency. Today the provider is the LabVIEW MCP plugin
(`labview-mcp`, Zühlke, on NI's LabVIEW 2026 AI service). When Emerson ships
its official one, both must work without the user noticing.

## The rule

Our tools take and return **VI paths and files**, nothing else. They never call
a provider's helper VIs, never write into a provider's folders (for example
`user.lib\LV_MCP` stubs) and never depend on a provider's internal names. A
provider only has to do the operations below; the agent maps each one to the
provider's tool with the table in the skill
(`skills/labview-lunit/references/codegen-providers.md`).

## What we need from a provider

| Operation | Input | Output |
| --- | --- | --- |
| Generate a VI | AIXML file, target VI path | the VI file on disk |
| Validate AIXML | AIXML file | errors, or ok |
| Export a VI | VI path | AIXML |
| Executable? | VI path | yes, or broken with LabVIEW's reasons |
| Terminal names of a VI to call | VI path | names, types, connector index |
| Load a project VI so a Call can resolve | project + VI path | loaded |

AIXML is NI's format, used by NI's LabVIEW AI service, so any provider built
on that service reads the same documents. A provider that took a different
diagram description would need its own skeleton format; the skeleton tool
(`lunit_test_method_skeleton`) is the one place that would change.

## What our tools do around it

The LUnit-specific steps are ours and provider-free:

- `lunit_test_method_skeleton` writes the AIXML start of a test method with
  stand-ins for the class terminals (AIXML has no class type) and, in a
  parameterized test, the `Unbundle By Name` of the case.
- `lunit_add_test_method` retypes the stand-ins to the class, makes the VI a
  member, saves, sets the icon, arranges the panel and checks that it runs.
  See [test-methods.md](test-methods.md).

## Measurement D1 (2026-11-29): Calls resolve directly

Question: does a `Call` to a loaded class member or project VI resolve when a
test method is generated, so that no placeholder stubs and no swaps are
needed?

Answer: **yes**, with labview-mcp 1.8.5 on LabVIEW 2026 Q3 (26.3.1f1).

- LMock's `Serial Driver` example, scratch copy, project opened in the IDE.
  A test calling `Mock Serial.lvclass:Create.vi`, `LMock.lvlib:One.vi` (with
  instance `One Identical Inputs.vi`), `Mock Serial.lvclass:Write.vi`,
  `Driver.lvclass:Create.vi`, `Read Voltage.vi`, `Destroy.vi` and
  `LMock Verifier.lvclass:Verify.vi` converted with every Call intact. After
  `Finish Test Method.vi` it ran and passed next to the three human tests.
- Temperature Converter fixture: a parameterized method calling
  `Temperature Converter.vi` twice, generated with the project open through
  the server, finished with `lunit_add_test_method`, ran 5 of 5.
- Condition: the callee must be **loaded in the IDE** when the VI is
  generated. Validation still answers `Unsupported SubVI` for project code;
  the conversion resolves it. With labview-mcp, open the project and one VI
  with `lvai_open_file`; `lvai_generate_vi` then converts past the refusal.
  A project opened only by our server (LabVIEWCLI) was **not** enough: the
  convert answered error 53 until the project was also opened with
  `lvai_open_file`.
- The class terminals stay stand-ins, because AIXML cannot write a class
  type (`ref{UDClassInst}` carries no class). A `path` stand-in wired into
  `Pass If Equal.vim` or `Verify.vi` converts (the wire is broken until the
  retype) and is fixed by `Control.Replace`. A cluster stand-in that mirrors
  the private data lets `Unbundle By Name` be authored, and keeps its fields
  after the retype.

So the swap tool in WP 3 is not on the normal path any more. It stays useful
for replacing nodes in existing VIs.

## Measurement D2 (2026-12-07): polymorphic calls need NI's backend

LMock's expectations are polymorphic palette VIs (`LMock.lvlib:One.vi`,
`Exactly.vi`, ...), one instance per comparator. The test method must call
the palette VI with the instance selected, as a human drops it. The AIXML
says so with `target` (the polymorphic VI), `instance` and `adapt="true"`.

| labview-mcp backend | `One.vi`, instance `One Matching String Inputs.vi` |
| --- | --- |
| pylabview (the plugin's default) | a plain node of `LMock One.lvlib:One Matching String Inputs.vi`; the polymorphic VI is not linked |
| grpc (NI's LabVIEW AI service) | a node of `LMock.lvlib:One.vi` with `One Matching String Inputs.vi` selected; still so after `Finish Test Method.vi` |

Measured on a scratch copy of LMock's Serial Driver example: Mock Create,
One (Matching String Inputs), Mock Write, Driver Create/Read
Voltage/Destroy, Verify; converted with `backend="grpc"`, finished
(`retyped 2`, `error out 1`, executable), links read with `pylv_extract`.

Our scripting cannot repair a pylabview-placed node: `{LV.SubVI} Replace`
with `One.vi` gives the polymorphic node, but the instance falls back to the
first one (`One Identical Inputs.vi`, every instance has the same connector
types), and VI Server has no property that selects an instance.

So the skill uses `backend="grpc"` for every test method. labview-mcp
accepts it only when the user's `%USERPROFILE%\.labviewmcp\settings.json`
holds `"gRPC_enabled": true`.

## Gotchas measured on labview-mcp

- `lvai_convert_aixml_to_vi` on AIXML with an **invalid property name**
  crashed LabVIEW twice (2026-11-29, `ConvertAIXMLToVI.vi` in the crash log).
  Always validate first; `lvai_generate_vi` does.
- `lvai_generate_vi` reports `ok: false` for a test method before the retype
  (it is broken until then). The file is written; go on with
  `lunit_add_test_method`.
- `lvai_run_vi_and_read_values` refuses an input with an empty value; omit
  it instead.
- Error 53 from the convert step also comes when a callee is loaded in
  another project's context. Measured 2026-11-29: a scratch project that
  listed the repository's `Finish Test Method.vi` was opened by a probe
  (`Project:Open`); every later convert calling that VI answered 53 until
  LabVIEW was restarted. Do not open projects that hold this repository's
  VIs; restart LabVIEW when a convert gives 53 with every callee open.
- Regenerating a scripting VI that the LUnit MCP server has loaded answers
  error 1357. Stop the server and restart LabVIEW first.
