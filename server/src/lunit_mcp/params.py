"""Field edits of Parameters.ctl: input checks and case remapping. No LabVIEW.

LabVIEW (Edit Parameters Field.vi) changes the typedef; this module decides
whether a request is valid before anything is touched, and computes the
cases to write back, mapped by field label. See docs/parameter-tools.md.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .cases import PARAMS, SCENARIO, _ITEM_SEP, is_shape_b

OPS = {"add": 0, "remove": 1, "rename": 2}  # Edit Parameters Field.vi's Operation

INTS = {"I8": (-2**7, 2**7 - 1), "I16": (-2**15, 2**15 - 1), "I32": (-2**31, 2**31 - 1),
        "I64": (-2**63, 2**63 - 1), "U8": (0, 2**8 - 1), "U16": (0, 2**16 - 1),
        "U32": (0, 2**32 - 1), "U64": (0, 2**64 - 1)}
FLOATS = {"DBL", "SGL"}
BASIC = set(INTS) | FLOATS | {"bool", "string", "path"}
TYPES_HELP = ("DBL, SGL, I8, I16, I32, I64, U8, U16, U32, U64, bool, string, path, "
              "enum (with items), a .ctl typedef path, or like:<existing field>")


class Fields:
    """Top-level fields of Parameters.ctl, from Describe Parameters.vi."""

    def __init__(self, fields_text: str) -> None:
        rows = []
        for line in fields_text.replace("\r", "").split("\n"):
            if line.strip():
                path, typ, td, items = (line.split("\t") + ["", "", ""])[:4]
                rows.append((path, typ, td, [x for x in items.split(_ITEM_SEP) if x]))
        heads = [r[0].split(".")[0] for r in rows]
        self.shape_b = set(heads) == {SCENARIO, PARAMS} and any(p.startswith(PARAMS + ".") for p, *_ in rows)
        self.labels: list[str] = []
        self.types: dict[str, str] = {}
        for path, typ, _td, _items in rows:
            if self.shape_b:
                if not path.startswith(PARAMS + "."):
                    continue
                path = path[len(PARAMS) + 1:]
            top = path.split(".")[0]
            top = top[:-2] if top.endswith("[]") else top
            if top not in self.labels:
                self.labels.append(top)
            if path in (top, top + "[]"):
                self.types[top] = typ


def _check_label(label: str) -> None:
    if not label or label != label.strip():
        raise ValueError("a field label must be non-empty, without leading or trailing spaces")
    if any(c in label for c in "\n\r\t\x1f") or "." in label:
        raise ValueError(f"field label {label!r}: no dots, tabs or line breaks")


def argument(type_: str, items: list[str] | None, fields: Fields) -> tuple[str, list[str]]:
    """Edit Parameters Field.vi's Argument and Enum Items for an add."""
    t = type_.strip()
    if t == "enum":
        if not items:
            raise ValueError("type enum needs items, e.g. items=[\"Off\", \"On\"]")
        if len(set(items)) != len(items) or any(not i or "\n" in i or "\r" in i for i in items):
            raise ValueError("enum items must be unique, non-empty and on one line each")
        return "carrier:enum", list(items)
    if items:
        raise ValueError("items are only for type enum")
    if t in BASIC:
        return f"carrier:{t}", []
    if t.lower().startswith("like:"):
        src = t[5:].strip()
        if src not in fields.labels:
            raise ValueError(f"like:{src}: no field {src!r}; fields: {', '.join(fields.labels)}")
        return f"field:{src}", []
    if t.lower().endswith(".ctl"):
        p = Path(t).expanduser()
        if not p.is_file():
            raise ValueError(f"typedef not found: {t}")
        return f"typedef:{p.resolve()}", []
    raise ValueError(f"unknown type {type_!r}; use {TYPES_HELP}")


def check_default(type_: str, items: list[str] | None, value: Any) -> Any:
    """Validate a default against a basic type before anything is changed.
    Typedef and like: defaults are checked by LabVIEW when the cases are
    written."""
    t = type_.strip()
    if t in INTS:
        lo, hi = INTS[t]
        if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
            raise ValueError(f"default for {t} must be an integer in [{lo}, {hi}]")
    elif t in FLOATS:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"default for {t} must be a number (NaN/Infinity allowed)")
        value = float(value)
    elif t == "bool":
        if not isinstance(value, bool):
            raise ValueError("default for bool must be true or false")
    elif t in ("string", "path"):
        if not isinstance(value, str):
            raise ValueError(f"default for {t} must be a string")
    elif t == "enum":
        if value not in (items or []):
            raise ValueError(f"default must be one of the items {items}")
    return value


def zero(type_: str, items: list[str] | None) -> Any:
    t = type_.strip()
    if t in INTS:
        return 0
    if t in FLOATS:
        return 0.0
    if t == "bool":
        return False
    if t in ("string", "path"):
        return ""
    if t == "enum" and items:
        return items[0]
    return None  # typedef / like: LabVIEW's own default, read back after the change


def _params(case: dict[str, Any]) -> dict[str, Any]:
    return case[PARAMS] if is_shape_b(case) else case


