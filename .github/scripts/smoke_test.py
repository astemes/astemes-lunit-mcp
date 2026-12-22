#!/usr/bin/env python3
"""Check a running LUnit MCP Server.vi on a copy of fixture A:

    smoke_test.py <project.lvproj> <port>

Every scripting VI must be executable, the cases must be read, and a change
of a case must reach the tests (one fails, and passes again). Exit code 1 and
a reason when a check fails."""

import json
import sys
import tempfile
import time
from pathlib import Path

from lunit_mcp.labview import ConnectionLost, LabVIEW, LabVIEWError, NotRunning
from lunit_mcp.project import settle
from lunit_mcp.report import parse

START_TIMEOUT = 30


def main(project: str, port: int) -> int:
    lv = LabVIEW(port=port, timeout=180)
    t0 = time.monotonic()
    while True:
        try:
            print(lv.call("ping"), f"({time.monotonic() - t0:.0f} s)", flush=True)
            break
        except (NotRunning, ConnectionLost):
            if time.monotonic() - t0 > START_TIMEOUT:
                print("the server does not answer")
                return 1
            time.sleep(1)

    bad = []
    scripting = Path(project).parent.parent / "source" / "Scripting"
    for vi in sorted(scripting.glob("*.vi")):
        try:
            head = lv.call("broken", str(vi)).replace("\r", "").split("\x1e")[0].split("\n")
        except LabVIEWError as e:
            bad.append(f"{vi.name}: {e}")
            continue
        if head[0].split("\t")[-1] == "0":
            bad.append(f"{vi.name}: broken")
    print(f"{len(list(scripting.glob('*.vi')))} scripting VIs, {len(bad)} broken")

    cls = next(Path(project).parent.rglob("Temperature Converter Test.lvclass"))

    def run() -> tuple[int, int]:
        report = Path(tempfile.mkdtemp()) / "report.xml"
        settle(cls)
        lv.call("run_tests", str(cls), str(report))
        res = parse(report.read_text(encoding="utf-8", errors="replace"))
        print(f"{res.tests} tests, {res.failed} failed", flush=True)
        return res.tests, res.failed

    text = lv.call("read_cases", str(cls))
    cases = json.loads(text)
    if len(cases) != 5:
        bad.append(f"read {len(cases)} cases, the fixture has 5")
    if run() != (5, 0):
        bad.append("the fixture's 5 tests do not pass")
    cases[0]["Parameters"]["Expected Out"] = 1
    lv.call("write_cases", str(cls), json.dumps(cases))
    if run() != (5, 1):
        bad.append("a wrong expected value does not fail one test")
    lv.call("write_cases", str(cls), text)
    if run() != (5, 0):
        bad.append("the tests do not pass after the case is put back")
    lv.call("shutdown")
    print("\n".join(bad) or "ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
