"""Side-effect check: classify the nodes that Read Diagram Nodes.vi lists.

Read Diagram Nodes.vi gives, per node on a block diagram (structures
included), "<class name>\\t<label text>\\t<callee path>". A primitive's label
is its palette name unless someone relabelled it. This module walks the call
tree from the VI under test (callees outside the LabVIEW installation only),
and names each side effect with the call path to it.

A call through a DynamicDispatchSubVI node into another class is a seam: the
object comes from outside the VI (an input, or private data set by a
constructor), so an LMock mock of that class can stand in for it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from collections.abc import Callable

from . import project as P

# (kind, regex on the label of a primitive or the name of a vi.lib VI)
_BY_NAME: list[tuple[str, re.Pattern[str]]] = [
    ("file I/O", re.compile(
        r"^(Open/Create/Replace File|Close File|Read from (Text|Binary) File|"
        r"Write to (Text|Binary) File|Read from Spreadsheet File|Write to Spreadsheet File|"
        r"Read Delimited Spreadsheet|Write Delimited Spreadsheet|Read Key|Write Key|"
        r"Open Config Data|Close Config Data|Delete|Copy|Move|Create Folder|List Folder|"
        r"Recursive File List|File/Directory Info|Get File Size|Set File Position|"
        r"Flush File|Refnum to Path|Read Characters From File|Read Lines From File|"
        r"Write Characters To File|Read File|Write File|Open File|Create File|"
        r"Read JSON From File|Write JSON To File|Load From XML File|Save To XML File)"
        r"(\.vi|\.vim)?$", re.I)),
    ("network", re.compile(r"^(TCP|UDP|HTTP|IrDA|Bluetooth|WebSocket)\b|^(GET|POST|PUT|DELETE|HEAD)(\.vi)?$|"
                           r"OpenHandle|CloseHandle|^Open Handle|^Close Handle", re.I)),
    ("instrument I/O", re.compile(r"^(VISA|GPIB|Serial|DAQmx|DAQ Assistant|IMAQ|FPGA|NI-)", re.I)),
    ("command line", re.compile(r"^System Exec(\.vi)?$", re.I)),
    ("registry or environment", re.compile(r"Registry|Environment Variable", re.I)),
    ("timing", re.compile(r"^(Wait \(ms\)|Wait Until Next ms Multiple|Wait|Time Delay|"
                          r"Get Date/Time In Seconds|Tick Count \(ms\)|High Resolution Relative Seconds)"
                          r"(\.vi)?$", re.I)),
    ("user dialog", re.compile(r"^(One Button Dialog|Two Button Dialog|Three Button Dialog|"
                               r"Display Message to User|Prompt User for Input|File Dialog)(\.vi)?$", re.I)),
]

_BY_CLASS: dict[str, str] = {
    "GlobalVariable": "global variable",
    "SharedVariable": "shared variable",
    "SharedVariableNode": "shared variable",
    "CallLibrary": "external code (Call Library Function)",
    "CallLibraryFunction": "external code (Call Library Function)",
    "CIN": "external code (CIN)",
    "PythonNode": "external code (Python node)",
    "DotNetConstructor": "external code (.NET)",
    "ActiveXConstructor": "external code (ActiveX)",
    "EventStructure": "user interface events (waits for the user)",
}

# Library VIs in those folders that only look at a value (refnum checks).
_PURE = re.compile(r"^Not an? .*Refnum|^Is .*Refnum Valid|^Valid .*Refnum", re.I)

# vi.lib folders whose VIs reach the outside world.
_BY_PATH: list[tuple[str, re.Pattern[str]]] = [
    ("file I/O", re.compile(r"[\\/](file\.llb|config\.llb)[\\/]", re.I)),
    ("network", re.compile(r"[\\/](httpClient|tcp\.llb|Utility[\\/]tcp|webservices|SMTP)", re.I)),
    ("instrument I/O", re.compile(r"[\\/](DAQmx|instr\.lib|_visa|serial\.llb|GPIB)", re.I)),
    ("command line", re.compile(r"[\\/]system\.llb[\\/]", re.I)),
    ("registry or environment", re.compile(r"registry\.llb", re.I)),
]


@dataclass
class Effect:
    kind: str
    what: str
    chain: list[str]          # VI names from the VI under test to the one with the node
    seam: str | None = None   # class reached by dynamic dispatch on the way, if any
    callee: str = ""          # path of the library VI with the effect (empty for a primitive)


@dataclass
class Report:
    effects: list[Effect] = field(default_factory=list)
    seams: dict[str, set[str]] = field(default_factory=dict)  # class -> methods
    own: set[str] = field(default_factory=set)      # dynamic dispatch into the class itself
    visited: int = 0
    truncated: bool = False
    unread: list[tuple[list[str], str]] = field(default_factory=list)  # (call path, why)


def _owner_file(vi: Path) -> Path | None:
    """The .lvclass a member VI belongs to: an 'X.lvclass' folder above it,
    or the one .lvclass file in a folder above it."""
    for p in list(vi.parents)[:4]:  # members may sit in sub-folders (Private, Read Methods)
        if p.suffix.lower() == ".lvclass":
            f = p / p.name
            return f if f.is_file() else p
        c = [f for f in p.glob("*.lvclass") if f.is_file()]
        if len(c) == 1:
            return c[0]
        if len(c) > 1:
            return None
    return None


def _owner_class(vi: Path) -> str | None:
    f = _owner_file(vi)
    return f.name if f else None


def _lineage(class_file: Path | None) -> set[str]:
    """The class and its ancestor classes in the project (by .lvclass name); a
    call into one of them is the object calling itself, not a seam. The parent
    class is the first one listed; interfaces follow it."""
    names: set[str] = set()
    seen: set[Path] = set()
    while class_file is not None and class_file.is_file() and class_file not in seen:
        seen.add(class_file)
        names.add(class_file.name)
        parent = next(iter(P.parent_items(class_file)), None)
        if parent is None:
            break
        names.add(parent[0])
        class_file = parent[1]
    return names


# "resource" is an ordinary folder name: it counts only inside a LabVIEW folder.
_LIBRARY = re.compile(r"[\\/](vi\.lib|instr\.lib|user\.lib|LabVIEW( \d{4})?[\\/]resource)[\\/]", re.I)


def is_library(callee: str) -> bool:
    """A VI shipped with LabVIEW or a toolkit: classified, not opened."""
    return bool(_LIBRARY.search(callee))


def classify(cls: str, label: str, callee: str) -> str | None:
    """The kind of side effect of one node, or None. A project VI is never
    classified by its name (a class may well have a "Delete.vi")."""
    if cls in _BY_CLASS:
        return _BY_CLASS[cls]
    if callee and not is_library(callee):
        return None
    name = PureWindowsPath(callee).name if callee else label
    if name and _PURE.search(name):
        return None
    for kind, rx in _BY_NAME:
        if name and rx.search(name):
            return kind
    if callee:
        for kind, rx in _BY_PATH:
            if rx.search(callee):
                return kind
    return None


def parse(report: str) -> list[tuple[str, str, str]]:
    out = []
    for line in report.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            out.append((parts[0], parts[1], parts[2]))
    return out


def walk(root: Path, nodes_of: Callable[[Path], str], limit: int = 400) -> Report:
    """Breadth-first over the call tree. nodes_of(vi) returns Read Diagram
    Nodes.vi's report. Library VIs (vi.lib, resource, instr.lib, user.lib)
    are classified by name and path, not opened. What the code reaches itself
    is walked before what lies behind a seam, so a VI that is reached both
    ways counts as the code's own."""
    rep = Report()
    self_classes = _lineage(_owner_file(root))
    direct: list[tuple[Path, list[str], str | None]] = [(root, [root.name], None)]
    behind: list[tuple[Path, list[str], str | None]] = []
    seen: set[str] = set()
    while direct or behind:
        vi, chain, seam = (direct or behind).pop(0)
        key = str(vi).lower()
        if key in seen:
            continue
        seen.add(key)
        if rep.visited >= limit:
            rep.truncated = True
            break
        try:
            nodes = parse(nodes_of(vi))
        except RuntimeError as e:
            if vi == root:
                raise
            rep.unread.append((chain, str(e)))
            continue
        rep.visited += 1
        for cls, label, callee in nodes:
            kind = classify(cls, label, callee)
            if kind:
                what = PureWindowsPath(callee).name if callee else (label or cls)
                rep.effects.append(Effect(kind, what, chain, seam, callee))
                continue
            if not callee:
                continue
            cp = Path(callee)
            if is_library(callee):
                continue
            next_seam = seam
            if cls == "DynamicDispatchSubVI":
                owner = _owner_class(cp)
                if owner and owner not in self_classes:
                    rep.seams.setdefault(owner, set()).add(cp.name)
                    next_seam = next_seam or owner
                elif owner:
                    rep.own.add(cp.name)
            (behind if next_seam else direct).append((cp, chain + [cp.name], next_seam))
    return rep


