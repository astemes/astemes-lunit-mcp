# Working agreement for AI agents in this repository

## Non-negotiables

- Test case data is stored only in `Parameters.vi` (array constant typed by
  `Parameters.ctl`). Never create JSON, CSV or text files that hold test cases.
- JSON is allowed only as the in-memory transport of an MCP tool call.
- Expected values must come from a specification, physics or a standard. Never
  fill expected values by running the code under test unless the user asks for
  characterization tests, and then say so in the case name.

## LabVIEW files

- Target LabVIEW 2020 and later. Save all LabVIEW source in LabVIEW 2020
  and use no features, functions or properties added after 2020.
- `.vi`, `.ctl`, `.lvclass`, `.lvlib` and `.lvproj` are binary to git. Do not
  edit them with text tools.
- Until the scripting library exists, LabVIEW files are created by Anton by
  hand. When a step needs a new VI, write its specification in `docs/` and
  list it as a hand task instead of guessing at file contents.

## Design rules

- Keep the MCP server thin. All logic lives in the LabVIEW scripting library
  in `source/Scripting/`, so it can also be called from CI and from LabVIEW.
- Scripting must run in the same LabVIEW application instance (project
  context) as the test classes it edits. Otherwise a second copy of the VI is
  loaded and saves conflict.
- Every tool validates its input against the `Parameters.ctl` type before it
  writes anything, and writes nothing on any error.
