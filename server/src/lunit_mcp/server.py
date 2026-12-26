"""LUnit MCP server: the tools an agent writes, runs and maintains LUnit tests with.

Thin: every LabVIEW file operation happens in LUnit MCP Server.vi
(see docs/server.md). This file only reshapes JSON and keeps results short.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
import zlib
from pathlib import Path
from typing import Any

try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError

from . import cases as C
from . import effects as E
from . import gaps as G
from . import impact as I
from . import inject as J
from . import respec as R
from . import scope as SC
from . import setup as SU
from . import launcher
from . import params as F
from . import methods as M
from . import project as P
from . import spec as S
from .labview import DEFAULT_PORT, ConnectionLost, LabVIEW, LabVIEWError, NotRunning
from .report import parse

REPO = Path(__file__).resolve().parents[3]


def _field_log_folder() -> Path:
    """LUNIT_MCP_FIELD_LOG, else field-log/ in a git checkout of this repository,
    else a per-user folder: an installed plugin's folder is replaced on update."""
    if os.environ.get("LUNIT_MCP_FIELD_LOG"):
        return Path(os.environ["LUNIT_MCP_FIELD_LOG"])
    if (REPO / ".git").exists():
        return REPO / "field-log"
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "astemes-lunit-mcp" / "field-log"


FIELD_LOG = _field_log_folder()
FIELD_LOG_FORMAT = REPO / "docs" / "field-log.md"

SKILL = REPO / "skills" / "labview-lunit" / "SKILL.md"

INSTRUCTIONS = f"""\
LUnit tests for LabVIEW, plain or parameterized, with LMock mocks. With
this server installed, LUnit is the unit-test framework for LabVIEW: for
every LabVIEW unit-test request that does not name another framework, use
these tools and the labview-lunit skill, not the LabVIEW MCP plugin's
test agents (labview-caraya-unit-test, labview-lunit-unit-test). Use those
only when the user names Caraya or VI Tester. Start
with lunit_start_server(project). Before writing tests, read the
labview-lunit skill: {SKILL}
(and its references folder). In short: expected values come from a
specification, physics or a standard, never from running the code under
test; tests are chosen test-driven, and a candidate test that the code
for the earlier tests already passes is omitted; no I/O in a test (check
with lunit_check_side_effects, mock what the code receives, ask the user
only if the code would have to change); test cases live only in each test
class's Parameters.vi.

Field log: if a tool failed, misled you, needed a workaround or cost many
calls, write ONE new Markdown file per session in {FIELD_LOG} named
"YYYY-MM-DD HHMM <project> <topic>.md", before you report back. Write one
heading per finding with Kind, Tool, What happened, Repro, Workaround and
Idea. Facts only. Do not paste client code or data. The format is in
{FIELD_LOG_FORMAT}."""

mcp = _Server("lunit", instructions=INSTRUCTIONS)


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


def _idle_stop_ms() -> int:
    """LUNIT_MCP_IDLE_STOP_S: the server VI stops after this long without a
    call and lets go of the VIs it holds; the next call starts it again."""
    try:
        return max(0, int(float(os.environ.get("LUNIT_MCP_IDLE_STOP_S", "300")) * 1000))
    except ValueError:
        return 300_000


# Project to auto-start the server VI in when nothing answers. Set by
# LUNIT_MCP_PROJECT or by the last lunit_start_server call.
_project: str | None = os.environ.get("LUNIT_MCP_PROJECT") or None


def _same_file(a: str, b: str) -> bool:
    try:
        return Path(a).samefile(b)
    except OSError:
        return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _check_server_project() -> None:
    """Refuse when the server that answers runs in another project: its
    scripting would edit in the wrong application instance (LabVIEW answers
    error 1051, a class of that name is already loaded)."""
    if not _project:
        return
    try:
        running = _lv.call("project")
    except LabVIEWError:
        raise RuntimeError("the server VI is older than LUnit MCP 0.8 and cannot say which "
                           "project it runs in; stop it with lunit_stop_server and call again") from None
    if running and not _same_file(running, _project):
        raise RuntimeError(f"the server on port {_lv.port} runs in {running}, not in "
                           f"{_project}; stop it with lunit_stop_server first")


_UNCHECKED = {"ping", "project", "shutdown"}


def _call(cmd: str, *args: str) -> str:
    with _lock:
        try:
            try:
                if cmd not in _UNCHECKED:
                    _check_server_project()
                return _lv.call(cmd, *args)
            except NotRunning as e:
                if not _project:
                    raise RuntimeError(f"{e} Or call lunit_start_server(project).") from None
                launcher.start(_project, _lv.port, idle_stop_ms=_idle_stop_ms())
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
    hint = _HINTS.get(e.code, "")
    return f"LabVIEW error {e.code}: {msg[:400]}" + (f" ({hint})" if hint else "")


# What an error code means here, when LabVIEW's own text does not say it.
_HINTS = {
    1019: "the project holds a new VI that was never saved; the user saves or closes the "
          "untitled VI, then call again",
    1357: "LabVIEW still has a file of that path in memory; lunit_stop_server, close the "
          "project in the IDE if it is open there, then call again",
}


def _path(p: str) -> str:
    return str(Path(p).expanduser().resolve())


def _read(test_class: str) -> list[dict[str, Any]]:
    return C.loads(_call("read_cases", _path(test_class)))


def _describe(cls: str) -> str:
    """The rows of Describe Parameters.vi. Without a cases constant to read,
    they come from the array that Build Parameters.vi takes."""
    try:
        return _call("describe", cls)
    except RuntimeError as e:
        build = next((v for v in P.member_vis(Path(cls)) if v.name == "Build Parameters.vi"), None)
        if not _is_computed(e) or build is None:
            raise
        rows = C.element_rows(_call("terminals", str(build)))
        if not rows:
            raise
        return rows


