"""May a test class use a VI, control or class? Files only, no LabVIEW.

A .lvclass and a .lvlib store the access scope of an item, or of the folder
above it, as NI.LibItem.Scope. LabVIEW breaks a caller that is outside the
scope without a broken wire, and says little about why, so the tools check
before they write (docs/method-spec.md).
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path, PureWindowsPath

from . import impact as I
from . import project as P

PUBLIC, PRIVATE, PROTECTED, COMMUNITY = 1, 2, 3, 4
_KEY = "NI.LibItem.Scope"
_LEVELS = 8   # folders above a file in which its class or library is looked for


def _own_scope(item: ET.Element) -> int | None:
    for p in item.findall("Property"):
        if p.get("Name") == _KEY and (p.text or "").strip().isdigit():
            return int(p.text.strip())
    return None


def _find(owner: Path, file: Path) -> tuple[int, list[str]] | None:
    """(scope of file in owner, owner's friends), None if it is not a member."""
    try:
        root = ET.parse(owner).getroot()
    except (ET.ParseError, OSError):
        return None
    want = I._key(file)
    friends = [it.get("Name", "") for it in root.iter("Item")
               if it.get("Type", "").startswith("Friended")]

    def walk(node: ET.Element, scope: int) -> int | None:
        for it in node.findall("Item"):
            own = _own_scope(it)
            # A private folder also hides what it holds with a scope of its own.
            s = scope if own is None or own == PUBLIC else own
            url = it.get("URL", "")
            if url and not url.startswith("/<") and I._key(P._resolve(owner, url)) == want:
                return s
            hit = walk(it, s)
            if hit is not None:
                return hit
        return None

    s = walk(root, PUBLIC)
    return None if s is None else (s, friends)


def scope(cls: Path, file: Path) -> int | None:
    """The scope of a member file of a class, None if it is no member."""
    hit = _find(cls, file)
    return hit[0] if hit else None


@lru_cache(maxsize=256)
def _listed(folder: str, _mtime: int) -> tuple[Path, ...]:
    """The classes, then the libraries, directly in a folder."""
    with os.scandir(folder) as entries:
        names = sorted(e.name for e in entries if e.name.lower().endswith((".lvclass", ".lvlib")))
    names.sort(key=lambda n: n.lower().endswith(".lvlib"))
    return tuple(Path(folder, n) for n in names)


def _libraries(folder: Path) -> tuple[Path, ...]:
    """_listed, read again only when the folder has changed: the folders above
    a project can hold many thousand files (a temporary folder), and every
    check of every VI walks through them."""
    try:
        return _listed(str(folder), folder.stat().st_mtime_ns)
    except OSError:
        return ()


def owner(file: Path) -> tuple[Path, int, list[str]] | None:
    """The class or library a file is a member of, its scope there and the
    owner's friends."""
    for d in list(file.parents)[:_LEVELS]:
        for f in _libraries(d):
            if f.is_file() and I._key(f) != I._key(file) and (hit := _find(f, file)):
                return f, hit[0], hit[1]
    return None


def _owners(file: Path) -> list[Path]:
    out: list[Path] = []
    while (o := owner(file)) and o[0] not in out:
        out.append(o[0])
        file = o[0]
    return out


def refusal(file: Path, user: Path) -> str | None:
    """Why the class `user` cannot use file, or None. Also checks the scope of
    the class in its library, and so on upwards."""
    mine = {I._key(user)} | {I._key(o) for o in _owners(user)}
    names = {PureWindowsPath(k).name for k in mine}
    seen: set[str] = set()
    item = file
    while (o := owner(item)) and I._key(o[0]) not in seen:
        own, scope, friends = o
        seen.add(I._key(own))
        if I._key(own) in mine:
            return None
        why = None
        if scope == PRIVATE:
            why = "private"
        elif scope == PROTECTED and own.name.lower() not in I.ancestors(user):
            why = "protected"
        elif scope == COMMUNITY and not names & {f.lower() for f in friends}:
            why = f"community scope without {user.name} as a friend"
        if why:
            return (f"{item.name} is {why} in {own.name}, so {user.name} cannot use it. Test "
                    "through a public VI, or ask the user to change the scope (community with "
                    "the test class as a friend keeps it closed to others)")
        item = own
    return None
