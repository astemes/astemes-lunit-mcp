"""Exported AIXML of a test method -> a method spec (docs/method-spec.md),
so a broken method can be repaired by editing its spec and writing it
again. The inverse of spec.Builder, for the methods it can express. No
LabVIEW here: the agent exports the VI with its code-generation provider,
and the project's files resolve the call targets to VI paths.

What cannot be expressed (a loop, a case structure, a pattern built at run
time) is reported, and nothing is guessed: the agent then edits the AIXML
itself (subskills/hand-written-aixml.md).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import impact as I
from . import project as P
from .spec import VI, _split_type, _top_split

_ESC = re.compile(r"\\([0-9A-Fa-f]{2})")


def unescape(s: str) -> str:
    return _ESC.sub(lambda m: chr(int(m.group(1), 16)), s)


def _split_list(s: str) -> list[str]:
    """A cluster or array literal's elements, top level: "[1,[a,b],x]"."""
    s = s.strip()
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1]
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur or parts:
        parts.append(cur)
    return parts


def value(aix_type: str, text: str) -> Any:
    """An AIXML constant value -> a JSON value (the inverse of spec.literal)."""
    base, inner = _split_type(aix_type)
    if base == "cluster":
        kids = [p.rsplit(".", 1) for p in _top_split(inner)]
        vals = _split_list(text)
        if len(vals) != len(kids):
            raise ValueError(f"cluster constant {text!r} does not match {aix_type}")
        return {n: value(t, v) for (t, n), v in zip(kids, vals)}
    if base == "array":
        m = re.match(r"^(.*\})\.[^{}]*$", inner)
        et = m.group(1) if m else inner
        return [value(et, v) for v in _split_list(text)] if text.strip("[] ") else []
    if inner and re.match(r"^u?int\d+$", base):
        items = _top_split(inner)
        i = int(text or 0)
        return items[i] if 0 <= i < len(items) else i
    if base in ("string", "path"):
        raw = unescape(text)
        if base == "string" and any(ord(c) < 32 and c not in "\t\r\n" or ord(c) > 126 for c in raw):
            return {"hex": raw.encode("latin-1").hex().upper()}
        return raw
    if base == "bool":
        return text.strip().lower() == "true"
    if base in ("double", "single", "extended"):
        f = float(text or 0)
        return int(f) if f.is_integer() and "." not in text and "e" not in text.lower() else f
    if re.match(r"^u?int\d+$", base):
        return int(text or 0)
    raise ValueError(f"no JSON value for a constant of type {aix_type!r}")


def _pairs(s: str | None) -> list[tuple[str, str]]:
    out = []
    for part in (s or "").split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            out.append((unescape(k), v))
    return out


def _qual(target: str) -> str:
    return unescape(target)


@dataclass
class Spec:
    spec: dict
    notes: list[str] = field(default_factory=list)


def vi_index(lvproj: Path) -> dict[str, Path]:
    """Qualified-name tail -> path, for the VIs of the project's classes
    ("Driver.lvclass:Read Voltage.vi") and loose project VIs ("X.vi")."""
    idx: dict[str, Path] = {}
    for c in P.classes(lvproj):
        for v in P.member_vis(c):
            idx.setdefault(f"{c.name}:{v.name}".lower(), v)
    try:
        root = ET.parse(lvproj).getroot()
    except (ET.ParseError, OSError):
        return idx
    for it in root.iter("Item"):
        url = it.get("URL", "")
        if it.get("Type") == "VI" and url and not url.startswith("/<") and url.lower().endswith(".vi"):
            p = P._resolve(lvproj, url)
            idx.setdefault(p.name.lower(), p)
    return idx


def _lookup(idx: dict[str, Path], qual: str) -> Path | None:
    parts = qual.split(":")
    for n in (2, 1):
        key = ":".join(parts[-n:]).lower()
        if key in idx:
            return idx[key]
    return None


_ASSERT = (("pass if equal.vim", "equal"), ("pass if specific error.vi", "error"),
           ("lmock verifier.lvclass:verify.vi", "verify"))
_SELECT = {"Unbundle By Name", "Index Array", "Array Size", "String Length"}


