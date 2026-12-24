"""Which tests and mocks a change to the code under test reaches. No LabVIEW
here: the block diagrams are read with Read Diagram Nodes.vi (command
`nodes`, see effects.py), passed in as nodes_of.

A change is a VI or a class (or interface). A test method is affected when
its diagram calls a changed VI, a member of a changed class, or a member of
a class that inherits from one (a mock of a changed interface, a child
class). With transitive=True the project VIs below the test are read too,
so a test that reaches a changed VI through the code under test is listed,
with the call path.

A mock is affected when it inherits from a changed class or interface: it
has to be regenerated (lmock_update_mock) before its tests can be repaired.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Callable

from . import effects as E
from . import project as P


_SUBVI = {"SubVI", "DynamicDispatchSubVI", "PolymorphicVI", "StaticVIReference"}


def _key(p: Path | str) -> str:
    return str(Path(p)).replace("/", "\\").lower()


@dataclass
class Change:
    path: Path
    kind: str           # "vi", "class", or "missing" (a subVI not found, not in the changes)

    @property
    def name(self) -> str:
        return self.path.name


@dataclass
class Hit:
    method: Path
    via: list[str]       # call path from the method to the changed VI, names
    change: Change


@dataclass
class Impact:
    changes: list[Change]
    mocks: list[tuple[Path, str]] = field(default_factory=list)   # (mock class, parent name)
    children: list[tuple[Path, str]] = field(default_factory=list)  # other classes that inherit
    tests: dict[Path, list[Path]] = field(default_factory=dict)  # test class -> methods
    fixtures: dict[Path, list[Path]] = field(default_factory=dict)  # test class -> Setup, Teardown
    hits: list[Hit] = field(default_factory=list)
    read: int = 0
    unread: list[tuple[Path, str]] = field(default_factory=list)  # VIs LabVIEW could not read
    truncated: bool = False
    transitive: bool = True


def changes(paths: list[str]) -> list[Change]:
    out = []
    for s in paths:
        p = Path(s)
        suf = p.suffix.lower()
        if suf in (".vi", ".vim"):
            out.append(Change(p, "vi"))
        elif suf == ".lvclass":
            out.append(Change(p, "class"))
        else:
            raise ValueError(f"{p}: a change is a .vi or a .lvclass (class or interface)")
    if not out:
        raise ValueError("changed: at least one .vi or .lvclass")
    return out


LMOCK_BASE = "mock.lvclass"     # every LMock mock inherits vi.lib/Astemes/LMock/Mock.lvclass


def ancestors(class_file: Path | None) -> set[str]:
    """The class and every class and interface it inherits, by lowercase
    .lvclass name. Unlike effects._lineage this follows all parents: an LMock
    mock lists Mock.lvclass first and the interface it mocks second."""
    names: set[str] = set()
    todo = [class_file] if class_file is not None else []
    while todo:
        f = todo.pop()
        if f.name.lower() in names:
            continue
        names.add(f.name.lower())
        for name, file in P.parent_items(f):
            if file is None:
                names.add(name.lower())
            else:
                todo.append(file)
    return names


def parent_files(class_file: Path) -> list[Path]:
    """The direct parents of a class that are files in the project (not vi.lib)."""
    return [file for _, file in P.parent_items(class_file) if file is not None]


def missing_overrides(class_file: Path) -> list[tuple[Path, list[str]]]:
    """(parent, its dynamic methods this class does not override), per
    project parent with at least one. A must-override method missing breaks
    the class, and every VI that loads it."""
    own = {v.name.lower() for v in P.member_vis(class_file)}
    out = []
    for parent in parent_files(class_file):
        miss = [m for m in P.dynamic_methods(parent) if m.lower() not in own]
        if miss:
            out.append((parent, miss))
    return out


def project_missing_overrides(lvproj: Path) -> list[tuple[Path, Path, list[str]]]:
    """(class, parent, missing) for every non-test class of the project."""
    out = []
    for c in P.classes(lvproj):
        if _is_test_class(c):
            continue
        out += [(c, par, miss) for par, miss in missing_overrides(c)]
    return out


def _is_test_class(c: Path) -> bool:
    """Also through a base class that an LUnit add-on installs in vi.lib, which
    is not read: it counts by its name ("LUnit Inheriting Test Case.lvclass")."""
    if ancestors(c) & {n.lower() for n in P._TEST_PARENTS}:
        return True
    todo, seen = [c], set()
    while todo:
        f = todo.pop()
        if _key(f) in seen:
            continue
        seen.add(_key(f))
        for name, file in P.parent_items(f):
            if file is not None:
                todo.append(file)
            elif name.lower().endswith("test case.lvclass"):
                return True
    return False


def _is_mock(c: Path) -> bool:
    return LMOCK_BASE in {n.lower() for n in P.parents(c)}


def test_methods(c: Path) -> list[Path]:
    """Member VIs of a test class that LUnit runs."""
    return [v for v in P.member_vis(c) if P.is_test_method(v.name)]


class _Matcher:
    """Does a callee path belong to a change?"""

    def __init__(self, chs: list[Change]):
        self.vis = {_key(c.path): c for c in chs if c.kind == "vi"}
        self.classes = {c.path.name.lower(): c for c in chs if c.kind == "class"}
        self.class_files = {_key(c.path): c for c in chs if c.kind == "class"}
        self._lineage: dict[str, set[str]] = {}

    def lineage(self, owner: Path | None) -> set[str]:
        if owner is None:
            return set()
        k = _key(owner)
        if k not in self._lineage:
            self._lineage[k] = ancestors(owner)
        return self._lineage[k]

    def by_name(self, label: str) -> Change | None:
        """A changed VI by file name, for a subVI LabVIEW could not find."""
        return next((c for c in self.vis.values() if c.name.lower() == label.lower()), None)

    def match(self, callee: Path) -> Change | None:
        hit = self.vis.get(_key(callee))
        if hit or not self.classes:
            return hit
        owner = E._owner_file(callee)
        if owner is not None and _key(owner) in self.class_files:
            return self.class_files[_key(owner)]
        for name in self.lineage(owner):
            if name in self.classes:
                return self.classes[name]
        return None


def find(lvproj: Path, chs: list[Change], nodes_of: Callable[[Path], str],
         transitive: bool = True, limit: int = 2000) -> Impact:
    rep = Impact(chs, transitive=transitive)
    m = _Matcher(chs)
    all_classes = P.classes(lvproj)
    tests = [c for c in all_classes if _is_test_class(c)]
    for c in all_classes:
        if c in tests:
            continue
        for parent in P.parents(c):
            if parent.lower() in m.classes:
                (rep.mocks if _is_mock(c) else rep.children).append((c, parent))
    cache: dict[str, list[tuple[str, str, str]]] = {}

    def callees(vi: Path) -> list[tuple[Path | None, str]]:
        """(callee path, label) per subVI node. A subVI LabVIEW cannot find
        has no path, only its label (a renamed or deleted VI)."""
        k = _key(vi)
        if k not in cache:
            if rep.read >= limit:
                rep.truncated = True
                return []
            rep.read += 1
            try:
                cache[k] = E.parse(nodes_of(vi))
            except RuntimeError as e:
                cache[k] = []       # the other tests can still be checked
                rep.unread.append((vi, str(e)))
        return [(Path(cal) if cal else None, label) for cls, label, cal in cache[k]
                if cal or (cls in _SUBVI and label.lower().endswith((".vi", ".vim")))]

    def qual(vi: Path) -> str:
        """"Mock Serial.lvclass:Create.vi": a VI name alone is ambiguous."""
        owner = E._owner_file(vi)
        return f"{owner.name}:{vi.name}" if owner is not None else vi.name

    for tc in tests:
        meths = test_methods(tc)
        rep.tests[tc] = meths
        rep.fixtures[tc] = [v for v in P.member_vis(tc) if v.name in P.FIXTURES]
        for meth in meths + rep.fixtures[tc]:
            # breadth-first from the method; the first match on each path is reported
            queue: list[tuple[Path, list[str]]] = [(meth, [])]
            seen: set[str] = {_key(meth)}
            found: dict[str, Hit] = {}
            while queue:
                vi, chain = queue.pop(0)
                for cal, label in callees(vi):
                    if cal is None:
                        via = chain + [f"{label} (missing)"]
                        ch = m.by_name(label) or Change(Path(label), "missing")
                        found.setdefault("missing:" + _key(ch.path), Hit(meth, via, ch))
                        continue
                    k = _key(cal)
                    if k in seen:
                        continue
                    seen.add(k)
                    via = chain + [qual(cal)]
                    ch = m.match(cal)
                    if ch is not None:
                        found.setdefault(_key(ch.path), Hit(meth, via, ch))
                        continue
                    if transitive and not E.is_library(str(cal)) and cal.suffix.lower() in (".vi", ".vim"):
                        queue.append((cal, via))
            rep.hits += list(found.values())
    return rep


def format_report(rep: Impact, broken: Callable[[Path], list[str]] | None = None) -> str:
    """Short text. broken(vi) gives the broken-wire lines of an affected method."""
    lines = ["changed: " + ", ".join(f"{c.name} ({c.kind})" for c in rep.changes)]
    if rep.mocks:
        lines.append("mocks to regenerate first (lmock_update_mock):")
        lines += [f"  {mk} (inherits {parent})" for mk, parent in rep.mocks]
    if rep.children:
        lines.append("classes that inherit it (check their overrides):")
        for c, parent in rep.children:
            miss = [m for par, ms in missing_overrides(c) if par.name.lower() == parent.lower()
                    for m in ms]
            lines.append(f"  {c.name} (inherits {parent})"
                         + (f": does not override {', '.join(miss)}" if miss else ""))
    by_class: dict[Path, dict[Path, list[Hit]]] = {}
    for h in rep.hits:
        cls = next(c for c, ms in rep.tests.items() if h.method in ms + rep.fixtures[c])
        by_class.setdefault(cls, {}).setdefault(h.method, []).append(h)
    total = sum(len(ms) for ms in rep.tests.values())
    n = sum(m in rep.tests[c] for c, ms in by_class.items() for m in ms)
    lines.append(f"affected test methods: {n} of {total} in {len(rep.tests)} test classes"
                 + (" (stopped at the limit; some VIs were not read)" if rep.truncated else ""))
    for cls in sorted(by_class, key=lambda p: p.name.lower()):
        lines.append(f"  {cls}")
        for meth in sorted(by_class[cls], key=lambda p: p.name.lower()):
            reach = "; ".join(
                (h.via[0] if len(h.via) == 1 else " > ".join(h.via))
                + ("" if h.via[-1].endswith(" (missing)")
                   or h.via[-1].lower() == h.change.name.lower()
                   or h.via[-1].lower().startswith(h.change.name.lower() + ":")
                   or h.via[-1].lower().endswith(":" + h.change.name.lower())
                   else f" ({h.change.name})")
                for h in by_class[cls][meth])
            around = " (runs around every test method of the class)" if meth.name in P.FIXTURES else ""
            lines.append(f"    {meth.name}{around}: {reach}")
            if broken:
                for b in broken(meth):
                    lines.append(f"      {b}")
    if rep.unread:
        lines.append("not read, so what they call is not checked (password, missing or broken):")
        lines += [f"  {v}: {why}" for v, why in rep.unread[:10]]
        if len(rep.unread) > 10:
            lines.append(f"  ... {len(rep.unread) - 10} more")
    if not rep.hits:
        lines.append("  none: no test calls the changed code"
                     + (", directly or through the project VIs below it" if rep.transitive
                        else " directly"))
    return "\n".join(lines)


# --- removing a test class ----------------------------------------------------

@dataclass
class Removal:
    cls: Path
    folder: str              # virtual folder in the project, "" for My Computer
    delete_dir: Path | None  # the class folder, when it holds only this class
    files: list[Path]        # else: the class file and its members


_OTHER_OWNERS = (".lvclass", ".lvlib", ".lvproj", ".lvlibp")


def removal(lvproj: Path, cls: Path) -> Removal:
    """Check that cls can be removed and say what goes. Raises ValueError
    with the reason; nothing is touched here."""
    if not _is_test_class(cls):
        raise ValueError(f"{cls.name} is not an LUnit test class (it does not inherit from "
                         f"{' or '.join(sorted(P._TEST_PARENTS))}); only test classes are removed")
    where = [f for f, c in P.class_folders(lvproj) if _key(c) == _key(cls)]
    if not where:
        raise ValueError(f"{cls.name} is not in {lvproj.name} under My Computer "
                         "(a class inside a library is not removed)")
    heirs = [c.name for c in P.classes(lvproj)
             if _key(c) != _key(cls) and cls.name.lower() in ancestors(c) - {c.name.lower()}]
    if heirs:
        raise ValueError(f"{', '.join(heirs)} inherit from {cls.name}; remove them first")
    d = cls.parent
    others = [f for f in d.rglob("*") if f.suffix.lower() in _OTHER_OWNERS and _key(f) != _key(cls)]
    alone = (not others and d.name.lower() == cls.stem.lower()
             and _key(d) != _key(lvproj.parent))
    if alone:
        return Removal(cls, where[0], d, [])
    return Removal(cls, where[0], None, [cls] + [v for v in P.member_vis(cls) if v.is_file()])


def delete_class_files(r: Removal) -> str:
    if r.delete_dir is not None:
        shutil.rmtree(r.delete_dir)
        return f"folder {r.delete_dir}"
    for f in r.files:
        f.unlink(missing_ok=True)
    return f"{len(r.files)} files: " + ", ".join(f.name for f in r.files)
