"""Which public VIs of a project no test calls. No LabVIEW here: the block
diagrams come from Read Diagram Nodes.vi through nodes_of, as in impact.py.

The walk is the one of impact.py, read the other way: from every test method
down, noting each project VI on the way. A dynamic dispatch call names the
method of the wire's class, not the version that runs, so two rules apply:

- A call from the code into a class that the test mocks runs the mock. It is
  not followed.
- A call into a parent's method reaches a child's version only in a test that
  also uses the child class.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath

from . import effects as E
from . import impact as I
from . import project as P
from . import scope as SC

_VI = (".vi", ".vim")
_DATA_ONLY = {"Bundle By Name", "Unbundle By Name"}
_MAKES_ERROR = "error cluster from error code.vi"


@dataclass
class Target:
    path: Path
    owner: Path | None        # its class or library, None for a VI of its own
    tests: dict[Path, str] = field(default_factory=dict)     # test method -> dispatch note or ""
    indirect: dict[Path, list[str]] = field(default_factory=dict)  # test method -> call path
    fixtures: set[Path] = field(default_factory=set)         # Setup or Teardown that reach it
    callers: set[str] = field(default_factory=set)
    facts: list[str] = field(default_factory=list)


@dataclass
class Gaps:
    targets: list[Target] = field(default_factory=list)
    hidden: int = 0                                          # VIs that are not public
    interfaces: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)         # test doubles in the test folder
    methods: int = 0
    test_classes: int = 0
    unread: list[tuple[Path, str]] = field(default_factory=list)
    truncated: bool = False


@dataclass
class _Item:
    path: Path
    owner: Path | None
    public: bool
    folder: str


def _items(lvproj: Path) -> list[_Item]:
    """The VIs and classes under My Computer, libraries and classes opened.
    A class is an item with owner == path."""
    out: list[_Item] = []
    seen: set[str] = set()

    def walk(node: ET.Element, file: Path, owner: Path | None, public: bool, folder: str) -> None:
        for it in node.findall("Item"):
            t, url = it.get("Type", ""), it.get("URL", "")
            if t in ("Dependencies", "Build") or url.startswith("/<"):
                continue
            own = SC._own_scope(it)
            pub = public and own in (None, SC.PUBLIC)
            if t == "Folder":
                walk(it, file, owner, pub, f"{folder}/{it.get('Name', '')}".strip("/"))
                continue
            if not url or t not in ("LVClass", "Library", "VI"):
                continue
            p = P._resolve(file, url)
            if I._key(p) in seen:
                continue
            seen.add(I._key(p))
            if t in ("LVClass", "Library"):
                try:
                    root = ET.parse(p).getroot()
                except (ET.ParseError, OSError):
                    continue
                if t == "LVClass":
                    out.append(_Item(p, p, pub, folder))
                walk(root, p, p, pub, folder)
            elif p.suffix.lower() in _VI:
                out.append(_Item(p, owner, pub, folder))

    try:
        project = ET.parse(lvproj).getroot()
    except (ET.ParseError, OSError):
        return []
    for mc in project.findall("Item"):
        if mc.get("Type") == "My Computer":
            walk(mc, lvproj, None, True, "")
    return out


def _under(folder: str, top: str) -> bool:
    return bool(top) and (folder == top or folder.startswith(top + "/"))


def find(lvproj: Path, nodes_of: Callable[[Path], str], target: Path | None = None,
         limit: int = 3000) -> Gaps:
    rep = Gaps()
    items = _items(lvproj)
    classes = [i for i in items if i.path == i.owner]
    tests = [c.path for c in classes if I._is_test_class(c.path)]
    mocks = {I._key(c.path): c.path for c in classes if I._is_mock(c.path)}
    interfaces = {I._key(c.path) for c in classes if P.is_interface(c.path)}
    test_keys = {I._key(t) for t in tests}
    top = P.test_folder(lvproj) if tests else ""

    # The code: everything that is no test, mock, interface or test double.
    code: list[_Item] = []
    by_key: dict[str, Target] = {}
    for i in items:
        k = I._key(i.owner) if i.owner else ""
        if k in test_keys or k in mocks:
            continue
        if _under(i.folder, top):
            if i.path == i.owner or i.owner is None:
                rep.skipped.append(i.path.name)
            continue
        if k in interfaces:
            if i.path == i.owner:
                rep.interfaces.append(i.path.name)
            continue
        if i.path == i.owner:
            continue
        code.append(i)
        if i.public:
            by_key[I._key(i.path)] = Target(i.path, i.owner)
        else:
            rep.hidden += 1

    raw: dict[str, str] = {}
    cache: dict[str, list[tuple[str, str, str]]] = {}

    def text_of(vi: Path) -> str:
        k = I._key(vi)
        if k not in raw:
            raw[k] = ""
            if len(raw) > limit:
                rep.truncated = True
            else:
                try:
                    raw[k] = nodes_of(vi)
                except RuntimeError as e:
                    rep.unread.append((vi, str(e)))
        return raw[k]

    def nodes(vi: Path) -> list[tuple[str, str, str]]:
        k = I._key(vi)
        if k not in cache:
            cache[k] = E.parse(text_of(vi))
        return cache[k]

    owners: dict[str, Path | None] = {I._key(i.path): i.owner for i in items}

    def owner_of(vi: Path) -> Path | None:
        k = I._key(vi)
        if k not in owners:
            owners[k] = E._owner_file(vi)
        return owners[k]

    lineage: dict[str, set[str]] = {}

    def ancestors(cls: Path) -> set[str]:
        k = I._key(cls)
        if k not in lineage:
            lineage[k] = I.ancestors(cls)
        return lineage[k]

    # Overrides: (parent class name, method name) -> the versions in child classes.
    overrides: dict[tuple[str, str], list[Target]] = {}
    for t in by_key.values():
        if t.owner is not None and t.owner.suffix.lower() == ".lvclass":
            for a in ancestors(t.owner) - {t.owner.name.lower()}:
                overrides.setdefault((a, t.path.name.lower()), []).append(t)

    def project_calls(vi: Path) -> list[tuple[Path, bool]]:
        return [(Path(cal), cls == "DynamicDispatchSubVI") for cls, _, cal in nodes(vi)
                if cal and not E.is_library(cal) and PureWindowsPath(cal).suffix.lower() in _VI]

    for tc in tests:
        rep.test_classes += 1
        meths = I.test_methods(tc)
        rep.methods += len(meths)
        fixtures = [v for v in P.member_vis(tc) if v.name in P.FIXTURES]
        for meth in meths + fixtures:
            _one_test(meth, meth in fixtures, tc, project_calls, owner_of, ancestors,
                      mocks, by_key, overrides)

    for i in code:
        for cal, dispatch in project_calls(i.path):
            hits = [by_key.get(I._key(cal))]
            o = owner_of(cal) if dispatch else None
            if o is not None:
                hits += overrides.get((o.name.lower(), cal.name.lower()), [])
            for t in hits:
                if t is not None and t.path != i.path:
                    t.callers.add(I._key(i.path))

    if target is not None:
        want = I._key(target)
        by_key = {k: t for k, t in by_key.items()
                  if k == want or (t.owner is not None and I._key(t.owner) == want)}
        if not by_key:
            raise ValueError(f"{target.name} has no public VI under My Computer in {lvproj.name} "
                             "that counts as code under test (interfaces, mocks and test classes "
                             "do not)")
    for t in by_key.values():
        t.facts = _facts(t, nodes, text_of)
    rep.targets = list(by_key.values())
    return rep


def _one_test(meth: Path, is_fixture: bool, tc: Path, project_calls, owner_of, ancestors,
              mocks: dict[str, Path], by_key: dict[str, Target],
              overrides: dict[tuple[str, str], list[Target]]) -> None:
    """Note on each target what this test method reaches."""
    # Which mocks the test uses: a call into what they stand in for runs them.
    # (path, call path, still in the test class's own VIs)
    def walk(mocked: set[str]):
        reached: list[tuple[Path, list[str], bool]] = []
        dispatched: list[tuple[Path, Path, list[str], bool]] = []
        used: set[str] = set()
        queue: list[tuple[Path, list[str], bool]] = [(meth, [], True)]
        seen = {I._key(meth)}
        while queue:
            vi, chain, own = queue.pop(0)
            for cal, dispatch in project_calls(vi):
                o = owner_of(cal)
                if o is not None:
                    used.add(I._key(o))
                if dispatch and o is not None:
                    # In the test's own diagram the object can still be the class
                    # under test (a decorator of the mocked interface).
                    if own or o.name.lower() not in mocked:
                        dispatched.append((o, cal, chain, own))
                    if o.name.lower() in mocked:
                        continue
                k = I._key(cal)
                if k in seen:
                    continue
                seen.add(k)
                if o is not None and I._key(o) in mocks:
                    continue
                reached.append((cal, chain, own))
                mine = own and o is not None and I._key(o) == I._key(tc)
                queue.append((cal, chain if mine else chain + [cal.name], mine))
        return reached, dispatched, used

    reached, dispatched, used = walk(set())
    mocked = {a for m in used & mocks.keys() for a in ancestors(mocks[m]) if a != I.LMOCK_BASE}
    if mocked:
        reached, dispatched, used = walk(mocked)

    def note(t: Target, chain: list[str], own: bool, how: str) -> None:
        if is_fixture:
            t.fixtures.add(meth)
        elif own:
            t.tests.setdefault(meth, how)
        else:
            t.indirect.setdefault(meth, chain)

    for vi, chain, own in reached:
        if (t := by_key.get(I._key(vi))) is not None:
            note(t, chain, own, "")
    for o, cal, chain, own in dispatched:
        for t in overrides.get((o.name.lower(), cal.name.lower()), []):
            if I._key(t.owner) in used:
                note(t, chain, own, f"through {o.name}")


def _facts(t: Target, nodes, text_of) -> list[str]:
    """What helps to rank a VI, from its own diagram and the effects below it."""
    out = [f"{len(t.callers)} caller" + ("" if len(t.callers) == 1 else "s")]
    own = nodes(t.path)
    labels = {label for _, label, _ in own}
    if not own:
        out.append("no nodes on its diagram")
    elif labels <= _DATA_ONLY:
        out.append("only reads or writes class data")
    if any((PureWindowsPath(cal).name if cal else label).lower() == _MAKES_ERROR
           for _, label, cal in own):
        out.append("makes an error of its own")
    if own:
        kinds = sorted({e.kind for e in E.walk(t.path, text_of).effects if not e.seam})
        if kinds:
            out.append("side effects in the code: " + ", ".join(kinds))
    return out


def format_report(rep: Gaps, most: int = 6) -> str:
    called = [t for t in rep.targets if t.tests]
    below = [t for t in rep.targets if not t.tests and t.indirect]
    never = [t for t in rep.targets if not t.tests and not t.indirect]
    lines = [f"public VIs: {len(rep.targets)}; a test calls {len(called)}, {len(below)} only run "
             f"below other code, no test reaches {len(never)} "
             f"({rep.methods} test methods in {rep.test_classes} test classes)"
             + (" (stopped at the limit; some VIs were not read)" if rep.truncated else "")]

    def group(ts: list[Target], extra: Callable[[Target], list[str]]) -> None:
        by: dict[str, list[Target]] = {}
        for t in ts:
            by.setdefault(str(t.owner) if t.owner else "", []).append(t)
        for owner in sorted(by, key=lambda o: (o == "", o.lower())):
            lines.append(f"  {owner or 'VIs in no class or library'}")
            for t in sorted(by[owner], key=lambda t: (-len(t.callers), t.path.name.lower())):
                name = t.path.name if owner else str(t.path)
                lines.append(f"    {name}: {'; '.join(t.facts)}")
                lines.extend(f"      {x}" for x in extra(t))

    def some(xs: list[str]) -> list[str]:
        return xs[:most] + ([f"... {len(xs) - most} more"] if len(xs) > most else [])

    if never:
        lines.append("no test reaches:")
        group(never, lambda t: ["only from " + ", ".join(
            sorted(f"{f.parent.name}\\{f.name}" for f in t.fixtures))] if t.fixtures else [])
    if below:
        lines.append("only run below other code (a failure there does not name them):")
        group(below, lambda t: some(sorted(
            f"{m.name}: {' > '.join(c)}" for m, c in t.indirect.items())))
    if called:
        lines.append("called by a test (compare the test names with the specification: "
                     "values, limits and error paths):")
        group(called, lambda t: some(sorted(
            m.name + (f" ({how})" if how else "") for m, how in t.tests.items())))
    if rep.interfaces:
        lines.append("interfaces, nothing to test: " + ", ".join(sorted(rep.interfaces)))
    if rep.skipped:
        lines.append("taken as test code (in the test folder): " + ", ".join(sorted(rep.skipped)))
    if rep.hidden:
        lines.append(f"not public, tested through the public VIs: {rep.hidden}")
    if rep.unread:
        lines.append("not read, so what they call is not known (password, missing or broken):")
        lines += [f"  {v}: {why}" for v, why in rep.unread[:10]]
        if len(rep.unread) > 10:
            lines.append(f"  ... {len(rep.unread) - 10} more")
    return "\n".join(lines)