def for_project(xml_text: str, lvproj: Path, read: Callable[[str], VI]) -> Spec:
    idx = vi_index(lvproj)
    mocks = {c.name.lower(): c for c in P.classes(lvproj) if I._is_mock(c)}
    return from_aixml(xml_text, read, lambda q: _lookup(idx, q), mocks)


def from_aixml(xml_text: str, read: Callable[[str], VI], resolve: Callable[[str], Path | None],
               mocks: dict[str, Path]) -> Spec:
    """read(path) gives a VI's terminals (Read Terminals.vi), to tell the
    object chain, which the builder wires by itself, from data."""
    root = ET.fromstring(xml_text)
    notes: list[str] = []
    name = _qual(root.get("_name", "")).split(":")[-1]
    if name.lower().endswith(".vi"):
        name = name[:-3]    # specs name a method without the extension
    desc = unescape(root.get("description", ""))

    prod: dict[str, tuple[ET.Element, str]] = {}      # net -> (element, output label)
    for el in root.iter():
        for lab, net in _pairs(el.get("outputs")):
            if net:
                prod[net] = (el, lab)
    for el in root.iter():
        if el.tag in ("Structure",):
            notes.append(f"a {el.get('_name', 'structure')}: not expressible as a spec")
        if el.tag == "Node" and el.get("_name") not in _SELECT | {"Unbundle By Name"}:
            notes.append(f"node {el.get('_name')!r}: not expressible as a spec")
    if any(n.startswith(("a ", "node ")) for n in notes):
        return Spec({}, notes + ["edit the AIXML instead (subskills/hand-written-aixml.md)"])

    tc_in = next((c for c in root.iter("Control")
                  if c.get("_name") in ("Test Case In", "LUnit Test Case In")
                  or c.get("type") == "ref{UDClassInst}"), None)
    tc_net = next((n for _, n in _pairs(tc_in.get("outputs"))), None) if tc_in is not None else None
    fields: dict[str, str] = {}                       # net -> "@field"
    for n in root.iter("Node"):
        if n.get("_name") == "Unbundle By Name" and any(v == tc_net for _, v in _pairs(n.get("inputs"))):
            for lab, net in _pairs(n.get("outputs")):
                fields[net] = "@" + lab.split(".", 1)[-1]

    calls = [c for c in root if c.tag == "Call"]
    kinds: list[str] = []
    mock_cls: Path | None = None
    for c in calls:
        q = _qual(c.get("target", "")).lower()
        if any(q.endswith(t) for t, _ in _ASSERT):
            kinds.append("assert")
        elif q.startswith("lmock.lvlib:") and c.get("instance"):
            kinds.append("expect")
        elif q.split(":")[-2:-1] and q.split(":")[-2] in mocks:
            kinds.append("mock")
            mock_cls = mocks[q.split(":")[-2]]
        else:
            kinds.append("step")

    step_of: dict[str, tuple[int, str]] = {}          # net -> (step index, output label)
    chain_nets: set[str] = set()                      # class outputs of steps
    mock_nets: set[str] = set()
    out_labels: dict[str, int] = {}

    def ref(net: str, want_class: bool) -> Any:
        if net in fields:
            return fields[net]
        if net in mock_nets:
            return "@mock" if want_class else None
        if net in step_of:
            i, lab = step_of[net]
            return f"@{lab}" if out_labels.get(lab) == 1 else f"@{i}.{lab}"
        el, lab = prod.get(net, (None, ""))
        if el is None:
            return None
        if el.tag == "Constant":
            return ("const", el)
        if el.tag == "Node" and el.get("_name") in _SELECT:
            src = next((v for k, v in _pairs(el.get("inputs")) if k in ("input cluster", "array", "string")), "")
            base = ref(src, False)
            if not isinstance(base, str):
                return None
            if el.get("_name") == "Unbundle By Name":
                return f"{base}.{lab}"
            if el.get("_name") == "Index Array":
                ix = next((v for k, v in _pairs(el.get("inputs")) if k == "index"), "")
                ie, _ = prod.get(ix, (None, ""))
                return f"{base}[{ie.get('value')}]" if ie is not None and ie.tag == "Constant" else None
            return f"{base}#size"
        return None

    def const_value(el: ET.Element, term_label: str) -> Any:
        v = value(el.get("type", ""), el.get("value", ""))
        lab = el.get("_name") or term_label
        return v if lab == term_label else {"value": v, "label": lab}

    def inputs(c: ET.Element, skip: set[str]) -> dict:
        given = {}
        for lab, net in _pairs(c.get("inputs")):
            if not net or lab in skip or lab.lower().startswith("error in"):
                continue
            r = ref(net, True)
            if r is None:
                continue
            if isinstance(r, tuple):
                el = r[1]
                if lab == "error out" and el.get("value") == "[false,0,]":
                    continue    # a When VI's default: the mocked call returns no error
                given[lab] = const_value(el, lab)
            else:
                given[lab] = r
        return given

    spec: dict = {"name": name, "description": desc}
    mock: dict = {}
    steps: list[dict] = []
    assertion: dict = {}
    pending_expect: dict | None = None
    for c, kind in zip(calls, kinds):
        q = _qual(c.get("target", ""))
        outs = _pairs(c.get("outputs"))
        if kind == "mock":
            vi = q.split(":")[-1]
            for _, net in outs:
                mock_nets.add(net)
            if vi.lower() == "create.vi":
                continue
            given = {k: v for k, v in inputs(c, set()).items() if v != "@mock"}
            if pending_expect is not None:
                pending_expect.update({"vi": vi, "in": given})
                mock["expect"] = pending_expect
                pending_expect = None
            elif vi.lower().startswith("when "):
                mock.setdefault("when", []).append({"vi": vi[5:], "in": given})
            else:
                notes.append(f"{q}: a mock call that is not an expectation; left out")
        elif kind == "expect":
            for _, net in outs:
                mock_nets.add(net)
            inst = _qual(c.get("instance", "")).split(":")[-1][:-3]
            times = q.split(":")[-1][:-3]
            match = inst[len(times):].strip()
            pending_expect = {"times": times, "match": match}
            args = {k: v for k, v in inputs(c, set()).items() if v != "@mock"}
            if args:
                pending_expect["args"] = args
        elif kind == "step":
            path = resolve(q)
            if path is None:
                notes.append(f"{q}: not found in the project; give its path")
            i = len(steps)
            vi_t = read(str(path)) if path else None
            class_in = {t.label for t in vi_t.class_ins()} if vi_t else set()
            class_out = {t.label for t in vi_t.class_outs()} if vi_t else set()
            chained = {lab for lab, net in _pairs(c.get("inputs")) if net in chain_nets and lab in class_in}
            given = inputs(c, chained)
            s = {"vi": str(path) if path else q}
            if given:
                s["in"] = given
            steps.append(s)
            for lab, net in outs:
                if lab in class_out:
                    chain_nets.add(net)
                    continue
                step_of[net] = (i, lab)
                out_labels[lab] = out_labels.get(lab, 0) + 1
        else:
            kind_name = next(k for t, k in _ASSERT if q.lower().endswith(t))
            assertion = {"kind": kind_name}
            ins = dict(_pairs(c.get("inputs")))
            d = prod.get(ins.get("Description", ""), (None, ""))[0]
            assertion["description"] = unescape(d.get("value", "")) if d is not None else ""
            if not assertion["description"]:
                notes.append("the assertion has no Description: write one (it is printed on a failure)")
            if kind_name == "equal":
                a = ref(ins.get("Actual", ""), False)
                e = ref(ins.get("Expected", ""), False)
                assertion["actual"] = a if isinstance(a, str) else None
                assertion["expected"] = (value(e[1].get("type", ""), e[1].get("value", ""))
                                         if isinstance(e, tuple) else e)
                dl = ref(ins.get("Delta", ""), False)
                if isinstance(dl, tuple):
                    assertion["delta"] = value(dl[1].get("type", ""), dl[1].get("value", ""))
                if assertion["actual"] is None:
                    notes.append("equal: the actual value is not a step output")
            elif kind_name == "error":
                codes = ref(ins.get("Error Codes", ""), False)
                assertion["codes"] = (value(codes[1].get("type", ""), codes[1].get("value", ""))
                                      if isinstance(codes, tuple) else [])
                src = step_of.get(ins.get("Assert error", ""))
                if src is not None:
                    assertion["after"] = src[0]
    if mock_cls is not None:
        mock = {"class": str(mock_cls), **mock}
        spec["mock"] = mock
    spec["steps"] = steps
    spec["assert"] = assertion
    if not assertion:
        notes.append("no assertion found")
    return Spec(spec, notes)

