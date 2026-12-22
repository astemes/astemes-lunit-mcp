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
from typing import Any
from collections.abc import Callable

from . import impact as I
from . import project as P
from .spec import VI, _split_type, _top_split, fixture

_ESC = re.compile(r"\\(\\|[0-9A-Fa-f]{2})")


def unescape(s: str) -> str:
    """AIXML text -> plain text. A backslash is \\5C, or doubled in an export."""
    return _ESC.sub(lambda m: "\\" if m[1] == "\\" else chr(int(m[1], 16)), s)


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
        return {n: value(t, v) for (t, n), v in zip(kids, vals, strict=True)}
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
           ("test case.lvclass:pass if.vi", "pass if"),
           ("lmock verifier.lvclass:verify.vi", "verify"))
# Nodes that spec.Builder places before Pass If.vi: "contains", or "equal" to NaN.
_CHECKS = {"Search/Split String", "Greater Or Equal To 0?", "Not A Number/Path/Refnum?"}
_SELECT = {"Unbundle By Name", "Index Array", "Array Size", "String Length"}
# Nodes the builder places around a value: spec.Builder puts them back.
_BUILT = {"Bundle By Name", "Bundle", "Build Array", "To Time Stamp", "Flatten To String",
          "Unflatten From String", "To More Specific Class"}


def _checked(net: str, prod: dict, ref: Callable[[str, bool], Any]) -> dict:
    """The assertion whose check gives this Boolean; empty when it is none of ours."""
    el, _ = prod.get(net, (None, ""))
    ins = dict(_pairs(el.get("inputs"))) if el is not None else {}
    if el is not None and el.get("_name") == "Not A Number/Path/Refnum?":
        actual = ref(ins.get("number/path/refnum", ""), False)
        return {"kind": "equal", "actual": actual, "expected": "NaN"} if isinstance(actual, str) else {}
    el, _ = prod.get(ins.get("x", ""), (None, ""))
    if el is None or el.get("_name") != "Search/Split String":
        return {}
    ins = dict(_pairs(el.get("inputs")))
    actual, e = ref(ins.get("string", ""), False), ref(ins.get("search string/char (-)", ""), False)
    if isinstance(e, tuple):
        e = value(e[1].get("type", ""), e[1].get("value", ""))
    return {"kind": "contains", "actual": actual, "expected": e} if isinstance(actual, str) else {}


def for_project(xml_text: str, lvproj: Path, read: Callable[[str], VI]) -> Spec:
    idx = vi_index(lvproj)
    mocks = {c.name.lower(): c for c in P.classes(lvproj) if I._is_mock(c)}

    def similar(qual: str, labels: set[str]) -> list[str]:
        """VIs that a renamed or moved callee may be now: same class (or loose,
        as it was) and with every terminal the call wires."""
        owner = qual.split(":")[-2].lower() + ":" if ":" in qual else ""
        out = []
        for key, path in idx.items():
            if (key.startswith(owner) if owner else ":" not in key):
                try:
                    have = {t.label for t in read(str(path)).terms}
                except (RuntimeError, ValueError):
                    continue
                if labels <= have:
                    out.append(str(path))
        return sorted(out)

    def find(qual: str) -> Path | None:
        """A callee of the project, else a loose VI that the project does not
        list, if one file of its name lies below the project."""
        if (hit := _lookup(idx, qual)) or ":" in qual:
            return hit
        files = [p for p in lvproj.parent.rglob(qual) if p.is_file()]
        return files[0] if len(files) == 1 else None

    return from_aixml(xml_text, read, find, mocks, similar)


