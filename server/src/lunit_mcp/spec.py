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

Values in "in": a JSON literal (typed from the terminal), {"value": v,
"label": "Expected voltage (V)"} for a labelled constant, "@mock" for the
mock, "@<field>" for a field of the parameterized case, "@<n>.<output>"
for an output of step n (0-based), "@<output>" for the latest step output
with that label. Class inputs that are not given take the object of their
chain: the mock's for mock calls, the code under test's for steps.

Assertions: {"kind": "verify"}; {"kind": "equal", "expected": v,
"actual": "@Voltage", "delta": d}; {"kind": "error", "codes": [5003],
"after": n}. Each takes "description". "error" goes right after step n
(default: the last step that is not Destroy/Close), and the later steps
take their error in from the assertion.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import methods as M
from .methods import ERR, IN, OUT, PANE, _a

CLASS = "LabVIEW Class Instance"
SIZE = "#size"     # "@Data#size": the number of elements of an array, or bytes of a string
ERR_IN, ERR_OUT = "error in (no error)", "error out"
_IS_ERR = re.compile(r"^error (in|out)", re.I)


@dataclass
class Term:
    idx: int
    out: bool
    rule: int          # 1 required, 2 recommended, 3 optional
    label: str
    type: str          # AIXML type, or CLASS
    default: str = ""
    items: list[str] = field(default_factory=list)
    kids: list[str] = field(default_factory=list)   # cluster element labels, in order
    elem_kids: bool = False
    node: Any = None       # methods._Node of the type, for selecting elements


@dataclass
class VI:
    name: str          # as LabVIEW calls it: "Driver.lvclass:Read Voltage.vi"
    terms: list[Term]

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
        root = M._tree(rows)
        node = root.kids.get(label) or next(iter(root.kids.values()), None)
        t = Term(idx=int(head[1]), out=head[2] == "out", rule=int(head[3] or 2), label=label,
                 type="")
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

