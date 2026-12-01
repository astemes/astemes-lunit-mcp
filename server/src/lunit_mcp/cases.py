"""Test case reshaping and compact formatting. No LabVIEW here.

Cases come from LabVIEW in the array element's native shape:
- shape A: the Parameters.ctl cluster itself, {"In": 1, ...}
- shape B: {"Scenario": "...", "Parameters": {"In": 1, ...}}

Agents pass cases FLAT: {"Scenario": "x", "In": 1, ...}. `to_native` maps a
flat case onto the shape of the existing cases.
"""

from __future__ import annotations

import json
import math
from typing import Any

SCENARIO, PARAMS = "Scenario", "Parameters"


def loads(text: str) -> list[dict[str, Any]]:
    # JSONtext writes NaN/Infinity bare; Python's json accepts them.
    data = json.loads(text) if text.strip() else []
    if not isinstance(data, list):
        raise ValueError("expected a JSON array of cases")
    return data


def dumps(cases: list[dict[str, Any]]) -> str:
    # repr-based float output round-trips exactly; NaN/Infinity stay bare.
    return json.dumps(cases, ensure_ascii=False, separators=(",", ":"))


def is_shape_b(case: dict[str, Any]) -> bool:
    return set(case) == {SCENARIO, PARAMS} and isinstance(case.get(PARAMS), dict)


def flat(case: dict[str, Any]) -> dict[str, Any]:
    if is_shape_b(case):
        return {SCENARIO: case[SCENARIO], **case[PARAMS]}
    return dict(case)


def to_native(new: dict[str, Any], like: list[dict[str, Any]],
              shape_b: bool | None = None) -> dict[str, Any]:
    """Map a flat (or already native) case onto the shape of `like`, or of
    shape_b when it is known from Parameters.ctl (a shape A test may have a
    Scenario field of its own)."""
    if is_shape_b(new):
        return new
    if shape_b is None:
        shape_b = is_shape_b(like[0]) if like else SCENARIO in new
    if not shape_b:
        return dict(new)
    rest = {k: v for k, v in new.items() if k != SCENARIO}
    return {SCENARIO: new.get(SCENARIO, ""), PARAMS: rest}


def check_names(cases: list[dict[str, Any]]) -> None:
    """Refuse a Scenario with ':'. LUnit splits a test name at ':' and shows
    the rest as a child node in the result tree, which breaks the UI."""
    bad = [label(i, c) for i, c in enumerate(cases)
           if ":" in str(flat(c).get(SCENARIO, ""))]
    if bad:
        raise ValueError("Scenario must not contain ':' (LUnit shows the text after it "
                         "as a child node in the result tree); use ',' or '-'. Cases: "
                         + ", ".join(bad))


