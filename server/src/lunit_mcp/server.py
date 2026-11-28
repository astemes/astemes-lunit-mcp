"""LUnit MCP server: parameterized LUnit test cases and test runs.

Thin: every LabVIEW file operation happens in LUnit MCP Server.vi
(see docs/server.md). This file only reshapes JSON and keeps results short.
"""

from __future__ import annotations

import functools
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError

from . import cases as C
from . import launcher
from .labview import DEFAULT_PORT, LabVIEW, LabVIEWError, NotRunning
from .report import parse

mcp = _Server("lunit")


def _tool():
    """Register a tool. Results are plain text only (structured output would
    repeat every result), and any error reaches the agent as one short line."""
    try:
        reg = mcp.tool(structured_output=False)
    except TypeError:
        reg = mcp.tool()

    def deco(fn):
        @functools.wraps(fn)
        def wrapped(*a, **k):
            try:
                return fn(*a, **k)
            except ToolError:
                raise
            except KeyError as e:
                raise ToolError(str(e.args[0]) if e.args else repr(e)) from None
            except Exception as e:
                raise ToolError(str(e)) from None
        return reg(wrapped)
    return deco

_lv = LabVIEW(port=int(os.environ.get("LUNIT_MCP_PORT", DEFAULT_PORT)))
_lock = threading.Lock()
# Set LUNIT_MCP_KEEP_REPORTS=1 to keep each JUnit report and name it in the result.
_KEEP_REPORTS = os.environ.get("LUNIT_MCP_KEEP_REPORTS", "") not in ("", "0")


# Project to auto-start the server VI in when nothing answers. Set by
# LUNIT_MCP_PROJECT or by the last lunit_start_server call.
_project: str | None = os.environ.get("LUNIT_MCP_PROJECT") or None


def _call(cmd: str, *args: str) -> str:
    with _lock:
        try:
            try:
                return _lv.call(cmd, *args)
            except NotRunning as e:
                if not _project:
                    raise RuntimeError(f"{e} Or call lunit_start_server(project).") from None
                launcher.start(_project, _lv.port)
                return _lv.call(cmd, *args)
        except NotRunning as e:
            raise RuntimeError(str(e)) from None
        except LabVIEWError as e:
            raise RuntimeError(_short_error(e)) from None


def _short_error(e: LabVIEWError) -> str:
    msg = e.message.replace("\r", "\n")
    # JSONtext puts the useful part after <ERR>
    if "<ERR>" in msg:
        msg = msg.split("<ERR>", 1)[1]
    msg = " ".join(msg.split())
    return f"LabVIEW error {e.code}: {msg[:400]}"


def _path(p: str) -> str:
    return str(Path(p).expanduser().resolve())


def _read(test_class: str) -> list[dict[str, Any]]:
    return C.loads(_call("read_cases", _path(test_class)))