def _esc_str(s: str) -> str:
    out = []
    for ch in s:
        if ord(ch) < 32 or ch in ",\\":
            out.append("\\%02X" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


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


def literal(aix_type: str, v: Any) -> str:
    """A JSON value -> AIXML constant value for the type."""
    base, inner = _split_type(aix_type)
    if base == "cluster":
        kids = [p.rsplit(".", 1) for p in _top_split(inner)]
        if isinstance(v, dict):
            missing = [n for _, n in kids if n not in v]
            if missing:
                raise ValueError(f"cluster value lacks {missing}")
            vals = [literal(t, v[n]) for t, n in kids]
        elif isinstance(v, (list, tuple)) and len(v) == len(kids):
            vals = [literal(t, x) for (t, _), x in zip(kids, v)]
        else:
            raise ValueError(f"a {aix_type} needs an object with {[n for _, n in kids]}")
        return "[" + ",".join(vals) + "]"
    if base == "array":
        m = re.match(r"^(.*\})\.[^{}]*$", inner)
        et = m.group(1) if m else inner
        if not isinstance(v, (list, tuple)):
            raise ValueError(f"a {aix_type} needs a JSON array")
        return "[" + ",".join(literal(et, x) for x in v) + "]"
    if inner and base in ("uint8", "uint16", "uint32", "int8", "int16", "int32"):
        items = _top_split(inner)
        if isinstance(v, str):
            if v not in items:
                raise ValueError(f"{v!r} is not one of {items}")
            return str(items.index(v))
        return str(int(v))
    if base == "string":
        if isinstance(v, dict) and set(v) == {"hex"}:
            # binary data (a PNG, a waveform): every byte as an AIXML escape
            raw = bytes.fromhex(re.sub(r"\s", "", v["hex"]))
            return "".join("\\%02X" % b for b in raw)
        return _esc_str(v if isinstance(v, str) else json.dumps(v))
    if base == "path":
        return _esc_str(str(v))
    if base == "bool":
        return "true" if v in (True, "true", "TRUE", 1) else "false"
    if base in ("double", "single", "extended"):
        return repr(float(v))
    if re.match(r"^u?int\d+$", base):
        return str(int(v))
    raise ValueError(f"no constant for type {aix_type!r}")


# --- JSON request bodies ----------------------------------------------------
# LMock's Matching String Inputs compares every string input with LabVIEW's
# Match Pattern (expected = pattern), other inputs with Equal. A JSON body is
# then matched by content: any whitespace, and numbers in any decimal form.

_MP_SPECIAL = set(r".?\^[]+*$")
_WS = "[ \t\r\n]*"


def _is_json(v: Any) -> bool:
    return isinstance(v, dict) and set(v) == {"json"}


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

class Builder:
    def __init__(self, read: Callable[[str], VI], fields_text: str | None, vilib: Path):
        self.read = read
        self.fields_text = fields_text
        self.vilib = vilib
        self.lines: list[str] = []
        self.uid = 1000
        self.loaded: list[str] = []      # VI paths the provider must have loaded
        self.case_fields: set[str] = set()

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
            if ref == "mock":
                if not ctx.get("mock"):
                    raise ValueError("@mock used but the spec has no mock")
                return ctx["mock"]
            m = re.match(r"^(\d+)\.(.+)$", ref)
            if m:
                key = (int(m.group(1)), m.group(2))
                if key not in ctx["outs"]:
                    raise ValueError(f"@{ref}: step {key[0]} has no output {key[1]!r} (yet)")
                return ctx["outs"][key]
            for (i, lab), net in reversed(list(ctx["outs"].items())):
                if lab == ref:
                    return net
            for (i, lab), net in reversed(list(ctx["outs"].items())):
                if ref.startswith(lab) and ref[len(lab):len(lab) + 1] in (".", "["):
                    return self._select(net, ctx["types"][net], ref[len(lab):], ctx)
            if self.fields_text is not None:
                self.case_fields.add(ref)
                return f"4110.Parameters.{ref}"
            raise ValueError(f"@{ref}: no step output with that label, and the class is "
                             "not parameterized")
        if term.type == CLASS:
            raise ValueError(f"{label}: a class input takes a wire (@mock or @<output>), "
                             "not a constant")
        uid = self._new()
        self.lines.append(f'  <Constant _name="{_a(label)}" outputs="value:{uid}.value" '
                          f'type="{_a(term.type)}" uid="{uid}" uid_parent="root" '
                          f'value="{_a(literal(term.type, v))}"/>')
        return f"{uid}.value"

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
        net = f"4110.Parameters.{name}"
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
        """Inputs of an expected call under Matching String Inputs: JSON values as
        patterns, other strings as exact patterns (case fields escaped at run time)."""
        out = {}
        for label, v in given.items():
            t = vi.term(label, out=False)
            if _is_json(v):
                if t.type != "string":
                    raise ValueError(f'{vi.name}: {label!r} is {t.type}, {{"json": ...}} needs a string')
                out[label] = self._pattern(json_pieces(v, self._is_field), f"{label} (JSON pattern)")
            elif t.type == "string":
                val, lab = (v["value"], v.get("label")) if isinstance(v, dict) and "value" in v else (v, None)
                if isinstance(val, str) and val.startswith("@"):
                    pieces = ["^", ("text", val[1:]), "$"]
                else:
                    pieces = ["^" + _mp_escape(val) + "$"]
                out[label] = self._pattern(pieces, lab or f"{label} (exact pattern)")
            else:
                out[label] = v
        return out

    def _select(self, net: str, term: Term, path: str, ctx: dict) -> str:
        """An element of a cluster or array output: ".field", "[i]", chained."""
        node, where = term.node, term.label
        for name, idx in re.findall(r"\.([^.\[\]]+)|\[(\d+)\]", path):
            if node is None:
                raise ValueError(f"@{term.label}{path}: {where} has no elements")
            uid = self._new()
            if name:
                if name not in node.kids:
                    raise ValueError(f"@{term.label}{path}: {where} has no field {name!r}; "
                                     f"fields: {', '.join(node.kids)}")
                self.lines.append(f'  <Node _name="Unbundle By Name" fields="{_a(name)}" '
                                  f'inputs="input cluster:{net}" outputs="{_a(name)}:{uid}.v" '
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

    def _call(self, vi: VI, given: dict, ctx: dict, chain: str, err: str | None,
              extra_in: dict | None = None, instance: str = "", target: str = "",
              step: int | None = None) -> tuple[int, str | None]:
        """Place a Call. Returns (uid, error-out net)."""
        uid = self._new()
        ins, outs = [], []
        given = dict(given or {})
        bad = [t.label for t in vi.terms if any(c in t.label for c in ",:")]
        if bad:
            raise ValueError(f"{vi.name}: terminal {bad[0]!r} has a comma or colon, which "
                             "AIXML cannot wire by name")
        for t in vi.ins():
            if t.label in given:
                ins.append(f"{t.label}:{self._value(given.pop(t.label), t, ctx)}")
            elif extra_in and t.label in extra_in:
                ins.append(f"{t.label}:{extra_in[t.label]}")
            elif t.type == CLASS and ctx.get(chain):
                ins.append(f"{t.label}:{ctx[chain]}")
            elif t is vi.err_in() and err:
                ins.append(f"{t.label}:{err}")
            else:
                if t.rule == 1 and t.type != CLASS:
                    raise ValueError(f"{vi.name}: required input {t.label!r} is not given")
                ins.append(f"{t.label}:")
        if given:
            raise ValueError(f"{vi.name} has no input {', '.join(map(repr, given))}; "
                             f"inputs: {', '.join(t.label for t in vi.ins())}")
        err_net = err
        for t in vi.outs():
            net = f"{uid}.o{t.idx}"
            outs.append(f"{t.label}:{net}")
            if t.type == CLASS:
                ctx[chain] = net
            elif t is vi.err_out():
                err_net = net
            if step is not None:
                ctx["outs"][(step, t.label)] = net
                ctx["types"][net] = t
        inst = f' instance="{_a(instance)}" adapt="true"' if instance else ""
        self.lines.append(f'  <Call target="{_a(target or vi.target)}"{inst} '
                          f'inputs="{_a(",".join(ins))}" outputs="{_a(",".join(outs))}" '
                          f'uid="{uid}" uid_parent="root"/>')
        return uid, err_net

    def _assertion(self, a: dict, ctx: dict, err: str | None) -> str:
        kind = a.get("kind", "equal")
        if kind not in M.ASSERTIONS:
            raise ValueError(f"assert kind must be one of {sorted(M.ASSERTIONS)}")
        desc = a.get("description", "").strip()
        if not desc:
            raise ValueError("assert needs a description: what is checked, the expected value "
                             "and its source (it is printed in the run report)")
        target = M.ASSERTIONS[kind][0]
        self.lines.append(f'  <Constant _name="Description" outputs="value:4120.value" '
                          f'type="string" uid="4120" uid_parent="root" value="{_a(_esc_str(desc))}"/>')
        ins = ["LUnit Test Case In:4100.value", "Description:4120.value",
               f"error in (no error):{err or ''}"]
        if kind == "verify":
            if not ctx.get("mock"):
                raise ValueError("verify needs a mock")
            ins.append(f"Mock:{ctx['mock']}")
        elif kind == "equal":
            actual = a.get("actual")
            if not (isinstance(actual, str) and actual.startswith("@")):
                raise ValueError('equal needs "actual": "@<output label>" (or "@<step>.<label>")')
            anet = self._value(actual, Term(0, False, 2, "Actual", "string"), ctx)
            at = ctx["types"].get(anet)
            if at is None and anet.startswith("4110."):
                raise ValueError("actual must be an output of a step, not a case field")
            exp = a.get("expected")
            if exp is None:
                raise ValueError('equal needs "expected"')
            et = Term(0, False, 2, f"Expected {at.label}", at.type, items=at.items)
            ins += [f"Actual:{anet}", f"Expected:{self._value(exp, et, ctx)}"]
            if "delta" in a:
                ins.append(f"Delta:{self._value(a['delta'], Term(0, False, 2, 'Tolerance', 'double'), ctx)}")
        else:  # error
            codes = a.get("codes")
            if not codes:
                raise ValueError('error needs "codes": [the spec\'s error code(s)]')
            ins.append(f"Assert error:{ctx['assert_err']}")
            ins.append("Error Codes:" + self._value(
                {"value": [int(c) for c in codes], "label": "Expected error codes"},
                Term(0, False, 2, "Error Codes", "array{int32}"), ctx))
        self.lines.append(f'  <Call target="{target}" inputs="{_a(",".join(ins))}" '
                          'outputs="LUnit Test Case Out:4190.t,error out:4190.e" uid="4190" '
                          'uid_parent="root"/>')
        return "4190.e"

    def build(self, spec: dict) -> str:
        name = spec.get("name", "").strip()
        if not re.match(r"^_*test", name, re.I):
            raise ValueError("name must start with Test")
        if not name.lower().endswith(".vi"):
            name += ".vi"
        a = spec.get("assert") or {}
        steps = spec.get("steps") or []
        if not steps:
            raise ValueError("steps: at least one call of the code under test")
        ctx: dict = {"outs": {}, "types": {}}
        err: str | None = None      # a test method has no error in
        mock = spec.get("mock")
        if mock:
            mcls = Path(mock["class"])
            if mcls.suffix.lower() != ".lvclass":
                raise ValueError("mock.class: the mock's .lvclass path")
            create = self._vi(str(mcls.parent / "Create.vi"))
            _, err = self._call(create, {}, ctx, "mock", err)
            exp = mock.get("expect")
            if exp:
                times = exp.get("times", "One")
                match = exp.get("match", "Identical Inputs")
                mv = self._vi(str(mcls.parent / exp["vi"]))
                exp_in = dict(exp.get("in") or {})
                if any(_is_json(v) for v in exp_in.values()):
                    if match not in ("Identical Inputs", "Matching String Inputs"):
                        raise ValueError(f'expect: {{"json": ...}} needs match "Matching '
                                         f'String Inputs", not {match!r}')
                    match = "Matching String Inputs"
                    exp_in = self._as_patterns(mv, exp_in)
                inst_path = self.vilib / "Astemes" / "LMock" / f"{times} {match}.vi"
                if not inst_path.is_file():
                    raise ValueError(f"no LMock expectation {times} {match} ({inst_path})")
                ev = self._vi(str(inst_path))
                _, err = self._call(ev, exp.get("args") or {}, ctx, "mock", err,
                                    target=f"LMock.lvlib\\3A{times}.vi",
                                    instance=f"LMock {times}.lvlib\\3A{times} {match}.vi")
                _, err = self._call(mv, exp_in, ctx, "mock", err)
            for w in mock.get("when") or []:
                wname = w["vi"] if w["vi"].lower().startswith("when ") else "When " + w["vi"]
                wv = self._vi(str(mcls.parent / wname))
                _, err = self._call(wv, w.get("in") or {}, ctx, "mock", err)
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
        if not done:
            err = self._assertion(a, ctx, err)
        head = self._head(name, spec.get("description", ""))
        tail = [f'  <Indicator _name="{OUT}" conIdx="3" connection="recommended" '
                'inputs="value:4190.t" type="path" uid="4191" uid_parent="root" value=""/>',
                f'  <Indicator _name="error out" conIdx="0" connection="recommended" '
                f'inputs="value:{err}" type="{ERR}" uid="4192" uid_parent="root" value="[false,0,]"/>',
                "</VI>", PANE]
        return "\n".join(head + self.lines + tail) + "\n"

    def _head(self, name: str, description: str) -> list[str]:
        sk = M.skeleton(name, description, self.fields_text).split("\n")
        keep = [l for l in sk if 'uid="4100"' in l or l.startswith("<VI ")]
        if self.fields_text is not None and self.case_fields:
            check_case_fields(self.case_fields, self.fields_text)
            fl = ",".join(f"Parameters.{f}" for f in sorted(self.case_fields))
            outs = ",".join(f"Parameters.{f}:4110.Parameters.{f}" for f in sorted(self.case_fields))
            keep.append(f'  <Node _name="Unbundle By Name" fields="{_a(fl)}" '
                        f'inputs="input cluster:4100.value" outputs="{_a(outs)}" uid="4110" '
                        'uid_parent="root"/>')
        return keep


def check_case_fields(used: set[str], fields_text: str) -> None:
    known = set(M.parameters(fields_text).kids)
    bad = sorted(used - known)
    if bad:
        raise ValueError(f"@{bad[0]}: not a field of the case; fields: {', '.join(sorted(known))}")
