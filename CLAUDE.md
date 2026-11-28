# Working agreement for AI agents in this repository

## Non-negotiables

- Test case data is stored only in the array constant in `Parameters.vi`.
  Its element is `Parameters.ctl`, or a cluster of a `Scenario` string and
  `Parameters.ctl` (see spike 01). Never create JSON, CSV or text files that
  hold test cases.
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
