# ADR 0008: A broken test method is repaired from its exported AIXML

Status: accepted

## Decision

Nothing is stored next to a test method to rebuild it. To repair a method,
the agent exports it to AIXML with the provider, `lunit_spec_from_aixml`
turns that back into a method spec, the agent changes what the code change
needs, and the method is written again from the spec
([method-spec.md](../method-spec.md)).

## Context

After a change to the code under test (a new input, a renamed VI) a test
method breaks. Writing its spec again from nothing costs the agent the
whole spec and risks changing what the test checks.

## Consequences

- Works on tests written by hand, not only on tests this MCP wrote.
- Methods with structures or nodes the spec format has no word for give no
  spec; the agent edits their AIXML instead.

## Alternatives considered

- **Store the spec in the VI's documentation.** The developer would read a
  JSON blob in the VI description, and it drifts when the VI is edited by
  hand. Rejected.
- **Edit the exported AIXML directly.** Kept as the fallback for methods
  the spec format cannot express.
