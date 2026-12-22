"""Offline tests of the spec values that need nodes, several mocks, expected
errors and class chains (spec.py), and their way back (respec.py)."""

import re
from pathlib import Path

import pytest

from lunit_mcp import respec as R
from lunit_mcp import spec as S

from test_spec import (D, ERRROWS, MK, REPORTS, VERIFY, VILIB, _lmock_exists, build,  # noqa: F401
                       calls, report, scalar, term)
from test_respec import MOCKS, norm, read, resolve

ERR = [term(0, "out", 2, "error out", ERRROWS("error out")),
       term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)"))]


def head(idx, d, rule, label, cls_name):
    return (f"\x1eT\t{idx}\t{d}\t{rule}\t{label}\t{cls_name}\n"
            f"{label}\tLabVIEW Class Instance\t\t\n")


def state(label):
    return (f"{label}\tCluster\tState.ctl\t\n{label}.Power\tDouble Float\t\t\n"
            f"{label}.Mode\tEnum U16\t\t\x1fIdle\x1fRun\n")


EXTRA = {
    D + "Set State.vi": report("Set State.vi", *ERR, term(11, "in", 1, "State", state("State")),
                               term(3, "out", 2, "State [now]", state("State [now]"))),
    D + "Set Time.vi": report("Set Time.vi", *ERR, term(11, "in", 1, "When", scalar("When", "Timestamp")),
                              term(3, "out", 2, "Then", scalar("Then", "Timestamp"))),
    D + "Now.vi": report("Now.vi", term(3, "out", 2, "Out", scalar("Out", "Double Float"))),
    D + "Use Child.vi": report("Child.lvclass:Use.vi", *ERR, head(11, "in", 1, "Base in", "Base.lvclass:"),
                               head(3, "out", 2, "Base out", "Base.lvclass:")),
    D + "Make Child.vi": report("Child.lvclass:Make.vi", *ERR, head(3, "out", 2, "Child out", "Child.lvclass:")),
    D + "Make Other.vi": report("Other.lvclass:Make.vi", *ERR, head(3, "out", 2, "Other out", "Other.lvclass:")),
}
FIELDS = "Scenario\tString\t\t\nPower\tDouble Float\t\t\n" + state("State")


@pytest.fixture(autouse=True)
def _reports(monkeypatch):
    for k, v in EXTRA.items():
        monkeypatch.setitem(REPORTS, k, v)


def equal(steps, actual, expected):
    return {"name": "Test X", "description": "d", "steps": steps,
            "assert": {"kind": "equal", "actual": actual, "expected": expected, "description": "x"}}


def back(xml):
    find = lambda q: resolve(q) if ":" in q else Path(D + q)  # noqa: E731
    return R.from_aixml(xml, read, find, MOCKS)


def test_case_field_inside_a_cluster_round_trips():
    spec = equal([{"vi": D + "Set State.vi", "in": {"State": {"Power": "@Power", "Mode": "Run"}}}],
                 "@State [now].Power", "@Power")
    _, xml = build(spec, FIELDS)
    assert 'Bundle By Name' in xml
    r = back(xml)
    assert norm(r.spec)["steps"] == spec["steps"]
    assert r.spec["assert"]["expected"] == "@Power"


def test_field_of_a_nested_case_cluster():
    _, xml = build(equal([{"vi": D + "Set State.vi", "in": {"State": "@State"}}],
                         "@State [now].Mode", "@State.Mode"), FIELDS)
    assert back(xml).spec["assert"]["expected"] == "@State.Mode"


def test_unknown_field_inside_a_cluster_is_refused():
    with pytest.raises((ValueError, KeyError), match="Powr"):
        build(equal([{"vi": D + "Set State.vi", "in": {"State": {"Powr": 1, "Mode": "Run"}}}],
                    "@State [now].Power", 1), FIELDS)


def test_time_stamp_iso_with_zone():
    _, xml = build(equal([{"vi": D + "Set Time.vi", "in": {"When": "1904-01-01T00:01:00Z"}}],
                         "@Then", "1904-01-01T01:01:00+01:00"))
    assert xml.count("To Time Stamp") == 2
    seconds = [float(v) for v in re.findall(r'type="double"[^>]*value="([^"]+)"', xml)]
    assert seconds.count(60.0) == 2


def test_time_stamp_without_zone_is_refused():
    with pytest.raises(ValueError, match="zone"):
        build(equal([{"vi": D + "Set Time.vi", "in": {"When": "2026-01-01T00:00:00"}}], "@Then", 0))


def test_step_without_inputs_has_no_empty_inputs_attribute():
    _, xml = build(equal([{"vi": D + "Now.vi"}], "@Out", 1.0))
    assert not re.search(r'<Call target="Now.vi"[^>]*inputs=""', xml)