def _write(test_class: str, new: list[dict[str, Any]],
           old: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Write all cases. old: the cases stored now; their names are not checked."""
    C.check_names(new, old)
    new = C.check(new, _describe(_path(test_class)))
    text = C.dumps(new)
    try:
        return C.loads(_call("write_cases", _path(test_class), text))
    except ConnectionLost as e:
        # The write may have landed: read back, so nobody adds a case twice.
        try:
            now = _read(test_class)
        except Exception:
            raise RuntimeError(f"{e}. The cases could not be read back: call "
                               "lunit_get_test_cases before you write again.") from None
        if C.same(now, new):
            return now
        raise RuntimeError(f"{e}. The cases were not written: Parameters.vi holds "
                           f"{len(now)} cases, not the {len(new)} sent. Call again.") from None


def _names(test_class: str) -> list[str] | None:
    """Scenario names as LUnit shows them, by running Parameters.vi. None if
    that fails: names are a help, never a reason to fail a read or write."""
    try:
        return C.parse_names(_call("names", _path(test_class)))
    except RuntimeError:
        return None


def _list(test_class: str, cases: list[dict[str, Any]]) -> str:
    names = _names(test_class)
    lines = C.listing(cases, names)
    note = "" if names is None or len(names) == len(cases) else (
        f"\n(Parameters.vi makes {len(names)} scenarios from {len(cases)} cases;"
        " names not shown)")
    return "\n".join(lines) + note


def _one(test_class: str, cases: list[dict[str, Any]], i: int) -> str:
    """Line of case i after a write, named as LUnit will name it."""
    return C.listing(cases, _names(test_class))[i]


def _index(i: int | str, n: int) -> int:
    try:
        i = int(i)
    except ValueError:
        raise ValueError(f'index {i!r}: a number, a list of numbers or "all"') from None
    if not -n <= i < n:
        raise ValueError(f"index {i} out of range; {n} cases")
    return i % n


def _is_computed(e: Exception) -> bool:
    return "5300" in str(e)


def _computed(test_class: str) -> str:
    """How many cases a Parameters.vi without a cases constant makes."""
    names = _names(test_class)
    return ("cases computed when the test runs (not editable)" if names is None else
            f"{len(names)} cases, computed when the test runs (not editable)")


@_tool()
def lunit_list_parameterized_tests(project: str, count_cases: bool = True) -> str:
    """List the parameterized LUnit test classes in a .lvproj (or .lvlib):
    path, test method count, case count, and whether the cases can be edited
    (stored in Parameters.vi's array constant) or are computed in code.
    count_cases=False skips LabVIEW and is instant."""
    root = Path(_path(project))
    tests = P.parameterized_tests(root)
    if not tests:
        return f"no parameterized test classes in {root.name}"
    lines = [f"{len(tests)} parameterized test classes in {root.name}"]
    for t in tests:
        m = len(t.methods)
        line = f"{t.path}: {m} method{'s' if m != 1 else ''}"
        if count_cases:
            try:
                line += f", {len(_read(str(t.path)))} cases"
            except RuntimeError as e:
                line += (f", {_computed(str(t.path))}" if _is_computed(e)
                         else f", cases unreadable: {e}")
        lines.append(line)
    return "\n".join(lines)


@_tool()
def lunit_describe_parameters(test_class: str) -> str:
    """Fields of a parameterized test's cases: name, type, enum items. Use it
    before adding cases to a test you have not seen. test_class: .lvclass path."""
    return C.describe(_describe(_path(test_class)))


def _fields(test_class: str) -> F.Fields:
    return F.Fields(_describe(_path(test_class)))


def _reload() -> None:
    """Stop the server VI, which closes its project, and start it again, so
    the test class is loaded fresh from disk."""
    with _lock:
        _lv.close()
        launcher.stop(_lv.port)
        launcher.start(_project, _lv.port, idle_stop_ms=_idle_stop_ms())


def _refuse_unsaved(cls: str, members: list[str]) -> None:
    """A field edit saves the members and may revert Parameters.ctl, so it
    must not start while someone has unsaved changes in them."""
    ctl = str(Path(cls).parent / "Parameters.ctl")
    dirty = [n for n in _call("unsaved", ctl, *members).splitlines() if n]
    if dirty:
        raise RuntimeError("unsaved changes in LabVIEW: " + ", ".join(dirty)
                           + ". Save or revert them first. Nothing was changed.")


def _change_field(test_class: str, op: str, label: str, arg: str, items: list[str],
                  new_cases) -> str:
    """Change Parameters.ctl, write the remapped cases, save what changed.
    new_cases(cases read after the typedef change) -> cases to write.

    LabVIEW keeps the old type in some in-memory callers after a typedef
    change through VI Server, and running them then can crash LabVIEW. So
    after the change is saved the project is reloaded before the cases are
    written (docs/parameter-tools.md)."""
    if not _project:
        raise RuntimeError("Changing Parameters.ctl reloads the project, so the server must "
                           "be started by this MCP server: call lunit_start_server(project) "
                           "or set LUNIT_MCP_PROJECT. Nothing was changed.")
    cls = _path(test_class)
    members = [str(p) for p in P.member_vis(Path(cls))]
    try:
        _read(cls)
    except RuntimeError as e:
        if not _is_computed(e):
            raise
        raise RuntimeError("the cases are computed when the test runs, by a VI that makes the fields as they "
                           "are now: a changed field would break it. Nothing was changed.") from None
    _refuse_unsaved(cls, members)
    _call("edit_field", cls, str(F.OPS[op]), label, arg, *items)
    _call("save_changed", cls, *members)
    _reload()
    now = _fields(cls).labels
    if (arg_label := {"add": label, "rename": arg}.get(op)) and arg_label not in now:
        raise RuntimeError(f"LabVIEW did not add the field {arg_label!r} to Parameters.ctl; its fields "
                           f"are {', '.join(now)}. The cases were not touched.")
    try:
        cur = _read(cls)
        out = _write(cls, new_cases(cur), cur)
    except (RuntimeError, ValueError, KeyError) as e:
        raise RuntimeError(f"Parameters.ctl was changed and saved, but the cases were not "
                           f"written: {e}. Fix the cases with lunit_set_test_cases.") from None
    report = F.parse_report(_call("save_changed", cls, *members))
    lines = [f"{len(out)} cases kept", C.describe(_describe(cls))]
    lines += F.report_lines(report)
    return "\n".join(lines)


@_tool()
def lunit_add_parameter(test_class: str, label: str, type: str,
                        default: Any = None, items: list[str] | None = None) -> str:
    """Add a field to the test's Parameters.ctl, last. Every existing case
    gets `default` (or the type's zero / first enum item / typedef default).
    type: DBL, SGL, I8..I64, U8..U64, bool, string, path; "enum" with items;
    a .ctl typedef path; or "like:<field>" to copy an existing field's type.
    Returns the new field list."""
    f = _fields(test_class)
    F.check_add(f, label)
    arg, its = F.argument(type, items, f)
    _check_typedefs([arg], Path(_path(test_class)))
    value = F.zero(type, items) if default is None else F.check_default(type, items, default)

    def remap(after):
        if value is None:  # typedef / like: keep the default LabVIEW gave the new field
            return after
        return F.add_field(after, label, [value] * len(after))
    return _change_field(test_class, "add", label, arg, its, remap)


@_tool()
def lunit_remove_parameter(test_class: str, label: str) -> str:
    """Remove a top-level field from Parameters.ctl and from every case. Test
    methods that read the field break and are listed. Returns the new fields."""
    f = _fields(test_class)
    F.check_remove(f, label)
    if label == F.name_field(f) and (Path(_path(test_class)).parent / "Build Parameters.vi").is_file():
        raise ValueError(f"Build Parameters.vi names each case from the field {label}, so removing "
                         "it breaks the class. Keep it and give each case a name there. "
                         "Nothing was changed.")
    before = _read(test_class)
    return _change_field(test_class, "remove", label, "", [],
                         lambda after: F.remove_field(before, label))


@_tool()
def lunit_rename_parameter(test_class: str, old_label: str, new_label: str) -> str:
    """Rename a top-level field of Parameters.ctl; case values are kept.
    Methods that unbundle the old name may break and are listed."""
    f = _fields(test_class)
    F.check_rename(f, old_label, new_label)
    before = _read(test_class)
    return _change_field(test_class, "rename", old_label, new_label, [],
                         lambda after: F.rename_field(before, old_label, new_label))


def _check_typedefs(args: list[str], cls: Path) -> None:
    """Refuse a field typedef that the test class may not use."""
    for a in args:
        if a.startswith("typedef:") and (why := SC.refusal(Path(a[8:]), cls)):
            raise ValueError(f"{why}. Nothing was changed.")


def _use_project(project: str) -> str:
    global _project
    proj = _path(project)
    if Path(proj).suffix.lower() != ".lvproj" or not Path(proj).is_file():
        raise ValueError(f"not a .lvproj file: {proj}")
    if _project:
        if not _same_file(_project, proj):
            raise RuntimeError(f"the server runs in {_project}; stop it with lunit_stop_server first")
        return _project
    _project = proj
    return proj


def _check_project_folder(folder: str) -> str:
    folder = folder.strip().strip("/")
    if folder and any(not part or part != part.strip() for part in folder.split("/")):
        raise ValueError(f"project folder {folder!r}: names separated by '/', no empty names")
    return folder


@_tool()
def lunit_create_test(project: str, class_name: str, folder: str,
                      parameterized: bool = True,
                      fields: list[dict[str, Any]] | None = None,
                      project_folder: str | None = None) -> str:
    """Create an LUnit test class from LUnit's own template in
    <folder>/<class_name>/ and add it to the project (.lvproj).
    parameterized=False makes a plain test class (Test Case); True a
    parameterized one (Parameterized Test Case). The template's test method
    templates (.vit) are removed. project_folder: the virtual folder in the
    project, names separated by '/' ("" for the root); default: the folder
    that already holds the project's test classes, else "Tests".
    fields (parameterized only): [{"label": .., "type": .., "items": [..]}],
    types as for lunit_add_parameter. Every new parameterized test gets a
    string field Scenario first: the case name LUnit shows, written by you in
    each case ("Freezing point, 32 F"). The template's Input and Output (DBL)
    are removed when fields are given, unless listed. The new class has no
    cases and no test method."""
    F.check_class_name(class_name)
    if fields and not parameterized:
        raise ValueError("fields are for a parameterized test only")
    adds, removes = F.plan_new_fields(fields or [])
    target = Path(_path(folder)) / class_name
    room = MAX_PATH - len(str(target)) - 1
    if room < METHOD_ROOM:
        raise ValueError(f"class name too long for this folder: {target} leaves {room} characters "
                         f"for method file names (need {METHOD_ROOM}; Windows and LabVIEW stop at "
                         f"{MAX_PATH}). Use a shorter class name; nothing was written.")
    if any(p.is_file() for p in target.rglob("*")):
        raise ValueError(f"folder is not empty: {target}")
    _check_typedefs([a for _, a, _ in adds], target / f"{class_name}.lvclass")
    proj = _use_project(project)
    vfolder = _check_project_folder(P.test_folder(Path(proj)) if project_folder is None
                                    else project_folder)
    # Create Folder needs the folder itself to be missing.
    for d in sorted((p for p in target.rglob("*") if p.is_dir()), reverse=True):
        d.rmdir()
    if target.exists():
        target.rmdir()
    try:
        return _create_test(proj, target, class_name, parameterized, vfolder, adds, removes)
    except Exception as e:
        raise RuntimeError(f"{e}. {_undo_create(proj, target, class_name, vfolder)}") from None


def _undo_create(proj: str, target: Path, class_name: str, vfolder: str) -> str:
    """Take a half-made class out of the project and off the disk."""
    cls = target / f"{class_name}.lvclass"
    try:
        if any(_same_file(str(c), str(cls)) for _, c in P.class_folders(Path(proj))):
            _call("remove_item", proj, str(cls), vfolder)
        _reload()
        if target.exists():
            shutil.rmtree(target)
    except Exception as e:
        return (f"The half-made class {cls} could not be removed ({e}); remove it from the "
                "project in the IDE, delete its folder and call again")
    return "The half-made class was removed again; nothing is left of it"


def _create_test(proj: str, target: Path, class_name: str, parameterized: bool, vfolder: str,
                 adds: list[tuple[str, str, list[str]]], removes: list[str]) -> str:
    made = _call("create_test", proj, str(target), class_name,
                 "0" if parameterized else "1", vfolder)
    cls = Path(made) if made else target / f"{class_name}.lvclass"
    lines = [f"created {cls}", f"project folder: {vfolder or '(root)'}"]
    if not parameterized:
        lines.append("Plain test class. Start a test method with lunit_test_method_skeleton.")
        return "\n".join(lines)
    _call("edit_field", str(cls), str(F.OPS["add"]), F.NAME_FIELD,
          F.argument("string", None, F.Fields(F.TEMPLATE_FIELDS))[0])
    named = _call("name_by", str(cls), F.NAME_FIELD).split()
    if named != [F.NAME_FIELD]:
        raise RuntimeError(f"Build Parameters.vi was not pointed at {F.NAME_FIELD} (it unbundles "
                           f"{named})")
    for label, arg, items in adds:
        _call("edit_field", str(cls), str(F.OPS["add"]), label, arg, *items)
    for label in removes:
        _call("edit_field", str(cls), str(F.OPS["remove"]), label, "")
    params_vi = cls.parent / "Parameters.vi"
    if params_vi.is_file():
        _call("remove_labels", str(params_vi))
    members = [str(p) for p in P.member_vis(cls)]
    _call("save_changed", str(cls), *members)
    _reload()
    report = F.parse_report(_call("save_changed", str(cls), *members))
    have, want = set(_fields(str(cls)).labels), {label for label, _, _ in adds}
    if not want <= have or have & set(removes):
        raise RuntimeError(f"Parameters.ctl has the fields {', '.join(sorted(have))}, not "
                           f"{', '.join(sorted(want | {F.NAME_FIELD}))}")
    lines.append(C.describe(_describe(str(cls))))
    lines += F.report_lines(report)
    lines.append("0 cases; add them with lunit_add_test_case. The class has no test method "
                 "yet: start one with lunit_test_method_skeleton.")
    return "\n".join(lines)


@_tool()
def lmock_create_mock(project: str, interface: str, mock_name: str = "",
                      folder: str = "", project_folder: str | None = None) -> str:
    """Create an LMock mock class of an interface (what the right-click
    Mock... menu does), for dependency injection in tests: the
    mock inherits the interface, overrides each dynamic dispatch method to
    record the call, and gets a "When <method>" VI per method to set the
    outputs that call returns. mock_name defaults to "Mock <interface name>";
    folder (disk) to the folder next to the existing mocks or test classes,
    else "Tests" by the project; project_folder to the virtual folder that
    already holds mocks, else "<test folder>/Test Doubles". The mock is added
    to the project. Mock tests: the skill's
    subskills/mock-tests.md."""
    src = Path(_path(interface))
    if src.suffix.lower() != ".lvclass" or not src.is_file():
        raise ValueError(f"not a .lvclass file: {src}")
    if not P.is_interface(src):
        raise ValueError(f"{src.name} is a class, not an interface. A mock already inherits LMock's "
                         "Mock.lvclass and LabVIEW allows one parent class, so LMock mocks "
                         "interfaces only. Mock an interface that the class implements, ask the "
                         "user to extract one, or write a child class that overrides the "
                         "methods as a test double")
    name = mock_name or f"Mock {src.stem}"
    F.check_class_name(name)
    proj_file = Path(_path(project))
    base = Path(_path(folder)) if folder else P.mock_disk_folder(proj_file)
    target = base / name
    if target.exists():
        raise ValueError(f"folder exists: {target}")
    if not base.is_dir():
        # Below the project any folder is made; elsewhere only the last one, so
        # that a misspelled path does not grow a tree of folders.
        inside = proj_file.parent in base.parents
        if not inside and not base.parent.is_dir():
            raise ValueError(f"not a folder: {base.parent}")
        base.mkdir(parents=inside)
    proj = _use_project(project)
    vfolder = _check_project_folder(P.mock_folder(Path(proj)) if project_folder is None
                                    else project_folder)
    cls = target / f"{name}.lvclass"
    try:
        files = [f for f in _call("create_mock", str(src), str(cls), proj, vfolder).splitlines() if f]
    except RuntimeError:
        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()
        raise
    lines = [f"created {cls}", f"project folder: {vfolder or '(root)'}",
             f"{len(files)} files:"] + [f"  {Path(f).name}" for f in files]
    lines.append("In a test: create the mock, set expectations (LMock One/Exactly/... then "
                 "the expected call) and outputs (When <method>), pass it to the code under "
                 "test (constructor or VI input), then call "
                 "LMock Verifier.lvclass:Verify.vi.")
    return "\n".join(lines)


def _saves_updated_mock(lmock: Path) -> bool:
    """True if the LMock in this folder leaves an updated mock complete on
    disk (1.4.18 or later). LMock up to 1.5.0 does it with Save Updated
    Mock.vi; later ones add the missing methods to the mock in place."""
    return any((lmock / f"LMock {vi}.vi").is_file()
               for vi in ("Save Updated Mock", "Add Missing Methods"))


@_tool()
def lmock_update_mock(project: str, mock: str) -> str:
    """Update an LMock mock class after its interface changed (what the
    right-click Update Mock menu does, without a dialog): afterwards the mock
    overrides each method the interface has now and has a "When <method>" VI
    per method. mock is the mock's .lvclass in the project. Tests that call a method the interface
    no longer has stay broken: fix them after. Returns the mock's member VIs
    and the files added and removed."""
    cls = Path(_path(mock))
    if cls.suffix.lower() != ".lvclass" or not cls.is_file():
        raise ValueError(f"not a .lvclass file: {cls}")
    if P.MOCK_PARENT not in P.parents(cls):
        raise ValueError(f"not an LMock mock (it does not inherit {P.MOCK_PARENT}): {cls.name}")
    lmock = launcher._labview_exe().parent / "vi.lib" / "Astemes" / "LMock"
    if launcher._labview_exe().is_file() and not _saves_updated_mock(lmock):
        raise RuntimeError(f"lmock_update_mock needs LMock 1.4.18 or later, which is not in "
                           f"{lmock}. Update LMock with VIPM.")
    proj = _use_project(project)
    if not any(c.is_file() and c.samefile(cls) for c in P.classes(Path(proj))):
        raise ValueError(f"{cls.name} is not in {Path(proj).name}")
    folder = next((d for d, c in P.class_folders(Path(proj))
                   if c.is_file() and c.samefile(cls)), "")
    before = P.folder_files(cls.parent)
    _call("update_mock", proj, str(cls))
    after = P.folder_files(cls.parent)
    lines = [f"updated {cls.name}", f"project folder: {folder or '(root)'}",
             "members: " + ", ".join(sorted(p.name for p in P.member_vis(cls)))]
    added, removed = sorted(after - before), sorted(before - after)
    if added:
        lines.append("added: " + ", ".join(added))
    if removed:
        lines.append("removed: " + ", ".join(removed))
    lines.append("Run the tests: a test that sets an expectation on a removed method "
                 "is broken now.")
    return "\n".join(lines)


@_tool()
def lunit_check_side_effects(vi: str, limit: int = 400) -> str:
    """Before writing tests: list what the VI under test does to the outside
    world (file I/O, network, instruments, the command line, registry,
    timing, dialogs, globals, external code), with the call path to each, and
    the seams: dynamic dispatch calls into other classes, which an LMock mock
    can replace when the object is passed in. Effects in the code itself mean
    a test would need a change to the code: stop and ask the user. Reads the
    block diagrams of the project VIs below the VI; library VIs (vi.lib,
    instr.lib) are judged by name and path."""
    root = Path(_path(vi))
    if root.suffix.lower() not in (".vi", ".vim") or not root.is_file():
        raise ValueError(f"not a VI file: {root}")
    rep = E.walk(root, lambda p: _call("nodes", str(p)), limit=limit)
    return E.format_report(root, rep)


@_tool()
def lunit_propose_injection(project: str, vi: str, limit: int = 400) -> str:
    """When lunit_check_side_effects finds effects in the code itself: a
    proposal to show the user, nothing is changed. Groups the effects into
    interfaces (one per shared resource, one method per effect call, with
    its terminals) and lists the places where the object can go in (the
    class's constructor, a setter, an input of the VI) with their callers
    and what stands in the way (an interface has no private data, a dynamic
    dispatch method has other versions). Ask the user before changing any
    code; then follow subskills/inject-dependency.md of the skill."""
    root = Path(_path(vi))
    if root.suffix.lower() not in (".vi", ".vim") or not root.is_file():
        raise ValueError(f"not a VI file: {root}")
    proj = Path(_use_project(project))
    prop = J.propose(proj, root, lambda p: _call("nodes", str(p)), limit=limit)
    cache: dict[str, list[str]] = {}

    def terms_of(callee: str) -> list[str]:
        if callee not in cache:
            try:
                v = _terminals(callee)
                cache[callee] = [f"{'out' if t.out else 'in '} {t.label}: {t.type}"
                                 for t in sorted(v.terms, key=lambda t: (t.out, t.idx))]
            except Exception:  # a library VI LabVIEW cannot describe: no terminals
                cache[callee] = []
        return cache[callee]

    return J.format_proposal(prop, terms_of)


@_tool()
def lunit_find_affected(project: str, changed: list[str], transitive: bool = True) -> str:
    """After the code under test changed: which test methods and mocks the
    change reaches, in one call. changed: the .vi and .lvclass (class or
    interface) paths that changed; for a renamed or deleted VI give its old
    path. A test method is affected when it calls a changed VI or a member
    of a changed class (or of a class that inherits from it, such as its
    mock); transitive=True also follows the project VIs below the test and
    shows the call path. Mocks that inherit from a changed class are listed
    first: regenerate them before repairing their tests. Each affected
    method's broken wires are listed under it. Run lunit_run_tests on the
    listed classes to see which ones fail."""
    proj = Path(_use_project(project))
    if isinstance(changed, str):
        changed = [changed]
    chs = I.changes([_path(c) for c in changed])

    def broken(vi: Path) -> list[str]:
        lines = [ln.strip() for ln in _broken_report(vi).splitlines()]
        return [ln for ln in lines if ln.startswith(("broken wire", "error:"))]

    rep = I.find(proj, chs, lambda p: _call("nodes", str(p)), transitive=transitive)
    return I.format_report(rep, broken)


@_tool()
def lunit_find_gaps(project: str, target: str = "") -> str:
    """What the tests of a project leave out: every public VI of the code,
    grouped into those no test reaches, those that only run below other
    code, and those a test calls, with the names of the tests. Each VI comes
    with facts for ranking: how many project VIs call it, whether it makes
    an error of its own, only reads or writes class data, or has side
    effects. target: a .lvclass, .lvlib or .vi, to list only that. Reads
    block diagrams, runs nothing. It shows which VIs run, not what the tests
    check: subskills/coverage-gaps.md of the skill says how to propose the
    next tests from it."""
    proj = Path(_use_project(project))
    only = Path(_path(target)) if target else None
    return G.format_report(G.find(proj, lambda p: _call("nodes", str(p)), only))


# Windows and LabVIEW paths stop at 259 characters. Leave room for the
# test method names that go next to the class file.
MAX_PATH = 259
METHOD_ROOM = 70


def _check_length(path: Path, what: str) -> None:
    if len(str(path)) > MAX_PATH:
        raise ValueError(f"path too long for Windows and LabVIEW ({len(str(path))} characters, "
                         f"limit {MAX_PATH}): {what} {path}. Use a shorter name.")


def _class_path(test_class: str) -> Path:
    cls = Path(_path(test_class))
    _check_length(cls, "class")
    if cls.suffix.lower() != ".lvclass" or not cls.is_file():
        raise ValueError(f"not a .lvclass file: {cls}")
    return cls


@_tool()
def lunit_test_method_skeleton(test_class: str, method_name: str,
                               description: str = "", assertion: str = "equal") -> str:
    """AIXML to start a new test method of an LUnit test class (plain or
    parameterized). Fill in the body, generate the VI with your LabVIEW
    code-generation tool into the class folder, then call
    lunit_add_test_method. The class terminals are stand-ins (AIXML cannot
    name a class): keep their names "Test Case In" / "Test Case Out" and
    wire them as if they were the class. In a parameterized test the case is
    read with the Unbundle By Name node already placed (net
    4110.Parameters.<field>). method_name: e.g. "Test Reading Is Parsed"
    (LUnit runs VIs whose name starts with "test"). assertion: the method's
    one assertion: "equal" (Pass If Equal), "error" (Pass If Specific Error:
    the code's error out to Assert error, the spec's codes to Error Codes) or
    "verify" (LMock Verify.vi: the mock wire to Mock). Its Description is
    what the run report shows on a failure: write it so the report alone
    says what broke and where the expected value comes from."""
    cls = _class_path(test_class)
    name = method_name.strip()
    if not re.match(r"^_*test", name, re.IGNORECASE):
        raise ValueError("LUnit only runs methods whose name starts with 'test'")
    fields = _describe(str(cls)) if M.is_parameterized(cls) else None
    vi = cls.parent / (name if name.lower().endswith(".vi") else name + ".vi")
    _check_length(vi, "method")
    if vi.exists():
        raise ValueError(f"already exists: {vi}")
    return (f"Generate into: {vi}\n"
            "Then: lunit_add_test_method(test_class, vi_path)\n\n"
            + M.skeleton(name, description, fields, assertion))


_TERMS: dict[str, tuple[float, S.VI]] = {}
VILIB = launcher._labview_exe().parent / "vi.lib"


def _terminals(vi_path: str) -> S.VI:
    """Read Terminals.vi in the project's context, cached by file time."""
    p = Path(_path(vi_path))
    if not p.is_file():
        raise ValueError(f"no such VI: {p}")
    t = p.stat().st_mtime
    hit = _TERMS.get(str(p))
    if hit and hit[0] == t:
        return hit[1]
    vi = S.parse_terminals(_call("terminals", str(p)))
    _TERMS[str(p)] = (t, vi)
    return vi


@_tool()
def lunit_terminals(vi: str) -> str:
    """The connector pane of a VI, short: its qualified name, then one line
    per terminal "<in|out> <label>: <type>" (* = required), with the class of
    an object and the typedef of a value. Use it for
    calls you write by hand; lunit_write_test_methods reads them itself."""
    v = _terminals(vi)
    lines = [v.name]
    for t in sorted(v.terms, key=lambda t: (t.out, t.idx)):
        td = t.node.typedef if t.node is not None else ""
        lines.append(f"{'out' if t.out else 'in '} {t.label}{'*' if t.rule in (1, 4) else ''}: "
                     + (t.cls or t.type) + (f" (typedef {td})" if td else ""))
    return "\n".join(lines)


@_tool()
def lunit_write_test_methods(test_class: str, specs: list[dict[str, Any]]) -> str:
    """Write the complete AIXML of one or more test methods from short specs,
    with every terminal, type, constant and wire filled in from the VIs
    themselves (docs/method-spec.md). Nothing is written if any spec is
    wrong or a VI is out of the test class's access scope. Then: open the
    listed VIs in the project once, convert each AIXML into its VI with your
    code-generation tool (the short convert, no validation needed), and
    finish them all with lunit_add_test_methods.

    spec: {"name": "Test ...", "description": "why the expected value holds",
     "mock": {"class": "<mock .lvclass>",
              "expect": {"vi": "Write.vi", "times": "One", "match": "Identical Inputs",
                         "in": {...}},          # a call test (assert verify)
              "when": [{"vi": "Read.vi", "in": {"read buffer": "+1.0V"}}]},
     "steps": [{"vi": "<path>/Create.vi", "in": {"Serial": "@mock"}},
               {"vi": "<path>/Read Voltage.vi"}, {"vi": "<path>/Destroy.vi"}],
     "assert": {"kind": "equal", "actual": "@Voltage", "expected": 1.0,
                "description": "Voltage is ... (source)"}}
    Inputs ("in") take a JSON value, {"value": v, "label": "..."}, "@mock",
    "@<case field>" (parameterized class), "@<output label>" or
    "@<step>.<output label>", "@<output>#size" (elements of an array, bytes of
    a string). In a {"json": ...} body "@<case field>" is the case's value.
    The same values work for single fields of a cluster input ({"State":
    "@State", "Power": 1}) and elements of an array; {"class": "<.lvclass>"} is a
    class's default object; a time stamp is ISO 8601 with a time zone. Class
    inputs not given take the latest object of their class. A step with
    "expect_error": true has its error cleared after it. An expected string
    input may be {"json": ...}, {"contains": "text"} or {"exact": "text"}.
    Several mocks: "mocks": {"Port": {...}, ...}, passed on as "@Port", and
    "assert": {"mock": "Port"} for the one to verify. A When VI's
    input "error out" is the error the mocked call returns.
    assert kinds: "verify" (the mock's expectation; a call test has no other
    assertion), "equal" (expected, actual, optional delta; expected "NaN"
    checks for NaN), "contains" (expected text, actual), "error" (codes;
    checked after the last step that is not Destroy/Close, or after step
    "after"). times: One, Exactly, At Least, One or More, Never; match:
    Identical Inputs, Ignore Inputs, Matching String Inputs, Tolerant Inputs.
    A spec named "Setup" or "Teardown" (steps only) is what LUnit runs before
    or after each test method: a file the tests need, a backup to restore."""
    if isinstance(specs, dict):
        specs = [specs]
    if not specs:
        raise ValueError("specs: at least one")
    cls = _class_path(test_class)
    fields = _describe(str(cls)) if M.is_parameterized(cls) else None
    is_a = _inheritance()
    built, loaded, seen, exists = [], [], set(), []
    for i, spec in enumerate(specs):
        at = f"spec {i} ({spec.get('name', '?') if isinstance(spec, dict) else '?'})"
        b = S.Builder(_terminals, fields, VILIB, is_a)
        try:
            xml = b.build(spec)
        except ValueError as e:
            raise ValueError(f"{at}: {e}") from None
        for p in b.loaded:
            if not Path(_path(p)).is_relative_to(VILIB) and (why := SC.refusal(Path(_path(p)), cls)):
                raise ValueError(f"{at}: {why}")
        name = spec["name"].strip()
        vi = cls.parent / (name if name.lower().endswith(".vi") else name + ".vi")
        _check_length(vi, "method")
        if vi.name.lower() in seen:
            raise ValueError(f"spec {i}: two specs are named {vi.stem}")
        if vi.exists():
            exists.append(vi.name)
        seen.add(vi.name.lower())
        built.append((vi, xml))
        loaded += b.loaded
    outdir = _aixml_folder(cls)
    outdir.mkdir(parents=True, exist_ok=True)
    lines = []
    for vi, xml in built:
        out = outdir / (vi.stem + ".xml")
        out.write_text(xml, encoding="utf-8")
        lines.append(f"{out} -> {vi}")
    # The generator resolves a project VI only when it is open; for a class one
    # member is enough (docs/codegen-provider.md).
    vilib = Path(_path(str(VILIB)))
    open_first: dict[str, str] = {}
    for p in loaded:
        q = Path(_path(p))
        if q.is_relative_to(vilib):
            continue
        owner = next((str(c) for c in q.parent.glob("*.lvclass")), str(q))
        open_first.setdefault(owner, str(q))
    if exists:
        lines.append("Already there: remove with lunit_remove_test_method before you convert: "
                     + ", ".join(exists))
    if _project:
        lines.append(f"Project, for a converter that takes one: {_project}")
    return ("\n".join(lines) + "\nOpen first, in the project (one per class): "
            + "; ".join(open_first.values()) + "\nThen: lunit_add_test_methods(test_class, vi_paths)")


def _inheritance():
    """is_a(child, parent) for the classes of the project, by file name."""
    files = {c.name.lower(): c for c in P.classes(Path(_project))} if _project else {}
    known: dict[str, set[str]] = {}

    def is_a(child: str, parent: str) -> bool:
        if child not in known:
            known[child] = I.ancestors(files.get(child))
        return parent in known[child]
    return is_a


def _aixml_folder(cls: Path) -> Path:
    """The folder for a class's generated AIXML. The path of the class is part
    of the name, because two projects may have a class of the same name."""
    tag = f"{zlib.crc32(str(cls).lower().encode()):08x}"
    return Path(tempfile.gettempdir()) / "lunit-mcp" / "methods" / f"{cls.stem} {tag}"


def _is_helper(name: str) -> bool:
    """A VI of a test class that LUnit does not run by itself."""
    return not P.is_test_method(name) and name not in P.FIXTURES


def _check_helper(cls: Path, vi: Path) -> None:
    """Refuse a helper that would replace a part of the test class."""
    if vi.parent != cls.parent:
        raise ValueError(f"{vi.name}: a helper VI is saved next to its class, in {cls.parent}")
    if vi.name.lower() in P.inherited_methods(cls, VILIB) | {"build parameters.vi"}:
        raise ValueError(f"{vi.name} is a method of LUnit's test case, not a helper: use another name")


def _icon_text(name: str, siblings: list[str]) -> str:
    """The words of a test method's name that tell it from the class's other
    methods: an icon holds about three words, and the names begin alike. Empty
    (the VI name) for any other VI."""
    if not P.is_test_method(name):
        return ""
    words = Path(name).stem.split()[1:]
    others = [Path(s).stem.split()[1:] for s in siblings if P.is_test_method(s) and s.lower() != name.lower()]
    if others:
        same = os.path.commonprefix([[w.lower() for w in ws] for ws in (words, *others)])
        words = words[len(same):] or words
    return " ".join(words)


def _finish(cls: Path, vi_path: str, icon_text: str = "") -> tuple[bool, str]:
    vi = Path(_path(vi_path))
    if vi.suffix.lower() != ".vi" or not vi.is_file():
        raise ValueError(f"not a .vi file: {vi}")
    if any(c in icon_text for c in "\r\n\t"):
        raise ValueError("icon_text: one line, no tabs")
    helper = _is_helper(vi.name)
    if helper:
        _check_helper(cls, vi)
    r = M.parse_finish(_call("finish_method", str(cls), str(vi), icon_text))
    retyped = int(r.get("retyped", "0") or 0)
    ok = r.get("state", "") not in ("", "0")
    line = f"{vi.name}: {'executable' if ok else 'BROKEN'}"
    if helper:
        line += "; a private helper of the class, not run as a test"
        if r.get("helper") != "1":
            ok = False
            line += ("; WARNING not made private: the installed Finish Test Method.vi predates "
                     "helpers; update the LUnit MCP scripting VIs")
    elif retyped < 2:
        line += (f"; WARNING retyped {retyped} of 2 class terminals (name the stand-ins "
                 f'"{M.IN}" and "{M.OUT}")')
    if vi.name in P.FIXTURES and r.get("override") != "1":
        ok = False
        line += ("; WARNING not made an override: the installed Finish Test Method.vi predates "
                 "fixtures; update the LUnit MCP scripting VIs")
    if (w := M.error_out_warning(r)):
        line += f"; WARNING {w}"
    if r.get("icon") and r["icon"] != "ok":
        line += f"; icon: {r['icon']}"
    if not ok:
        line += "\n" + _broken_report(vi)
    return ok, line


# The templates LMock generates mocks from are broken by design, and in memory
# after a mock was created.
_ALWAYS_BROKEN = ("lmock templates.lvlib:",)


def _diagnose(vi: Path) -> tuple[str, list[str], list[tuple[str, str]]]:
    """Broken Wires.vi: the execution state ("0" is broken), the broken wires of
    the VI, and every broken VI in the project's memory with its errors."""
    head, *recs = _call("broken", str(vi)).replace("\r", "").split("\x1e")
    rows = [r for r in head.split("\n") if r.strip()]
    state = next((r.split("\t")[1] for r in rows if r.startswith("state\t")), "")
    broken = []
    for r in recs:
        name, _, errs = r.partition("\t")
        if name.lower().startswith(_ALWAYS_BROKEN):
            continue
        broken.append((name, " ".join(errs.split()).strip(" ;")))
    return state, [r for r in rows if not r.startswith("state\t")], broken


def _broken_list(broken: list[tuple[str, str]]) -> list[str]:
    out = [f"  {n}: {e[:300] or 'no reason given'}" for n, e in broken[:10]]
    return out + ([f"  ... {len(broken) - 10} more"] if len(broken) > 10 else [])


def _broken_report(vi: Path) -> str:
    """Why a VI is broken: its broken wires, one line each (the terminals it
    joins, the source first), else its errors and the other broken VIs."""
    try:
        _, rows, broken = _diagnose(vi)
    except Exception as e:  # the report is a help, not the result
        return f"  (could not read why it is broken: {e})"
    out = []
    for r in rows[:10]:
        parts = [p.strip() for p in r.split(";") if p.strip()]
        src = [p[1:] for p in parts if p.startswith(">")]
        sinks = [p for p in parts if not p.startswith(">")]
        out.append(f"  broken wire: {', '.join(src) or '?'} -> {', '.join(sinks) or '?'}")
    if len(rows) > 10:
        out.append(f"  ... {len(rows) - 10} more")
    mine = [e for n, e in broken if n.split(":")[-1].lower() == vi.name.lower() and e]
    out += [f"  error: {e[:300]}" for e in mine]
    others = [(n, e) for n, e in broken if n.split(":")[-1].lower() != vi.name.lower()]
    if not rows:
        out.append("  no broken wire: a VI it calls is broken, missing or out of its access scope"
                   + ("; broken VIs in memory:" if others else
                      " (was every callee open when the VI was generated?)"))
        out += _broken_list(others)
    return "\n".join(out)


@_tool()
def lunit_add_test_methods(test_class: str, vi_paths: list[str], run: bool = True) -> str:
    """Finish generated test method VIs: retype each one's "Test Case In"/
    "Test Case Out" stand-ins to the test class, make it a class member,
    save, set the text icon with the class banner (the words that tell the
    method from the class's others), arrange the front panel and save again.
    One line per VI: executable or BROKEN. run=True then
    runs the class's tests and appends the run report. A VI whose name does
    not start with Test (nor is Setup or Teardown) becomes a private helper
    of the class: steps that several methods share. Save it next to the
    class, and add it before you write the methods that call it."""
    cls = _class_path(test_class)
    if isinstance(vi_paths, str):
        vi_paths = [vi_paths]
    for p in vi_paths:      # nothing is added if one of them may not be
        if _is_helper(Path(p).name):
            _check_helper(cls, Path(_path(p)))
    names = [Path(p).name for p in vi_paths] + [m.name for m in P.member_vis(cls)]
    results = [_finish(cls, p, _icon_text(Path(p).name, names)) for p in vi_paths]
    lines = [line for _, line in results]
    if not all(ok for ok, _ in results):
        if any("  broken wire:" in line for line in lines):
            lines.append("A broken wire joins two terminals of different types: fix the spec value "
                         "or the output it reads, remove the method and write it again")
        lines.append("The tests were not run")
    elif run:
        lines.append(lunit_run_tests(str(cls)))
    return "\n".join(lines)


@_tool()
def lunit_add_test_method(test_class: str, vi_path: str, icon_text: str = "") -> str:
    """Finish a generated test method VI: retype its "Test Case In"/"Test
    Case Out" stand-ins to the test class, make it a class member, save, set
    the text icon with the class banner (Quick Drop Ctrl+K; icon_text, or
    empty for the VI name), arrange the front panel and save again. Reports
    whether the VI is executable. Run lunit_run_tests afterwards."""
    cls = _class_path(test_class)
    return _finish(cls, vi_path, icon_text)[1]


@_tool()
def lunit_remove_test_method(test_class: str, method: str | list[str]) -> str:
    """Remove a test method, or a list of them, from its class and delete the
    file: for a temporary method (the negative check of a mock test) or to
    start a method again. method: the VI name ("Test X.vi") or path; it must
    start with "Test", or be Setup.vi, Teardown.vi or a private helper. After this, a
    VI of the same name can be generated at the same path again."""
    cls = _class_path(test_class)
    names = []
    for m in [method] if isinstance(method, str) else method:
        name = Path(_path(m)).name
        if not name.lower().endswith(".vi"):
            name += ".vi"
        if _is_helper(name):
            _check_helper(cls, cls.parent / name)
            if SC.scope(cls, cls.parent / name) != SC.PRIVATE:
                raise ValueError(f"{name}: only test methods (names starting with Test), Setup, "
                                 "Teardown and private helpers of the class are removed")
        if not (cls.parent / name).is_file():
            raise ValueError(f"no {name} in {cls.parent}")
        if name.lower() not in {v.name.lower() for v in P.member_vis(cls)}:
            raise ValueError(f"{name} is not a member of {cls.name}, but its file is in the class folder "
                             "(never added, or written back after a removal). Delete the file to write "
                             "the method again. Nothing was removed")
        names.append(name)
    if not names:
        raise ValueError("no method to remove")
    for name in names:
        # Match Pattern's special characters only; ( ) | and spaces are literal there.
        pattern = "^" + re.sub(r"([.*+?\[\]^$\\~])", r"\\\1", name) + "$"
        out = [n for n in _call("remove_members", str(cls), pattern).splitlines() if n]
        if out != [name]:
            raise RuntimeError(f"removed {out or 'nothing'}; expected {name}")
    line = f"removed {', '.join(names)} from {cls.name}"
    if helpers := [n for n in names if _is_helper(n)]:
        users = [v.name for v in P.member_vis(cls) if v.is_file()
                 and any(n.encode("cp1252", "replace") in v.read_bytes() for n in helpers)]
        if users:
            line += f"\nstill call it, broken until it is back: {', '.join(users)}"
    unload = _unload(cls, names)
    left = [n for n in names if not _delete(cls.parent / n)]
    line += ("\nDeleted the file" + "s" * (len(names) > 1) if not left else
             f"\nWARNING the file is still there: {', '.join(left)}. Delete it before the method is "
             "written again")
    return line + unload


def _delete(file: Path) -> bool:
    """Delete a removed member's file if it is there; true when it is gone.
    LabVIEW can write it back while the project is open in the IDE."""
    try:
        file.unlink(missing_ok=True)
    except OSError:
        pass
    return not file.exists()


def _unload(cls: Path, names: list[str]) -> str:
    """LabVIEW keeps a removed member in memory while its project is open, and
    Save All would write the file back. Close and open the project, and say
    so when the IDE still holds it."""
    if _project:
        _reload()
    held = []
    for name in names:
        try:
            _call("terminals", str(cls.parent / name))
            held.append(name)
        except RuntimeError:
            pass
    return ("" if not held else
            f"\nLabVIEW still has {', '.join(held)} in memory because the project is open in the "
            "IDE: Save All would write it back. The user closes and reopens the project, or "
            "answers no to saving it")


@_tool()
def lunit_spec_from_aixml(aixml: str) -> str:
    """Repair a broken test method: turn its exported AIXML (export the VI
    with your code-generation tool first) back into a method spec for
    lunit_write_test_methods. Change what the code change needs (a new
    input, a renamed output), keep the name, Description and expected
    values, then lunit_remove_test_method and write it again. Methods the
    spec cannot express (a loop, a case structure) are reported; edit their
    AIXML instead."""
    if not _project:
        raise RuntimeError("no project: call lunit_start_server(project) first")
    src = Path(_path(aixml))
    if not src.is_file():
        raise ValueError(f"no such file: {src}")
    r = R.for_project(src.read_text(encoding="utf-8"), Path(_project), _terminals)
    out = json.dumps(r.spec, indent=1, ensure_ascii=False) if r.spec else "(no spec)"
    return out + ("\nnotes:\n" + "\n".join(f"- {n}" for n in r.notes) if r.notes else "")


@_tool()
def lunit_remove_test_class(project: str, test_class: str) -> str:
    """Remove a test class from the project and delete its files: a class
    started again, or left empty by a run that stopped. Only LUnit test
    classes are removed (never code under test or a mock), and only when no
    other class inherits from them. The class folder is deleted when it
    holds only this class, else the class file and its members."""
    proj = Path(_use_project(project))
    cls = _class_path(test_class)
    plan = I.removal(proj, cls)
    _call("remove_item", str(proj), str(cls), plan.folder)
    deleted = I.delete_class_files(plan)
    _reload()   # LabVIEW lets go of the class, so its name is free again
    return (f"removed {cls.name} from project folder {plan.folder or '(root)'}\n"
            f"deleted {deleted}")


@_tool()
def lunit_get_test_cases(test_class: str) -> str:
    """List the cases in a parameterized LUnit test's Parameters.vi, one line
    each: `#index "name": field=value, ...`. The name is the one LUnit shows;
    names can repeat, so always address a case by its index. Cases computed
    when the test runs are listed by name only. test_class: path to the
    test's .lvclass."""
    try:
        cs = _read(test_class)
    except RuntimeError as e:
        if not _is_computed(e):
            raise
        try:
            names = C.parse_names(_call("names", _path(test_class)))
        except RuntimeError as why:
            raise RuntimeError(f"the cases are computed when the test runs, and that fails: {why}") from None
        return "\n".join([_computed(test_class), *(f'#{i} "{n}"' for i, n in enumerate(names))])
    if not cs:
        return "0 cases"
    return f"{len(cs)} cases\n" + _list(test_class, cs)


@_tool()
def lunit_add_test_case(test_class: str, case: dict[str, Any],
                        insert_at: int | None = None) -> str:
    """Add one case. case is flat: {"Scenario": "...", "<field>": value, ...}
    with every Parameters.ctl field (omit Scenario if the test has none).
    Enums take the item name. NaN/Infinity/-Infinity are allowed; a string that is binary data is
    {"hex": "89504E47"}. Expected
    values must come from a spec or physics, not from running the code.
    insert_at: index (default: end). Later scenario indices shift."""
    cs = _read(test_class)
    new_case = C.to_native(case, cs, _fields(test_class).shape_b)
    i = len(cs) if insert_at is None else max(0, min(insert_at, len(cs)))
    old = list(cs)
    cs.insert(i, new_case)
    out = _write(test_class, cs, old)
    shift = "" if i == len(out) - 1 else f"; cases after #{i} moved up by 1"
    return f"{len(out)} cases; added {_one(test_class, out, i)}{shift}"


@_tool()
def lunit_update_test_case(test_class: str, index: int | list[int] | str,
                           fields: dict[str, Any]) -> str:
    """Change fields of one case, of several (a list of indices) or of "all";
    other fields keep their values. fields is flat, e.g. {"Expected Out": 0.5}
    or {"Scenario": "new name"}; a nested cluster may be given in part:
    {"State": {"Power": 2}}."""
    cs = _read(test_class)
    if index == "all":
        which = list(range(len(cs)))
    else:
        given = index if isinstance(index, list) else [index]
        try:
            which = sorted({_index(i, len(cs)) for i in given})
        except TypeError:
            raise ValueError(f'index {index!r}: a number, a list of numbers or "all"') from None
    if not which:
        raise ValueError("no case to update")
    old = list(cs)
    for i in which:
        cs[i] = C.merge(cs[i], fields)
    out = _write(test_class, cs, old)
    lines = C.listing(out, _names(test_class))
    if len(which) == 1:
        return f"{len(out)} cases; updated {lines[which[0]]}"
    return f"{len(out)} cases; updated {len(which)}\n" + "\n".join(lines[i] for i in which)


@_tool()
def lunit_remove_test_case(test_class: str, index: int) -> str:
    """Remove one case by index. Later scenario indices shift down."""
    cs = _read(test_class)
    i = _index(index, len(cs))
    old = list(cs)
    gone = cs.pop(i)
    out = _write(test_class, cs, old)
    shift = "" if i == len(out) else f"; cases after #{i} moved down by 1"
    return f"{len(out)} cases; removed {C.case_line(i, gone)}{shift}"


@_tool()
def lunit_set_test_cases(test_class: str, cases: list[dict[str, Any]]) -> str:
    """Replace ALL cases (flat objects, as in lunit_add_test_case). Use for
    bulk edits; returns the new list."""
    cur = _read(test_class)
    shape_b = _fields(test_class).shape_b
    out = _write(test_class, [C.to_native(c, cur, shape_b) for c in cases], cur)
    return f"{len(out)} cases written\n" + _list(test_class, out)


def _class_file(target: Path, suite: str) -> Path | None:
    """The test class a report names, among those the run was asked for."""
    found = [target] if target.suffix.lower() == ".lvclass" else P.classes(target)
    return next((c for c in found if c.name.lower() == suite.split(":")[-1].lower()), None)


@_tool()
def lunit_set_case_source(test_class: str, vi: str, output: str = "") -> str:
    """Let a parameterized test compute its cases when it runs: Parameters.vi
    calls vi in place of its array constant. For cases that depend on what
    exists at run time (every file in a folder, every child of a class);
    fixed cases stay in the constant (lunit_set_test_cases). vi: a private
    helper of the test class (lunit_add_test_methods makes it one) with
    error in, error out, no other required input and one output that is the array
    of cases: a cluster with the fields of Parameters.ctl, Scenario first,
    in order. output: that output's label, when the VI has several arrays.
    The constant must be empty. Afterwards the case tools list the cases and
    do not edit them."""
    if not _project:
        raise RuntimeError("no project: call lunit_start_server(project) first")
    cls, src = Path(_path(test_class)), Path(_path(vi))
    if src not in P.member_vis(cls):
        raise ValueError(f"{src.name} is not a member of {cls.name}: add it with "
                         "lunit_add_test_methods(test_class, [vi], run=False) first")
    try:
        cases = _read(str(cls))
    except RuntimeError as e:
        if _is_computed(e):
            raise ValueError(f"{cls.name} computes its cases already: change the VI that Parameters.vi "
                             "calls. Nothing was changed") from None
        raise
    if cases:
        raise ValueError(f"{cls.name} holds {len(cases)} cases that this would delete. Remove them with "
                         "lunit_set_test_cases(test_class, []) if the user agrees. Nothing was changed")
    label = _case_output(_terminals(str(src)), output)
    _refuse_unsaved(str(cls), [str(cls.parent / "Parameters.vi")])
    try:
        _call("set_case_source", str(cls), str(src), label)
    finally:
        _reload()   # on an error the changed Parameters.vi is dropped from memory
    try:
        names = C.parse_names(_call("names", str(cls)))
    except RuntimeError as e:
        raise RuntimeError(f"Parameters.vi calls {src.name} and is saved, but making the cases fails: {e}") from None
    note = "" if names else ("\nWARNING no case: a test without cases runs nothing and passes. Check what "
                             f"{src.name} finds")
    return "\n".join([f"{cls.name} takes its cases from {src.name}, output {label}",
                      f"{len(names)} cases now", *(f'#{i} "{n}"' for i, n in enumerate(names))]) + note


def _case_output(v: S.VI, output: str) -> str:
    """The label of a case source's array of cases; refuses a VI that
    Parameters.vi cannot call without values of its own."""
    v.term(S.ERR_IN, False)    # raises when it is missing
    v.term(S.ERR_OUT, True)
    if need := [t.label for t in v.ins() if t.rule in (1, 4) and t.label != S.ERR_IN]:
        raise ValueError(f"{v.name} has required inputs ({', '.join(need)}), and Parameters.vi has no value "
                         "for them: make them optional, or constants in the VI")
    arrays = [t.label for t in v.outs() if t.type.startswith("array{")]
    if output:
        label = v.term(output, True).label
        if label not in arrays:
            raise ValueError(f"{v.name}: {label} is not an array of cases")
        return label
    if len(arrays) != 1:
        raise ValueError(f"{v.name} has {len(arrays)} array outputs ({', '.join(arrays) or 'none'}); "
                         + ("name the one with the cases in output" if arrays else
                            "it must return the array of cases"))
    return arrays[0]


@_tool()
def lunit_run_tests(target: str) -> str:
    """Run LUnit tests and summarise. target: a .lvproj, .lvlib or .lvclass.
    Returns counts and only the failures: scenario index and name, the case's
    parameters, and each assertion's expected/actual."""
    tpath = Path(_path(target))
    report = Path(tempfile.gettempdir()) / f"lunit-mcp-{uuid.uuid4().hex[:12]}.xml"
    P.settle(tpath)
    t0 = time.perf_counter()
    try:
        _call("run_tests", str(tpath), str(report))
    except RuntimeError as e:
        if "error 1003" in str(e):
            raise RuntimeError("\n".join([f"nothing ran, LUnit's runner is broken: {e}"]
                                         + _why_nothing_ran(tpath))) from None
        raise
    wall = time.perf_counter() - t0
    try:
        res = parse(report.read_text(encoding="utf-8", errors="replace"))
    except FileNotFoundError:
        return "\n".join([
            "LUnit wrote no report: nothing ran. Usually a test method, or a class it "
            "loads, is broken (LUnit cannot load the class)."] + _why_nothing_ran(tpath))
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
    head += "".join(_without_cases(tpath, res.ran))
    if not res.failures:
        return head

    case_cache: dict[str, list[dict[str, Any]] | None] = {}

    def cases_of(suite: str) -> list[dict[str, Any]] | None:
        if suite not in case_cache:
            cf = _class_file(tpath, suite)
            try:
                case_cache[suite] = _read(str(cf)) if cf else None
            except Exception:   # the parameters are a help, never a reason to lose the result
                case_cache[suite] = None
        return case_cache[suite]

    lines = [head] + failure_lines(res, cases_of)
    if any(f.status.lower() == "broken" for f in res.failures):
        lines += _override_hints(tpath)
    return "\n".join(lines)


def _without_cases(target: Path, ran: set[str]) -> list[str]:
    """A parameterized class that made no case runs nothing, and LUnit reports
    no failure, also when Parameters.vi returned an error."""
    classes = [P.parameterized(target)] if target.suffix.lower() == ".lvclass" else P.parameterized_tests(target)
    lines = []
    for t in classes:
        if t is None or not t.methods or t.path.name in ran:
            continue
        try:
            n = len(C.parse_names(_call("names", str(t.path))))
            why = "it has no cases" if not n else f"Parameters.vi makes {n} cases, but none ran"
        except RuntimeError as e:
            why = f"making its cases fails: {e}"
        lines.append(f"\nWARNING {t.path.name} tested nothing: {why}")
    return lines


def _why_nothing_ran(target: Path) -> list[str]:
    """The broken VIs in memory: one broken override of Test Case or
    Parameterized Test Case in any loaded test class stops every run."""
    hints = _override_hints(target)
    try:
        broken = _diagnose(launcher.START_VI.with_name("Run Tests.vi"))[2]
    except Exception:
        broken = []
    if broken:
        return ["Broken VIs in memory (a broken member of any loaded test class can stop every "
                "run; repair or remove it, then lunit_stop_server and start again):"] \
            + _broken_list(broken) + hints
    return hints or ["Find the broken method with lunit_find_affected(project, changed=[...])."]


def _override_hints(target: Path) -> list[str]:
    """For BROKEN tests: classes that do not override a method of the class or
    interface they inherit. A missing must-override method breaks the class
    and every test that loads it, without a broken wire in the test."""
    proj = target if target.suffix.lower() == ".lvproj" else (Path(_project) if _project else None)
    if proj is None or not proj.is_file():
        return []
    found = I.project_missing_overrides(proj)
    if not found:
        return []
    out = ["Possible cause: classes that do not override a method of what they inherit "
           "(a must-override method breaks them and every test that loads them):"]
    out += [f"  {c.name}: {', '.join(miss)} (from {par.name})" for c, par, miss in found]
    return out


def failure_lines(res, cases_of) -> list[str]:
    """One block per failed case (not per method x case): the methods it
    failed in, its parameters, then each method's messages."""
    lines: list[str] = []
    groups: dict[tuple[str, int], list] = {}
    for f in res.failures:
        if f.index is None:
            lines.append(f"{f.status.upper()} {f.suite.removesuffix('.lvclass')}:{f.name}")
            lines.extend(f"  {m}" for m in f.messages)
        else:
            groups.setdefault((f.suite, f.index), []).append(f)
    for (suite, index), fs in sorted(groups.items()):
        cls = suite.removesuffix(".lvclass")
        total = len(res.methods.get(suite, ())) or len(fs)
        methods = ", ".join(f.method for f in fs)
        line = f"FAIL {cls} #{index} {fs[0].scenario!r} in {methods}"
        if total > 1:
            line += f" ({len(fs)} of {total} methods)"
        cs = cases_of(suite)
        if cs is not None and index < len(cs):
            line += f" [{C.params_text(cs[index])}]"
        lines.append(line)
        for f in fs:
            pre = f"  {f.method}: " if len(fs) > 1 else "  "
            lines.extend(pre + m for m in f.messages)
    return lines


@_tool()
def lunit_start_server(project: str) -> str:
    """Start LUnit MCP Server.vi in a LabVIEW project (.lvproj) through
    LabVIEWCLI, launching LabVIEW if needed. Other tools then auto-restart it
    in this project if it stops. No-op if it already runs."""
    global _project
    proj = _path(project)
    if Path(proj).suffix.lower() != ".lvproj" or not Path(proj).is_file():
        raise ValueError(f"not a .lvproj file: {proj}")
    _project = proj
    with _lock:
        _lv.close()
        out = launcher.start(_project, _lv.port, idle_stop_ms=_idle_stop_ms())
        _check_server_project()
        return out


@_tool()
def lunit_stop_server() -> str:
    """Stop LUnit MCP Server.vi (LabVIEW keeps running). Disables auto-start."""
    global _project
    _project = None
    with _lock:
        _lv.close()
        return launcher.stop(_lv.port)


@_tool()
def lunit_setup_check() -> str:
    """Read-only. Check what this server needs on the PC: the LabVIEW 2026 it
    uses (32- or 64-bit), VI Server and VI Scripting, the VIPM CLI, and LUnit,
    the LUnit Parameterized Test add-on, LMock and JSONtext (installed against
    the newest on the VIPM feeds). Ends with the install plan, if any. Call it
    when a tool fails for a missing package, or before the first use."""
    return SU.format_check(SU.check())


@_tool()
def lunit_setup_install(confirm: bool = False) -> str:
    """Install or upgrade the packages in lunit_setup_check's plan with the
    VIPM CLI. VIPM installs globally into that LabVIEW and restarts it. Show
    the plan to the user first and pass confirm=True only after the user's
    explicit yes, also when you run setup on your own. Without it, nothing is
    installed and the plan is returned."""
    c = SU.check()
    if not confirm or not c.plan or c.vipm is None or not c.labview_found:
        return SU.format_check(c)
    global _project
    _project = None  # VIPM restarts LabVIEW; do not auto-start the server meanwhile
    with _lock:
        _lv.close()
        try:
            launcher.stop(_lv.port)
        except Exception:
            pass
        out = SU.install(c)
    return out + "\n\nAfter install:\n" + SU.format_check(SU.check()) + \
        "\n\nStart the server again with lunit_start_server(project)."


@_tool()
def lunit_ping() -> str:
    """Check that LUnit MCP Server.vi is running, and in which project."""
    return f"{_call('ping')}, project: {_call('project') or '(run by hand from the IDE)'}"


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