def from_aixml(xml_text: str, read: Callable[[str], VI], resolve: Callable[[str], Path | None],
               mocks: dict[str, Path],
               similar: Callable[[str, set[str]], list[str]] | None = None) -> Spec:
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
        if el.tag == "Node" and el.get("_name") not in _SELECT | _BUILT | _CHECKS:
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
    calls_out = {net for c in calls for _, net in _pairs(c.get("outputs")) if net}
    used_mocks: dict[str, Path] = {}                  # mock class file name -> path
    for c in calls:
        q = _qual(c.get("target", "")).lower()
        if any(q.endswith(t) for t, _ in _ASSERT):
            kinds.append("assert")
        elif q.startswith("lmock.lvlib:") and c.get("instance"):
            kinds.append("expect")
        elif q.split(":")[-2:-1] and q.split(":")[-2] in mocks:
            kinds.append("mock")
            used_mocks[q.split(":")[-2]] = mocks[q.split(":")[-2]]
        elif q.split(":")[-1] == "clear errors.vi" and all(
                net in calls_out and lab.lower().startswith("error in")
                for lab, net in _pairs(c.get("inputs")) if net):
            kinds.append("clear")
        else:
            kinds.append("step")

    class_ref: dict[str, str] = {}                    # class output net -> "@<step>.<label>"
    step_of: dict[str, tuple[int, str]] = {}          # net -> (step index, output label)
    chain_nets: set[str] = set()                      # class outputs of steps
    mock_nets: dict[str, str] = {}                    # net -> mock name
    one = len(used_mocks) <= 1
    mock_name = {k: "mock" if one else v.stem for k, v in used_mocks.items()}
    out_labels: dict[str, int] = {}

    def ref(net: str, want_class: bool) -> Any:
        if net in fields:
            return fields[net]
        if net in mock_nets:
            return f"@{mock_nets[net]}" if want_class else None
        if net in step_of:
            i, lab = step_of[net]
            return f"@{lab}" if out_labels.get(lab) == 1 else f"@{i}.{lab}"
        el, lab = prod.get(net, (None, ""))
        if el is None:
            return None
        if el.tag == "Constant":
            if el.get("class"):
                return {"class": unescape(el.get("class", ""))}
            return ("const", el)
        if el.tag == "Node" and el.get("_name") in _BUILT:
            return built(el)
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

    def plain(net: str) -> Any:
        """The spec value on a net, without a label."""
        r = ref(net, True)
        return value(r[1].get("type", ""), r[1].get("value", "")) if isinstance(r, tuple) else r

    def built(el: ET.Element) -> Any:
        """The spec value that spec.Builder made a value-building node for."""
        node, ins = el.get("_name"), _pairs(el.get("inputs"))
        first = {k: v for k, v in reversed(ins)}
        if node == "To Time Stamp":
            return plain(first.get("number", ""))
        if node == "Flatten To String":
            return plain(first.get("anything", ""))
        if node == "Unflatten From String":
            return plain(first.get("binary string", ""))
        if node == "To More Specific Class":
            return plain(first.get("reference", ""))
        if node == "Build Array":
            return [plain(v) for k, v in ins if k == "element"]
        if node == "Bundle By Name":
            base = plain(first.get("input cluster", ""))
            if isinstance(base, dict):
                base.update({k: plain(v) for k, v in ins if k != "input cluster"})
                return base
        return None      # a plain Bundle does not name its fields

    def const_value(el: ET.Element, term_label: str) -> Any:
        v = value(el.get("type", ""), el.get("value", ""))
        lab = el.get("_name") or term_label
        return v if lab == term_label else {"value": v, "label": lab}

    def inputs(c: ET.Element, skip: set[str]) -> dict:
        given = {}
        for lab, net in _pairs(c.get("inputs")):
            if not net or lab in skip:
                continue
            if lab.lower().startswith("error in"):
                el = prod.get(net, (None, ""))[0]    # the chain, or an error the spec gives
                if (el is None or el.tag not in ("Constant", "Node")
                        or el.get("value") == "[false,0,]"):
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
    mock_spec: dict[str, dict] = {k: {"class": str(v)} for k, v in used_mocks.items()}
    steps: list[dict] = []
    assertion: dict = {}
    pending_expect: dict | None = None
    last_expected = ""
    for c, kind in zip(calls, kinds, strict=True):
        q = _qual(c.get("target", ""))
        outs = _pairs(c.get("outputs"))
        if kind == "mock":
            vi, owner = q.split(":")[-1], q.split(":")[-2].lower()
            mock, me = mock_spec[owner], mock_name[owner]
            for _, net in outs:
                mock_nets[net] = me
            if vi.lower() == "create.vi":
                continue
            given = {k: v for k, v in inputs(c, set()).items() if v != f"@{me}"}
            if pending_expect is not None:
                pending_expect.update({"vi": vi, "in": given})
                mock["expect"] = pending_expect
                last_expected = me
                pending_expect = None
            elif vi.lower().startswith("when "):
                mock.setdefault("when", []).append({"vi": vi[5:], "in": given})
            else:
                notes.append(f"{q}: a mock call that is not an expectation; left out")
        elif kind == "expect":
            me = next((mock_nets[n] for _, n in _pairs(c.get("inputs")) if n in mock_nets), "mock")
            for _, net in outs:
                mock_nets[net] = me
            inst = _qual(c.get("instance", "")).split(":")[-1][:-3]
            times = q.split(":")[-1][:-3]
            match = inst[len(times):].strip()
            pending_expect = {"times": times, "match": match}
            args = {k: v for k, v in inputs(c, set()).items() if v != f"@{me}"}
            if args:
                pending_expect["args"] = args
        elif kind == "clear":
            # An expected error: the builder clears it again after this step.
            if steps:
                steps[-1]["expect_error"] = True
        elif kind == "step":
            path = resolve(q)
            if path is None:
                labels = {k for k, v in _pairs(c.get("inputs")) + outs if v}
                near = similar(q, labels) if similar else []
                notes.append(f"{q}: not found in the project; give its path"
                             + (". VIs with the terminals the call wires, if it was renamed: "
                                + ", ".join(near[:5]) if near else ""))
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
                    class_ref[net] = f"@{i}.{lab}"
                    continue
                step_of[net] = (i, lab)
                out_labels[lab] = out_labels.get(lab, 0) + 1
        else:
            kind_name = next(k for t, k in _ASSERT if q.lower().endswith(t))
            if assertion:
                notes.append("a second assertion: a spec holds one, the last is kept; add the "
                             "other to the written AIXML by hand")
            assertion = {"kind": kind_name}
            ins = dict(_pairs(c.get("inputs")))
            d = prod.get(ins.get("Description", ""), (None, ""))[0]
            assertion["description"] = unescape(d.get("value", "")) if d is not None else ""
            if not assertion["description"]:
                notes.append("the assertion has no Description, and the spec needs one: write "
                             "what is checked, the expected value and its source")
            if kind_name == "equal":
                actual = ins.get("Actual", "")
                a = class_ref.get(actual) or ref(actual, False)
                e = ref(ins.get("Expected", ""), True)
                assertion["actual"] = a if isinstance(a, str) else None
                assertion["expected"] = (value(e[1].get("type", ""), e[1].get("value", ""))
                                         if isinstance(e, tuple) else e)
                dl = ref(ins.get("Delta", ""), False)
                if isinstance(dl, tuple):
                    assertion["delta"] = value(dl[1].get("type", ""), dl[1].get("value", ""))
                if assertion["actual"] is None:
                    notes.append("equal: the actual value is not a step output")
            elif kind_name == "pass if":
                assertion |= _checked(ins.get("Pass?", ""), prod, ref)
                if "actual" not in assertion:
                    return Spec({}, notes + ["Pass If: not expressible as a spec; edit the AIXML instead "
                                             "(subskills/hand-written-aixml.md)"])
            elif kind_name == "error":
                codes = ref(ins.get("Error Codes", ""), False)
                assertion["codes"] = (value(codes[1].get("type", ""), codes[1].get("value", ""))
                                      if isinstance(codes, tuple) else codes or [])
                src = step_of.get(ins.get("Assert error", ""))
                if src is not None:
                    assertion["after"] = src[0]
    if mock_spec and one:
        spec["mock"] = next(iter(mock_spec.values()))
    elif mock_spec:
        spec["mocks"] = {mock_name[k]: v for k, v in mock_spec.items()}
        if assertion.get("kind") == "verify" and last_expected:
            assertion["mock"] = last_expected
    spec["steps"] = steps
    if assertion:
        spec["assert"] = assertion
    elif not fixture(spec["name"]):
        spec["assert"] = {}
        notes.append("no assertion found")
    return Spec(spec, notes)

