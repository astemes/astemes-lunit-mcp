"""Offline tests of gaps.py on a made-up project (files only, fake diagrams)."""

from pathlib import Path

import pytest

from lunit_mcp import gaps as G

LUNIT = [("Test Case.lvclass", "/&lt;vilib&gt;/Astemes/LUnit/Test Case.lvclass")]
SERIAL = ("Serial.lvclass", "../../Serial/Serial.lvclass")
MOCK = ("Mock.lvclass", "/&lt;vilib&gt;/Astemes/LMock/Mock.lvclass")


@pytest.fixture
def proj(tmp_path):
    def mk(rel, members, parents=(), private=(), interface=False):
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        head = '<Property Name="NI.LVClass.IsInterface" Type="Bool">true</Property>' if interface else ""
        items = "".join(f'<Item Name="{n}" Type="Parent" URL="{u}"/>' for n, u in parents)
        for m in members:
            scope = '<Property Name="NI.LibItem.Scope" Type="Int">2</Property>' if m in private else ""
            items += f'<Item Name="{m}" Type="VI" URL="../{m}">{scope}</Item>'
        f.write_text(f'<?xml version="1.0"?><Library>{head}{items}</Library>', encoding="utf-8")

    mk("Serial/Serial.lvclass", ["Read.vi"], interface=True)
    mk("Mock Serial/Mock Serial.lvclass", ["Create.vi", "Read.vi"], [MOCK, SERIAL])
    mk("Port/Port.lvclass", ["Read.vi", "Open.vi"], [SERIAL])
    mk("Log/Log.lvclass", ["Read.vi", "Wrap.vi"], [SERIAL])
    mk("Driver/Driver.lvclass", ["Volts.vi", "Parse.vi", "Range.vi", "Name.vi", "Hidden.vi"],
       private=["Hidden.vi"])
    mk("Tests/Driver Test.lvclass", ["Test A.vi", "Test B.vi", "Helper.vi", "Setup.vi"], LUNIT)
    mk("Tests/Double/Double.lvclass", ["Read.vi"], [("Serial.lvclass", "../../../Serial/Serial.lvclass")])

    def item(u):
        return f'<Item Name="{Path(u).name}" Type="LVClass" URL="../{u}"/>'
    lv = tmp_path / "P.lvproj"
    lv.write_text(
        '<?xml version="1.0"?><Project><Item Name="My Computer" Type="My Computer">'
        '<Item Name="Tests" Type="Folder">' + item("Tests/Driver Test.lvclass")
        + item("Mock Serial/Mock Serial.lvclass") + item("Tests/Double/Double.lvclass") + "</Item>"
        + "".join(map(item, ["Serial/Serial.lvclass", "Port/Port.lvclass", "Log/Log.lvclass",
                             "Driver/Driver.lvclass"]))
        + '<Item Name="Main.vi" Type="VI" URL="../Main.vi"/>'
        '<Item Name="Dependencies" Type="Dependencies"><Item Name="Far.vi" Type="VI" URL="../Far.vi"/>'
        "</Item></Item></Project>", encoding="utf-8")
    t = tmp_path
    sub, dyn = "SubVI", "DynamicDispatchSubVI"
    diagrams = {
        "Tests/Test A.vi": [(sub, "Mock Serial/Create.vi"), (dyn, "Mock Serial/Read.vi"),
                            (sub, "Driver/Volts.vi"), (sub, "Port/Open.vi")],
        "Tests/Test B.vi": [(sub, "Tests/Helper.vi")],
        "Tests/Helper.vi": [(sub, "Log/Wrap.vi"), (dyn, "Serial/Read.vi")],
        "Tests/Setup.vi": [(sub, "Driver/Range.vi")],
        "Driver/Volts.vi": [(dyn, "Serial/Read.vi"), (sub, "Driver/Parse.vi")],
        "Main.vi": [(sub, "Driver/Volts.vi"), (dyn, "Serial/Read.vi")],
    }
    extra = {"Driver/Name.vi": "NamedUnbundler\tUnbundle By Name\t\n",
             "Driver/Range.vi": "SubVI\tError Cluster From Error Code.vi\t\n"}

    def nodes_of(vi):
        rel = Path(vi).relative_to(t).as_posix()
        return extra.get(rel, "") + "".join(f"{c}\t\t{t / u}\n" for c, u in diagrams.get(rel, []))
    return lv, nodes_of, t


def by_name(rep):
    return {(t.owner.stem if t.owner else "", t.path.stem): t for t in rep.targets}


def test_groups(proj):
    lv, nodes_of, _ = proj
    got = by_name(G.find(lv, nodes_of))
    assert set(got) == {("Port", "Read"), ("Port", "Open"), ("Log", "Read"), ("Log", "Wrap"),
                        ("Driver", "Volts"), ("Driver", "Parse"), ("Driver", "Range"),
                        ("Driver", "Name"), ("", "Main")}
    assert [m.name for m in got["Driver", "Volts"].tests] == ["Test A.vi"]
    parse = got["Driver", "Parse"]
    assert not parse.tests and list(parse.indirect.values()) == [["Volts.vi"]]
    assert not got["", "Main"].tests and not got["", "Main"].indirect


def test_a_mocked_call_does_not_reach_the_real_class(proj):
    lv, nodes_of, _ = proj
    port = by_name(G.find(lv, nodes_of))["Port", "Read"]
    # Test A uses Port and dispatches to Serial's Read below Volts, but through the mock.
    assert not port.tests and not port.indirect


def test_dispatch_reaches_the_child_the_test_uses(proj):
    lv, nodes_of, _ = proj
    log = by_name(G.find(lv, nodes_of))["Log", "Read"]
    assert [(m.name, how) for m, how in log.tests.items()] == [("Test B.vi", "through Serial.lvclass")]


def test_setup_is_no_test(proj):
    lv, nodes_of, _ = proj
    rng = by_name(G.find(lv, nodes_of))["Driver", "Range"]
    assert not rng.tests and [f.name for f in rng.fixtures] == ["Setup.vi"]


def test_facts_and_report(proj):
    lv, nodes_of, _ = proj
    rep = G.find(lv, nodes_of)
    out = G.format_report(rep)
    assert "public VIs: 9; a test calls 4, 1 only run below other code, no test reaches 4" in out
    assert "Range.vi: 0 callers; makes an error of its own\n      only from Tests\\Setup.vi" in out
    assert "Name.vi: 0 callers; only reads or writes class data" in out
    assert "Volts.vi: 1 caller" in out
    assert "interfaces, nothing to test: Serial.lvclass" in out
    assert "Double.lvclass" in out and "Mock Serial" not in out
    assert "not public, tested through the public VIs: 1" in out
    assert "Far.vi" not in out


def test_target(proj):
    lv, nodes_of, t = proj
    rep = G.find(lv, nodes_of, t / "Port/Port.lvclass")
    assert set(by_name(rep)) == {("Port", "Read"), ("Port", "Open")}
    with pytest.raises(ValueError, match="no public VI"):
        G.find(lv, nodes_of, t / "Serial/Serial.lvclass")


def test_an_unreadable_vi_is_reported(proj):
    lv, nodes_of, _ = proj

    def nodes(vi):
        if Path(vi).name == "Main.vi":
            raise RuntimeError("password")
        return nodes_of(vi)
    assert "Main.vi: password" in G.format_report(G.find(lv, nodes))
