# ADR 0002: A thin Python MCP server and a command server VI

Status: accepted

## Decision

The MCP server is a Python process (stdio, FastMCP). It talks over local TCP
to `LUnit MCP Server.vi`, which runs inside LabVIEW in the application
instance of the project that holds the tests, and calls the scripting
library. Everything that touches a LabVIEW file happens in the scripting
library; Python does MCP, checks that need no LabVIEW, JSON reshaping and
short answers. Design: [server.md](../server.md).

## Context

- The scripting must run in the same application instance as the test
  classes it edits, or LabVIEW loads a second copy of a VI and saves
  conflict.
- Starting LabVIEWCLI for every call costs seconds; a server VI that stays
  loaded answers in milliseconds.
- The scripting library must stay callable from LabVIEW and from CI without
  an MCP client.

## Consequences

- Two runtimes: Python (through uv) and LabVIEW 2026 with VI Server on.
- The server VI serves one project at a time; every tool checks the
  project before it writes.
- Reshaping cases (add, update, remove one case) is done in Python on top
  of the read and write commands; validation and saving stay in
  `Write Parameters.vi`.

## Alternatives considered

- **A LabVIEW-native MCP server** (tools are VIs, for example built on a
  LabVIEW MCP toolkit). One runtime, but slower to iterate on the MCP side
  and tied to one MCP implementation in LabVIEW. Rejected.
- **A Python server calling LabVIEW through VI Server per call.** No server
  VI, but every call pays the connection and loading cost, and the calls
  would not run in the project's application instance. Rejected.
