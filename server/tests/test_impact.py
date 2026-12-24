"""Offline tests of impact.py on a made-up project (files only, fake diagrams)."""

from pathlib import Path

import pytest

from lunit_mcp import impact as I


def cls_xml(members, parents=()):
    items = "".join(f'<Item Name="{n}" Type="Parent" URL="{u}"/>' for n, u in parents)
    vis = "".join(f'<Item Name="{m}" Type="VI" URL="../{m}"/>' for m in members)
    return f'<?xml version="1.0"?><Library LVVersion="1"><Property Name="x"/>{items}{vis}</Library>'


@pytest.fixture
def proj(tmp_path):
    def mk(rel, members, parents=()):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(cls_xml(members, parents), encoding="utf-8")
        for m in members:
            (f.parent / m).write_bytes(b"")
        return f
    mk("Serial/Serial.lvclass", ["Read.vi", "Write.vi"])
    mk("Mock Serial/Mock Serial.lvclass", ["Create.vi", "Read.vi", "When Read.vi"],
       [("Mock.lvclass", "/&lt;vilib&gt;/Astemes/LMock/Mock.lvclass"),
        ("Serial.lvclass", "../../Serial/Serial.lvclass")])
    mk("Sim/Sim Serial.lvclass", ["Read.vi"], [("Serial.lvclass", "../../Serial/Serial.lvclass")])
    mk("Driver/Driver.lvclass", ["Create.vi", "Read Voltage.vi", "Parse.vi"])
    mk("Tests/Driver Test.lvclass", ["Test A.vi", "Test B.vi", "Setup.vi"],
       [("Test Case.lvclass", "/&lt;vilib&gt;/Astemes/LUnit/Test Case.lvclass")])
    lv = tmp_path / "P.lvproj"
    urls = ["Serial/Serial.lvclass", "Mock Serial/Mock Serial.lvclass", "Sim/Sim Serial.lvclass",
            "Driver/Driver.lvclass", "Tests/Driver Test.lvclass"]
    lv.write_text('<?xml version="1.0"?><Project><Item Name="My Computer" Type="My Computer">'
                  + "".join(f'<Item Name="{Path(u).name}" Type="LVClass" URL="../{u}"/>' for u in urls)
                  + "</Item></Project>", encoding="utf-8")
    t = tmp_path
    diagrams = {
        t / "Tests/Test A.vi": [t / "Mock Serial/Create.vi", t / "Driver/Read Voltage.vi"],
        t / "Tests/Test B.vi": [t / "Driver/Create.vi"],
        t / "Driver/Read Voltage.vi": [t / "Driver/Parse.vi", t / "Serial/Read.vi"],
        t / "Driver/Create.vi": [],
    }

    def nodes_of(vi):
        return "".join(f"SubVI\t\t{c}\n" for c in diagrams.get(Path(vi), []))
    return lv, nodes_of, t


def test_class_change_lists_mock_children_and_tests(proj):
    lv, nodes_of, t = proj
    rep = I.find(lv, I.changes([str(t / "Serial/Serial.lvclass")]), nodes_of)
    assert [m.name for m, _ in rep.mocks] == ["Mock Serial.lvclass"]
    assert [c.name for c, _ in rep.children] == ["Sim Serial.lvclass"]
    assert [(h.method.name, h.via) for h in rep.hits] == [("Test A.vi", ["Mock Serial.lvclass:Create.vi"])]
    out = I.format_report(rep)
    assert "affected test methods: 1 of 2 in 1 test classes" in out
    assert "Test A.vi: Mock Serial.lvclass:Create.vi (Serial.lvclass)" in out


def test_transitive_shows_the_call_path(proj):
    lv, nodes_of, t = proj
    ch = I.changes([str(t / "Driver/Parse.vi")])
    rep = I.find(lv, ch, nodes_of)
    assert [h.via for h in rep.hits] == [["Driver.lvclass:Read Voltage.vi", "Driver.lvclass:Parse.vi"]]
    assert I.find(lv, ch, nodes_of, transitive=False).hits == []
    assert "Read Voltage.vi > Driver.lvclass:Parse.vi" in I.format_report(rep)


def test_only_test_methods_are_checked(proj):
    lv, nodes_of, t = proj
    rep = I.find(lv, I.changes([str(t / "Driver/Create.vi")]), nodes_of)
    assert [h.method.name for h in rep.hits] == ["Test B.vi"]
    assert sorted(m.name for m in rep.tests[t / "Tests/Driver Test.lvclass"]) == ["Test A.vi", "Test B.vi"]


