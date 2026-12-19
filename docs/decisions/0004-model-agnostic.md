# ADR 0004: Any MCP client, any model

Status: accepted

## Decision

Claude Code is the main target, but the server, its instructions and the
skill must work with any agent that speaks MCP. A Claude-only feature is
used only when its benefit is large, and then with a plain fallback.

## Consequences

- The skill is plain Markdown in the open Agent Skills layout, with no
  harness-specific syntax.
- The server's MCP instructions point to the skill, so a client that does
  not install plugins still finds it.
- Claude Code gets a plugin manifest that wraps the same files; other
  clients register the server by hand ([install.md](../install.md)).
- The eval must run a second model and client ([roadmap.md](../roadmap.md)).
