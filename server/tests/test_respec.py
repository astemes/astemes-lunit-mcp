"""Round trips spec -> AIXML (spec.Builder) -> spec (respec.from_aixml), offline."""

import copy
from pathlib import Path

import pytest

from lunit_mcp import respec as R
from lunit_mcp import spec as S

from test_spec import D, JSON_FIELDS, MK, REPORTS, VERIFY, VILIB, _lmock_exists, build  # noqa: F401


def read(p):
    key = p.replace("\\", "/")
    return S.parse_terminals(REPORTS[key] if key in REPORTS else REPORTS[str(Path(p))])


def resolve(q):
    cls, vi = q.split(":")[-2:]
    folder = {"Driver.lvclass": D, "Mock Serial.lvclass": MK}.get(cls)
    return Path(folder + vi) if folder else None


MOCKS = {"mock serial.lvclass": Path(MK + "Mock Serial.lvclass")}


def norm(spec):
    """Paths as forward-slash strings, for comparison."""
    s = copy.deepcopy(spec)
    for st in s.get("steps", []):
        st["vi"] = st["vi"].replace("\\", "/")
    if "mock" in s:
        s["mock"]["class"] = s["mock"]["class"].replace("\\", "/")
    return s


def roundtrip(spec, fields=None):
    _, xml = build(spec, fields)
    return R.from_aixml(xml, read, resolve, MOCKS)


def test_verify_spec_round_trips():
    r = roundtrip(VERIFY)
    got = norm(r.spec)
    want = norm(copy.deepcopy(VERIFY))
    want["mock"]["expect"].update({"times": "One", "match": "Identical Inputs"})
    assert got["mock"] == want["mock"]
    assert got["steps"] == want["steps"]
    assert got["assert"] == want["assert"]
    assert r.notes == []


def test_equal_with_element_and_size_round_trips():
    spec = {"name": "Test Status Voltage", "description": "d",
            "steps": [{"vi": D + "Create.vi"}, {"vi": D + "Status.vi"}],
            "assert": {"kind": "equal", "actual": "@Status.channels[1].output.voltage",
                       "expected": 4.0, "delta": 0.01, "description": "voltage of channel 1"}}
    got = roundtrip(spec).spec
    assert got["assert"]["actual"] == "@Status.channels[1].output.voltage"
    assert got["assert"]["expected"] == 4.0 and got["assert"]["delta"] == 0.01
    spec["assert"]["actual"] = "@Status.channels#size"
    spec["assert"]["expected"] = 2
    spec["assert"].pop("delta")
    assert roundtrip(spec).spec["assert"]["actual"] == "@Status.channels#size"


def test_case_fields_round_trip():
    fields = ("Scenario\tString\t\t\nParameters\tCluster\t\t\n"
              "Parameters.Command\tString\t\t\nParameters.Reply\tString\t\t\n")
    spec = dict(VERIFY, mock={"class": MK + "Mock Serial.lvclass",
                              "expect": {"vi": "Write.vi", "in": {"write buffer": "@Command"}},
                              "when": [{"vi": "Read.vi", "in": {"read buffer": "@Reply"}}]})
    got = roundtrip(spec, fields).spec
    assert got["mock"]["expect"]["in"] == {"write buffer": "@Command"}
    assert got["mock"]["when"] == [{"vi": "Read.vi", "in": {"read buffer": "@Reply"}}]


def test_a_runtime_json_pattern_is_reported_not_guessed():
    from test_spec import json_spec
    r = roundtrip(json_spec({"json": {"voltage": "@Voltage"}}), JSON_FIELDS)
    assert r.spec == {} and any("not expressible" in n for n in r.notes)


@pytest.mark.parametrize("typ, text, want", [
    ("string", r"a\2Cb\0A", "a,b\n"), ("double", "0.1234", 0.1234), ("int32", "-3", -3),
    ("uint16{Off,On}", "1", "On"), ("bool", "true", True), ("array{int32}", "[1,2]", [1, 2]),
    ("cluster{bool.status,int32.code,string.source}", "[false,5,x]", {"status": False, "code": 5, "source": "x"}),
    ("string", r"\FF\D8", {"hex": "FFD8"}),
])
def test_values(typ, text, want):
    assert R.value(typ, text) == want


def test_a_doubled_backslash_in_an_export_is_one():
    assert R.unescape("C:\\\\s\\\\24 x\\2C\\5Cy") == "C:\\s\\24 x,\\y"


def test_a_fixture_round_trips_without_an_assertion():
    spec = {"name": "Setup", "description": "d", "steps": [{"vi": D + "Create.vi"}]}
    r = roundtrip(spec)
    assert "assert" not in r.spec and r.notes == [] and r.spec["name"] == "Setup"
