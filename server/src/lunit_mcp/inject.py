"""Propose a dependency injection for the effects in the code itself
(docs/side-effects.md#propose-an-injection). Read-only: nothing here writes a file.

The side-effect walk (effects.py) gives each effect in the code with the
library VI or primitive that causes it. Effects that share a resource (the
same vi.lib folder, or for primitives the same kind) become one interface
with one method per distinct callee. The places where the object can go in
are listed with the facts that decide between them. The interface's own
methods call today's code, so an object that is not given keeps the
behaviour and callers need no change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Callable

from . import effects as E
from . import impact as I
from . import project as P

_NAMES = {
    "config.llb": "Config Store",
    "file I/O": "File Store",
    "network": "Connection",
    "instrument I/O": "Instrument",
    "command line": "Command Runner",
    "registry or environment": "Environment",
    "timing": "Clock",
    "user dialog": "User Dialog",
}

_CONSTRUCTOR = re.compile(r"^(Create|Init|Initialize|New|Construct)\b|^Open", re.I)
_LLB = re.compile(r"[\\/]([^\\/]+\.llb)[\\/]", re.I)


@dataclass
class Method:
    name: str
    callee: str                     # library VI path, or "" for a primitive
    kind: str
    used_in: list[str] = field(default_factory=list)   # call paths, " > " joined


@dataclass
class Interface:
    name: str
    resource: str                   # the vi.lib folder or the kind of effect
    methods: list[Method] = field(default_factory=list)


@dataclass
class Proposal:
    vi: Path
    interfaces: list[Interface]
    owner: Path | None              # class of the VI under test
    constructor: Path | None        # injection point when it is the constructor
    callers: list[Path]             # callers of the constructor (empty without one)
    visited: int = 0
    truncated: bool = False
    vi_callers: list[Path] = field(default_factory=list)   # callers of the VI under test
    unread: int = 0                 # VIs LabVIEW could not read
    implementers: list[Path] = field(default_factory=list)  # classes, when the owner is an interface
    family: list[Path] = field(default_factory=list)        # the VI's other dynamic dispatch versions


def resource(e: E.Effect) -> str:
    """What an effect's calls share: the .llb of a library VI, else the kind."""
    m = _LLB.search(e.callee or "")
    return m.group(1).lower() if m else e.kind


def interface_name(res: str, kind: str) -> str:
    return _NAMES.get(res) or _NAMES.get(kind) or f"{kind.title()} Port"


def group(rep: E.Report) -> list[Interface]:
    out: dict[str, Interface] = {}
    for e in rep.effects:
        if e.seam:
            continue
        res = resource(e)
        itf = out.setdefault(res, Interface(interface_name(res, e.kind), res))
        name = Path(e.what).stem if e.what.lower().endswith((".vi", ".vim")) else e.what
        m = next((m for m in itf.methods if m.name == name), None)
        if m is None:
            m = Method(name, e.callee, e.kind)
            itf.methods.append(m)
        path = " > ".join(e.chain)
        if path not in m.used_in:
            m.used_in.append(path)
    return _merge_primitives(list(out.values()))


def _last(path: str) -> str:
    return path.rsplit(" > ", 1)[-1]


def _merge_primitives(itfs: list[Interface]) -> list[Interface]:
    """A primitive (no .llb) of the same kind, used only in VIs that also call
    a library group, belongs to that group: the Close File next to Open
    Config Data in one VI works on the same resource. A Wait next to them
    does not (another kind)."""
    libs = [i for i in itfs if i.resource.endswith(".llb")]
    for itf in [i for i in itfs if not i.resource.endswith(".llb")]:
        for m in list(itf.methods):
            homes = {_last(u) for u in m.used_in}
            target = next((lib for lib in libs
                           if any(lm.kind == m.kind for lm in lib.methods)
                           and homes <= {_last(u) for lm in lib.methods for u in lm.used_in}), None)
            if target is not None:
                itf.methods.remove(m)
                target.methods.append(m)
    return [i for i in itfs if i.methods]


