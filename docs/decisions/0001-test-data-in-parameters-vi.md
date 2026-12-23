# ADR 0001: Test case data lives in Parameters.vi

Status: accepted

## Decision

Parameterized test cases are stored only as LabVIEW data in the array constant
of the test's `Parameters.vi`, typed by `Parameters.ctl`. MCP tools read and
write that constant through VI scripting. JSON is used only as the transport
format inside a tool call and is never written to disk.

## Context

The developer must be able to understand what a test case does by looking at
the test in LabVIEW, the same way as for a hand-written parameterized test.
The LUnit Parameterized Test Add-on already defines the place for this data:
`Parameters.ctl` declares the input and expected-output fields, and
`Parameters.vi` holds an array constant with one element per scenario. LUnit
runs the test method once per element and prefixes the scenario name with its
array index.

## Consequences

- Tests written by an agent look exactly like tests written by a person. No
  second format to learn, review or keep in sync.
- Diffs are reviewed with LVCompare, not as text diffs.
- The tools need VI scripting and must run in the LabVIEW development
  environment, in the project's application instance.
- Cases that exist only when the test runs are not stored: `Parameters.vi`
  calls a VI that makes them
  ([parameter-tools.md](../parameter-tools.md#cases-computed-at-run-time)).
- Removing or inserting a case shifts the index prefix of later scenarios.
- An array constant shows only its visible elements, so every write resizes
  the constant to show all cases ([parameter-tools.md](../parameter-tools.md)).

## Alternatives considered

- **JSON or text file next to the test.** Agent-friendly and text-diffable,
  but splits the test into two places and hides the data from LabVIEW
  developers. Rejected.
- **One labelled cluster constant per case, wired into Build Array.** Most
  readable on the diagram, but differs from the add-on template and needs
  object placement and wiring by script. Rejected.
