"""Compact test method specs -> complete AIXML. No LabVIEW here.

An agent describes a test method as a short JSON spec (the calls in order,
their constant inputs, the one assertion) and gets back the whole AIXML
with terminal names, types, uids and wires filled in. Terminal names and
types come from Read Terminals.vi (command `terminals`), read in the
project's context. The code-generation provider still turns the AIXML into
a VI (docs/codegen-provider.md). See docs/method-spec.md.

Spec (JSON object):

    {"name": "Test Read Voltage Sends Measure Command",
     "description": "VI description: the behaviour and why the value holds",
     "mock": {"class": "<path>/Mock Serial.lvclass",
              "expect": {"vi": "Write.vi", "times": "One", "match": "Identical Inputs",
                         "in": {"write buffer": "MEASURE:VOLTAGE?"}, "args": {}},
              "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
     "steps": [{"vi": "<path>/Create.vi", "in": {"Serial": "@mock"}},
               {"vi": "<path>/Read Voltage.vi"},
               {"vi": "<path>/Destroy.vi"}],
     "assert": {"kind": "verify", "description": "..."}}

Several mocks: "mocks": {"Port": {"class": ..., "when": [...]}, ...} instead
of "mock"; each is passed on as "@Port". Verify checks the one with an
"expect", or the one that "assert": {"mock": "Port"} names.

Values in "in": a JSON literal (typed from the terminal), {"value": v,
"label": "Expected voltage (V)"} for a labelled constant, "@mock" for the
mock, "@<field>" for a field of the parameterized case, "@<n>.<output>"
for an output of step n (0-based), "@<output>" for the latest step output
with that label, {"class": "<path>.lvclass"} for a class's default object.
The same values work for the fields of a cluster and the elements of an
array. Class inputs that are not given take the latest object of the same
class (or a child class) in their chain: the mock's for mock calls, the
code under test's for steps.

"expect_error": true on a step clears its error, so the later steps and the
assertion run.

Assertions: {"kind": "verify"}; {"kind": "equal", "expected": v,
"actual": "@Voltage", "delta": d}; {"kind": "error", "codes": [5003],
"after": n}; {"kind": "contains", "expected": "text", "actual": "@Message"}.
An "expected" of "NaN" on a floating point output checks for NaN, which is
not equal to itself. A code may be a case field. Each takes "description". "error" goes right after step n
(default: the last step that is not Destroy/Close), and the later steps
take their error in from the assertion.

Fixtures: a spec named "Setup" or "Teardown" is the class's override of that
method, which LUnit runs before or after each test method. It has steps, no
mock and no assertion.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any
from collections.abc import Callable

from . import methods as M
from .methods import ERR, OUT, PANE, _a
from .project import FIXTURES

CLASS = "LabVIEW Class Instance"
SIZE = "#size"     # "@Data#size": the number of elements of an array, or bytes of a string
ERR_IN, ERR_OUT = "error in (no error)", "error out"
_IS_ERR = re.compile(r"^error (in|out)", re.I)


@dataclass
class Term:
    idx: int
    out: bool
    rule: int          # 1 required, 2 recommended, 3 optional, 4 dynamic dispatch, 0 unknown
    label: str
    type: str          # AIXML type, or CLASS
    default: str = ""
    items: list[str] = field(default_factory=list)
    kids: list[str] = field(default_factory=list)   # cluster element labels, in order
    elem_kids: bool = False
    node: Any = None       # cases.Node of the type, for selecting elements
    cls: str = ""          # qualified class name ("Lib.lvlib:Motor.lvclass"), "" if unknown


@dataclass
class VI:
    name: str          # as LabVIEW calls it: "Driver.lvclass:Read Voltage.vi"
    terms: list[Term]
    path: str = ""

    @property
    def target(self) -> str:
        return self.name.replace(":", "\\3A")

    def term(self, label: str, out: bool | None = None) -> Term:
        hits = [t for t in self.terms if t.label == label and (out is None or t.out == out)]
        if not hits:
            hits = [t for t in self.terms if t.label.lower() == label.lower()
                    and (out is None or t.out == out)]
        if not hits:
            side = "" if out is None else (" output" if out else " input")
            have = ", ".join(t.label for t in self.terms if out is None or t.out == out)
            raise ValueError(f"{self.name} has no{side} {label!r}; it has: {have}")
        return hits[0]

    def ins(self) -> list[Term]:
        return [t for t in self.terms if not t.out]

    def outs(self) -> list[Term]:
        return [t for t in self.terms if t.out]

    def err_in(self) -> Term | None:
        # Not "error out": a When VI's input of that name is the error the mocked
        # call returns, not the error chain.
        return next((t for t in self.ins() if t.type == ERR
                     and t.label.lower().startswith("error in")), None)

    def err_out(self) -> Term | None:
        return next((t for t in self.outs() if _IS_ERR.match(t.label) and t.type == ERR), None)

    def class_ins(self) -> list[Term]:
        return [t for t in self.ins() if t.type == CLASS]

    def class_outs(self) -> list[Term]:
        return [t for t in self.outs() if t.type == CLASS]


def parse_terminals(report: str) -> VI:
    """Read Terminals.vi report -> VI."""
    text = report.replace("\r", "")
    blocks = text.split("\x1e")
    name = blocks[0].strip()
    terms = []
    for b in blocks[1:]:
        lines = b.split("\n")
        head = lines[0].split("\t")
        if head[0] != "T" or len(head) < 5:
            continue
        rows = "\n".join(lines[1:])
        label = head[4]
        root = M.tree(rows)
        node = root.kids.get(label) or next(iter(root.kids.values()), None)
        t = Term(idx=int(head[1]), out=head[2] == "out", rule=int(head[3] or 0), label=label,
                 type="", cls=head[5].strip(":") if len(head) > 5 else "")
        if node is None or node.type == CLASS:
            t.type = CLASS
        else:
            try:
                t.type, t.default = M._type(node)
            except ValueError:
                t.type = node.type or "unsupported"
            t.items = list(node.items)
            t.kids = list(node.kids)
            t.node = node
        terms.append(t)
    return VI(name, terms)


# --- AIXML literals ---------------------------------------------------------

_esc_str = M.esc_str


_net_label = M.net_label
_case_net = M.case_net


def _split_type(t: str) -> tuple[str, str]:
    """'cluster{double.voltage,...}' -> ('cluster', 'double.voltage,...')."""
    m = re.match(r"^(\w+)\{(.*)\}$", t, re.S)
    return (m.group(1), m.group(2)) if m else (t, "")


def _top_split(s: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        parts.append(cur)
    return parts


def _integer(base: str, v: Any) -> str:
    """A whole number that fits the integer type. Nothing is rounded: a test
    that expects 1.7 of an integer output must not quietly expect 1."""
    try:
        n = int(v)
        whole = not isinstance(v, bool) and (isinstance(v, str) or n == v)
    except (TypeError, ValueError, OverflowError):
        whole = False
    if not whole:
        raise ValueError(f"{v!r} is not a whole number, and the type is {base}")
    bits = int(re.sub(r"\D", "", base))
    lo, hi = (0, 2**bits - 1) if base.startswith("u") else (-2**(bits - 1), 2**(bits - 1) - 1)
    if not lo <= n <= hi:
        raise ValueError(f"{n} does not fit {base} ({lo} to {hi})")
    return str(n)


def _number(base: str, v: Any) -> str:
    try:
        if isinstance(v, bool):
            raise ValueError
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{v!r} is not a number, and the type is {base}") from None
    return repr(f)


def _element(aix_type: str, v: Any) -> str:
    """A literal inside a cluster or array, where a bracket in a text would be
    read as the start or end of another one."""
    text = literal(aix_type, v)
    if _split_type(aix_type)[0] in ("string", "path"):
        text = text.replace("[", "\\5B").replace("]", "\\5D")
    return text


def literal(aix_type: str, v: Any) -> str:
    """A JSON value -> AIXML constant value for the type."""
    base, inner = _split_type(aix_type)
    if base == "cluster":
        kids = [p.rsplit(".", 1) for p in _top_split(inner)]
        if isinstance(v, dict):
            names = [n for _, n in kids]
            missing, unknown = [n for n in names if n not in v], [n for n in v if n not in names]
            if missing or unknown:
                raise ValueError("; ".join(
                    ([f"cluster value lacks {missing}"] if missing else [])
                    + ([f"no field {unknown}; fields: {', '.join(names)}"] if unknown else [])))
            vals = [_element(t, v[n]) for t, n in kids]
        elif isinstance(v, (list, tuple)) and len(v) == len(kids):
            vals = [_element(t, x) for (t, _), x in zip(kids, v, strict=True)]
        else:
            raise ValueError(f"a {aix_type} needs an object with {[n for _, n in kids]}")
        return "[" + ",".join(vals) + "]"
    if base == "array":
        m = re.match(r"^(.*\})\.[^{}]*$", inner)
        et = m.group(1) if m else inner
        if not isinstance(v, (list, tuple)):
            raise ValueError(f"a {aix_type} needs a JSON array")
        vals = [_element(et, x) for x in v]
        if vals == [""]:
            raise ValueError("an array of one empty text cannot be told from an empty array in AIXML; "
                             "read it from a case field")
        return "[" + ",".join(vals) + "]"
    if inner and base in ("uint8", "uint16", "uint32", "int8", "int16", "int32"):
        items = _top_split(inner)
        if isinstance(v, str):
            if v not in items:
                raise ValueError(f"{v!r} is not one of {items}")
            return str(items.index(v))
        n = _integer(base, v)
        if int(n) >= len(items):
            raise ValueError(f"{n} is no item of the enum; items: {items}")
        return n
    if base == "string":
        if isinstance(v, dict) and set(v) == {"hex"}:
            # binary data (a PNG, a waveform): every byte as an AIXML escape
            raw = bytes.fromhex(re.sub(r"\s", "", v["hex"]))
            return "".join(f"\\{b:02X}" for b in raw)
        if _is_match(v):
            raise ValueError(f'{{"{next(iter(v))}": ...}} matches the input of an expected call '
                             "(expect.in); here give the text itself")
        return _esc_str(v if isinstance(v, str) else json.dumps(v))
    if base == "path":
        return _esc_str(str(v))
    if base == "timestamp":
        if v in ("", None):
            return ""
        raise ValueError("a time stamp constant is built from its seconds, not written as text")
    if base == "bool":
        flag = {"true": "true", "false": "false", "1": "true", "0": "false"}.get(str(v).lower())
        if flag is None:
            raise ValueError(f"{v!r} is not true or false")
        return flag
    if base in ("double", "single", "extended"):
        return _number(base, v)
    if re.match(r"^u?int\d+$", base):
        return _integer(base, v)
    raise ValueError(f"no constant for type {aix_type!r}")


_EPOCH = datetime(1904, 1, 1, tzinfo=timezone.utc)


def seconds(v: Any) -> float:
    """A JSON time stamp -> LabVIEW seconds (since 1904-01-01 UTC): a number is
    taken as it is, a string is ISO 8601 with a time zone."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    try:
        t = datetime.fromisoformat(re.sub(r"[zZ]$", "+00:00", str(v)))
    except ValueError:
        t = None
    if t is None or t.tzinfo is None:
        raise ValueError(f"time stamp {v!r}: give ISO 8601 with a time zone "
                         '("2026-01-31T12:00:00Z") or LabVIEW seconds')
    return (t - _EPOCH).total_seconds()