def merge(old: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    """Change only the named fields of a native case. Fields are flat."""
    if is_shape_b(old):
        params = dict(old[PARAMS])
        scenario = old[SCENARIO]
        for k, v in fields.items():
            if k == SCENARIO:
                scenario = v
            elif k == PARAMS and isinstance(v, dict):
                params.update(v)
            else:
                if k not in params:
                    raise KeyError(f"no field {k!r}; fields: {', '.join(params)}")
                params[k] = v
        return {SCENARIO: scenario, PARAMS: params}
    out = dict(old)
    for k, v in fields.items():
        if k not in out:
            raise KeyError(f"no field {k!r}; fields: {', '.join(out)}")
        out[k] = v
    return out


def value_text(v: Any) -> str:
    if isinstance(v, float):
        if math.isnan(v):
            return "NaN"
        if math.isinf(v):
            return "Infinity" if v > 0 else "-Infinity"
        return repr(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def params_text(case: dict[str, Any]) -> str:
    f = flat(case)
    f.pop(SCENARIO, None)
    return ", ".join(f"{k}={value_text(v)}" for k, v in f.items())


def case_line(i: int, case: dict[str, Any], name: str | None = None) -> str:
    """`#i "name": k=v, ...`. name is what LUnit shows (from Parameters.vi);
    without it, shape B falls back to the Scenario field."""
    if name is None and is_shape_b(case):
        name = case.get(SCENARIO)
    head = f"#{i} {json.dumps(name, ensure_ascii=False)}" if name is not None else f"#{i}"
    return f"{head}: {params_text(case)}"


def parse_names(text: str) -> list[str]:
    """Scenario Names.vi's Names Text: one name per line."""
    lines = text.replace("\r", "").split("\n")
    return lines[:-1] if lines and lines[-1] == "" else lines


def listing(cases: list[dict[str, Any]], names: list[str] | None) -> list[str]:
    """One line per case, named as LUnit names them, with repeats marked."""
    if names is not None and len(names) != len(cases):
        names = None  # Build Parameters.vi does not map 1:1; do not guess
    first: dict[str, int] = {}
    out = []
    for i, c in enumerate(cases):
        n = names[i] if names is not None else None
        line = case_line(i, c, n)
        if n is not None:
            if n in first:
                line += f"  (same name as #{first[n]})"
            else:
                first[n] = i
        out.append(line)
    return out


def label(i: int, case: dict[str, Any]) -> str:
    if is_shape_b(case):
        return f'#{i} {json.dumps(case[SCENARIO], ensure_ascii=False)}'
    return f"#{i}"


_SHORT = {"Double Float": "DBL", "Single Float": "SGL", "Extended Float": "EXT",
          "String": "string", "Boolean": "bool", "Path": "path", "Timestamp": "timestamp"}
_ITEM_SEP = "\x1f"  # Describe Parameters.vi puts it before every enum item


class _Node:
    def __init__(self) -> None:
        self.type = ""
        self.typedef = ""
        self.items: list[str] = []
        self.kids: dict[str, _Node] = {}
        self.elem: _Node | None = None


def _insert(root: _Node, path: str, typ: str, td: str, items: list[str]) -> None:
    # "Channels[].Ch.Port": "[]" marks an array element; the label right
    # after it is the element's own label, which a case never uses.
    node = root
    parts = path.split(".")
    i = 0
    while i < len(parts):
        part = parts[i]
        arr = part.endswith("[]")
        name = part[:-2] if arr else part
        node = node.kids.setdefault(name, _Node())
        if arr:
            node.type = node.type or "Array"
            node.elem = node.elem or _Node()
            node = node.elem
            i += 1  # skip the element label
            if i >= len(parts):
                break
        i += 1
    node.type, node.typedef, node.items = typ, td, items


def _type_text(n: _Node) -> str:
    if n.elem is not None or n.type == "Array":
        return "array of " + (_type_text(n.elem) if n.elem else "?")
    if n.kids:
        return "{" + ", ".join(f"{k}: {_type_text(c)}" for k, c in n.kids.items()) + "}"
    t = _SHORT.get(n.type, n.type)
    if n.type.startswith("Enum"):
        t = "enum " + json.dumps(n.items, ensure_ascii=False)
    if n.typedef:
        t += f" (typedef {n.typedef})"
    return t


def _lines(prefix: str, n: _Node, out: list[str]) -> None:
    # Clusters outside arrays are flattened with dots; arrays and their
    # elements are shown inline.
    for k, c in n.kids.items():
        name = f"{prefix}{k}"
        if c.kids and c.elem is None and c.type != "Array":
            _lines(name + ".", c, out)
        else:
            out.append(f"{name}: {_type_text(c)}")


def describe(fields_text: str) -> str:
    """Format Describe Parameters.vi output (path TAB type TAB typedef TAB
    items, one line per field, items each preceded by 0x1F) for an agent."""
    root = _Node()
    for line in fields_text.replace("\r", "").split("\n"):
        if not line.strip():
            continue
        path, typ, td, items = (line.split("\t") + ["", "", ""])[:4]
        _insert(root, path, typ, td, [x for x in items.split(_ITEM_SEP) if x])
    shape_b = SCENARIO in root.kids and PARAMS in root.kids and bool(root.kids[PARAMS].kids)
    out = ["shape B: Scenario + Parameters (cases are flat: Scenario and the fields below)"
           if shape_b else
           "shape A: Parameters only; cases are flat (the fields below). Build Parameters.vi "
           "names each case from Scenario when that field exists, else from Input"]
    if shape_b:
        out.append(f"{SCENARIO}: {_type_text(root.kids[SCENARIO])}")
        _lines("", root.kids[PARAMS], out)
    else:
        _lines("", root, out)
    if any("." in ln.split(":", 1)[0] for ln in out[1:]):
        out.append('dotted names are nested clusters: pass {"A": {"b": ...}}')
    return "\n".join(out)