def _write(test_class: str, new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return C.loads(_call("write_cases", _path(test_class), C.dumps(new)))


def _index(i: int, n: int) -> int:
    if not -n <= i < n:
        raise ValueError(f"index {i} out of range; {n} cases")
    return i % n


@_tool()
def lunit_describe_parameters(test_class: str) -> str:
    """Fields of a parameterized test's cases: name, type, enum items. Use it
    before adding cases to a test you have not seen. test_class: .lvclass path."""
    return C.describe(_call("describe", _path(test_class)))


@_tool()
def lunit_get_test_cases(test_class: str) -> str:
    """List the cases in a parameterized LUnit test's Parameters.vi, one line
    each: `#index "Scenario": field=value, ...`. test_class: path to the
    test's .lvclass."""
    cs = _read(test_class)
    if not cs:
        return "0 cases"
    return f"{len(cs)} cases\n" + "\n".join(C.case_line(i, c) for i, c in enumerate(cs))


@_tool()
def lunit_add_test_case(test_class: str, case: dict[str, Any],
                        insert_at: int | None = None) -> str:
    """Add one case. case is flat: {"Scenario": "...", "<field>": value, ...}
    with every Parameters.ctl field (omit Scenario if the test has none).
    Enums take the item name. NaN/Infinity/-Infinity are allowed. Expected
    values must come from a spec or physics, not from running the code.
    insert_at: index (default: end). Later scenario indices shift."""
    cs = _read(test_class)
    new_case = C.to_native(case, cs)
    i = len(cs) if insert_at is None else max(0, min(insert_at, len(cs)))
    cs.insert(i, new_case)
    out = _write(test_class, cs)
    shift = "" if i == len(out) - 1 else f"; cases after #{i} moved up by 1"
    return f"{len(out)} cases; added {C.case_line(i, out[i])}{shift}"


@_tool()
def lunit_update_test_case(test_class: str, index: int, fields: dict[str, Any]) -> str:
    """Change fields of one case; other fields keep their values. fields is
    flat, e.g. {"Expected Out": 0.5} or {"Scenario": "new name"}."""
    cs = _read(test_class)
    i = _index(index, len(cs))
    cs[i] = C.merge(cs[i], fields)
    out = _write(test_class, cs)
    return f"{len(out)} cases; updated {C.case_line(i, out[i])}"


@_tool()
def lunit_remove_test_case(test_class: str, index: int) -> str:
    """Remove one case by index. Later scenario indices shift down."""
    cs = _read(test_class)
    i = _index(index, len(cs))
    gone = cs.pop(i)
    out = _write(test_class, cs)
    shift = "" if i == len(out) else f"; cases after #{i} moved down by 1"
    return f"{len(out)} cases; removed {C.case_line(i, gone)}{shift}"


@_tool()
def lunit_set_test_cases(test_class: str, cases: list[dict[str, Any]]) -> str:
    """Replace ALL cases (flat objects, as in lunit_add_test_case). Use for
    bulk edits; returns the new list."""
    cur = _read(test_class)
    like = cur if cur or not cases else [C.to_native(cases[0], [])]
    out = _write(test_class, [C.to_native(c, like) for c in cases])
    return f"{len(out)} cases written\n" + "\n".join(
        C.case_line(i, c) for i, c in enumerate(out))


def _class_file(target: Path, suite: str) -> Path | None:
    if target.suffix.lower() == ".lvclass":
        return target if target.name == suite else None
    root = target.parent
    for p in root.rglob(suite):
        return p
    return None


@_tool()
def lunit_run_tests(target: str) -> str:
    """Run LUnit tests and summarise. target: a .lvproj, .lvlib or .lvclass.
    Returns counts and only the failures: scenario index and name, the case's
    parameters, and each assertion's expected/actual."""
    tpath = Path(_path(target))
    report = Path(tempfile.gettempdir()) / f"lunit-mcp-{uuid.uuid4().hex[:12]}.xml"
    t0 = time.perf_counter()
    _call("run_tests", str(tpath), str(report))
    wall = time.perf_counter() - t0
    try:
        res = parse(report.read_text(encoding="utf-8", errors="replace"))
    except FileNotFoundError:
        return f"LUnit wrote no report (expected {report}); nothing ran?"
    finally:
        if not _KEEP_REPORTS:
            try:
                report.unlink()
            except OSError:
                pass

    head = f"{res.tests} tests: {res.passed} passed, {res.failed} failed"
    if res.skipped:
        head += f", {res.skipped} skipped"
    head += f" ({wall:.1f} s)"
    if _KEEP_REPORTS:
        head += f"\nreport: {report}"
    if not res.failures:
        return head

    lines = [head]
    case_cache: dict[str, list[dict[str, Any]] | None] = {}
    for f in res.failures:
        cls = f.suite.removesuffix(".lvclass")
        if f.index is not None:
            if f.suite not in case_cache:
                cf = _class_file(tpath, f.suite)
                try:
                    case_cache[f.suite] = _read(str(cf)) if cf else None
                except RuntimeError:
                    case_cache[f.suite] = None
            cs = case_cache[f.suite]
            line = f"FAIL {cls}:{f.method} #{f.index} {f.scenario!r}"
            if cs is not None and f.index < len(cs):
                line += f" [{C.params_text(cs[f.index])}]"
        else:
            line = f"{f.status.upper()} {cls}:{f.name}"
        lines.append(line)
        lines.extend(f"  {m}" for m in f.messages)
    return "\n".join(lines)


@_tool()
def lunit_start_server(project: str) -> str:
    """Start LUnit MCP Server.vi in a LabVIEW project (.lvproj) through
    LabVIEWCLI, launching LabVIEW if needed. Other tools then auto-restart it
    in this project if it stops. No-op if it already runs."""
    global _project
    _project = _path(project)
    with _lock:
        _lv.close()
        return launcher.start(_project, _lv.port)


@_tool()
def lunit_stop_server() -> str:
    """Stop LUnit MCP Server.vi (LabVIEW keeps running). Disables auto-start."""
    global _project
    _project = None
    with _lock:
        _lv.close()
        return launcher.stop(_lv.port)


@_tool()
def lunit_ping() -> str:
    """Check that LUnit MCP Server.vi is running."""
    return _call("ping")


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