def _with(case: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    return {SCENARIO: case[SCENARIO], PARAMS: params} if is_shape_b(case) else params


def add_field(cases: list[dict[str, Any]], label: str, values: list[Any]) -> list[dict[str, Any]]:
    out = []
    for c, v in zip(cases, values, strict=True):
        p = dict(_params(c))
        p[label] = v
        out.append(_with(c, p))
    return out


def remove_field(cases: list[dict[str, Any]], label: str) -> list[dict[str, Any]]:
    return [_with(c, {k: v for k, v in _params(c).items() if k != label}) for c in cases]


def rename_field(cases: list[dict[str, Any]], old: str, new: str) -> list[dict[str, Any]]:
    return [_with(c, {(new if k == old else k): v for k, v in _params(c).items()}) for c in cases]


def check_add(fields: Fields, label: str) -> None:
    _check_label(label)
    if label in fields.labels:
        raise ValueError(f"field {label!r} already exists")
    if label == PARAMS:
        raise ValueError(f"field label {PARAMS!r} is reserved: with Scenario it marks the other "
                         "layout of a test case; use a more specific label")
    if fields.shape_b and label == SCENARIO:
        raise ValueError("Scenario is the name column of this test, not a parameter")


def check_existing(fields: Fields, label: str) -> None:
    if label not in fields.labels:
        raise ValueError(f"no top-level field {label!r}; fields: {', '.join(fields.labels)}"
                         " (nested fields cannot be edited with this tool)")


def check_remove(fields: Fields, label: str) -> None:
    check_existing(fields, label)
    if len(fields.labels) == 1:
        raise ValueError("cannot remove the last field of Parameters.ctl")


def check_rename(fields: Fields, old: str, new: str) -> None:
    check_existing(fields, old)
    check_add(fields, new)


# Parameters.ctl of the add-on's template (shape A). Its Build Parameters.vi
# names each scenario from Input; lunit_create_test adds a Scenario string
# and points Build Parameters.vi at it (docs/create-test.md).
TEMPLATE_FIELDS = "Input\tDouble Float\t\t\nOutput\tDouble Float\t\t\n"
_BAD_NAME = set('\\/:*?"<>|') | {chr(i) for i in range(32)}


def check_class_name(name: str) -> None:
    if not name or name != name.strip() or name.endswith(".") or set(name) & _BAD_NAME:
        raise ValueError(f"class name {name!r}: not a valid file name")
    if name.lower().endswith(".lvclass"):
        raise ValueError("give the class name without .lvclass")


NAME_FIELD = "Scenario"


def name_field(fields: Fields) -> str:
    """The field Build Parameters.vi names each case from: Scenario in a
    class made by lunit_create_test, Input in the plain template."""
    return NAME_FIELD if NAME_FIELD in fields.labels else "Input"


def plan_new_fields(fields: list[dict[str, Any]]) -> tuple[list[tuple[str, str, list[str]]], list[str]]:
    """Edits for a new test from the template: [(label, argument, items)] to
    add after the Scenario string field, and the template fields (Input,
    Output) to remove because they were not listed."""
    f = Fields(TEMPLATE_FIELDS)
    f.labels.append(NAME_FIELD)
    adds, seen = [], set()
    for spec in fields:
        if not isinstance(spec, dict) or set(spec) - {"label", "type", "items"}:
            raise ValueError('each field is {"label": .., "type": .., "items": [..]} (items for enum)')
        label, type_ = spec.get("label", ""), spec.get("type", "")
        if label in seen:
            raise ValueError(f"field {label!r} is listed twice")
        seen.add(label)
        if label == NAME_FIELD:
            raise ValueError("Scenario (the case name) is added to every new test; do not list it")
        if label in ("Input", "Output"):
            if type_ != "DBL" or spec.get("items"):
                raise ValueError(f"{label} is a template field of type DBL; use another label")
            continue
        check_add(f, label)
        arg, items = argument(type_, spec.get("items"), f)
        adds.append((label, arg, items))
        f.labels.append(label)
    removes = [t for t in ("Input", "Output") if fields and t not in seen]
    return adds, removes


def parse_report(text: str) -> list[tuple[str, str, bool]]:
    """Save Changed VIs.vi Report: name TAB action TAB execution state
    (0 = broken) per line -> (name, action, broken)."""
    out = []
    for line in text.replace("\r", "").split("\n"):
        parts = line.split("\t")
        if len(parts) == 3:
            out.append((parts[0], parts[1], parts[2].strip() == "0"))
    return out


def report_lines(report: list[tuple[str, str, bool]]) -> list[str]:
    lines = []
    saved = [n for n, a, _ in report if a == "saved"]
    dirty = [n for n, a, _ in report if a == "unsaved changes"]
    broken = [n for n, _, b in report if b]
    if saved:
        lines.append("saved: " + ", ".join(saved))
    if dirty:
        lines.append("not saved, they have unsaved changes in LabVIEW: " + ", ".join(dirty))
    if broken:
        lines.append("BROKEN, fix by hand (they use the changed field): " + ", ".join(broken))
    return lines
