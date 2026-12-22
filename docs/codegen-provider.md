# Code-generation provider boundary

This MCP does not generate block diagrams. A LabVIEW code-generation MCP (the
"provider") does, and is a required dependency
([ADR 0003](decisions/0003-codegen-provider.md)). The provider today is the
LabVIEW MCP plugin (`labview-mcp`, Zühlke, on NI's LabVIEW 2026 AI service).

## The rule

Our tools take and return **VI paths and files**, nothing else. They never
call a provider's helper VIs, never write into a provider's folders (for
example `user.lib\LV_MCP` stubs) and never depend on a provider's internal
names. A provider only has to do the operations below; the agent maps each
one to the provider's tool with the table in the skill
(`skills/labview-lunit/references/codegen-providers.md`).

## What we need from a provider

| Operation | Input | Output |
| --- | --- | --- |
| Generate a VI | AIXML file, target VI path | the VI file on disk |
| Validate AIXML | AIXML file | errors, or ok |
| Export a VI | VI path | AIXML |
| Executable? | VI path | yes, or broken |
| Load a project VI so a Call can resolve | project + VI path | loaded |
| Create an interface; add a dynamic dispatch method | name and folder; class + AIXML | the `.lvclass` and the VI |
| Add a private data field of an interface type, with a write accessor | class, field name, interface | the changed class, the accessor VI |

The last two rows are used only to inject a dependency
([side-effects.md](side-effects.md#make-the-injection)).

AIXML is NI's format, used by NI's LabVIEW AI service, so any provider built
on that service reads the same documents. A provider that took a different
diagram description would need its own writer in place of `spec.py` and
`methods.py`.

## What our tools do around it

The LUnit-specific steps are ours and provider-free:

- `lunit_write_test_methods` and `lunit_test_method_skeleton` write the
  AIXML of a test method, with stand-ins for the class terminals (AIXML has
  no class type).
- `lunit_add_test_methods` retypes the stand-ins to the class, places the
  native error out, makes the VI a member, saves, sets the icon, arranges
  the panel and checks that it runs ([test-methods.md](test-methods.md)).

## Calls to project code resolve directly

A `Call` to a class member or project VI resolves when the test method is
converted, with no placeholder stubs and no node swaps, on this condition:
the callee is **loaded in the IDE** with its project when the VI is
converted. With labview-mcp, open the project and the called VIs with
`lvai_open_file`. A project opened only by our server (LabVIEWCLI) is not
enough: the convert answers error 53.

Validation still answers `Unsupported SubVI` for project code, and the
method is not executable until `lunit_add_test_methods` retypes the class
stand-ins. A `path` stand-in wired into `Pass If Equal.vim` or `Verify.vi`
converts (the wire is broken until the retype) and is fixed by
`Control.Replace`. A cluster stand-in that mirrors the private data lets
`Unbundle By Name` be authored and keeps its fields after the retype.

## Polymorphic calls need NI's backend

LMock's expectations are polymorphic palette VIs (`LMock.lvlib:One.vi`,
`Exactly.vi`, ...), one instance per comparator. The test method must call
the palette VI with the instance selected, as a human drops it. The AIXML
says so with `target` (the polymorphic VI), `instance` and `adapt="true"`.

| labview-mcp backend | `One.vi`, instance `One Matching String Inputs.vi` |
| --- | --- |
| pylabview (the plugin's default) | a plain node of `LMock One.lvlib:One Matching String Inputs.vi`; the polymorphic VI is not linked |
| grpc (NI's LabVIEW AI service) | a node of `LMock.lvlib:One.vi` with `One Matching String Inputs.vi` selected, also after `Finish Test Method.vi` |

Our scripting cannot repair a pylabview-placed node: `{LV.SubVI} Replace`
with `One.vi` gives the polymorphic node, but the instance falls back to the
first one (every instance has the same connector types), and VI Server has
no property that selects an instance.

So the skill uses `backend="grpc"` for test methods. One kind cannot take it:
a method with a class constant (`{"class": ...}` in a spec). AIXML has no
class constant; `class=` on a `Constant` is the pylabview backend's own
attribute, and NI's converter refuses it with -2628. labview-mcp
accepts it only when the user's `%USERPROFILE%\.labviewmcp\settings.json`
holds `"gRPC_enabled": true`.

## Gotchas with labview-mcp

These apply when building this repository's scripting VIs; the ones an agent
writing tests meets are in the skill's provider table.

- `lvai_convert_aixml_to_vi` on AIXML with an **invalid property name**
  crashes LabVIEW. Validate hand-written AIXML first; `lvai_generate_vi`
  does.
- `lvai_run_vi_and_read_values` refuses an input with an empty value; omit
  it instead.
- Error 53 from a convert also comes when a callee is loaded in another
  project's context. Do not open projects that hold this repository's VIs;
  restart LabVIEW when a convert gives 53 with every callee open.
- A convert with a Call to `Describe Type.vi` succeeds only with no active
  project (`lvai_close_active_project` first).
- Regenerating a scripting VI that the LUnit MCP server has loaded answers
  error 1357. Stop the server and restart LabVIEW first.
- A failed validation or convert keeps that VI name in memory (1051) until
  LabVIEW restarts.
- A VI without the trailer `<?lvmcp pane="4815"?>` after `</VI>` gets the
  station's default pane pattern, where the same `conIdx` numbers are other
  slots. Every file in `aixml/` has it.
- `lvai_create_class` can write duplicate items into a `.lvproj` that is open
  in the IDE. Compare the `.lvproj` in git after it.
- The generator refuses a new VI with no required input. For a VI whose
  inputs must all be recommended (a LabVIEWCLI entry point), generate it
  once with the input required, then regenerate it with the input
  recommended.
