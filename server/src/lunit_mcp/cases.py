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
import re
import sys
from typing import Any

SCENARIO, PARAMS = "Scenario", "Parameters"
# The system code page: LabVIEW keeps strings as bytes in it.
CODE_PAGE = "mbcs" if sys.platform == "win32" else "cp1252"


def loads(text: str) -> list[dict[str, Any]]:
    # JSONtext writes NaN/Infinity bare; Python's json accepts them.
    data = json.loads(text) if text.strip() else []
    if not isinstance(data, list):
        raise ValueError("expected a JSON array of cases")
    return data


def dumps(cases: list[dict[str, Any]]) -> str:
    # repr-based float output round-trips exactly; NaN/Infinity stay bare.
    text = json.dumps(cases, ensure_ascii=False, separators=(",", ":"))
    # JSONtext reads \u escapes with uppercase hex digits only.
    return re.sub(r"\\(?:u([0-9a-f]{4})|.)",
                  lambda m: "\\u" + m.group(1).upper() if m.group(1) else m.group(0), text)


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


def check_names(cases: list[dict[str, Any]], old: list[dict[str, Any]] | None = None) -> None:
    """Refuse a new Scenario with ':'. LUnit splits a test name at ':' and shows
    the rest as a child node in the result tree, which breaks the UI. A name
    that is already stored (old) is left alone."""
    stored = {str(flat(c).get(SCENARIO, "")) for c in old or []}
    bad = [label(i, c) for i, c in enumerate(cases)
           if ":" in (n := str(flat(c).get(SCENARIO, ""))) and n not in stored]
    if bad:
        raise ValueError("Scenario must not contain ':' (LUnit shows the text after it "
                         "as a child node in the result tree); use ',' or '-'. Cases: "
                         + ", ".join(bad))


def _merge_value(old: Any, new: Any, path: str) -> Any:
    """A nested cluster keeps the fields that new does not name."""
    if not (isinstance(old, dict) and isinstance(new, dict)):
        return new
    out = dict(old)
    for k, v in new.items():
        if k not in old:
            raise KeyError(f"no field {path + k!r}; fields: {', '.join(old)}")
        out[k] = _merge_value(old[k], v, f"{path}{k}.")
    return out