def constructor(owner: Path | None) -> Path | None:
    """The constructor of the class or of its nearest ancestor in the project."""
    seen: set[Path] = set()
    while owner is not None and owner.is_file() and owner not in seen:
        seen.add(owner)
        ctors = sorted((v for v in P.member_vis(owner) if _CONSTRUCTOR.search(v.stem)),
                       key=lambda v: (not v.stem.lower().startswith("create"), v.name))
        if ctors:
            return ctors[0]
        owner = next(iter(I.parent_files(owner)), None)
    return None


def _ancestor_files(cls: Path) -> list[Path]:
    out: list[Path] = []
    todo = I.parent_files(cls)
    while todo:
        c = todo.pop(0)
        if c.is_file() and c not in out:
            out.append(c)
            todo += I.parent_files(c)
    return out


def implementers(lvproj: Path, interface: Path) -> list[Path]:
    """The project's classes with private data that implement an interface."""
    name = interface.name.lower()
    return [c for c in P.classes(lvproj)
            if name in I.ancestors(c) and not P.is_interface(c) and not I._is_mock(c)]


def family(lvproj: Path, vi: Path, owner: Path | None) -> list[Path]:
    """For a dynamic dispatch VI: the methods of the same name in the classes
    above and below. They share one connector pane, so a new terminal goes on
    all of them."""
    def version(c: Path) -> Path | None:
        return next((v for v in P.member_vis(c) if v.name.lower() == vi.name.lower()), None)

    def dynamic(c: Path) -> bool:
        return vi.name.lower() in (m.lower() for m in P.dynamic_methods(c))

    if owner is None or not dynamic(owner):
        return []
    top = [owner] + [a for a in _ancestor_files(owner) if dynamic(a)]
    names = {c.name.lower() for c in top}
    out = [version(c) for c in top[1:]]
    out += [version(c) for c in P.classes(lvproj) if c not in top and names & I.ancestors(c)]
    return [v for v in dict.fromkeys(out) if v is not None and v != vi]


def callers(lvproj: Path, target: Path, nodes_of: Callable[[Path], str],
            limit: int = 200) -> list[Path]:
    """Project VIs that call target. Candidates by a byte search of the VI
    files under the project folder for the target's file name (and its
    class name), then confirmed by the callee paths of their nodes."""
    name = target.name.encode("latin-1", "replace")
    owner = E._owner_file(target)
    cls = owner.name.encode("latin-1", "replace") if owner else None
    found: list[Path] = []
    checked = 0
    for vi in sorted(lvproj.parent.rglob("*.vi*")):
        if vi.suffix.lower() not in (".vi", ".vim") or vi == target:
            continue
        try:
            data = vi.read_bytes()
        except OSError:
            continue
        if name not in data or (cls and cls not in data):
            continue
        if checked >= limit:
            break
        checked += 1
        try:
            nodes = E.parse(nodes_of(vi))
        except RuntimeError:
            continue
        if any(c and Path(c).resolve() == target.resolve() for _, _, c in nodes):
            found.append(vi)
    return found


def propose(lvproj: Path, vi: Path, nodes_of: Callable[[Path], str],
            limit: int = 400) -> Proposal:
    rep = E.walk(vi, nodes_of, limit=limit)
    itfs = group(rep)
    owner = E._owner_file(vi)
    ctor = constructor(owner) if itfs else None
    who = callers(lvproj, ctor, nodes_of) if ctor is not None else []
    vi_who = callers(lvproj, vi, nodes_of) if itfs else []
    if itfs and owner is not None:
        # an override is called through its ancestors' method of the same name
        for anc in _ancestor_files(owner):
            same = [v for v in P.member_vis(anc) if v.name.lower() == vi.name.lower()]
            for v in same:
                vi_who += [c for c in callers(lvproj, v, nodes_of) if c not in vi_who]
    impl = implementers(lvproj, owner) if itfs and owner is not None and P.is_interface(owner) else []
    return Proposal(vi, itfs, owner, ctor, who, rep.visited, rep.truncated, vi_who,
                    len(rep.unread), impl, family(lvproj, vi, owner) if itfs else [])