def _is_ref(v: Any) -> bool:
    return isinstance(v, str) and len(v) > 1 and v.startswith("@")


def _is_class(v: Any) -> bool:
    return isinstance(v, dict) and set(v) == {"class"}


def _typedefs(node: Any) -> tuple:
    """The typedef names in a type, in order: two types with the same layout
    but other typedefs are not equal to a malleable Pass If Equal."""
    if node is None:
        return ()
    kids = [k for c in node.kids.values() for k in _typedefs(c)]
    return ((node.typedef,) if node.typedef else ()) + tuple(kids) + _typedefs(node.elem)


# --- JSON request bodies ----------------------------------------------------
# LMock's Matching String Inputs compares every string input with LabVIEW's
# Match Pattern (expected = pattern), other inputs with Equal. A JSON body is
# then matched by content: any whitespace, and numbers in any decimal form.

_MP_SPECIAL = set(r".?\^[]+*$")
_WS = "[ \t\r\n]*"


PASS_IF = "Test Case.lvclass\\3APass If.vi"
FLOATS = {"single", "double", "extended"}
KINDS = {*M.ASSERTIONS, "contains"}


def _is_nan(v: Any) -> bool:
    """NaN as a number, or as text: JSON has no NaN."""
    if isinstance(v, dict) and "value" in v:
        v = v["value"]
    return v == "NaN" or isinstance(v, float) and v != v


def _is_json(v: Any) -> bool:
    return isinstance(v, dict) and set(v) == {"json"}


MATCH_KEYS = {"json", "contains", "exact"}   # how an expected string input is matched


def _is_match(v: Any) -> bool:
    return isinstance(v, dict) and len(v) == 1 and set(v) <= MATCH_KEYS


def _mp_escape(s: str) -> str:
    return "".join("\\" + c if c in _MP_SPECIAL else c for c in s)


# Text that follows a number in a pattern: "2" also matches "2.0" and "2.000".
NUM_TAIL = r"\.?0*"


