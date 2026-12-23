"""Find parameterized LUnit test classes in a project. Files only, no LabVIEW.

A .lvproj and a .lvlib are XML; each <Item Type="LVClass"|"Library"> has a URL
relative to the file itself ("../Tests/A/A.lvclass" from "P.lvproj" means
"<dir of P>/Tests/A/A.lvclass"). URLs starting with "/<" are symbolic
(vi.lib, user.lib) and skipped: test classes live in the project.
"""

from __future__ import annotations

import html
import os
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TestClass:
    path: Path
    methods: list[str]


def _resolve(owner: Path, url: str) -> Path:
    # URL is relative to the owner FILE, as if it were a folder.
    return Path(os.path.normpath(os.path.join(str(owner), url.replace("/", os.sep))))


def _items(xml_file: Path) -> list[tuple[str, str]]:
    try:
        root = ET.parse(xml_file).getroot()
    except (ET.ParseError, OSError):
        return []
    out = []
    for it in root.iter("Item"):
        t, url = it.get("Type", ""), it.get("URL", "")
        if t in ("LVClass", "Library") and url and not url.startswith("/<"):
            out.append((t, url))
    return out


def classes(container: Path) -> list[Path]:
    """All .lvclass files a .lvproj or .lvlib lists, libraries followed."""
    seen: set[Path] = set()
    found: list[Path] = []

    def walk(f: Path) -> None:
        for t, url in _items(f):
            p = _resolve(f, url)
            if p in seen:
                continue
            seen.add(p)
            if t == "LVClass":
                found.append(p)
            else:
                walk(p)

    walk(container)
    return found


_MEMBER = re.compile(r'<Item Name="([^"]+)" Type="VI"')
_TEST_NAME = re.compile(r"_*test.*\.vi$", re.I | re.S)


# The methods LUnit runs around each test method, by the file name of the parent's method.
FIXTURES = ("Setup.vi", "Teardown.vi")


def is_test_method(name: str) -> bool:
    """LUnit runs the member VIs whose name starts with "test", in any case and
    after any number of underscores."""
    return bool(_TEST_NAME.match(name))


def parameterized(lvclass: Path) -> TestClass | None:
    """A test class built on the Parameterized Test Case template overrides
    Parameters.vi and keeps it next to the .lvclass."""
    try:
        text = lvclass.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    members = [html.unescape(m) for m in _MEMBER.findall(text)]
    if "Parameters.vi" not in members or not (lvclass.parent / "Parameters.vi").exists():
        return None
    return TestClass(lvclass, sorted(m for m in members if is_test_method(m)))


def parameterized_tests(container: Path) -> list[TestClass]:
    return [tc for tc in (parameterized(p) for p in classes(container)) if tc]


def member_vis(lvclass: Path) -> list[Path]:
    """Member VIs of a class (from the .lvclass XML), as absolute paths."""
    try:
        root = ET.parse(lvclass).getroot()
    except (ET.ParseError, OSError):
        return []
    return [_resolve(lvclass, it.get("URL", "")) for it in root.iter("Item")
            if it.get("Type") == "VI" and it.get("URL", "").lower().endswith(".vi")
            and not it.get("URL", "").startswith("/<")]


_ITEM = re.compile(r'<Item Name="([^"]+)" Type="VI"[^>]*>(.*?)</Item>', re.S)


def dynamic_methods(lvclass: Path) -> list[str]:
    """Names of a class's dynamic dispatch member VIs (from the .lvclass XML:
    NI.ClassItem.IsStaticMethod is false), the methods a child can override."""
    try:
        text = lvclass.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return [html.unescape(name) for name, body in _ITEM.findall(text)
            if '"NI.ClassItem.IsStaticMethod" Type="Bool">false<' in body]


def is_interface(lvclass: Path) -> bool:
    try:
        text = lvclass.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return '"NI.LVClass.IsInterface" Type="Bool">true<' in text


def inherited_methods(lvclass: Path, vilib: Path) -> set[str]:
    """Lower-case names of the member VIs of every class above this one, also
    those in vi.lib. A member of the same name is an override."""
    out: set[str] = set()
    todo, seen = [lvclass], {lvclass}
    while todo:
        f = todo.pop()
        try:
            root = ET.parse(f).getroot()
        except (ET.ParseError, OSError):
            continue
        items = list(root.iter("Item"))
        if f != lvclass:
            out |= {it.get("Name", "").lower() for it in items if it.get("Type") == "VI"}
        for it in items:
            if it.get("Type") != "Parent":
                continue
            url = it.get("URL", "")
            head, _, rest = url.partition(">/")
            if head.lower() == "/<vilib":
                up = vilib / rest
            else:
                up = None if url.startswith("/<") else _resolve(f, url)
            if up is not None and up not in seen:
                seen.add(up)
                todo.append(up)
    return out