def test_class_chain_follows_the_class():
    steps = [{"vi": D + "Make Child.vi"}, {"vi": D + "Make Other.vi"}, {"vi": D + "Use Child.vi"}]
    b = S.Builder(read, None, VILIB, lambda c, p: (c, p) == ("child.lvclass", "base.lvclass"))
    b.is_file = lambda p: True
    xml = b.build(equal(steps, "@Base out", {"class": D + "Child.lvclass"}))
    made = dict(x.split(":", 1) for x in calls(xml)[0][2].split(","))["Child out"]
    assert f"Base in:{made}" in calls(xml)[2][1]


def test_class_chain_refuses_another_class():
    steps = [{"vi": D + "Make Other.vi"}, {"vi": D + "Use Child.vi"}]
    b = S.Builder(read, None, VILIB, lambda c, p: False)
    with pytest.raises(ValueError, match="Base"):
        b.build(equal(steps, "@Base out", {"class": D + "Child.lvclass"}))


def test_expect_error_clears_the_chain_and_round_trips():
    spec = equal([{"vi": D + "Set Time.vi", "in": {"When": 0}, "expect_error": True},
                  {"vi": D + "Now.vi"}], "@Out", 1.0)
    _, xml = build(spec)
    assert sum("Clear Errors" in t for t, _, _ in calls(xml)) == 1
    assert back(xml).spec["steps"][0]["expect_error"] is True


def test_given_error_in_round_trips():
    err = {"status": True, "code": 7, "source": "x"}
    _, xml = build(equal([{"vi": D + "Set Time.vi", "in": {"When": 0, "error in (no error)": err}}],
                         "@error out.code", 7))
    assert back(xml).spec["steps"][0]["in"]["error in (no error)"] == err


def test_two_mocks_verify_the_named_one():
    m = VERIFY["mock"]
    spec = {**VERIFY, "mocks": {"A": m, "B": {"class": m["class"]}},
            "steps": [{"vi": D + "Create.vi", "in": {"Serial": "@A"}}, {"vi": D + "Read Voltage.vi"}],
            "assert": {**VERIFY["assert"], "mock": "A"}}
    del spec["mock"]
    _, xml = build(spec)
    assert sum(t.endswith("ACreate.vi") and "Mock Serial" in t for t, _, _ in calls(xml)) == 2
    with pytest.raises((ValueError, KeyError)):
        build({**spec, "assert": {**VERIFY["assert"], "mock": "C"}})


def test_contains_matches_literal_text():
    spec = {**VERIFY, "mock": {**VERIFY["mock"], "expect": {
        "vi": "Write.vi", "in": {"write buffer": {"contains": "HE[L]"}}}}}
    REPORTS[str(VILIB / "Astemes/LMock/One Matching String Inputs.vi")] = REPORTS[
        str(VILIB / "Astemes/LMock/One Identical Inputs.vi")]
    _, xml = build(spec)
    assert "Matching String Inputs" in xml
    assert re.search(r'value="HE(\\5C|\\)\\?\[L', xml) or "HE\\5C[L\\5C]" in xml


def test_second_assertion_is_reported():
    _, xml = build(VERIFY)
    call = next(ln for ln in xml.splitlines() if "Verify.vi" in ln)
    assert any("second assertion" in n for n in back(xml.replace(call, call + "\n" + call)).notes)


def test_renamed_callee_gets_candidates():
    _, xml = build(equal([{"vi": D + "Now.vi"}], "@Out", 1.0))
    r = R.from_aixml(xml, read, lambda q: None, {}, lambda q, labels: ["C:/p/Later.vi"] if labels == {"Out"} else [])
    assert "Later.vi" in r.notes[0]


@pytest.mark.parametrize("a, node", [
    ({"kind": "equal", "actual": "@Out", "expected": "NaN"}, "Not A Number/Path/Refnum?"),
    ({"kind": "contains", "actual": "@error out.source", "expected": "out of range, x"}, "Search/Split String")])
def test_nan_and_contains_round_trip(a, node):
    steps = [{"vi": D + "Now.vi"}, {"vi": D + "Set Time.vi", "in": {"When": 0}}]
    _, xml = build({"name": "Test X", "description": "d", "steps": steps,
                    "assert": {**a, "description": "e"}})
    assert node in xml and "Pass If.vi" in xml and "Pass If Equal" not in xml
    assert back(xml).spec["assert"] == {**a, "description": "e"}


def test_contains_needs_text():
    with pytest.raises(ValueError, match="compares text"):
        build({"name": "Test X", "description": "d", "steps": [{"vi": D + "Now.vi"}],
               "assert": {"kind": "contains", "actual": "@Out", "expected": "1", "description": "e"}})
