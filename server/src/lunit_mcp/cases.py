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


def to_native(new: dict[str, Any], like: list[dict[str, Any]]) -> dict[str, Any]:
    """Map a flat (or already native) case onto the shape of `like`."""
    if is_shape_b(new):
        return new
    shape_b = is_shape_b(like[0]) if like else SCENARIO in new
    if not shape_b:
        return dict(new)
    rest = {k: v for k, v in new.items() if k != SCENARIO}
    return {SCENARIO: new.get(SCENARIO, ""), PARAMS: rest}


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


def case_line(i: int, case: dict[str, Any]) -> str:
    name = case.get(SCENARIO) if is_shape_b(case) else None
    head = f"#{i} {json.dumps(name, ensure_ascii=False)}" if name is not None else f"#{i}"
    return f"{head}: {params_text(case)}"


def label(i: int, case: dict[str, Any]) -> str:
    if is_shape_b(case):
        return f'#{i} {json.dumps(case[SCENARIO], ensure_ascii=False)}'
    return f"#{i}"


_SHORT = {"Double Float": "DBL", "Single Float": "SGL", "Extended Float": "EXT",
          "String": "string", "Boolean": "bool", "Path": "path", "Timestamp": "timestamp"}


def describe(fields_text: str) -> str:
    """Format Describe Parameters.vi output (path TAB type TAB typedef TAB
    |items, one per line) for an agent: one line per field, flat names."""
    rows = []
    for line in fields_text.replace("\r", "").split("\n"):
        if not line.strip():
            continue
        path, typ, td, items = (line.split("\t") + ["", "", ""])[:4]
        rows.append((path, typ, td, [i for i in items.split("|") if i]))
    shape_b = any(p == SCENARIO for p, *_ in rows) and \
        any(p.startswith(PARAMS + ".") for p, *_ in rows)
    out = ["shape B: Scenario + Parameters (cases are flat: Scenario and the fields below)"
           if shape_b else "shape A: Parameters only (no Scenario; LUnit names scenarios)"]
    for path, typ, td, items in rows:
        name = path[len(PARAMS) + 1:] if shape_b and path.startswith(PARAMS + ".") else path
        t = _SHORT.get(typ, typ)
        if typ.startswith("Enum"):
            t = "enum {" + ", ".join(items) + "}"
        if td:
            t += f" (typedef {td})"
        out.append(f"{name}: {t}")
    if any("." in (p[len(PARAMS) + 1:] if shape_b and p.startswith(PARAMS + ".") else p)
           for p, *_ in rows):
        out.append("dotted names are nested clusters: pass {\"A\": {\"b\": ...}}")
    return "\n".join(out)