def settle(target: Path) -> float:
    """Wait, at most one second, until the second in which a test class was last
    saved is over; returns the seconds waited. LUnit's test index sees file
    times in whole seconds, so a class saved again within the second of a run
    would be run from the index, with its old cases."""
    found = [target] if target.suffix.lower() == ".lvclass" else classes(target)
    newest = 0.0
    for folder in {c.parent for c in found}:
        try:
            newest = max([newest, *(f.stat().st_mtime for f in folder.iterdir())])
        except OSError:
            continue
    now = time.time()
    left = int(newest) + 1 - now
    if not 0 < left <= 1:
        return 0.0
    time.sleep(left)
    return left


MOCK_PARENT = "Mock.lvclass"  # every LMock mock inherits LMock's Mock.lvclass


def folder_files(folder: Path) -> set[str]:
    """Names of the files directly in a folder (empty if it is missing)."""
    try:
        return {p.name for p in folder.iterdir() if p.is_file()}
    except OSError:
        return set()


_PARENT = re.compile(r'<Item Name="([^"]+)" Type="Parent"(?: URL="([^"]*)")?')
_TEST_PARENTS = {"Test Case.lvclass", "Parameterized Test Case.lvclass"}


def parent_items(lvclass: Path) -> list[tuple[str, Path | None]]:
    """(name, file) of each direct parent an .lvclass lists, in its order. The
    file is None for a parent in vi.lib or another symbolic folder."""
    try:
        text = lvclass.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out: list[tuple[str, Path | None]] = []
    for name, url in _PARENT.findall(text):
        url = html.unescape(url)
        out.append((html.unescape(name),
                    _resolve(lvclass, url) if url and not url.startswith("/<") else None))
    return out


def parents(lvclass: Path) -> list[str]:
    """Names of the direct parents an .lvclass lists (its inheritance)."""
    return [name for name, _ in parent_items(lvclass)]


def class_folders(lvproj: Path) -> list[tuple[str, Path]]:
    """(virtual folder, .lvclass) for every class directly under My Computer
    in the project, the folder as names joined by "/" ("" for the root)."""
    try:
        root = ET.parse(lvproj).getroot()
    except (ET.ParseError, OSError):
        return []
    out: list[tuple[str, Path]] = []

    def walk(node: ET.Element, path: list[str]) -> None:
        for it in node.findall("Item"):
            t, url = it.get("Type", ""), it.get("URL", "")
            if t == "Folder" and not url:
                walk(it, path + [it.get("Name", "")])
            elif t == "LVClass" and url and not url.startswith("/<"):
                out.append(("/".join(path), _resolve(lvproj, url)))

    for mc in root.findall("Item"):
        if mc.get("Type") == "My Computer":
            walk(mc, [])
    return out


def _most_common(folders: list[str]) -> str | None:
    if not folders:
        return None
    return max(sorted(set(folders)), key=folders.count)


def test_folder(lvproj: Path) -> str:
    """The virtual folder that holds most of the project's LUnit test classes;
    "Tests" if there are none."""
    f = _most_common([d for d, c in class_folders(lvproj) if set(parents(c)) & _TEST_PARENTS])
    return "Tests" if f is None else f


def mock_folder(lvproj: Path) -> str:
    """The virtual folder that holds most of the project's mock classes
    (named "Mock ..."); else "Test Doubles" under the test folder."""
    f = _most_common([d for d, c in class_folders(lvproj) if c.stem.startswith("Mock ")])
    if f is not None:
        return f
    t = test_folder(lvproj)
    return f"{t}/Test Doubles" if t else "Test Doubles"


def mock_disk_folder(lvproj: Path) -> Path:
    """Where a new mock's folder goes on disk: next to the existing mocks,
    else next to the test classes, else in "Tests" by the project. A class in
    "<dir>/<Name>/<Name>.lvclass" counts as <dir>."""
    def home(c: Path) -> Path:
        d = c.parent
        if d.suffix.lower() == ".lvclass":
            d = d.parent
        return d.parent

    found = class_folders(lvproj)
    for pick in (lambda c: c.stem.startswith("Mock "),
                 lambda c: bool(set(parents(c)) & _TEST_PARENTS)):
        dirs = [str(home(c)) for _, c in found if pick(c)]
        if dirs:
            return Path(max(sorted(set(dirs)), key=dirs.count))
    return lvproj.parent / "Tests"
