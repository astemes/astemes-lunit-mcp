"""Offline tests of the checks before a write: cases, scope, ports, fields."""

import json
import socket

import pytest

from lunit_mcp import cases as C
from lunit_mcp import effects as E
from lunit_mcp import launcher
from lunit_mcp import params as F
from lunit_mcp import project as P
from lunit_mcp import scope as SC
from lunit_mcp import server as V
from lunit_mcp.labview import ConnectionLost

FIELDS = ("Scenario\tString\t\t\nText\tString\t\t\nState\tCluster\t\t\n"
          "State.Power\tDouble Float\t\t\nState.On\tBoolean\t\t\n")
CASE = {"Scenario": "a", "Text": "t", "State": {"Power": 1.0, "On": True}}


def test_check_names_the_nested_field():
    bad = {"Scenario": "a", "Text": "t", "State": {"Powr": 1.0, "On": True}}
    with pytest.raises(ValueError, match=r"missing State\.Power; unknown State\.Powr"):
        C.check([bad], FIELDS)
    assert C.check([CASE], FIELDS) == [CASE]


def test_hex_string_becomes_one_character_per_byte():
    text = C.check([{**CASE, "Text": {"hex": "89 50 00"}}], FIELDS)[0]["Text"]
    assert len(text) == 3 and text[1:] == "P\0"
    with pytest.raises(ValueError, match="hex digits"):
        C.check([{**CASE, "Text": {"hex": "8"}}], FIELDS)


def test_dumps_writes_uppercase_escapes():
    text = C.dumps([{"T": "\x1b\x0b\\u00ab"}])
    assert "\\u001B\\u000B\\\\u00ab" in text
    assert json.loads(text) == [{"T": "\x1b\x0b\\u00ab"}]


def test_merge_keeps_the_rest_of_a_nested_cluster():
    assert C.merge(CASE, {"State": {"Power": 2}})["State"] == {"Power": 2, "On": True}
    with pytest.raises(KeyError, match=r"State\.X"):
        C.merge(CASE, {"State": {"X": 2}})


def test_stored_colon_names_do_not_block_other_edits():
    old = [{"Scenario": "a: b", "N": 1}]
    C.check_names([{"Scenario": "a: b", "N": 2}], old)
    with pytest.raises(ValueError, match="':'"):
        C.check_names([{"Scenario": "a: c", "N": 2}], old)


def test_a_field_named_parameters_does_not_make_shape_b():
    text = "Scenario\tString\t\t\nParameters\tDouble Float\t\t\nN\tI32\t\t\n"
    assert not C.is_shape_b({"Scenario": "a", "Parameters": 1.0, "N": 2})
    assert not F.Fields(text).shape_b


def test_same_cases():
    assert C.same([{"a": 1, "b": float("nan")}], [{"a": 1.0, "b": float("nan")}])
    assert not C.same([{"a": 1}], [])


def write_with(monkeypatch, stored):
    def call(cmd, *a):
        if cmd == "write_cases":
            raise ConnectionLost("gone")
        return FIELDS
    monkeypatch.setattr(V, "_call", call)
    monkeypatch.setattr(V, "_path", lambda p: p)
    monkeypatch.setattr(V, "_read", lambda p: stored)
    return V._write("x.lvclass", [CASE], [])


def test_lost_connection_reads_back(monkeypatch):
    assert write_with(monkeypatch, [CASE]) == [CASE]
    with pytest.raises(RuntimeError, match="were not written"):
        write_with(monkeypatch, [])


def test_broken_report_names_the_broken_callee(monkeypatch, tmp_path):
    rep = "state\t0\n\x1eTest X.vi\tSubVI is not executable\n\x1eSub.vi\tMissing thing\n\x1eLMock Templates.lvlib:T.vi\tbad"
    monkeypatch.setattr(V, "_call", lambda *a: rep)
    out = V._broken_report(tmp_path / "Test X.vi")
    assert "Sub.vi: Missing thing" in out and "no broken wire" in out
    assert "LMock Templates" not in out


def test_port_in_use():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        assert "not available" in launcher.port_problem(s.getsockname()[1], 0.1)


def item(name, typ, url="", scope=None, inner=""):
    prop = f'<Property Name="NI.LibItem.Scope" Type="Int">{scope}</Property>' if scope else ""
    return f'<Item Name="{name}" Type="{typ}" URL="{url}">{prop}{inner}</Item>'


def library(path, *items):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("<Library>" + "".join(items) + "</Library>", encoding="utf-8")


@pytest.fixture
def code(tmp_path):
    vis = [("Pub", None), ("Prot", 3), ("Com", 4)]
    library(tmp_path / "Dev/Dev.lvclass",
            *(item(f"{n}.vi", "VI", f"../{n}.vi", s) for n, s in vis),
            item("Hidden", "Folder", "", 2, item("Priv.vi", "VI", "../Priv.vi")),
            '<Item Name="Friends List" Type="Friends List">'
            '<Item Name="Dev Test.lvclass" Type="Friended Library"/></Item>')
    for n in ("Pub", "Prot", "Com", "Priv"):
        (tmp_path / f"Dev/{n}.vi").touch()
    for t in ("Dev Test", "Other Test"):
        library(tmp_path / f"Tests/{t}/{t}.lvclass")
    return tmp_path


@pytest.mark.parametrize("vi, test, why", [
    ("Pub", "Other Test", None), ("Priv", "Dev Test", "private"), ("Prot", "Dev Test", "protected"),
    ("Com", "Dev Test", None), ("Com", "Other Test", "community")])
def test_scope(code, vi, test, why):
    got = SC.refusal(code / f"Dev/{vi}.vi", code / f"Tests/{test}/{test}.lvclass")
    assert (got is None) if why is None else (got and why in got)


def test_scope_of_a_private_class_in_a_library(code):
    library(code / "Dev.lvlib", item("Dev.lvclass", "LVClass", "../Dev/Dev.lvclass", 2))
    got = SC.refusal(code / "Dev/Pub.vi", code / "Tests/Dev Test/Dev Test.lvclass")
    assert got and "Dev.lvclass is private in Dev.lvlib" in got


def test_interface_marker(tmp_path):
    f = tmp_path / "I.lvclass"
    f.write_text('<Property Name="NI.LVClass.IsInterface" Type="Bool">true</Property>')
    assert P.is_interface(f)
    f.write_text("<Library/>")
    assert not P.is_interface(f)


def test_own_dynamic_dispatch_is_listed(tmp_path):
    rep = E.Report(own={"Write.vi"})
    assert "test double child" in E.format_report(tmp_path / "X.vi", rep)
