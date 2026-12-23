"""Parse LUnit's JUnit-style XML report into a short failure summary."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

# "Test Convert.vi:1 - Tiny.vi" -> method, index, scenario
_PARAM_NAME = re.compile(r"^(?P<method>.+?\.vi):(?P<index>\d+) - (?P<scenario>.*?)(?:\.vi)?$")
_TYPE_TAG = re.compile(r"\((?:Double|Single|Extended) Float\)|\((?:I|U)(?:8|16|32|64)\)|\((?:String|Boolean)\)")


@dataclass
class Failure:
    suite: str          # "Temperature Converter Test.lvclass"
    name: str           # testcase name as LUnit shows it
    method: str
    index: int | None
    scenario: str | None
    status: str
    messages: list[str] = field(default_factory=list)


@dataclass
class Result:
    tests: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    time: float = 0.0
    failures: list[Failure] = field(default_factory=list)
    # parameterized methods per suite, so a failed case can say "2 of 15"
    methods: dict[str, set[str]] = field(default_factory=dict)
    ran: set[str] = field(default_factory=set)      # suites with at least one test


def _message(el: ET.Element) -> str:
    msg = (el.get("message") or "").strip()
    text = (el.text or "").strip()
    kind = el.get("type") or el.tag
    # An assertion's expected/actual is in message, its Description in the
    # text; a "Test Case" entry has only text.
    parts = [msg, text] if msg and text and text != msg else [msg or text]
    body = "; ".join(re.sub(r"\s*[\r\n]+\s*", "; ", _TYPE_TAG.sub("", p)).strip("; ")
                     for p in parts)
    return f"{kind}: {body}" if body else ""


# Characters XML 1.0 does not allow, as they are or as a reference. LUnit
# writes the bytes of a compared string into the report as they are.
_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_REF = re.compile(r"&#(?:x([0-9a-fA-F]+)|(\d+));")


def _legal(xml_text: str) -> str:
    """The report with every illegal character shown as \\XX."""
    def ref(m: re.Match[str]) -> str:
        code = int(m[1], 16) if m[1] else int(m[2])
        return m[0] if code in (9, 10, 13) or code >= 32 else f"\\{code:02X}"
    return _REF.sub(ref, _ILLEGAL.sub(lambda m: f"\\{ord(m[0]):02X}", xml_text))


def parse(xml_text: str) -> Result:
    root = ET.fromstring(_legal(xml_text))
    r = Result()
    for suite in root.iter("testsuite"):
        sname = suite.get("name", "")
        tcs = list(suite.iter("testcase"))
        # A parameterized method also gets one summary testcase named after
        # the method itself; its scenarios are reported on their own.
        parents = {m["method"] for m in (_PARAM_NAME.match(t.get("name", "")) for t in tcs) if m}
        if parents:
            r.methods.setdefault(sname, set()).update(parents)
        for tc in tcs:
            if tc.get("name", "") in parents:
                continue
            r.tests += 1
            r.ran.add(sname)
            r.time += float(tc.get("time") or 0)
            status = tc.get("status") or ""
            probs = tc.findall("failure") + tc.findall("error")
            if tc.find("skipped") is not None or status.lower() == "skipped":
                r.skipped += 1
                continue
            if not probs and status.lower() in ("", "passed", "pass"):
                r.passed += 1
                continue
            r.failed += 1
            name = tc.get("name", "")
            m = _PARAM_NAME.match(name)
            msgs = [t for t in (_message(p) for p in probs) if t]
            # LUnit adds a generic "Test Case: Failed" entry; drop it when
            # there is something more specific.
            specific = [t for t in msgs if not t.startswith("Test Case: ")]
            r.failures.append(Failure(
                suite=sname, name=name,
                method=m["method"] if m else name,
                index=int(m["index"]) if m else None,
                scenario=m["scenario"] if m else None,
                status=status or ("Error" if tc.find("error") is not None else "Failed"),
                messages=specific or msgs,
            ))
    return r
