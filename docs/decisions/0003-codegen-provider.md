# ADR 0003: Block diagrams come from a separate code-generation MCP

Status: accepted

## Decision

This MCP does not generate block diagrams. A LabVIEW code-generation MCP (the
provider) does, and it is a required dependency. Our tools take and return
VI paths and files only: they never call a provider's helper VIs, write into
its folders or depend on its internal names. The skill maps each operation
we need to the provider's tools in one table per provider
([codegen-provider.md](../codegen-provider.md)).

## Context

The LabVIEW MCP plugin (`labview-mcp`) generates VIs from AIXML today.
Emerson is expected to release an official code-generation MCP. Users must
be able to use either without noticing a difference in our tools.

## Consequences

- Supporting a new provider means a new column in
  `skills/labview-lunit/references/codegen-providers.md`, nothing in our
  tools.
- AIXML is the shared format. The test method builders write AIXML, and the
  agent hands it to the provider; one convert call per method.
- LUnit-specific steps (retyping the class terminals, membership, icon,
  panel) are ours and run after the provider has written the VI.

## Alternatives considered

- **Generate diagrams in this MCP.** Would duplicate a large, fast-moving
  piece of work that NI's LabVIEW AI service already does. Rejected.
- **Call the provider from our server** (as its MCP client). Saves one
  convert call per method, but ties the server to one provider's API.
  Possible later, behind an adapter.
