# Field log: what agents learn while using the MCP

Agents that use the LUnit MCP (and the LabVIEW MCP plugin next to it) on real
projects write down what they learn. We read the log later and turn it into
fixes, better tool descriptions and tests for this repository.

The log is a plain folder on the PC that runs the server:

- `field-log/` in a git checkout of this repository;
- otherwise `%LOCALAPPDATA%\astemes-lunit-mcp\field-log`, because an
  installed plugin's folder is replaced on update;
- `LUNIT_MCP_FIELD_LOG`, if set, wins.

The server tells every client the path in its MCP instructions. `field-log/`
is in `.gitignore`, because entries are written from client projects and can
name their code. Nothing in it is committed. A finding becomes part of the repository only after a person
has rewritten it without client details (into `docs/`, an issue or a test).

## When to write an entry

Write one entry per session that used the MCP, before you report back, if
any of these happened:

- A tool failed, refused, or answered something misleading.
- A tool succeeded, but the result was wrong (miswired, wrong file, wrong
  place in the project, a stale value).
- You needed a workaround, a retry, a hand step or a scratch tool.
- You were unsure what a tool or parameter means and had to find out.
- Something was slow or cost many calls for little work.
- An idea for a tool, a parameter or a better default came up.
- Something worked well that is not obvious and should be kept.

If the session went smoothly, write nothing. The log is for things we
can improve.

## Where and how

- One new file per session. Never edit or delete another session's file.
  This keeps parallel agents from overwriting each other.
- Name: `YYYY-MM-DD HHMM <project> <topic>.md`, for example
  `2026-11-28 1430 myproject driver tests.md`.
- Write it with your file-writing tool. Plain Markdown, no front matter.

Use this layout:

```markdown
# <one line: what the session did>

Project: <repo folder name>   Agent: <model, harness>   Date: <ISO date>
Tools: <MCP tools used, e.g. lunit_set_test_cases, lvai_convert_aixml_to_vi>

## Findings

### <short title of the finding>
- Kind: bug | misleading answer | missing feature | slow | docs | worked well
- Tool: <tool name and the parameters that matter>
- What happened: <observed vs expected; exact error text if short>
- Repro: <smallest steps that show it>
- Workaround: <what you did instead, or "none">
- Idea: <how the MCP could prevent it; optional>
- Cost: <rough extra calls or minutes; optional>
```

## Rules

- **Facts only.** Write what you observed. Mark a guess as a guess. Do not
  write what the user felt unless they said it; then quote them.
- **No client code.** Do not paste the client's VIs, AIXML, source, data or
  documents into an entry. Name a file or a VI only when the finding needs
  it. Never write credentials. Some repositories are proprietary: if the
  user has said a repository must not be referenced, describe the pattern
  and leave out names and paths.
- **One finding per heading**, so findings can be picked up one by one.
- **Repro beats story.** A three-line repro is worth more than a page of
  narrative.
- Name both tools when the problem sits between them, for example this MCP and
  the LabVIEW MCP plugin.

## Picking it up

When working on this repository, read the entries in `field-log/` that are
newer than the last pass. For each finding, either fix it (with a test where
that is simple), record it as a known limitation in the matching `docs/`
page, or reject it with a reason. Then move the file to `field-log/done/`.
