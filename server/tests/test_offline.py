"""Tests that need no LabVIEW. Run: uv run --with pytest pytest tests"""

import math
from pathlib import Path

from lunit_mcp import cases as C
from lunit_mcp.labview import flatten, unflatten
from lunit_mcp.report import parse

B = [{"Scenario": "Freezing", "Parameters": {"In": 32, "Expected Out": 0, "Direction": "F to C"}}]


def test_framing_roundtrip():
    f = ["write_cases", "C:\\a b\\x.lvclass", '[{"a":"\u00e5\n\t"}]', ""]
    assert unflatten(flatten(f)) == f
    # LabVIEW layout: I32 count, then I32 length + bytes, big-endian
    assert flatten(["ab"]) == b"\x00\x00\x00\x01\x00\x00\x00\x02ab"


def test_flat_case_maps_to_shape_b():
    n = C.to_native({"Scenario": "Boiling", "In": 212, "Expected Out": 100, "Direction": "F to C"}, B)
    assert n == {"Scenario": "Boiling", "Parameters": {"In": 212, "Expected Out": 100, "Direction": "F to C"}}


def test_flat_case_shape_a():
    a = [{"In": 1, "Out": 2}]
    assert C.to_native({"In": 3, "Out": 4}, a) == {"In": 3, "Out": 4}


def test_merge_changes_only_named_fields():
    m = C.merge(B[0], {"Expected Out": 0.5, "Scenario": "x"})
    assert m == {"Scenario": "x", "Parameters": {"In": 32, "Expected Out": 0.5, "Direction": "F to C"}}


def test_merge_rejects_unknown_field():
    try:
        C.merge(B[0], {"Nope": 1})
    except KeyError as e:
        assert "Nope" in str(e)
    else:
        raise AssertionError


def test_exact_doubles_and_nan_roundtrip():
    text = '[{"Scenario":"x","Parameters":{"In":0.30000000000000004,"Expected Out":NaN,"D":-Infinity}}]'
    cs = C.loads(text)
    assert cs[0]["Parameters"]["In"] == 0.30000000000000004
    assert math.isnan(cs[0]["Parameters"]["Expected Out"])
    assert C.dumps(cs) == text
    assert C.case_line(0, cs[0]) == '#0 "x": In=0.30000000000000004, Expected Out=NaN, D=-Infinity'


def test_report_failures():
    r = parse((Path(__file__).parent / "report_sample.xml").read_text(encoding="utf-8"))
    assert (r.tests, r.passed, r.failed) == (3, 1, 2)
    f = r.failures[0]
    assert (f.method, f.index, f.scenario) == ("Test Convert.vi", 1, "Tiny")
    assert f.messages == ["Pass if Equal: Expected: 0.000000 (+/-0.005000); Actual: -17.611111"]


def test_report_skips_parameterized_summary():
    r = parse((Path(__file__).parent / "report_parent.xml").read_text(encoding="utf-8"))
    assert (r.tests, r.passed, r.failed) == (4, 2, 2)
    assert [f.index for f in r.failures] == [1, 2]


def test_describe_shape_b():
    t = ("Scenario\tString\t\t\nParameters.In\tDouble Float\t\t\n"
         "Parameters.Direction\tEnum U16\tDirection.ctl\t|F to C|C to F\n")
    assert C.describe(t) == (
        "shape B: Scenario + Parameters (cases are flat: Scenario and the fields below)\n"
        "Scenario: string\nIn: DBL\nDirection: enum {F to C, C to F} (typedef Direction.ctl)")


def test_describe_shape_a_u16():
    t = "Raw\tU16\t\t\nExpected Error Code\tI32\t\t\n"
    assert C.describe(t).splitlines()[1:] == ["Raw: U16", "Expected Error Code: I32"]