def merge(old: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    """Change only the named fields of a native case. Fields are flat; a
    nested cluster may be given in part."""
    if is_shape_b(old):
        fields = dict(fields)
        scenario = fields.pop(SCENARIO, old[SCENARIO])
        if set(fields) == {PARAMS} and PARAMS not in old[PARAMS]:
            fields = fields[PARAMS]
        return {SCENARIO: scenario, PARAMS: _merge_value(old[PARAMS], fields, "")}
    return _merge_value(old, fields, "")


def same(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> bool:
    """Do two lists hold the same cases? 1 equals 1.0 and NaN equals NaN."""
    def eq(x: Any, y: Any) -> bool:
        if isinstance(x, dict) and isinstance(y, dict):
            return set(x) == set(y) and all(eq(x[k], y[k]) for k in x)
        if isinstance(x, list) and isinstance(y, list):
            return len(x) == len(y) and all(map(eq, x, y))
        if isinstance(x, float) and isinstance(y, float) and math.isnan(x):
            return math.isnan(y)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            return x == y or math.isclose(x, y, rel_tol=1e-6)   # an SGL field rounds
        return x == y
    return eq(a, b)


def _from_hex(v: dict[str, Any], path: str) -> str:
    """Bytes -> the text that LabVIEW stores as those bytes. JSONtext converts
    between UTF-8 and the system's code page, one byte per character."""
    try:
        raw = bytes.fromhex(re.sub(r"\s", "", str(v["hex"])))
    except ValueError:
        raise ValueError(f"{path}: hex needs pairs of hex digits") from None
    out = []
    for b in raw:
        try:
            out.append(bytes([b]).decode(CODE_PAGE))
        except UnicodeDecodeError:
            out.append(chr(b))
    return "".join(out)


def check(cases: list[dict[str, Any]], fields_text: str) -> list[dict[str, Any]]:
    """Compare native cases with Parameters.ctl (Describe Parameters.vi) and
    name every missing or unknown field with its path, before LabVIEW sees
    them. Returns the cases with {"hex": ...} string values as bytes."""
    root = tree(fields_text)
    problems: list[str] = []

    def walk(v: Any, n: Node, path: str) -> Any:
        if n.elem is not None:
            if not isinstance(v, list):
                problems.append(f"{path}: needs a JSON array")
                return v
            return [walk(x, n.elem, f"{path}[{i}]") for i, x in enumerate(v)]
        if n.kids:
            if not isinstance(v, dict):
                problems.append(f"{path or 'case'}: needs an object with {', '.join(n.kids)}")
                return v
            pre = f"{path}." if path else ""
            missing = [pre + k for k in n.kids if k not in v]
            unknown = [pre + k for k in v if k not in n.kids]
            if missing:
                problems.append("missing " + ", ".join(missing))
            if unknown:
                problems.append("unknown " + ", ".join(unknown))
            return {k: walk(x, n.kids[k], pre + k) if k in n.kids else x for k, x in v.items()}
        if n.type == "String" and isinstance(v, dict) and set(v) == {"hex"}:
            return _from_hex(v, path)
        return v

    out, bad = [], []
    for i, case in enumerate(cases):
        problems.clear()
        out.append(walk(case, root, ""))
        if problems:
            bad.append(f"{label(i, case)}: " + "; ".join(problems))
    if bad:
        more = f" (and {len(bad) - 5} more cases)" if len(bad) > 5 else ""
        raise ValueError("cases do not match Parameters.ctl, nothing was written: "
                         + " | ".join(bad[:5]) + more)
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
    if isinstance(v, str) and any(ord(ch) < 32 for ch in v):
        return json.dumps(v, ensure_ascii=False)     # control characters visible
    return str(v)


def params_text(case: dict[str, Any]) -> str:
    f = flat(case)
    f.pop(SCENARIO, None)
    return ", ".join(f"{k}={value_text(v)}" for k, v in f.items())


def case_line(i: int, case: dict[str, Any], name: str | None = None) -> str:
    """`#i "name": k=v, ...`. name is what LUnit shows (from Parameters.vi);
    without it, shape B falls back to the Scenario field."""
    stored = case.get(SCENARIO)
    if name is None and is_shape_b(case):
        name = stored
    more = ""
    if name is not None and isinstance(stored, str) and stored != name:
        more = f" (Scenario {json.dumps(stored, ensure_ascii=False)})"
    head = f"#{i} {json.dumps(name, ensure_ascii=False)}" if name is not None else f"#{i}"
    return f"{head}{more}: {params_text(case)}"


def parse_names(text: str) -> list[str]:
    """Scenario Names.vi's Names Text: one name per line."""
    lines = text.replace("\r", "").split("\n")
    return lines[:-1] if lines and lines[-1] == "" else lines


def element_rows(terminals: str) -> str:
    """The rows Describe Parameters.vi would give, from a Read Terminals.vi
    report of Build Parameters.vi: the fields of the element of its input array."""
    for block in terminals.replace("\r", "").split("\x1e")[1:]:
        head, *rows = block.split("\n")
        cells = head.split("\t")
        if len(cells) < 5 or cells[2] != "in" or len(rows) < 3 or rows[0].split("\t")[1:2] != ["Array"]:
            continue
        prefix = rows[1].split("\t")[0] + "."
        kept = [r[len(prefix):] for r in rows[2:] if r.startswith(prefix)]
        # Describe Parameters.vi has no row for a cluster itself.
        return "".join(f"{r}\n" for r in kept if r.split("\t")[1:2] != ["Cluster"])
    return ""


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


class Node:
    """One element of a LabVIEW type, from a Describe Type.vi row."""

    def __init__(self) -> None:
        self.type = ""
        self.typedef = ""
        self.items: list[str] = []
        self.kids: dict[str, Node] = {}
        self.elem: Node | None = None
        self.elem_label = ""        # an array element's own label


def _insert(root: Node, path: str, typ: str, td: str, items: list[str]) -> None:
    # "Channels[].Ch.Port": "[]" marks an array element; the label right
    # after it is the element's own label, which a case never uses.
    node = root
    parts = path.split(".")
    i = 0
    while i < len(parts):
        part = parts[i]
        arr = part.endswith("[]")
        name = part[:-2] if arr else part
        node = node.kids.setdefault(name, Node())
        if arr:
            node.type = node.type or "Array"
            node.elem = node.elem or Node()
            i += 1  # the element label
            if i < len(parts):
                node.elem_label = parts[i]
            node = node.elem
            if i >= len(parts):
                break
        i += 1
    node.type, node.typedef, node.items = typ, td, items


def _type_text(n: Node) -> str:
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


def _lines(prefix: str, n: Node, out: list[str]) -> None:
    # Clusters outside arrays are flattened with dots; arrays and their
    # elements are shown inline.
    for k, c in n.kids.items():
        name = f"{prefix}{k}"
        if c.kids and c.elem is None and c.type != "Array":
            _lines(name + ".", c, out)
        else:
            out.append(f"{name}: {_type_text(c)}")


def tree(fields_text: str) -> Node:
    root = Node()
    for line in fields_text.replace("\r", "").split("\n"):
        if not line.strip():
            continue
        path, typ, td, items = (line.split("\t") + ["", "", ""])[:4]
        _insert(root, path, typ, td, [x for x in items.split(_ITEM_SEP) if x])
    return root


def describe(fields_text: str) -> str:
    """Format Describe Parameters.vi output (path TAB type TAB typedef TAB
    items, one line per field, items each preceded by 0x1F) for an agent."""
    root = tree(fields_text)
    shape_b = set(root.kids) == {SCENARIO, PARAMS} and bool(root.kids[PARAMS].kids)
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