def _list(lines: list[str], vis: list[Path], indent: str = "      ") -> None:
    lines += [f"{indent}{_qual(c)}" for c in vis]


def format_proposal(p: Proposal, terms_of: Callable[[str], list[str]] | None = None) -> str:
    skipped = f", {p.unread} could not be read: see lunit_check_side_effects" if p.unread else ""
    if not p.interfaces:
        return (f"{p.vi.name}: no side effects in the code itself ({p.visited} VIs read{skipped}); "
                "nothing to inject. Mock the seams lunit_check_side_effects lists, if any.")
    lines = [f"PROPOSAL for {p.vi.name} ({p.visited} VIs read{skipped}"
             + ("; stopped at the limit" if p.truncated else "") + "). Nothing was changed."]
    for itf in p.interfaces:
        lines.append(f"Interface {itf.name!r} (effects that share {itf.resource}):")
        for m in itf.methods:
            lines.append(f"  method {m.name} [{m.kind}], called in:")
            for u in m.used_in:
                lines.append(f"    {u}")
            if terms_of and m.callee:
                for t in terms_of(m.callee):
                    lines.append(f"      {t}")
    refs = sorted({t.split(": ", 1)[1] for itf in p.interfaces for m in itf.methods
                   if terms_of and m.callee for t in terms_of(m.callee)
                   if ": " in t and "refnum" in t.lower()})
    if refs:
        lines.append(f"Shared resource: {', '.join(refs)}. Either it stays where it is and goes "
                     "through the interface's methods as today, or a class that implements the "
                     "interface holds it; then every VI that uses it changes too.")
    lines.append("Where to inject: no option is always right. Read the code (how objects "
                 "of the class are made, who opens the resource), then let the user choose:")
    n = 1
    if p.constructor is not None:
        own = E._owner_file(p.constructor)
        where = ("stored in the private data" if own is None or not P.is_interface(own) else
                 f"but {own.name} is an interface and has no private data to store it in")
        inside = [c for c in p.callers if E._owner_file(c) == own]
        lines.append(f"  {n}. Constructor input on {_qual(p.constructor)}, {where}. "
                     f"Callers: {len(p.callers)}"
                     + (f", {len(inside)} inside its own class" if inside else "")
                     + (":" if p.callers else ""))
        _list(lines, p.callers)
        if p.callers and len(inside) == len(p.callers):
            lines.append("     Only the class itself calls it: objects are made some other way "
                         "(a class constant, a parent's constructor), so a test may have no "
                         "place to pass the object in.")
        n += 1
    if p.owner is not None:
        name = p.interfaces[0].name if len(p.interfaces) == 1 else "<interface>"
        if P.is_interface(p.owner):
            lines.append(f"  {n}. Setter Set {name}.vi on a class that implements {p.owner.name} "
                         "(an interface has no private data), and a method through which "
                         f"{p.vi.name} gets the object from that class. Existing callers do not "
                         f"change. Implementing classes: {len(p.implementers)}:")
            lines += [f"      {c.name}" for c in p.implementers]
        else:
            lines.append(f"  {n}. Setter Set {name}.vi on {p.owner.name}, stored in the private "
                         "data; the test calls it before the VI under test. Existing callers do "
                         "not change.")
        n += 1
    lines.append(f"  {n}. Input of {_qual(p.vi)} itself. Callers: {len(p.vi_callers)}"
                 + (":" if p.vi_callers else ""))
    _list(lines, p.vi_callers)
    if p.family:
        lines.append("     It is a dynamic dispatch method: the new input has to go on every "
                     f"version of it, {len(p.family)} more:")
        _list(lines, p.family)
    lines.append("Default behaviour: the interface's own methods call today's VIs. An input "
                 "left unwired, or a private data field nobody set, runs them, so behaviour "
                 "does not change and callers need no change.")
    lines.append("Show this to the user and ask before changing any code.")
    return "\n".join(lines)


def _qual(vi: Path) -> str:
    owner = E._owner_file(vi)
    return f"{owner.name}:{vi.name}" if owner is not None else vi.name
