"""Offline tests of the checks before a write: cases, scope, ports, fields."""

import json
import os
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


def test_scope_reads_a_folder_again_only_when_it_changes(code, monkeypatch):
    vi, user = code / "Dev/Priv.vi", code / "Tests/Dev Test/Dev Test.lvclass"
    SC._listed.cache_clear()
    assert SC.refusal(vi, user)
    scans = []
    scandir = SC.os.scandir
    monkeypatch.setattr(SC.os, "scandir", lambda d: scans.append(d) or scandir(d))
    assert SC.refusal(vi, user)
    assert not [d for d in scans if str(d).startswith(str(code))]
    library(code / "New.lvlib", item("Dev.lvclass", "LVClass", "../Dev/Dev.lvclass", 2))
    assert "New.lvlib" in SC.refusal(code / "Dev/Pub.vi", user)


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


@pytest.fixture
def helper_class(tmp_path, monkeypatch):
    """A test class with a private helper, below a parent in a made-up vi.lib."""
    vilib = tmp_path / "vi.lib"
    vilib.mkdir()
    (vilib / "Base.lvclass").write_text('<Library><Item Name="Run.vi" Type="VI" URL="../Run.vi"/></Library>',
                                        encoding="utf-8")
    (vilib / "Test Case.lvclass").write_text(
        '<Library><Item Name="Base.lvclass" Type="Parent" URL="../Base.lvclass"/>'
        '<Item Name="Suite.vi" Type="VI" URL="../Suite.vi"/></Library>', encoding="utf-8")
    cls = tmp_path / "T" / "T.lvclass"
    cls.parent.mkdir()
    cls.write_text(
        '<Library><Item Name="Test Case.lvclass" Type="Parent" URL="/&lt;vilib&gt;/Test Case.lvclass"/>'
        '<Item Name="Make File.vi" Type="VI" URL="../Make File.vi">'
        '<Property Name="NI.LibItem.Scope" Type="Int">2</Property></Item>'
        '<Item Name="Open.vi" Type="VI" URL="../Open.vi"/>'
        '<Item Name="Test A.vi" Type="VI" URL="../Test A.vi"/></Library>', encoding="utf-8")
    for n in ("Make File.vi", "Open.vi", "New.vi", "Run.vi"):
        (cls.parent / n).write_bytes(b"")
    (cls.parent / "Test A.vi").write_bytes(b"..Make File.vi..")
    monkeypatch.setattr(V, "VILIB", vilib)
    monkeypatch.setattr(V, "_path", lambda p: str(p))
    monkeypatch.setattr(V, "_unload", lambda cls, names: "")
    return cls


def test_classes_of_one_name_do_not_share_generated_files():
    a, b = P.Path("C:/a/T/T.lvclass"), P.Path("C:/b/T/T.lvclass")
    assert V._aixml_folder(a) != V._aixml_folder(b)
    assert V._aixml_folder(a) == V._aixml_folder(P.Path("c:/A/T/T.lvclass"))


def test_an_icon_shows_what_sets_the_method_apart():
    names = ["Test Set Voltage Sends Command.vi", "Test Set Voltage Returns Error.vi", "Setup.vi", "Make File.vi"]
    assert V._icon_text(names[0], names) == "Sends Command"
    assert V._icon_text(names[0], names[:1]) == "Set Voltage Sends Command"
    assert V._icon_text("Test Set Voltage.vi", names) == "Set Voltage"
    assert V._icon_text("test_me.vi", names) == ""
    assert V._icon_text("Setup.vi", names) == ""


def test_a_helper_is_reported_as_private(helper_class, monkeypatch):
    rep = "retyped\t0\nerror out\t1\nicon\tok\nstate\t1\noverride\t0\nhelper\t1\n"
    monkeypatch.setattr(V, "_call", lambda *a: rep)
    out = V.lunit_add_test_methods(str(helper_class), [str(helper_class.parent / "New.vi")], run=False)
    assert out == "New.vi: executable; a private helper of the class, not run as a test"