def format_report(root: Path, rep: Report) -> str:
    lines = [f"{root.name}: {rep.visited} VIs read"
             + (" (stopped at the limit; the rest was not read)" if rep.truncated else "")]
    direct = [e for e in rep.effects if not e.seam]
    behind = [e for e in rep.effects if e.seam]
    if direct:
        lines.append("SIDE EFFECTS IN THE CODE (not behind an injected object): "
                     "a test would touch the outside world. Stop and ask the user before "
                     "writing tests that need a change to the code; propose an interface "
                     "for each effect, injected into the constructor or the VI.")
        for e in direct:
            lines.append(f"  {e.kind}: {e.what} in {' > '.join(e.chain)}")
    else:
        lines.append("No side effects in the code itself"
                     + (", as far as it was read." if rep.unread or rep.truncated else "."))
    if rep.unread:
        lines.append("NOT READ (password, missing or broken): what these do is unknown, so look "
                     "before you call the code free of effects:")
        for chain, why in rep.unread[:10]:
            lines.append(f"  {' > '.join(chain)}: {why}")
        if len(rep.unread) > 10:
            lines.append(f"  ... {len(rep.unread) - 10} more")
    if rep.seams:
        lines.append("Seams (dynamic dispatch into other classes; if the code under test "
                     "receives that object, mock it with lmock_create_mock and inject it"
                     + ("; a mock does not remove the effects in the code itself above"
                        if direct else "") + "):")
        for cls in sorted(rep.seams):
            lines.append(f"  {cls}: {', '.join(sorted(rep.seams[cls]))}")
    if rep.own:
        lines.append("Dynamic dispatch methods of the class itself (a child class can override "
                     "them; for a class that is meant to be inherited, test it through a test "
                     "double child that you write): " + ", ".join(sorted(rep.own)))
    if behind:
        lines.append("Side effects behind a seam (the default implementation; a mock "
                     "replaces them):")
        for e in behind:
            lines.append(f"  {e.kind}: {e.what} in {' > '.join(e.chain)} (via {e.seam})")
    return "\n".join(lines)
