# ADR 0009: Distribution as a Claude Code plugin marketplace

Status: accepted

## Decision

- This repository is a Claude Code plugin marketplace
  (`.claude-plugin/marketplace.json`) with one plugin, installed from the
  repository itself. A release is a commit on `main` with a new
  `plugin.json` version and a tag.
- The Python server runs with `uv` from the plugin folder; uv brings Python
  and the dependencies. No frozen executable.
- The scripting VIs ship inside the plugin, saved for LabVIEW 2020 by the
  release workflow ([save-for-previous.md](../save-for-previous.md)). There
  is no VIPM package for this MCP.
- LUnit, the LUnit Parameterized Test add-on, LMock and JSONtext stay VIPM
  packages. The setup tools check them and install them with the VIPM CLI
  after the user's yes, because VIPM installs into that LabVIEW for every
  project on it.
- Running the tests in CI is not this MCP's job: the tests it writes are
  plain LUnit tests, and CI runs them with LUnit's own tooling.

## Context

Users install with two commands and get updates through Claude Code's
marketplace update. The VIs must run in LabVIEW 2020 and later, but the
code-generation provider that makes them runs only in LabVIEW 2026, so the
VIs cannot be generated on the user's machine.

## Alternatives considered

- **A release zip as the plugin source** (`"source": "archive"`). Smaller
  download, but the repository already holds exactly the files a user
  needs. Not needed so far.
- **A frozen server executable** (PyInstaller). One prerequisite less, but
  harder to debug. Revisit if users struggle with uv.
