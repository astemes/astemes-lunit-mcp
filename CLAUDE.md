# Working agreement for AI agents in this repository

## Non-negotiables

- Test case data is stored only in the array constant in `Parameters.vi`.
  Its element is `Parameters.ctl`, or a cluster of a `Scenario` string and
  `Parameters.ctl` (docs/parameter-tools.md). Never create JSON, CSV or
  text files that hold test cases.
- JSON is allowed only as the in-memory transport of an MCP tool call.
- Expected values must come from a specification, physics or a standard. Never
  fill expected values by running the code under test unless the user asks for
  characterization tests, and then say so in the case name.

## LabVIEW files

- Target LabVIEW 2020 and later. Source is saved in LabVIEW 2026, because
  the LabVIEW MCP plugin runs only there, and is saved back to 2020 later.
  Use no features, functions or properties added after 2020.
- `.vi`, `.ctl`, `.lvclass`, `.lvlib` and `.lvproj` are binary to git. Do not
  edit them with text tools.
- VIs are generated from AIXML with the LabVIEW MCP plugin, in the running
  LabVIEW 2026. The AIXML in `source/Scripting/aixml/` is the source of each
  VI: change the AIXML and regenerate, never only the VI. Write the VI's
  specification in `docs/` first.
- Steps the plugin cannot do (for example opening a project and saving it in
  the IDE) are hand tasks for Anton. List them instead of guessing at file
  contents.
- Test scripting VIs that save files on scratch copies of the fixtures, never
  on `fixtures/` itself.

## Design rules

- Keep the MCP server thin. All logic lives in the LabVIEW scripting library
  in `source/Scripting/`, so it can also be called from CI and from LabVIEW.
- Scripting must run in the same LabVIEW application instance (project
  context) as the test classes it edits. Otherwise a second copy of the VI is
  loaded and saves conflict.
- Every tool validates its input against the `Parameters.ctl` type before it
  writes anything, and writes nothing on any error.

## Documentation

The documentation describes the present state only. Git holds the history.

- **No tombstones.** Do not write "changed from", "was", "no longer",
  "originally", "used to", "since version", "replaced", "fixed", status
  lines with dates, or spike, work package or eval run numbers. When
  something changes, rewrite the text as if it had always been so, and
  delete what no longer holds. The only record of change is the release
  notes of a published release.
- **Facts, not stories.** A measurement stays as the fact it showed and the
  conditions it holds under (versions, setup), not as a dated account of
  how it was found. Keep a reason when it stops someone from undoing a
  choice ("called dynamically, because a static call reserves the test
  classes").
- **Decisions go in `docs/decisions/`**, one ADR each: the decision, the
  context, the consequences and the alternatives with why they lost. When a
  decision changes, rewrite its ADR.
- **Work not yet done goes in `docs/roadmap.md`.** A plan for an item lives
  there while the item is open. When it is done, the topic page describes
  the result and the item leaves the roadmap. Topic pages may name known
  limits; they hold no plans or open questions.
- **One place per fact.** Each fact lives on one page; other pages link to
  it. Before adding text, find the page that owns the topic:

  | Topic | Page |
  | --- | --- |
  | What the plugin is, requirements, install | `README.md`, `docs/install.md` |
  | Working on this repository, releases | `CONTRIBUTING.md`, `docs/save-for-previous.md` |
  | Rules for agents in this repository | this file |
  | Tool catalog | `docs/mcp-tools.md` |
  | Server, protocol, start, run results | `docs/server.md` |
  | Cases and fields of parameterized tests | `docs/parameter-tools.md` |
  | Creating and removing test classes | `docs/create-test.md` |
  | Test methods, skeleton, finishing, broken report | `docs/test-methods.md` |
  | Method specs, spec from AIXML | `docs/method-spec.md` |
  | Mocks; LMock's non-interactive update | `docs/mocks.md`, `docs/lmock-update-in-project.md` |
  | Side effects, injection proposal | `docs/side-effects.md` |
  | What a change reaches | `docs/impact.md` |
  | What the tests leave out | `docs/coverage-gaps.md` |
  | Code-generation provider | `docs/codegen-provider.md` |
  | Eval rubric, corpus, current results | `docs/eval.md` |
  | Field log format | `docs/field-log.md` |
  | Install trend | `docs/traffic.md` |
  | Each scripting VI, one line | `source/Scripting/README.md` |
  | Fixtures | `fixtures/README.md` |
  | How an agent writes tests | `skills/labview-lunit/` |

  The skill is for agents that write tests; `docs/` is for people and
  agents who work on this repository. The skill says what to do, `docs/`
  says how the tools do it. Do not copy text between them.
- **No client names.** Never name a client, a client project or its code in
  the repository, also not in commit messages
  (docs/decisions/0006-open-source-eval-corpus.md).