def test_a_helper_may_not_replace_a_part_of_lunit(helper_class, monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(V, "_call", lambda *a: called.append(a))
    for vi, why in ((helper_class.parent / "Run.vi", "a method of LUnit's test case"),
                    (tmp_path / "Loose.vi", "saved next to its class")):
        with pytest.raises(Exception, match=why):
            V.lunit_add_test_methods(str(helper_class), [str(helper_class.parent / "Test A.vi"), str(vi)])
    assert not called


def test_removing_a_helper_names_its_callers(helper_class, monkeypatch):
    monkeypatch.setattr(V, "_call", lambda *a: "Make File.vi\n")
    out = V.lunit_remove_test_method(str(helper_class), "Make File")
    assert "still call it, broken until it is back: Test A.vi" in out
    with pytest.raises(Exception, match="private helpers"):
        V.lunit_remove_test_method(str(helper_class), "Open.vi")


def test_a_removal_says_what_became_of_the_file(helper_class, monkeypatch):
    file = helper_class.parent / "Test A.vi"
    monkeypatch.setattr(V, "_call", lambda *a: "Test A.vi\n")
    monkeypatch.setattr(V, "_unload", lambda cls, names: file.write_bytes(b"") and "" or "")  # the IDE writes it back
    assert "Deleted the file" in V.lunit_remove_test_method(str(helper_class), "Test A")
    assert not file.exists()

    file.write_bytes(b"")
    monkeypatch.setattr(V, "_delete", lambda f: False)
    out = V.lunit_remove_test_method(str(helper_class), "Test A")
    assert "WARNING the file is still there: Test A.vi" in out and "Deleted" not in out


def test_a_file_that_is_no_member_is_not_removed(helper_class, monkeypatch):
    called = []
    monkeypatch.setattr(V, "_call", lambda *a: called.append(a))
    (helper_class.parent / "Test Left.vi").write_bytes(b"")
    with pytest.raises(Exception, match="not a member of T.lvclass"):
        V.lunit_remove_test_method(str(helper_class), "Test Left")
    assert not called


BUILD = ("T.lvclass:Build Parameters.vi\n\x1eP\t4815\n\x1eT\t2\tout\t2\tArray out\t\nArray out\tArray\t\t\n"
         "Array out[].\tCluster\t\t\nArray out[]..Scenario\tString\t\t\n\x1eT\t10\tin\t1\tArray in\t\n"
         "Array in\tArray\t\t\nArray in[].\tCluster\t\t\nArray in[]..Scenario\tString\t\t\n"
         "Array in[]..Parameters\tCluster\tT.lvclass:Parameters.ctl\t\nArray in[]..Parameters.In\tDouble Float\t\t\n")


def test_fields_of_computed_cases_come_from_build_parameters():
    assert C.element_rows(BUILD) == "Scenario\tString\t\t\nParameters.In\tDouble Float\t\t\n"
    assert C.element_rows("X.vi\n\x1eP\t4815\n\x1eT\t0\tin\t1\tN\t\nN\tI32\t\t\n") == ""


def computed_class(monkeypatch, helper_class, names="a\nb\n", computed=True, terms="", sent=None):
    """The helper class, with cases that a VI computes (or an empty constant)."""
    def call(cmd, *args):
        if sent is not None:
            sent.append((cmd, *args))
        if cmd in ("read_cases", "describe") and computed:
            raise RuntimeError("LabVIEW error 5300: Find Parameters Constant.vi: ...")
        return {"read_cases": "[]", "names": names, "terminals": terms, "unsaved": ""}.get(cmd, "ok")
    monkeypatch.setattr(V, "_call", call)
    monkeypatch.setattr(V, "_project", "P.lvproj")
    monkeypatch.setattr(V, "_reload", lambda: None)
    return str(helper_class)


def test_computed_cases_are_listed_and_not_edited(helper_class, monkeypatch):
    sent = []
    cls = computed_class(monkeypatch, helper_class, sent=sent)
    assert V.lunit_get_test_cases(cls).splitlines() == [
        "2 cases, computed when the test runs (not editable)", '#0 "a"', '#1 "b"']
    monkeypatch.setattr(V, "_describe", lambda c: "Scenario\tString\t\t\n")
    with pytest.raises(Exception, match="Nothing was changed"):
        V.lunit_add_parameter(cls, "New", "DBL")
    with pytest.raises(Exception, match="5300"):
        V.lunit_set_test_cases(cls, [])
    with pytest.raises(Exception, match="computes its cases already"):
        V.lunit_set_case_source(cls, str(helper_class.parent / "Make File.vi"))
    assert not {c for c, *_ in sent} & {"edit_field", "write_cases", "set_case_source"}


ERR_T = "\x1eT\t{}\t{}\t2\t{}\t\n{}\tCluster\t\t\n"
ARR_T = "\x1eT\t3\tout\t2\tCases\t\nCases\tArray\t\t\nCases[].K\tCluster\t\t\nCases[].K.Scenario\tString\t\t\n"


def test_a_case_source_must_fit_parameters_vi(helper_class, monkeypatch):
    ok = ("T.lvclass:Make File.vi\n" + ERR_T.format(8, "in", *["error in (no error)"] * 2)
          + ERR_T.format(0, "out", *["error out"] * 2) + ARR_T)
    source = str(helper_class.parent / "Make File.vi")

    def run(terms, names="a\n", vi=source):
        V._TERMS.clear()
        sent = []
        cls = computed_class(monkeypatch, helper_class, names, False, terms, sent)
        return V.lunit_set_case_source(cls, vi), sent

    out, sent = run(ok)
    assert "1 cases now" in out and ("set_case_source", str(helper_class), source, "Cases") in sent
    assert "WARNING no case" in run(ok, names="")[0]
    for terms, vi, why in ((ok.replace(ARR_T, ""), source, "0 array outputs"),
                           (ok + "\x1eT\t9\tin\t1\tFolder\t\nFolder\tPath\t\t\n", source, "required inputs .Folder"),
                           (ok, str(helper_class.parent / "New.vi"), "not a member")):
        with pytest.raises(Exception, match=why):
            run(terms, vi=vi)


def test_a_run_waits_for_the_second_of_the_last_save(helper_class, monkeypatch):
    slept = []
    monkeypatch.setattr(P.time, "sleep", slept.append)
    monkeypatch.setattr(P.time, "time", lambda: 2000.25)
    for saved, wait in ((2000.1, 0.75), (1999.9, 0), (2005.0, 0)):   # just now, before, clock ahead
        for f in helper_class.parent.iterdir():
            os.utime(f, (saved, saved))
        assert P.settle(helper_class) == wait
    assert slept == [0.75]


def test_a_class_without_cases_is_named_after_a_run(monkeypatch, tmp_path):
    def cls(name):
        p = tmp_path / f"{name}.lvclass"
        return P.TestClass(p, [p.with_name("Test A.vi")])
    monkeypatch.setattr(P, "parameterized_tests", lambda t: [cls("Ran"), cls("Empty"), cls("Fails")])

    def names(cmd, path):
        if "Fails" in path:
            raise RuntimeError("LabVIEW error 7: folder not found")
        return ""
    monkeypatch.setattr(V, "_call", names)
    assert V._without_cases(tmp_path / "P.lvproj", {"Ran.lvclass"}) == [
        "\nWARNING Empty.lvclass tested nothing: it has no cases",
        "\nWARNING Fails.lvclass tested nothing: making its cases fails: LabVIEW error 7: folder not found"]
