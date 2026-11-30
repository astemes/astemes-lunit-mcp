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
    vilib = "../../../vi.lib/Astemes"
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
