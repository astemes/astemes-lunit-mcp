# astemes-lunit-mcp

An MCP server and agent skill that let an AI agent, such as Claude Code, write,
run and maintain LUnit unit tests
for your LabVIEW code.

**Status:** preview, version 0.0.3. Tool names and behavior can still change
between versions. [Roadmap](docs/roadmap.md).

## What problem it solves

LabVIEW code is binary, so an agent cannot write tests for it the way it does
for text code. This plugin gives the agent tools for the LUnit steps:

- create test classes, plain or parameterized, and add test methods and test
  cases,
- create and update LMock mocks, so tests do not touch hardware, files or the
  network,
- run the tests and read the results,
- repair tests after the code under test changed.

The skill keeps the tests honest: expected values come from a specification,
physics or a standard, never from running the code under test.

It works with any MCP client and any model. The server is a standard MCP
server and the skill is plain Markdown, with nothing tied to one vendor.
Claude Code installs it as a plugin; other clients register the server and
point the agent at the skill by hand
([docs/install.md](docs/install.md#other-mcp-clients)). So far the evals
have run with Claude Code; a second client and model are planned
([roadmap](docs/roadmap.md), spike 07).

## Requirements

- Windows with **LabVIEW 2026**, 32-bit or 64-bit.
- In LabVIEW, under **Tools > Options**:
  - **VI Server:** enable TCP/IP.
  - **VI Scripting:** enable *Show VI Scripting functions, properties and
    methods*.
- These VIPM packages: **LUnit**, the **LUnit Parameterized Test** add-on,
  **LMock** (1.4.18 or later) and **JSONtext**. With VIPM 2026 or later the
  agent can check and install them for you (`lunit_setup_check`, then
  `lunit_setup_install` after your yes). VIPM restarts LabVIEW when it
  installs a package: save open work first.
- [uv](https://docs.astral.sh/uv/getting-started/installation/). It brings
  Python and the server's dependencies on first start.
- The LabVIEW MCP plugin (`labview-mcp`), which the agent uses to write block
  diagrams. See [docs/codegen-provider.md](docs/codegen-provider.md). Turn
  on its NI gRPC backend, which places LMock's polymorphic palette VIs: create
  `%USERPROFILE%\.labviewmcp\settings.json` with `{ "gRPC_enabled": true }`.

## Install in Claude Code

```
/plugin marketplace add astemes/astemes-lunit-mcp
/plugin install labview-lunit@astemes
```

Then run `/reload-plugins` or restart Claude Code. Run `/mcp` and check that
`lunit` is listed.

The LabVIEW MCP plugin has its own test agents and defaults to Caraya. To make
LUnit the framework in a project, add this line to the project's `CLAUDE.md`:

```
Unit tests for LabVIEW code are LUnit tests, written with the labview-lunit
skill and the lunit MCP server, not with the LabVIEW MCP plugin's test agents.
```

## Try it

Open Claude Code in the folder that holds your LabVIEW project and ask, for
example: *"Write LUnit tests for Temperature Converter.lvclass"*. The agent
starts the server in your project and opens LabVIEW if needed. The first start
can take up to a minute.

Updates, configuration and other MCP clients:
[docs/install.md](docs/install.md). To work on the plugin itself:
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
