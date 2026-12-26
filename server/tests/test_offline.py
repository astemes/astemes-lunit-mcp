"""Tests that need no LabVIEW. Run: uv run --with pytest pytest tests"""

import math
from pathlib import Path

from lunit_mcp import cases as C
from lunit_mcp import methods as M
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


def test_scenario_with_colon_refused():
    import pytest
    C.check_names([{"Scenario": "ok, spec", "Parameters": {"In": 1}}, {"Scenario": "x", "In": 2}])
    with pytest.raises(ValueError, match="#1"):
        C.check_names([{"Scenario": "ok", "In": 1}, {"Scenario": "Reply: negative", "Parameters": {"In": 2}}])
    C.check_names([{"Input": 1.0}])  # no Scenario field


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


def test_listing_marks_repeated_names():
    cs = [{"Net": "A", "V": 1}, {"Net": "B", "V": 2}, {"Net": "A", "V": 3}]
    assert C.listing(cs, ["Net A", "Net B", "Net A"]) == [
        '#0 "Net A": Net=A, V=1', '#1 "Net B": Net=B, V=2',
        '#2 "Net A": Net=A, V=3  (same name as #0)']
    # names that do not map 1:1 to cases are not shown
    assert C.listing(cs, ["x"]) == ["#0: Net=A, V=1", "#1: Net=B, V=2", "#2: Net=A, V=3"]
    assert C.parse_names("a\nb\n") == ["a", "b"]


def test_failures_grouped_by_case():
    from lunit_mcp.report import Failure, Result
    from lunit_mcp.server import failure_lines

    def f(m, i, msg):
        return Failure("T.lvclass", f"{m}:{i} - n{i}", m, i, f"n{i}", "Failed", [msg])
    res = Result(failures=[f("A.vi", 1, "x"), f("B.vi", 1, "y"), f("A.vi", 2, "z")],
                 methods={"T.lvclass": {"A.vi", "B.vi", "C.vi"}})
    cases = [{"V": 0}, {"V": 1}, {"V": 2}]
    assert failure_lines(res, lambda s: cases) == [
        "FAIL T #1 'n1' in A.vi, B.vi (2 of 3 methods) [V=1]",
        "  A.vi: x", "  B.vi: y",
        "FAIL T #2 'n2' in A.vi (1 of 3 methods) [V=2]",
        "  z"]


def test_project_finds_parameterized_classes(tmp_path):
    from lunit_mcp import project as P

    def cls(rel, members, params_vi=True):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("<Library>" + "".join(
            f'<Item Name="{m}" Type="VI" URL="../{m}"/>' for m in members) + "</Library>")
        if params_vi:
            (f.parent / "Parameters.vi").write_text("")

    cls("T/A/A.lvclass", ["Parameters.vi", "Build Parameters.vi", "Test One.vi", "test two.vi"])
    cls("T/B/B.lvclass", ["Test X.vi"], params_vi=False)          # plain test class
    cls("L/C/C.lvclass", ["Parameters.vi", "Test Y.vi"])           # inside a library
    (tmp_path / "L" / "L.lvlib").write_text(
        '<Library><Item Name="C.lvclass" Type="LVClass" URL="../C/C.lvclass"/></Library>')
    (tmp_path / "p.lvproj").write_text(
        '<Project><Item Name="My Computer" Type="My Computer">'
        '<Item Name="A.lvclass" Type="LVClass" URL="../T/A/A.lvclass"/>'
        '<Item Name="B.lvclass" Type="LVClass" URL="../T/B/B.lvclass"/>'
        '<Item Name="L.lvlib" Type="Library" URL="../L/L.lvlib"/>'
        '<Item Name="x.lvclass" Type="LVClass" URL="/&lt;vilib&gt;/x.lvclass"/>'
        '</Item></Project>')
    ts = P.parameterized_tests(tmp_path / "p.lvproj")
    assert [(t.path.name, t.methods) for t in ts] == [
        ("A.lvclass", ["Test One.vi", "test two.vi"]), ("C.lvclass", ["Test Y.vi"])]


