"""Propose a dependency injection for the effects in the code itself
(docs/inject-dependency.md). Read-only: nothing here writes a file.

The side-effect walk (effects.py) gives each effect in the code with the
library VI or primitive that causes it. Effects that share a resource (the
same vi.lib folder, or for primitives the same kind) become one interface
with one method per distinct callee. The interface is injected into the
constructor of the class under test when it has one, else as an input of
the VI under test; a default implementation that calls today's code keeps
the behaviour, so callers need no change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import effects as E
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
    callers: list[Path]
    visited: int = 0
    truncated: bool = False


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
        parents = [p for p in _parent_files(owner)]
        owner = parents[0] if parents else None
    return None


def _parent_files(cls: Path) -> list[Path]:
    from . import impact
    return impact.parent_files(cls)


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
    target = ctor or vi
    who = callers(lvproj, target, nodes_of) if itfs else []
    return Proposal(vi, itfs, owner, ctor, who, rep.visited, rep.truncated)


def format_proposal(p: Proposal, terms_of: Callable[[str], list[str]] | None = None) -> str:
    if not p.interfaces:
        return (f"{p.vi.name}: no side effects in the code itself ({p.visited} VIs read); "
                "nothing to inject. Mock the seams lunit_check_side_effects lists, if any.")
    lines = [f"PROPOSAL for {p.vi.name} ({p.visited} VIs read"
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
        lines.append("Shared resource to keep in the implementing class's private data: "
                     + ", ".join(refs))
    if p.constructor is not None:
        lines.append(f"Inject: into the constructor {_qual(p.constructor)}: a new input of "
                     "the interface type, stored in the class's private data, read where "
                     "the effect calls are today.")
    else:
        lines.append(f"Inject: as a new input of {_qual(p.vi)}"
                     + (" (its class has no constructor)" if p.owner else "") + ".")
    lines.append("Default implementation: a class per interface whose methods call "
                 "today's VIs, so behaviour does not change; the new input defaults to it.")
    target = p.constructor or p.vi
    if p.callers:
        lines.append(f"Callers of {_qual(target)} ({len(p.callers)}; with the default "
                     "value they need no change):")
        lines += [f"  {_qual(c)}" for c in p.callers]
    else:
        lines.append(f"No project VI calls {_qual(target)}.")
    if p.constructor is not None and p.owner is not None and all(
            E._owner_file(c) == E._owner_file(p.constructor) for c in p.callers):
        lines.append(f"Note: {p.constructor.name} is called only inside its own class, so "
                     "objects are made some other way (a class constant, a parent's "
                     "constructor). Then a setter (Set <interface>.vi) on the class, called "
                     "by the test before the VI under test, may fit better: ask the user.")
    lines.append("Show this to the user and ask before changing any code.")
    return "\n".join(lines)


def _qual(vi: Path) -> str:
    owner = E._owner_file(vi)
    return f"{owner.name}:{vi.name}" if owner is not None else vi.name