def test_changes_must_be_vis_or_classes():
    with pytest.raises(ValueError, match="a change is a .vi or a .lvclass"):
        I.changes(["C:/x/T.ctl"])


def test_a_missing_subvi_is_matched_by_name(proj, monkeypatch):
    lv, nodes_of, t = proj
    def nodes(vi):
        if Path(vi).name == "Test B.vi":
            return "SubVI\tCreate.vi\t\nSubVI\tOther Gone.vi\t\n"
        return nodes_of(vi)
    rep = I.find(lv, I.changes([str(t / "Driver/Create.vi")]), nodes)
    got = sorted((h.method.name, h.via[-1], h.change.kind) for h in rep.hits)
    assert got == [("Test B.vi", "Create.vi (missing)", "vi"),
                   ("Test B.vi", "Other Gone.vi (missing)", "missing")]


def test_removal_of_a_test_class_in_its_own_folder(proj):
    lv, _, t = proj
    (t / "Tests").rename(t / "Driver Test")
    lvt = lv.read_text(encoding="utf-8").replace("../Tests/Driver Test.lvclass", "../Driver Test/Driver Test.lvclass")
    lv.write_text(lvt, encoding="utf-8")
    r = I.removal(lv, t / "Driver Test/Driver Test.lvclass")
    assert r.delete_dir == t / "Driver Test" and r.folder == ""
    assert "folder" in I.delete_class_files(r) and not (t / "Driver Test").exists()


def test_removal_in_a_shared_folder_deletes_only_the_class_files(proj):
    lv, _, t = proj
    (t / "Tests/Other.lvclass").write_text("x", encoding="utf-8")
    r = I.removal(lv, t / "Tests/Driver Test.lvclass")
    assert r.delete_dir is None
    assert sorted(f.name for f in r.files) == ["Driver Test.lvclass", "Setup.vi", "Test A.vi", "Test B.vi"]


@pytest.mark.parametrize("rel, msg", [("Driver/Driver.lvclass", "not an LUnit test class"),
                                      ("Mock Serial/Mock Serial.lvclass", "not an LUnit test class")])
def test_removal_refuses_code_and_mocks(proj, rel, msg):
    lv, _, t = proj
    with pytest.raises(ValueError, match=msg):
        I.removal(lv, t / rel)


def test_removal_refuses_a_class_with_children(proj):
    lv, _, t = proj
    f = t / "Tests2/Child Test.lvclass"
    f.parent.mkdir()
    f.write_text('<Library><Item Name="Driver Test.lvclass" Type="Parent" '
                 'URL="../../Tests/Driver Test.lvclass"/></Library>',
                 encoding="utf-8")
    lv.write_text(lv.read_text(encoding="utf-8").replace(
        "</Item></Project>", '<Item Name="Child Test.lvclass" Type="LVClass" '
        'URL="../Tests2/Child Test.lvclass"/></Item></Project>'),
        encoding="utf-8")
    with pytest.raises(ValueError, match="inherit from Driver Test.lvclass"):
        I.removal(lv, t / "Tests/Driver Test.lvclass")


def test_a_fixture_that_reaches_the_change_is_listed(proj):
    lv, nodes_of, t = proj

    def nodes(vi):
        return f"SubVI\t\t{t / 'Driver/Parse.vi'}\n" if vi.name == "Setup.vi" else ""
    out = I.format_report(I.find(lv, I.changes([str(t / "Driver/Parse.vi")]), nodes))
    assert "affected test methods: 0 of 2" in out
    assert "Setup.vi (runs around every test method of the class): Driver.lvclass:Parse.vi" in out
    assert "none:" not in out


def test_a_test_class_can_inherit_from_an_add_on_in_vi_lib(tmp_path):
    base = tmp_path / "Base Test.lvclass"
    base.write_text(cls_xml([], [("LUnit Inheriting Test Case.lvclass",
                                  "/&lt;vilib&gt;/x/LUnit Inheriting Test Case.lvclass")]), encoding="utf-8")
    child = tmp_path / "Child Test.lvclass"
    child.write_text(cls_xml([], [("Base Test.lvclass", "../Base Test.lvclass")]), encoding="utf-8")
    own = tmp_path / "Load.lvclass"
    own.write_text(cls_xml([], [("Load Test Case.lvclass", "../Load Test Case.lvclass")]), encoding="utf-8")
    assert I._is_test_class(child) and not I._is_test_class(own)