def json_pieces(v: Any, field: Callable[[str], bool] | None = None) -> list[Any]:
    """The Match Pattern of the JSON text of v as pieces: pattern text, or
    ("json", name) where a case field's value goes in at run time. field(s)
    says whether the string s ("@Voltage") is a case field."""
    out: list[Any] = []

    def put(x: Any) -> None:
        if isinstance(x, str) and out and isinstance(out[-1], str):
            out[-1] += x
        else:
            out.append(x)

    def p(x: Any) -> None:
        if isinstance(x, dict):
            put("{" + _WS)
            for i, (k, val) in enumerate(x.items()):
                if i:
                    put(_WS + "," + _WS)
                put(_mp_escape(json.dumps(str(k))) + _WS + ":" + _WS)
                p(val)
            put(_WS + "}")
        elif isinstance(x, list):
            put(r"\[" + _WS)
            for i, e in enumerate(x):
                if i:
                    put(_WS + "," + _WS)
                p(e)
            put(_WS + r"\]")
        elif isinstance(x, bool) or x is None:
            put(json.dumps(x))
        elif isinstance(x, (int, float)):
            txt = repr(float(x)) if isinstance(x, float) else str(x)
            if "e" in txt or "inf" in txt or "nan" in txt:
                raise ValueError(f"json: number {x!r} cannot be matched; use a plain value")
            whole, _, frac = txt.partition(".")
            frac = frac.rstrip("0")
            put(_mp_escape(whole) + (r"\." + frac + "0*" if frac else NUM_TAIL))
        elif isinstance(x, str) and field and field(x):
            out.append(("json", x[1:]))
        else:
            put(_mp_escape(json.dumps(x, ensure_ascii=False)))

    put("^" + _WS)
    p(v["json"] if _is_json(v) else v)
    put(_WS + "$")
    return out


def json_pattern(v: Any) -> str:
    """A Match Pattern that matches the JSON text of v, however it is spaced."""
    return "".join(json_pieces(v))


# --- the builder ------------------------------------------------------------

# Every key a part of a spec may have. An unknown key is refused: a misspelled
# "in" would otherwise give a test that checks something else.
_KEYS = {
    "spec": {"name", "description", "mock", "mocks", "steps", "assert"},
    "mock": {"class", "in", "expect", "when"},
    "expect": {"vi", "times", "match", "in", "args"},
    "when": {"vi", "in"},
    "step": {"vi", "in", "expect_error"},
    "assert": {"kind", "description", "actual", "expected", "delta", "codes", "after", "mock"},
}


def fixture(name: Any) -> bool:
    """Is this the name of a class's Setup or Teardown? The spelling counts: the
    override has the file name of the parent's method."""
    return str(name or "").strip().removesuffix(".vi") + ".vi" in FIXTURES


def _check_part(part: Any, kind: str, where: str) -> None:
    if not isinstance(part, dict):
        raise ValueError(f"{where}: needs an object, not {part!r}")
    if unknown := [k for k in part if k not in _KEYS[kind]]:
        raise ValueError(f"{where}: unknown {', '.join(map(repr, unknown))}; "
                         f"it takes {', '.join(sorted(_KEYS[kind]))}")
    if "vi" in _KEYS[kind] and not (isinstance(part.get("vi"), str) and part["vi"]):
        raise ValueError(f'{where}: needs "vi"')
    for k in ("in", "args"):
        if k in _KEYS[kind] and not isinstance(part.get(k) or {}, dict):
            raise ValueError(f'{where}: "{k}" needs an object {{"<input label>": value}}')


def _check_list(part: Any, kind: str, where: str) -> None:
    if not isinstance(part, list):
        raise ValueError(f"{where}: needs a list")
    for i, x in enumerate(part):
        _check_part(x, kind, f"{where}[{i}]")


def check_shape(spec: Any) -> None:
    """Refuse a spec with unknown keys or parts of the wrong kind."""
    _check_part(spec, "spec", "spec")
    if fixture(spec.get("name")) and (bad := [k for k in ("mock", "mocks", "assert") if spec.get(k)]):
        raise ValueError(f"{spec['name']} takes steps only, no {' or '.join(bad)}: a mock or an "
                         "assertion belongs in the test method")
    if spec.get("mock") and spec.get("mocks"):
        raise ValueError('give "mock" or "mocks", not both')
    mocks = spec.get("mocks") or {}
    if not isinstance(mocks, dict):
        raise ValueError('mocks: needs an object {"<name>": {"class": ...}}')
    named = [("mock", spec["mock"])] if spec.get("mock") else [
        (f"mocks.{k}", v) for k, v in mocks.items()]
    for where, mock in named:
        _check_part(mock, "mock", where)
        if mock.get("expect"):
            _check_part(mock["expect"], "expect", f"{where}.expect")
        _check_list(mock.get("when") or [], "when", f"{where}.when")
    steps = spec.get("steps")
    if not steps:
        raise ValueError("steps: at least one call of the code under test")
    _check_list(steps, "step", "steps")
    _check_part(spec.get("assert") or {}, "assert", "assert")
    after = (spec.get("assert") or {}).get("after")
    if after is not None and (type(after) is not int or not 0 <= after < len(steps)):
        raise ValueError(f"assert.after: {after!r} is no step; the steps are 0 to {len(steps) - 1}")

_PATH = re.compile(r"\.|\[\d+\]")     # what may follow an output label: ".field" or "[2]"


def _blank(node: Any) -> Any:
    """The JSON value of a type's default, for a field that is wired over."""
    if node.elem is not None:
        return []
    if node.kids:
        return {k: _blank(c) for k, c in node.kids.items()}
    return "" if node.type in ("String", "Path", "Timestamp") else 0


