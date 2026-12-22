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
from lunit_mcp.report import parse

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
    rep = ("state\t0\n\x1eTest X.vi\tSubVI is not executable\n\x1eSub.vi\tMissing thing\n"
           "\x1eLMock Templates.lvlib:T.vi\tbad")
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


def test_an_effect_reached_both_ways_is_the_codes_own(tmp_path):
    for c in ("Driver", "Port"):
        (tmp_path / c).mkdir()
        (tmp_path / c / f"{c}.lvclass").write_text("<Library/>", encoding="utf-8")
    root, send, log = (tmp_path / "Driver/Run.vi", tmp_path / "Port/Send.vi", tmp_path / "Log.vi")
    step = tmp_path / "Step.vi"
    diagrams = {root: [("DynamicDispatchSubVI", "", send), ("SubVI", "", step)],
                send: [("SubVI", "", log)], step: [("SubVI", "", log)],
                log: [("Function", "Write to Text File", "")]}
    rep = E.walk(root, lambda p: "".join(f"{c}\t{n}\t{v}\n" for c, n, v in diagrams[p]))
    assert [(e.kind, e.chain, e.seam) for e in rep.effects] == [
        ("file I/O", ["Run.vi", "Step.vi", "Log.vi"], None)]
    assert "SIDE EFFECTS IN THE CODE" in E.format_report(root, rep)


def test_an_unreadable_vi_is_reported_not_fatal(tmp_path):
    root, locked = tmp_path / "Run.vi", tmp_path / "Locked.vi"

    def nodes(p):
        if p == locked:
            raise RuntimeError("LabVIEW error 1040: password")
        return f"SubVI\t\t{locked}\n"
    text = E.format_report(root, E.walk(root, nodes))
    assert "as far as it was read" in text and "Run.vi > Locked.vi: LabVIEW error 1040" in text
    with pytest.raises(RuntimeError):
        E.walk(locked, nodes)


def test_a_project_folder_named_resource_is_no_library():
    assert not E.is_library(r"C:\proj\resource\Read.vi")
    assert E.is_library(r"C:\Program Files\National Instruments\LabVIEW 2026\resource\dialog\X.vi")
    assert E.is_library(r"C:\Program Files\National Instruments\LabVIEW 2026\vi.lib\X.vi")


def test_names_and_folders_with_an_ampersand(tmp_path):
    (tmp_path / "R&D").mkdir()
    (tmp_path / "R&D" / "Base.lvclass").write_text("<Library/>", encoding="utf-8")
    child = tmp_path / "Child.lvclass"
    child.write_text('<Library><Item Name="Base.lvclass" Type="Parent" URL="../R&amp;D/Base.lvclass"/>'
                     '<Item Name="Mock.lvclass" Type="Parent" URL="/&lt;vilib&gt;/Astemes/Mock.lvclass"/>'
                     '</Library>', encoding="utf-8")
    assert P.parent_items(child) == [("Base.lvclass", tmp_path / "R&D" / "Base.lvclass"), ("Mock.lvclass", None)]


@pytest.mark.parametrize("name, runs", [("Test A.vi", True), ("__test b.vi", True), ("test.vi", True),
                                        ("Setup.vi", False), ("My Test.vi", False), ("Test A.vit", False)])
def test_which_members_lunit_runs(name, runs):
    assert P.is_test_method(name) is runs


def test_report_with_bytes_xml_does_not_allow():
    text = ('<testsuites><testsuite name="T.lvclass"><testcase name="Test A.vi" status="Failed" time="0">'
            '<failure type="Pass if Equal" message="Expected: \x89PNG\x01&#x2;&#10;Actual: x"/></testcase>'
            '</testsuite></testsuites>')
    assert parse(text).failures[0].messages == ["Pass if Equal: Expected: \x89PNG\\01\\02; Actual: x"]


def test_names_that_cannot_be_read_do_not_fail_a_write(monkeypatch):
    def lost(cmd, *args):
        raise ConnectionLost("broke")
    monkeypatch.setattr(V, "_call", lost)
    assert V._names("T.lvclass") is None


def test_a_failed_create_is_rolled_back_whatever_failed(monkeypatch, tmp_path):
    proj = tmp_path / "P.lvproj"
    proj.write_text("<Project/>", encoding="utf-8")
    monkeypatch.setattr(V, "_project", None)
    monkeypatch.setattr(V, "_undo_create", lambda *a: "rolled back")

    def fail(*a):
        raise ConnectionLost("LabVIEW went away")
    monkeypatch.setattr(V, "_create_test", fail)
    with pytest.raises(Exception, match="went away. rolled back"):
        V.lunit_create_test(str(proj), "New Test", str(tmp_path))


def test_the_same_project_in_another_spelling(monkeypatch, tmp_path):
    proj = tmp_path / "P.lvproj"
    proj.write_text("<Project/>", encoding="utf-8")
    monkeypatch.setattr(V, "_project", str(proj))
    monkeypatch.setattr(V, "_path", lambda p: str(tmp_path / "." / "sub" / ".." / "P.lvproj"))
    (tmp_path / "sub").mkdir()
    assert V._use_project("P.lvproj") == str(proj)


def test_start_refuses_a_path_that_is_no_project(monkeypatch, tmp_path):
    monkeypatch.setattr(V, "_project", "kept")
    with pytest.raises(Exception, match="not a .lvproj"):
        V.lunit_start_server(str(tmp_path / "X.lvclass"))
    assert V._project == "kept"


@pytest.mark.parametrize("index", ["first", [0, "x"]])
def test_update_names_a_bad_index(monkeypatch, index):
    monkeypatch.setattr(V, "_read", lambda c: [{"A": 1}])
    with pytest.raises(Exception, match='a number, a list of numbers or "all"'):
        V.lunit_update_test_case("T.lvclass", index, {"A": 2})