def test_param_fields_and_checks():
    from lunit_mcp import params as F
    f = F.Fields(_rows(("Scenario", "String"), ("Parameters.In", "Double Float"),
                       ("Parameters.M.Hi", "U32"), ("Parameters.Ch", "Array"),
                       ("Parameters.Ch[].x.P", "I32")))
    assert f.shape_b and f.labels == ["In", "M", "Ch"]
    F.check_add(f, "Tol")
    for bad in ["In", "Scenario", "", " x", "a.b"]:
        try:
            F.check_add(f, bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    try:
        F.check_remove(f, "Hi")  # nested: not editable here
    except ValueError as e:
        assert "nested" in str(e)
    assert F.argument("U16", None, f) == ("carrier:U16", [])
    assert F.argument("enum", ["A | B", "C"], f) == ("carrier:enum", ["A | B", "C"])
    assert F.argument("like:M", None, f) == ("field:M", [])
    for t, items in [("enum", None), ("enum", ["a", "a"]), ("DBL", ["x"]), ("float", None)]:
        try:
            F.argument(t, items, f)
        except ValueError:
            pass
        else:
            raise AssertionError(t)
    assert F.check_default("U8", None, 255) == 255
    assert F.check_default("DBL", None, 1) == 1.0
    for t, v in [("U8", 256), ("I32", 1.5), ("bool", 0), ("enum", "Z")]:
        try:
            F.check_default(t, ["A"], v)
        except ValueError:
            pass
        else:
            raise AssertionError((t, v))
    assert (F.zero("enum", ["A", "B"]), F.zero("I8", None), F.zero("x.ctl", None)) == ("A", 0, None)


def test_param_case_remap():
    from lunit_mcp import params as F
    b = [{"Scenario": "s", "Parameters": {"In": 1, "Dir": "F"}}]
    a = [{"In": 1, "Dir": "F"}]
    assert F.add_field(b, "Tol", [0.5]) == [{"Scenario": "s", "Parameters": {"In": 1, "Dir": "F", "Tol": 0.5}}]
    assert F.remove_field(a, "In") == [{"Dir": "F"}]
    assert list(F.rename_field(b, "In", "Input")[0]["Parameters"]) == ["Input", "Dir"]


def test_member_vis(tmp_path):
    from lunit_mcp import project as P
    f = tmp_path / "C" / "C.lvclass"
    f.parent.mkdir()
    f.write_text('<Library><Item Name="a.vi" Type="VI" URL="../a.vi"/>'
                 '<Item Name="P.ctl" Type="VI" URL="../P.ctl"/>'
                 '<Item Name="x.vi" Type="VI" URL="/&lt;vilib&gt;/x.vi"/></Library>')
    assert P.member_vis(f) == [tmp_path / "C" / "a.vi"]


def _rows(*rows):
    # Describe Parameters.vi lines: path TAB type TAB typedef TAB items,
    # each item preceded by 0x1F.
    return "".join("\t".join([r[0], r[1], r[2] if len(r) > 2 else "",
                              "".join("\x1f" + i for i in r[3:])]) + "\n" for r in rows)


def test_describe_shape_b():
    t = _rows(("Scenario", "String"), ("Parameters.In", "Double Float"),
              ("Parameters.Direction", "Enum U16", "Direction.ctl", "F to C", "C to F"))
    assert C.describe(t).splitlines() == [
        "shape B: Scenario + Parameters (cases are flat: Scenario and the fields below)",
        "Scenario: string", "In: DBL",
        'Direction: enum ["F to C", "C to F"] (typedef Direction.ctl)']


def test_describe_shape_a_u16():
    t = _rows(("Raw", "U16"), ("Expected Error Code", "I32"))
    assert C.describe(t).splitlines()[1:] == ["Raw: U16", "Expected Error Code: I32"]


def test_describe_arrays_and_pipes():
    # Paths as Describe Parameters.vi gives them.
    t = _rows(("Net", "Enum U16", "", "A+ | B-", "C (D) | E", "None"),
              ("Channels", "Array"), ("Channels[].Ch.Port", "I32"),
              ("Channels[].Ch.Channel", "I32"),
              ("Matrix.Hi", "U32"), ("Matrix.Lo", "U32"),
              ("Relays", "Array"), ("Relays[].Numeric", "I32"),
              ("Scale", "Double Float"))
    assert C.describe(t).splitlines()[1:] == [
        'Net: enum ["A+ | B-", "C (D) | E", "None"]',
        "Channels: array of {Port: I32, Channel: I32}",
        "Matrix.Hi: U32", "Matrix.Lo: U32",
        "Relays: array of I32",
        "Scale: DBL",
        'dotted names are nested clusters: pass {"A": {"b": ...}}']



def test_save_report():
    from lunit_mcp import params as F
    r = F.parse_report("A.vi\tsaved\t1\nB.vi\tunchanged\t0\r\n\n")
    assert r == [("A.vi", "saved", False), ("B.vi", "unchanged", True)]
    assert F.report_lines(r) == ["saved: A.vi", "BROKEN, fix by hand (they use the changed field): B.vi"]


def test_create_checks():
    from lunit_mcp import params as F
    F.check_class_name("Ohm Test")
    for bad in ["", "a/b", "x.lvclass", " a", "a:b"]:
        try:
            F.check_class_name(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    adds, drop = F.plan_new_fields([{"label": "Input", "type": "DBL"},
                                    {"label": "R", "type": "DBL"},
                                    {"label": "Mode", "type": "enum", "items": ["A", "B"]}])
    assert adds == [("R", "carrier:DBL", []), ("Mode", "carrier:enum", ["A", "B"])]
    assert drop == ["Output"]
    assert F.plan_new_fields([]) == ([], [])
    assert F.plan_new_fields([{"label": "Output", "type": "DBL"}]) == ([], ["Input"])
    assert F.name_field(F.Fields(F.TEMPLATE_FIELDS)) == "Input"
    for bad in [[{"label": "Input", "type": "I32"}], [{"label": "R", "type": "DBL"}] * 2,
                [{"label": "Scenario", "type": "string"}],
                [{"label": "R", "type": "DBL", "default": 1}]]:
        try:
            F.plan_new_fields(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)


# --- test method skeletons (methods.py) ---


def test_stand_in_shape_b_typedef_enum():
    t = _rows(("Scenario", "String"), ("Parameters.In", "Double Float"),
              ("Parameters.Expected Out", "Double Float"),
              ("Parameters.Direction", "Enum U16", "Direction.ctl", "F to C", "C to F"))
    typ, val, fields = M.stand_in(t)
    # As read from the Temperature Converter fixture.
    assert typ == "cluster{cluster{double.In,double.Expected Out,uint16{F to C,C to F}.Direction}.Parameters}"
    assert val == "[[0,0,0]]"
    assert fields == ["In", "Expected Out", "Direction"]


def test_stand_in_shape_a_nested():
    t = _rows(("Raw", "U16"), ("Limits.Lo", "I32"), ("Limits.Hi", "I32"),
              ("Name", "String"), ("Relays", "Array"), ("Relays[].Numeric", "I32"))
    typ, val, fields = M.stand_in(t)
    assert typ == ("cluster{cluster{uint16.Raw,cluster{int32.Lo,int32.Hi}.Limits,"
                   "string.Name,array{int32}.Relays}.Parameters}")
    assert val == "[[0,[0,0],,[]]]"


def test_skeleton_plain_and_parameterized():
    plain = M.skeleton("Test Parse", "why", None)
    assert '_name="Test Parse.vi"' in plain and 'type="path"' in plain
    assert "Unbundle" not in plain
    par = M.skeleton("Test Convert", "", _rows(("In", "Double Float")))
    assert 'fields="Parameters.In"' in par
    assert 'outputs="Parameters.In:4110.Parameters.In"' in par


def test_skeleton_pins_pane_4815():
    # conIdx 11/3/0 are slots of 4815; without the trailer the composer picks 4833
    for xml in (M.skeleton("Test Parse", "", None),
                M.skeleton("Test Convert", "", _rows(("In", "Double Float")))):
        assert xml.rsplit("</VI>", 1)[1].strip() == '<?lvmcp pane="4815"?>'


def test_skeleton_assertions():
    import pytest
    err = M.skeleton("Test Bad Input", "", None, "error")
    assert "Pass If Specific Error.vi" in err and "Assert error:,Error Codes:" in err
    ver = M.skeleton("Test Sends", "", None, "verify")
    assert "Verify.vi" in ver and "Mock:," in ver and "Pass If Equal" not in ver
    with pytest.raises(ValueError):
        M.skeleton("Test X", "", None, "both")


def test_skeleton_refuses_comma_field():
    import pytest
    with pytest.raises(ValueError):
        M.stand_in(_rows(("a,b", "I32")))


def test_is_parameterized(tmp_path):
    f = tmp_path / "T.lvclass"
    f.write_text('<Item Name="Parameterized Test Case.lvclass" Type="Parent" URL="x"/>')
    assert M.is_parameterized(f)
    f.write_text('<Item Name="Test Case.lvclass" Type="Parent" URL="x"/>')
    assert not M.is_parameterized(f)


def test_parse_finish():
    assert M.parse_finish("retyped\t2\r\nicon\t\nstate\t1\n") == {
        "retyped": "2", "icon": "", "state": "1"}


def test_error_out_warning():
    r = M.parse_finish("retyped\t2\nerror out\t1\nicon\t\nstate\t1\n")
    assert r["error out"] == "1" and M.error_out_warning(r) == ""
    assert "expected 1" in M.error_out_warning({"error out": "0"})
    assert "predates" in M.error_out_warning({"retyped": "2"})


def _write_class(p, parent):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<Library><Item Name="Parent Libraries" Type="Parent Libraries">'
                 f'<Item Name="{parent}" Type="Parent" URL="/&lt;vilib&gt;/x/{parent}"/>'
                 '</Item></Library>', encoding="utf-8")


def test_default_project_folders(tmp_path):
    from lunit_mcp import project as P
    _write_class(tmp_path / "A Test" / "A Test.lvclass", "Test Case.lvclass")
    _write_class(tmp_path / "B Test" / "B Test.lvclass", "Parameterized Test Case.lvclass")
    _write_class(tmp_path / "Mock S" / "Mock S.lvclass", "S.lvclass")
    _write_class(tmp_path / "S" / "S.lvclass", "LabVIEW Object.lvclass")
    proj = tmp_path / "P.lvproj"
    proj.write_text(
        '<Project><Item Name="My Computer" Type="My Computer">'
        '<Item Name="Tests" Type="Folder"><Item Name="Unit" Type="Folder">'
        '<Item Name="A Test.lvclass" Type="LVClass" URL="../A Test/A Test.lvclass"/>'
        '<Item Name="B Test.lvclass" Type="LVClass" URL="../B Test/B Test.lvclass"/>'
        '</Item></Item>'
        '<Item Name="S.lvclass" Type="LVClass" URL="../S/S.lvclass"/>'
        '</Item></Project>', encoding="utf-8")
    assert P.test_folder(proj) == "Tests/Unit"
    assert P.mock_folder(proj) == "Tests/Unit/Test Doubles"
    assert P.mock_disk_folder(proj) == tmp_path
    text = proj.read_text(encoding="utf-8").replace(
        "</Item></Item>",
        '</Item><Item Name="Doubles" Type="Folder">'
        '<Item Name="Mock S.lvclass" Type="LVClass" URL="../Mock S/Mock S.lvclass"/></Item></Item>')
    proj.write_text(text, encoding="utf-8")
    assert P.mock_folder(proj) == "Tests/Doubles"


def test_default_test_folder_without_tests(tmp_path):
    from lunit_mcp import project as P
    proj = tmp_path / "P.lvproj"
    proj.write_text('<Project><Item Name="My Computer" Type="My Computer"/></Project>',
                    encoding="utf-8")
    assert P.test_folder(proj) == "Tests"
    assert P.mock_folder(proj) == "Tests/Test Doubles"
    assert P.mock_disk_folder(proj) == tmp_path / "Tests"


def test_side_effects_walk(tmp_path):
    from lunit_mcp import effects as E
    T = chr(9)
    (tmp_path / "Driver").mkdir()
    (tmp_path / "Driver" / "Driver.lvclass").write_text("x")
    (tmp_path / "Serial" / "Serial.lvclass").mkdir(parents=True)
    root = tmp_path / "Driver" / "Read Voltage.vi"
    helper = tmp_path / "Driver" / "Log.vi"
    read = tmp_path / "Serial" / "Serial.lvclass" / "Read.vi"
    vilib = r"C:\LV\vi.lib\Utility\system.llb\System Exec.vi"
    diagrams = {
        root: [("DynamicDispatchSubVI", "Read.vi", str(read)),
               ("SubVI", "Log.vi", str(helper)),
               ("FormatScanString", "Scan From String", "")],
        helper: [("Function", "Open/Create/Replace File", ""),
                 ("SubVI", "System Exec.vi", vilib)],
        read: [("Function", "VISA Read", "")],
    }

    def nodes_of(p):
        return "".join(f"{c}{T}{label}{T}{v}\n" for c, label, v in diagrams[p])

    rep = E.walk(root, nodes_of)
    kinds = {(e.kind, e.what, e.seam) for e in rep.effects}
    assert ("file I/O", "Open/Create/Replace File", None) in kinds
    assert ("command line", "System Exec.vi", None) in kinds
    assert ("instrument I/O", "VISA Read", "Serial.lvclass") in kinds
    assert rep.seams == {"Serial.lvclass": {"Read.vi"}}
    text = E.format_report(root, rep)
    assert "Stop and ask" in text and "Serial.lvclass: Read.vi" in text


def test_project_vi_never_classified_by_name():
    from lunit_mcp import effects as E
    assert E.classify("SubVI", "Delete.vi", r"C:\proj\My.lvclass\Delete.vi") is None
    assert E.classify("SubVI", "Delete.vi", r"C:\LV\vi.lib\x\Delete.vi") == "file I/O"
    assert E.classify("GlobalVariable", "", "") == "global variable"
    assert E.classify("Function", "Delete From Array", "") is None
    lib = r"C:\LV\vi.lib\Utility\config.llb"
    assert E.classify("SubVI", "x", lib + r"\Not A Config Data Refnum.vi") is None
    assert E.classify("SubVI", "x", lib + r"\Read Key (Double).vi") == "file I/O"


def test_create_test_refuses_long_class_path(tmp_path):
    import pytest
    from lunit_mcp import server as S
    deep = tmp_path / ("d" * 120) / ("e" * 60)
    with pytest.raises(Exception, match="too long"):
        S.lunit_create_test(str(tmp_path / "p.lvproj"), "Example Instrument Driver Output Action Parameterized Test",
                            str(deep), parameterized=False)


def _mock_project(tmp_path, parents):
    d = tmp_path / "Mock Serial"
    d.mkdir()
    items = "".join(f'<Item Name="{n}" Type="Parent" URL="x"/>' for n in parents)
    (d / "Mock Serial.lvclass").write_text(
        f'<Library LVVersion="20008000">{items}<Item Name="Read.vi" Type="VI" URL="../Read.vi"/></Library>',
        encoding="utf-8")
    (d / "Read.vi").write_bytes(b"")
    proj = tmp_path / "p.lvproj"
    proj.write_text('<Project><Item Name="My Computer" Type="My Computer"><Item Name="Doubles" Type="Folder">'
                    '<Item Name="Mock Serial.lvclass" Type="LVClass" URL="../Mock Serial/Mock Serial.lvclass"/>'
                    '</Item></Item></Project>', encoding="utf-8")
    return proj, d / "Mock Serial.lvclass"


def test_update_mock_refuses_a_class_that_is_not_a_mock(tmp_path, monkeypatch):
    import pytest
    from lunit_mcp import server as S
    monkeypatch.setattr(S, "_project", None)
    proj, cls = _mock_project(tmp_path, ["Serial.lvclass"])
    with pytest.raises(Exception, match="not an LMock mock"):
        S.lmock_update_mock(str(proj), str(cls))


def test_update_mock_checks_the_installed_lmock(tmp_path, monkeypatch):
    import pytest
    from lunit_mcp import server as S
    monkeypatch.setattr(S, "_project", None)
    exe = tmp_path / "LabVIEW" / "LabVIEW.exe"
    lmock = exe.parent / "vi.lib" / "Astemes" / "LMock"
    lmock.mkdir(parents=True)
    exe.write_bytes(b"")
    monkeypatch.setattr(S.launcher, "_labview_exe", lambda: exe)
    monkeypatch.setattr(S, "_call", lambda cmd, *args: "Mock Serial.lvclass")
    proj, cls = _mock_project(tmp_path, ["Mock.lvclass", "Serial.lvclass"])
    # LMock before 1.4.18 has the updater, but leaves the mock incomplete on disk.
    (lmock / "LMock Update Mock Class In Project.vi").write_bytes(b"")
    with pytest.raises(Exception, match="1.4.18 or later"):
        S.lmock_update_mock(str(proj), str(cls))
    for vi in ("LMock Save Updated Mock.vi",    # 1.4.18 to 1.5.0
               "LMock Add Missing Methods.vi"):  # 1.5.1 and later
        (lmock / vi).write_bytes(b"")
        assert "updated Mock Serial.lvclass" in S.lmock_update_mock(str(proj), str(cls))
        (lmock / vi).unlink()


def test_update_mock_reports_added_and_removed_files(tmp_path, monkeypatch):
    from lunit_mcp import server as S
    monkeypatch.setattr(S, "_project", None)
    # No LabVIEW here: the check of the installed LMock is skipped.
    monkeypatch.setattr(S.launcher, "_labview_exe", lambda: tmp_path / "LabVIEW.exe")
    proj, cls = _mock_project(tmp_path, ["Mock.lvclass", "Serial.lvclass"])
    sent = []

    def fake(cmd, *args):
        sent.append((cmd, *args))
        (cls.parent / "Read.vi").unlink()
        (cls.parent / "Flush.vi").write_bytes(b"")
        return "Mock Serial.lvclass"

    monkeypatch.setattr(S, "_call", fake)
    out = S.lmock_update_mock(str(proj), str(cls))
    assert sent == [("update_mock", str(proj.resolve()), str(cls.resolve()))]
    assert "project folder: Doubles" in out
    assert "added: Flush.vi" in out and "removed: Read.vi" in out


def test_server_in_another_project_is_refused(tmp_path, monkeypatch):
    import pytest
    from lunit_mcp import server as S
    a, b = tmp_path / "a.lvproj", tmp_path / "b.lvproj"
    a.write_text("<Project/>")
    b.write_text("<Project/>")
    monkeypatch.setattr(S, "_project", str(b))

    class Fake:
        port = 1
        def call(self, cmd, *args):
            return str(a) if cmd == "project" else "ok"
    monkeypatch.setattr(S, "_lv", Fake())
    with pytest.raises(RuntimeError, match="runs in"):
        S._call("names", "x")
    assert S._call("ping") == "ok"
    monkeypatch.setattr(S, "_project", str(a))
    assert S._call("names", "x") == "ok"


def test_missing_overrides(tmp_path):
    from lunit_mcp import impact as I
    (tmp_path / "Serial").mkdir()
    dyn = '<Property Name="NI.ClassItem.IsStaticMethod" Type="Bool">false</Property>'
    (tmp_path / "Serial" / "Serial.lvclass").write_text(
        f'<Library><Item Name="Read.vi" Type="VI" URL="../Read.vi">{dyn}</Item>'
        f'<Item Name="Flush.vi" Type="VI" URL="../Flush.vi">{dyn}</Item></Library>', encoding="utf-8")
    (tmp_path / "Sim").mkdir()
    (tmp_path / "Sim" / "Sim.lvclass").write_text(
        '<Library><Item Name="Serial.lvclass" Type="Parent" URL="../../Serial/Serial.lvclass"/>'
        '<Item Name="Read.vi" Type="VI" URL="../Read.vi"/></Library>', encoding="utf-8")
    miss = I.missing_overrides(tmp_path / "Sim" / "Sim.lvclass")
    assert [(p.name, m) for p, m in miss] == [("Serial.lvclass", ["Flush.vi"])]