class Builder:
    def __init__(self, read: Callable[[str], VI], fields_text: str | None, vilib: Path,
                 is_a: Callable[[str, str], bool] | None = None):
        """is_a(child, parent): does the class child inherit from parent (class
        file names)? Without it only the same class counts."""
        self.is_a = is_a or (lambda child, parent: False)
        self.read = read
        self.fields_text = fields_text
        self.vilib = vilib
        self.lines: list[str] = []
        self.uid = 1000
        self.loaded: list[str] = []      # VI paths the provider must have loaded
        self.case_fields: set[str] = set()
        self.cleared: set[str] = set()   # error nets right after a Clear Errors

    def _new(self) -> int:
        self.uid += 10
        return self.uid

    def _vi(self, path: str) -> VI:
        vi = self.read(path)
        if path not in self.loaded:
            self.loaded.append(path)
        return vi

    # value -> net
    def _value(self, v: Any, term: Term, ctx: dict) -> str:
        label = term.label
        if isinstance(v, dict) and set(v) == {"net"}:
            return v["net"]
        if isinstance(v, dict) and "value" in v:
            label, v = v.get("label") or label, v["value"]
        if isinstance(v, str) and v.startswith("@"):
            ref = v[1:]
            if ref.endswith(SIZE):
                base = self._value("@" + ref[:-len(SIZE)], term, ctx)
                bt = ctx["types"].get(base)
                if bt is None:
                    raise ValueError(f"@{ref}: {SIZE} counts a step output (an array or a "
                                     "string), not a case field")
                return self._size(base, bt, ref, ctx)
            if ref in ctx["mocks"]:
                return ctx["mocks"][ref]
            if ref == "mock":
                raise ValueError("@mock used but the spec has no mock"
                                 + (f"; its mocks: {', '.join('@' + m for m in ctx['mocks'])}"
                                    if ctx["mocks"] else ""))
            m = re.match(r"^(\d+)\.(.+)$", ref)
            if m:
                return self._output(ref, m.group(2), ctx, int(m.group(1)))
            net = self._output(ref, ref, ctx, None)
            if net is not None:
                return net
            if self.fields_text is not None:
                self.case_fields.add(ref)
                return _case_net(ref)
            raise ValueError(f"@{ref}: no step output with that label, and the class is "
                             "not parameterized")
        if _is_class(v):
            return self._object(label, v["class"], term, ctx)
        if term.type == CLASS:
            raise ValueError(f"{label}: a class input takes a wire (@mock or @<output>) or "
                             '{"class": "<path>.lvclass"} for the default object, not a constant')
        if term.node is not None and self._composed(v, term.node):
            return self._compose(v, term.node, label, ctx)
        if term.type == "timestamp" and v not in ("", None):
            return self._timestamp(label, v)
        uid = self._new()
        self.lines.append(f'  <Constant _name="{_a(label)}" outputs="value:{uid}.value" '
                          f'type="{_a(term.type)}" uid="{uid}" uid_parent="root" '
                          f'value="{_a(literal(term.type, v))}"/>')
        return f"{uid}.value"

    def _output(self, ref: str, path: str, ctx: dict, step: int | None) -> str | None:
        """The net of a step output, or of an element of it ("Out.field",
        "Out[2]"). step None: the latest step that has it. The longest output
        label that fits wins, so a label may itself hold a dot or a bracket."""
        hits = [(len(lab), i, lab, net) for (i, lab), net in ctx["outs"].items()
                if (step is None or i == step)
                and (path == lab or path.startswith(lab) and _PATH.match(path[len(lab):]))]
        if not hits:
            if step is None:
                return None
            raise ValueError(f"@{ref}: step {step} has no output {path!r} (yet)")
        n, _, _, net = max(hits)
        return self._select(net, ctx["types"][net], path[n:], ctx) if path[n:] else net

    def _object(self, label: str, path: str, term: Term, ctx: dict) -> str:
        """The default object of a class: a class constant."""
        p = Path(path)
        if p.suffix.lower() != ".lvclass" or not PureWindowsPath(path).is_absolute() or not self.is_file(p):
            raise ValueError(f'{label}: {{"class": ...}} needs the full path of a .lvclass file, '
                             f"got {path!r}")
        if term.type != CLASS:
            raise ValueError(f"{label} is {term.type or 'not a class'}, not a class")
        if term.cls and not self._fits(p.name, term.cls):
            raise ValueError(f"{label} is a {term.cls}; {p.name} is not that class or a child of it")
        uid = self._new()
        self.lines.append(f'  <Constant _name="{_a(label)}" outputs="value:{uid}.value" '
                          f'type="ref{{UDClassInst}}" class="{_a(_net_label(str(p)))}" '
                          f'uid="{uid}" uid_parent="root" value=""/>')
        net = f"{uid}.value"
        ctx["cls"][net] = p.name
        ctx["types"].setdefault(net, Term(0, True, 2, label, CLASS, cls=p.name))
        return net

    @staticmethod
    def is_file(p: Path) -> bool:
        return p.is_file()

    def _timestamp(self, label: str, v: Any) -> str:
        """A time stamp from its seconds: some code generators drop the value
        of a time stamp constant."""
        n = self._const(f"{label} (seconds since 1904-01-01 UTC)", "double", repr(seconds(v)))
        uid = self._new()
        self.lines.append(f'  <Node _name="To Time Stamp" inputs="number:{n}" '
                          f'outputs="Time Stamp:{uid}.v" uid="{uid}" uid_parent="root"/>')
        return f"{uid}.v"

    def _composed(self, v: Any, node: Any) -> bool:
        """Does the value of a cluster or array need nodes: a wire, an object or
        a time stamp somewhere inside?"""
        if _is_ref(v) or _is_class(v):
            return True
        if node.type == "Timestamp":
            return v not in ("", None)
        if node.elem is not None:
            return isinstance(v, (list, tuple)) and any(self._composed(x, node.elem) for x in v)
        if node.kids:
            if isinstance(v, dict):
                return any(self._composed(v[k], c) for k, c in node.kids.items() if k in v)
            if isinstance(v, (list, tuple)) and len(v) == len(node.kids):
                return any(self._composed(x, c) for x, c in zip(v, node.kids.values(), strict=True))
        return False

    def _compose(self, v: Any, node: Any, label: str, ctx: dict) -> str:
        """A cluster or array with wires in it. A cluster is a constant with the
        wired fields bundled in by name; with a class inside there is no such
        constant, so every field is bundled. An array is built from its elements."""
        term = Term(0, False, 2, label, "", node=node)
        try:
            term.type, term.default = M._type(node)
        except ValueError:
            term.type = CLASS if node.type == CLASS else ""
        term.items = list(node.items)
        if _is_ref(v) or _is_class(v) or not self._composed(v, node) or not (
                node.kids or node.elem is not None):
            if not term.type:
                raise ValueError(f"{label}: no constant for type {node.type!r}; wire it "
                                 '("@<output>") or give each field')
            term.node = None
            return self._value(v, term, ctx)
        if node.elem is not None:
            nets = [self._compose(x, node.elem, f"{label} {i}", ctx) for i, x in enumerate(v)]
            uid = self._new()
            self.lines.append(f'  <Node _name="Build Array" inputs="'
                              f'{",".join(f"element:{n}" for n in nets)}" '
                              f'outputs="appended array:{uid}.v" uid="{uid}" uid_parent="root"/>')
            return f"{uid}.v"
        if not isinstance(v, dict):
            v = dict(zip(node.kids, v, strict=True))
        missing, unknown = [k for k in node.kids if k not in v], [k for k in v if k not in node.kids]
        if missing or unknown:
            raise ValueError(f"{label}: " + "; ".join(
                ([f"cluster value lacks {missing}"] if missing else [])
                + ([f"no field {unknown}; fields: {', '.join(node.kids)}"] if unknown else [])))
        wired = [k for k in node.kids if self._composed(v[k], node.kids[k])]
        if term.type:
            base = {k: (_blank(c) if k in wired else v[k]) for k, c in node.kids.items()}
            cuid = self._const(label, term.type, literal(term.type, base))
            nets = [(k, self._compose(v[k], node.kids[k], k, ctx)) for k in wired]
            uid = self._new()
            ins = ",".join(f"{_net_label(k)}:{n}" for k, n in nets)
            self.lines.append(f'  <Node _name="Bundle By Name" fields="'
                              f'{_a(",".join(_net_label(k) for k in wired))}" '
                              f'inputs="{_a(ins)},input cluster:{cuid}" '
                              f'outputs="output cluster:{uid}.v" uid="{uid}" uid_parent="root"/>')
            return f"{uid}.v"
        nets = [(k, self._compose(v[k], c, k, ctx)) for k, c in node.kids.items()]
        uid = self._new()
        ins = ",".join(f"element:{n}" for _, n in nets)
        self.lines.append(f'  <Node _name="Bundle" inputs="{ins}" '
                          f'outputs="output cluster:{uid}.v" uid="{uid}" uid_parent="root"/>')
        return f"{uid}.v"

    def _clear(self, err: str | None) -> str | None:
        """Drop an expected error but keep the order: Clear Errors on the wire."""
        if not err or err in self.cleared:
            return err
        uid = self._new()
        self.cleared.add(f"{uid}.e")
        self.lines.append(f'  <Call target="Clear Errors.vi" inputs="error in (no error):{err}" '
                          f'outputs="error out:{uid}.e" uid="{uid}" uid_parent="root"/>')
        return f"{uid}.e"

    def _fits(self, have: str, want: str) -> bool:
        """Can an object of class have be wired to a terminal of class want?"""
        h, w = have.split(":")[-1].lower(), want.split(":")[-1].lower()
        return h == w or w == "labview object" or self.is_a(h, w)

    def _chained(self, t: Term, vi: VI, chain: str, ctx: dict) -> str | None:
        """The object an unnamed class input takes: the latest of its chain
        whose class fits. When a class is unknown the latest one, as long as
        the VI has only one class input to fill."""
        nets = ctx["chain"].get(chain) or []
        if not nets:
            return None
        if t.cls and all(ctx["cls"].get(n) for n in nets):
            same = t.cls.split(":")[-1].lower()
            fit = [n for n in nets if ctx["cls"][n].split(":")[-1].lower() == same]
            fit = fit or [n for n in nets if self._fits(ctx["cls"][n], t.cls)]
            return fit[-1] if fit else None
        return nets[-1]

    def _size(self, net: str, t: Term, ref: str, ctx: dict) -> str:
        """The number of elements of an array, or of bytes of a string."""
        uid = self._new()
        if t.type.startswith("array"):
            self.lines.append(f'  <Node _name="Array Size" inputs="array:{net}" '
                              f'outputs="size(s):{uid}.v" uid="{uid}" uid_parent="root"/>')
        elif t.type == "string":
            self.lines.append(f'  <Node _name="String Length" inputs="string:{net}" '
                              f'outputs="length:{uid}.v" uid="{uid}" uid_parent="root"/>')
        else:
            raise ValueError(f"@{ref}: {t.label} is {t.type}; {SIZE} counts an array or a string")
        out = f"{uid}.v"
        ctx["types"][out] = Term(0, True, 2, f"{t.label} size", "int32")
        return out

    # --- patterns for Matching String Inputs --------------------------------

    def _field_type(self, name: str) -> str:
        if self.fields_text is None:
            raise ValueError(f"@{name}: no case fields, the class is not parameterized")
        known = M.parameters(self.fields_text).kids
        if name not in known:
            raise ValueError(f"@{name}: not a field of the case; fields: {', '.join(sorted(known))}")
        self.case_fields.add(name)
        return known[name].type

    def _is_field(self, s: str) -> bool:
        # In a parameterized class every "@name" string in a JSON body is a case field.
        return self.fields_text is not None and s.startswith("@") and len(s) > 1

    def _const(self, label: str, typ: str, value: str) -> str:
        uid = self._new()
        self.lines.append(f'  <Constant _name="{_a(label)}" outputs="value:{uid}.value" '
                          f'type="{typ}" uid="{uid}" uid_parent="root" value="{_a(value)}"/>')
        return f"{uid}.value"

    def _mp_escape_net(self, net: str) -> str:
        """Match Pattern escape of a string at run time: a backslash before each
        special character, the backslash itself first."""
        yes = self._const("replace all?", "bool", "true")
        for ch in "\\" + "".join(sorted(_MP_SPECIAL - {"\\"})):
            uid = self._new()
            find = self._const("special character", "string", _esc_str(ch))
            repl = self._const("escaped", "string", _esc_str("\\" + ch))
            self.lines.append(f'  <Node _name="Search and Replace String" inputs="input string:'
                              f'{net},search string:{find},replace string:{repl},replace all?:'
                              f'{yes}" outputs="result string:{uid}.r" uid="{uid}" '
                              'uid_parent="root"/>')
            net = f"{uid}.r"
        return net

    def _field_pattern(self, name: str, json_text: bool) -> str:
        """Net of the pattern text of case field name: its value, escaped. In a
        JSON body a string goes in quotes and a number also matches 2.0 for 2."""
        typ = self._field_type(name)
        net = _case_net(name)
        if typ == "String":
            esc = self._mp_escape_net(net)
            if not json_text:
                return esc
            q = self._const("quote", "string", '"')
            return self._concat([q, esc, q])
        if not json_text:
            raise ValueError(f"@{name}: a {typ} field is matched as text only inside a JSON body")
        if typ == "Boolean":
            uid = self._new()
            t = self._const("true", "string", "true")
            f = self._const("false", "string", "false")
            self.lines.append(f'  <Node _name="Select" inputs="t:{t},s:{net},f:{f}" '
                              f'outputs="s? t\\3Af:{uid}.v" uid="{uid}" uid_parent="root"/>')
            return f"{uid}.v"
        if typ in ("Double Float", "Single Float", "Extended Float") or re.match(r"^[IU]\d+$", typ):
            # %.; a point as decimal separator, %# no trailing zeros
            fmt = "%d" if typ[0] in "IU" else "%.;%#.12f"
            uid = self._new()
            fc = self._const("format string", "string", _esc_str(fmt))
            self.lines.append(f'  <Node _name="Format Into String" inputs="input 1:{net},'
                              f'format string:{fc}" outputs="resulting string:{uid}.s" '
                              f'uid="{uid}" uid_parent="root"/>')
            esc = self._mp_escape_net(f"{uid}.s")
            tail = self._const("trailing zeros", "string", _esc_str(NUM_TAIL))
            return self._concat([esc, tail])
        raise ValueError(f"@{name}: a {typ} field cannot be matched as a pattern; use a "
                         "String, Boolean or number field")

    def _concat(self, nets: list[str]) -> str:
        uid = self._new()
        ins = ",".join(f"string:{n}" for n in nets)
        self.lines.append(f'  <Node _name="Concatenate Strings" inputs="{ins}" '
                          f'outputs="concatenated string:{uid}.c" uid="{uid}" uid_parent="root"/>')
        return f"{uid}.c"

    def _pattern(self, pieces: list[Any], label: str) -> Any:
        """A spec value for the pattern: a constant when it has no case field,
        else the net of the pattern built at run time."""
        if all(isinstance(x, str) for x in pieces):
            return {"value": "".join(pieces), "label": label}
        nets = [self._const(label, "string", _esc_str(x)) if isinstance(x, str)
                else self._field_pattern(x[1], x[0] == "json") for x in pieces]
        return {"net": self._concat(nets)}

    def _as_patterns(self, vi: VI, given: dict) -> dict:
        """Inputs of an expected call under Matching String Inputs: {"json": v} by
        content, {"contains": s} anywhere in the text, {"exact": s} and a plain
        string as the whole text (case fields escaped at run time)."""
        out = {}
        for label, v in given.items():
            t = vi.term(label, out=False)
            how = next(iter(v)) if _is_match(v) else None
            if how and t.type != "string":
                raise ValueError(f'{vi.name}: {label!r} is {t.type}, {{"{how}": ...}} needs a string')
            if how == "json":
                out[label] = self._pattern(json_pieces(v, self._is_field), f"{label} (JSON pattern)")
            elif t.type == "string":
                val, lab = (v["value"], v.get("label")) if isinstance(v, dict) and "value" in v else (v, None)
                val = v[how] if how else val
                if not isinstance(val, str):
                    raise ValueError(f"{vi.name}: {label!r} needs text, not {val!r}")
                piece = ("text", val[1:]) if _is_ref(val) else _mp_escape(val)
                if how == "contains":
                    if not val:
                        raise ValueError(f"{vi.name}: {label!r}: an empty contains matches every call")
                    pieces, lab = [piece], lab or f"{label} (contains)"
                elif isinstance(piece, str):
                    pieces = ["^" + piece + "$"]
                else:
                    pieces = ["^", piece, "$"]
                out[label] = self._pattern(pieces, lab or f"{label} (exact pattern)")
            else:
                out[label] = v
        return out

    def _select(self, net: str, term: Term, path: str, ctx: dict) -> str:
        """An element of a cluster or array output: ".field", "[i]", chained."""
        node, where, rest = term.node, term.label, path
        while rest:
            if node is None:
                raise ValueError(f"@{term.label}{path}: {where} has no elements")
            m = re.match(r"\[(\d+)\]", rest)
            idx, name = (m.group(1) if m else ""), ""
            if m:
                rest = rest[m.end():]
            elif rest.startswith("."):
                # A label may hold dots and brackets ("Z [mm]"): the longest one that fits.
                fit = [k for k in node.kids if rest[1:].startswith(k)
                       and (len(rest) == len(k) + 1 or _PATH.match(rest[len(k) + 1:]))]
                name = max(fit, key=len) if fit else re.split(r"\.|\[\d+\]", rest[1:])[0]
                rest = rest[len(name) + 1:]
            if not m and not name:
                raise ValueError(f"@{term.label}{path}: expected .<field> or [<index>] at {rest!r}")
            uid = self._new()
            if name:
                if name not in node.kids:
                    raise ValueError(f"@{term.label}{path}: {where} has no field {name!r}; "
                                     f"fields: {', '.join(node.kids)}")
                nl = _a(_net_label(name))
                self.lines.append(f'  <Node _name="Unbundle By Name" fields="{nl}" '
                                  f'inputs="input cluster:{net}" outputs="{nl}:{uid}.v" '
                                  f'uid="{uid}" uid_parent="root"/>')
                node, where = node.kids[name], f"{where}.{name}"
            else:
                if node.elem is None:
                    raise ValueError(f"@{term.label}{path}: {where} is not an array")
                iuid = self._new()
                self.lines.append(f'  <Constant _name="Index" outputs="value:{iuid}.value" '
                                  f'type="int32" uid="{iuid}" uid_parent="root" value="{idx}"/>')
                self.lines.append(f'  <Node _name="Index Array" inputs="array:{net},index:'
                                  f'{iuid}.value" outputs="element:{uid}.v" uid="{uid}" '
                                  'uid_parent="root"/>')
                node, where = node.elem, f"{where}[{idx}]"
            net = f"{uid}.v"
        t = Term(0, True, 2, where.split(".")[-1].split("[")[0], "", node=node)
        try:
            t.type, t.default = M._type(node)
        except ValueError as e:
            raise ValueError(f"@{term.label}{path}: {e}") from None
        t.items = list(node.items)
        ctx["types"][net] = t
        return net

    def _note_object(self, chain: str, net: str, cls: str, ctx: dict) -> None:
        ctx["chain"].setdefault(chain, []).append(net)
        ctx["cls"][net] = cls

    def _call(self, vi: VI, given: dict, ctx: dict, chain: str, err: str | None,
              extra_in: dict | None = None, instance: str = "", target: str = "",
              step: int | None = None, fill: bool = False) -> tuple[int, str | None]:
        """Place a Call. Returns (uid, error-out net). fill: a required input
        that is not given gets its type's empty value."""
        uid = self._new()
        ins, outs = [], []
        given = dict(given or {})
        dispatch = ""      # class of the object on the dynamic dispatch input
        for t in vi.ins():
            lab = _net_label(t.label)
            if t.label in given:
                net = self._value(given.pop(t.label), t, ctx)
            elif extra_in and t.label in extra_in:
                net = extra_in[t.label]
            elif t.type == CLASS and (net := self._chained(t, vi, chain, ctx)):
                pass
            elif t is vi.err_in() and err:
                net = err
            elif t.rule == 1 and t.type != CLASS and fill:
                net = self._const(t.label, _a(t.type), t.default)
            elif t.rule == 1 and t.type != CLASS:
                raise ValueError(f"{vi.name}: required input {t.label!r} is not given")
            elif t.type == CLASS and t.cls and t.rule in (1, 4):
                raise ValueError(
                    f"{vi.name}: class input {t.label!r} ({t.cls}) is not "
                    "given and no earlier call makes an object that fits it; give "
                    '"@<output>", or {"class": "<path>.lvclass"} for the default object')
            else:
                net = ""
            if net or t.rule != 0:
                ins.append(f"{lab}:{net}")
            if net and t.type == CLASS and t.rule == 4:
                dispatch = ctx["cls"].get(net, "")
        if given:
            raise ValueError(f"{vi.name} has no input {', '.join(map(repr, given))}; "
                             f"inputs: {', '.join(t.label for t in vi.ins())}")
        err_net = err
        for t in vi.outs():
            net = f"{uid}.o{t.idx}"
            outs.append(f"{_net_label(t.label)}:{net}")
            if t.type == CLASS:
                # A dynamic dispatch output has the class of the dispatched object.
                kind = dispatch if t.rule == 4 and dispatch else t.cls
                if chain.startswith("mock:"):
                    kind = ctx["mock_cls"][chain] if vi.name.lower().startswith("lmock") else kind
                self._note_object(chain, net, kind, ctx)
            elif t is vi.err_out():
                err_net = net
            if step is not None:
                ctx["outs"][(step, t.label)] = net
                ctx["types"][net] = t
        inst = f' instance="{_a(instance)}" adapt="true"' if instance else ""
        # An empty inputs="" makes some converters fail with error 1.
        wires = "".join(f'{k}="{_a(",".join(v))}" ' for k, v in (("inputs", ins), ("outputs", outs)) if v)
        self.lines.append(f'  <Call target="{_a(target or vi.target)}"{inst} '
                          f'{wires}uid="{uid}" uid_parent="root"/>')
        return uid, err_net

    def _assertion(self, a: dict, ctx: dict, err: str | None) -> str:
        kind = a.get("kind", "equal")
        if kind not in KINDS:
            raise ValueError(f"assert kind must be one of {sorted(KINDS)}")
        desc = a.get("description", "").strip()
        if not desc:
            raise ValueError("assert needs a description: what is checked, the expected value "
                             "and its source (it is printed in the run report)")
        target = PASS_IF if kind == "contains" else M.ASSERTIONS[kind][0]
        self.lines.append(f'  <Constant _name="Description" outputs="value:4120.value" '
                          f'type="string" uid="4120" uid_parent="root" value="{_a(_esc_str(desc))}"/>')
        ins = ["LUnit Test Case In:4100.value", "Description:4120.value"]
        if kind == "verify":
            ins.append(f"Mock:{ctx['mocks'][self._verified(a, ctx)]}")
        elif kind in ("equal", "contains"):
            actual = a.get("actual")
            if not (isinstance(actual, str) and actual.startswith("@")):
                raise ValueError(f'{kind} needs "actual": "@<output label>" (or "@<step>.<label>")')
            anet = self._value(actual, Term(0, False, 2, "Actual", "string"), ctx)
            at = ctx["types"].get(anet)
            if at is None:
                raise ValueError("actual must be an output of a step, not a case field")
            exp = a.get("expected")
            if exp is None:
                raise ValueError(f'{kind} needs "expected"')
            if kind == "contains":
                return self._pass_if(ins, err, self._contains(anet, at, exp, ctx), anet)
            if at.type in FLOATS and _is_nan(exp):
                return self._pass_if(ins, err, self._node(
                    "Not A Number/Path/Refnum?", f"number/path/refnum:{anet}", "NaN/Path/Refnum?"))
            et = Term(0, False, 2, f"Expected {at.label}", at.type, items=at.items, node=at.node)
            enet = self._value(exp, et, ctx)
            if at.type == CLASS:
                anet, err = self._as_class(anet, enet, at, ctx, err)
            else:
                enet = self._as_typedef(enet, anet, at, exp, ctx)
            ins += [f"Actual:{anet}", f"Expected:{enet}"]
            if "delta" in a:
                ins.append(f"Delta:{self._value(a['delta'], Term(0, False, 2, 'Tolerance', 'double'), ctx)}")
        else:  # error
            codes = a.get("codes")
            if not codes:
                raise ValueError('error needs "codes": [the spec\'s error code(s)]')
            ins.append(f"Assert error:{ctx['assert_err']}")
            if any(_is_ref(c) for c in codes):
                one = Term(0, False, 2, "Expected error code", "int32")
                nets = [self._value(c, one, ctx) for c in codes]
                ins.append("Error Codes:" + self._node(
                    "Build Array", ",".join(f"element:{n}" for n in nets), "appended array"))
            else:
                ins.append("Error Codes:" + self._value(
                    {"value": [int(c) for c in codes], "label": "Expected error codes"},
                    Term(0, False, 2, "Error Codes", "array{int32}"), ctx))
        return self._place(target, ins, err)

    def _place(self, target: str, ins: list[str], err: str | None) -> str:
        ins.insert(2, f"error in (no error):{err or ''}")
        self.lines.append(f'  <Call target="{target}" inputs="{_a(",".join(ins))}" '
                          'outputs="LUnit Test Case Out:4190.t,error out:4190.e" uid="4190" '
                          'uid_parent="root"/>')
        return "4190.e"

    def _node(self, name: str, ins: str, out: str) -> str:
        """A node with one output that is used; returns its net."""
        uid = self._new()
        self.lines.append(f'  <Node _name="{_a(name)}" inputs="{_a(ins)}" '
                          f'outputs="{_a(out)}:{uid}.v" uid="{uid}" uid_parent="root"/>')
        return f"{uid}.v"

    def _pass_if(self, ins: list[str], err: str | None, passed: str, message: str = "") -> str:
        return self._place(PASS_IF, [*ins, f"Pass?:{passed}"] + ([f"Message:{message}"] if message else []), err)

    def _contains(self, anet: str, at: Term, exp: Any, ctx: dict) -> str:
        """Does the actual string hold the expected text? The run report shows
        the actual string."""
        if at.type != "string":
            raise ValueError(f"contains compares text; {at.label} is {at.type}")
        if exp == "" or not (isinstance(exp, str) or isinstance(exp, dict) and "value" in exp):
            raise ValueError('contains needs "expected": the text to find')
        enet = self._value(exp, Term(0, False, 2, "Expected text", "string"), ctx)
        off = self._node("Search/Split String", f"string:{anet},search string/char (-):{enet}", "offset of match")
        return self._node("Greater Or Equal To 0?", f"x:{off}", "x >= 0?")

    def _verified(self, a: dict, ctx: dict) -> str:
        """The name of the mock that a verify assertion checks."""
        name, exp = a.get("mock"), ctx["expects"]
        if not ctx["mocks"]:
            raise ValueError("verify needs a mock")
        if name is not None:
            if name not in ctx["mocks"]:
                raise ValueError(f"assert.mock: no mock {name!r}; mocks: {', '.join(ctx['mocks'])}")
            return name
        if len(ctx["mocks"]) == 1:
            return next(iter(ctx["mocks"]))
        if len(exp) != 1:
            raise ValueError('several mocks: name the one to verify in "assert": {"mock": ...}; '
                             "a test method checks one mock's expectation")
        return exp[0]

    def _as_class(self, anet: str, enet: str, at: Term, ctx: dict,
                  err: str | None) -> tuple[str, str | None]:
        """Cast the actual object to the expected one's class when the types
        differ: Pass If Equal takes one type, and the cast checks the class."""
        want = ctx["cls"].get(enet, "")
        have = ctx["cls"].get(anet) or at.cls
        if not want or not have or want.split(":")[-1].lower() == have.split(":")[-1].lower():
            return anet, err
        uid = self._new()
        self.lines.append(f'  <Node _name="To More Specific Class" inputs="reference:{anet},'
                          f'error in:{err or ""},target class:{enet}" outputs="specific class '
                          f'reference:{uid}.v,error out:{uid}.e" uid="{uid}" uid_parent="root"/>')
        return f"{uid}.v", f"{uid}.e"

    def _as_typedef(self, enet: str, anet: str, at: Term, exp: Any, ctx: dict) -> str:
        """Give the expected value the actual's typedefs. Pass If Equal compares
        a cluster or array with its typedefs, so a plain constant with the same
        values fails. The layout is the same, so the flattened data is read back
        as the actual's type."""
        node = at.node
        if node is None or not (node.kids or node.elem is not None) or not _typedefs(node):
            return enet
        ref = exp["value"] if isinstance(exp, dict) and set(exp) <= {"value", "label"} and "value" in exp else exp
        if _is_ref(ref):
            src = ctx["types"].get(enet)
            snode = src.node if src else None
            if src is None and self.fields_text is not None:
                snode = case_node(ref[1:], self.fields_text)
            if _typedefs(snode) == _typedefs(node):
                return enet
        u1, u2 = self._new(), self._new()
        self.lines.append(f'  <Node _name="Flatten To String" inputs="anything:{enet}" '
                          f'outputs="data string:{u1}.s" uid="{u1}" uid_parent="root"/>')
        self.lines.append(f'  <Node _name="Unflatten From String" inputs="binary string:{u1}.s,'
                          f'type:{anet}" outputs="value:{u2}.v" uid="{u2}" uid_parent="root"/>')
        return f"{u2}.v"

    def _mock(self, name: str, mock: dict, ctx: dict, err: str | None) -> str | None:
        """Create a mock, set its expectation and the values it returns."""
        chain = f"mock:{name}"
        mcls = Path(mock.get("class", ""))
        if mcls.suffix.lower() != ".lvclass":
            raise ValueError(f"{name}: class: the mock's .lvclass path")
        ctx["mock_cls"][chain] = mcls.name
        create = self._vi(str(mcls.parent / "Create.vi"))
        _, err = self._call(create, mock.get("in") or {}, ctx, chain, err)
        exp = mock.get("expect")
        if exp:
            ctx["expects"].append(name)
            times = exp.get("times", "One")
            # "no call at all" is what Never means when no input is named
            match = exp.get("match") or ("Ignore Inputs" if times == "Never" and not exp.get("in")
                                         else "Identical Inputs")
            mv = self._vi(str(mcls.parent / exp["vi"]))
            exp_in = dict(exp.get("in") or {})
            how = next((next(iter(v)) for v in exp_in.values() if _is_match(v)), None)
            if how:
                if match not in ("Identical Inputs", "Matching String Inputs"):
                    raise ValueError(f'expect: {{"{how}": ...}} needs match "Matching '
                                     f'String Inputs", not {match!r}')
                match = "Matching String Inputs"
                exp_in = self._as_patterns(mv, exp_in)
            inst_path = self.vilib / "Astemes" / "LMock" / f"{times} {match}.vi"
            if not inst_path.is_file():
                raise ValueError(f"no LMock expectation {times} {match} ({inst_path})")
            ev = self._vi(str(inst_path))
            _, err = self._call(ev, exp.get("args") or {}, ctx, chain, err,
                                target=f"LMock.lvlib\\3A{times}.vi",
                                instance=f"LMock {times}.lvlib\\3A{times} {match}.vi")
            _, err = self._call(mv, exp_in, ctx, chain, err, fill=match == "Ignore Inputs")
        for w in mock.get("when") or []:
            wname = w["vi"] if w["vi"].lower().startswith("when ") else "When " + w["vi"]
            wv = self._vi(str(mcls.parent / wname))
            given = w.get("in") or {}
            _, err = self._call(wv, given, ctx, chain, err)
            if any(_IS_ERR.match(k) and not k.lower().startswith("error in") for k in given):
                ctx["error_reply"] = True
        ctx["mocks"][name] = ctx["chain"][chain][-1]
        return err

    def build(self, spec: dict) -> str:
        check_shape(spec)
        name = str(spec.get("name") or "").strip()
        fix = fixture(name)
        if not fix and not re.match(r"^_*test", name, re.I):
            raise ValueError("name must start with Test, or be Setup or Teardown")
        if not name.lower().endswith(".vi"):
            name += ".vi"
        a = spec.get("assert") or {}
        steps = spec["steps"]
        # chain: name -> object nets, oldest first; cls: object net -> class name
        ctx: dict = {"outs": {}, "types": {}, "mocks": {}, "chain": {}, "cls": {},
                     "mock_cls": {}, "expects": [], "error_reply": False}
        # A test method has no error in; a fixture has the pane of the method it overrides.
        err: str | None = "4101.value" if fix else None
        mocks = spec.get("mocks") or ({"mock": spec["mock"]} if spec.get("mock") else {})
        for mname, mock in mocks.items():
            if not re.match(r"^[A-Za-z]", mname) or re.search(r"[.\[\]#]", mname):
                raise ValueError(f"mock name {mname!r}: start with a letter; no dots, brackets or #")
            try:
                err = self._mock(mname, mock, ctx, err)
            except ValueError as e:
                raise ValueError(f"mock {mname!r}: {e}" if spec.get("mocks") else str(e)) from None
        kind = a.get("kind", "equal")
        after = a.get("after")
        if kind == "error" and after is None:
            names = [Path(s["vi"]).stem.lower() for s in steps]
            idx = [i for i, n in enumerate(names) if not n.startswith(("destroy", "close"))]
            after = idx[-1] if idx else len(steps) - 1
        done = False
        for i, s in enumerate(steps):
            vi = self._vi(s["vi"])
            _, err = self._call(vi, s.get("in") or {}, ctx, "obj", err, step=i)
            if kind == "error" and i == after:
                ctx["assert_err"] = err
                err = self._assertion(a, ctx, None)
                done = True
            elif s.get("expect_error"):
                err = self._clear(err)
        # Read what the error says, or check the calls after an error the mock
        # returned: the error is the data under test and must not skip the check.
        actual = str(a.get("actual", ""))
        if not done and err and (kind == "verify" and ctx["error_reply"]
                                 or kind in ("equal", "contains") and self._reads_error(actual, ctx)):
            err = self._clear(err)
        if not done and not fix:
            err = self._assertion(a, ctx, err)
        head = self._head(name, spec.get("description", ""))
        if fix:
            head.append(f'  <Control _name="{ERR_IN}" conIdx="8" connection="recommended" '
                        f'outputs="value:4101.value" type="{ERR}" uid="4101" uid_parent="root" '
                        'value="[false,0,]"/>')
        # The class wire of a fixture goes straight through, so its stand-ins have one type.
        out, typ, val = "4190.t", "path", ""
        if fix:
            out = "4100.value"
            if self.fields_text is not None:
                typ, val, _ = M.stand_in(self.fields_text)
        tail = [f'  <Indicator _name="{OUT}" conIdx="3" connection="recommended" '
                f'inputs="value:{out}" type="{_a(typ)}" uid="4191" uid_parent="root" value="{_a(val)}"/>',
                f'  <Indicator _name="error out" conIdx="0" connection="recommended" '
                f'inputs="value:{err}" type="{ERR}" uid="4192" uid_parent="root" value="[false,0,]"/>',
                "</VI>", PANE]
        return "\n".join(head + self.lines + tail) + "\n"

    def _reads_error(self, actual: str, ctx: dict) -> bool:
        path = re.sub(r"^\d+\.", "", actual[1:])
        labels = {lab for (_, lab), net in ctx["outs"].items()
                  if ctx["types"][net].type == ERR and _IS_ERR.match(lab)}
        return any(path == lab or path.startswith(lab + ".") for lab in labels)

    def _head(self, name: str, description: str) -> list[str]:
        sk = M.skeleton(name, description, self.fields_text).split("\n")
        keep = [ln for ln in sk if 'uid="4100"' in ln or ln.startswith("<VI ")]
        if self.fields_text is not None and self.case_fields:
            check_case_fields(self.case_fields, self.fields_text)
            used = sorted(self.case_fields)
            keep.append(M.unbundle_case(used))
        return keep


def case_node(name: str, fields_text: str) -> Any:
    """The type of a case field, or of a field inside a cluster field
    ("State.Power"); None if there is none."""
    def find(node: Any, rest: str) -> Any:
        if rest in node.kids:
            return node.kids[rest]
        for k in sorted(node.kids, key=len, reverse=True):
            if rest.startswith(k + ".") and (hit := find(node.kids[k], rest[len(k) + 1:])):
                return hit
        return None
    return find(M.parameters(fields_text), name)


def check_case_fields(used: set[str], fields_text: str) -> None:
    known = M.parameters(fields_text).kids
    bad = sorted(f for f in used if case_node(f, fields_text) is None)
    if bad:
        raise ValueError(f"@{bad[0]}: not a field of the case; fields: {', '.join(sorted(known))}")
