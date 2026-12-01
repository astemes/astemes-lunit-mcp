"""Offline tests of the injection proposal (docs/inject-dependency.md)."""

from pathlib import Path

from lunit_mcp import effects as E
from lunit_mcp import inject as J

CFG = r"C:\LV\vi.lib\Utility\config.llb"


def _class(folder: Path, name: str, members: list[str], parent: str = "") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    items = "".join(f'<Item Name="{m}" Type="VI" URL="../{m}"/>' for m in members)
    par = (f'<Item Name="{Path(parent).name}" Type="Parent" URL="{parent}"/>' if parent else "")
    f = folder / f"{name}.lvclass"
    f.write_text(f'<Library LVVersion="20008000">{par}{items}</Library>', encoding="utf-8")
    for m in members:
        (folder / m).write_bytes(b"x")
    return f


def test_effects_sharing_an_llb_become_one_interface_with_one_method_per_call():
    rep = E.Report(effects=[
        E.Effect("file I/O", "Read Key (Double).vi", ["Read Double.vi"], None, CFG + r"\Read Key (Double).vi"),
        E.Effect("file I/O", "Write Key (Double).vi", ["Read Double.vi"], None, CFG + r"\Write Key (Double).vi"),
        E.Effect("file I/O", "Read Key (Double).vi", ["Read Double.vi", "X.vi"], None, CFG + r"\Read Key (Double).vi"),
        E.Effect("timing", "Wait (ms)", ["Read Double.vi"]),
        E.Effect("network", "TCP Read", ["Read Double.vi"], "Serial.lvclass"),   # behind a seam: not ours
    ])
    itfs = J.group(rep)
    assert [(i.name, i.resource) for i in itfs] == [("Config Store", "config.llb"), ("Clock", "timing")]
    cfg = itfs[0]
    assert [m.name for m in cfg.methods] == ["Read Key (Double)", "Write Key (Double)"]
    assert cfg.methods[0].used_in == ["Read Double.vi", "Read Double.vi > X.vi"]


def test_a_primitive_next_to_a_library_call_joins_that_interface():
    rep = E.Report(effects=[
        E.Effect("file I/O", "Open Config Data.vi", ["R.vi", "Open Config.vi"], None,
                 CFG + r"\Open Config Data.vi"),
        E.Effect("file I/O", "Close File", ["R.vi", "Open Config.vi"]),
        E.Effect("timing", "Wait (ms)", ["R.vi"]),
    ])
    itfs = J.group(rep)
    assert [(i.name, [m.name for m in i.methods]) for i in itfs] == [
        ("Config Store", ["Open Config Data", "Close File"]), ("Clock", ["Wait (ms)"])]


def test_constructor_is_found_in_the_class_or_an_ancestor(tmp_path):
    base = _class(tmp_path / "Base", "Base", ["Open Config.vi"])
    child = _class(tmp_path / "Child", "Child", ["Read Double.vi"], "../../Base/Base.lvclass")
    assert J.constructor(base).name == "Open Config.vi"
    assert J.constructor(child).name == "Open Config.vi"
    plain = _class(tmp_path / "Plain", "Plain", ["Read.vi"])
    assert J.constructor(plain) is None


def test_create_wins_over_open(tmp_path):
    c = _class(tmp_path / "C", "C", ["Open Port.vi", "Create.vi"])
    assert J.constructor(c).name == "Create.vi"


def test_callers_are_confirmed_by_the_callee_path(tmp_path):
    proj = tmp_path / "P.lvproj"
    proj.write_text("<Project/>", encoding="utf-8")
    target = tmp_path / "Lib" / "Open Config.vi"
    target.parent.mkdir()
    target.write_bytes(b"x")
    a = tmp_path / "A.vi"
    a.write_bytes(b"...Open Config.vi...")
    b = tmp_path / "B.vi"
    b.write_bytes(b"...Open Config.vi...")        # names it but calls another one
    c = tmp_path / "C.vi"
    c.write_bytes(b"nothing")
    nodes = {a: f"SubVI\tOpen Config.vi\t{target}", b: "SubVI\tOpen Config.vi\tD:\\other\\Open Config.vi"}
    asked = []

    def nodes_of(p):
        asked.append(p.name)
        return nodes.get(p, "")

    assert J.callers(proj, target, nodes_of) == [a]
    assert "C.vi" not in asked


def test_format_without_effects_proposes_nothing():
    p = J.Proposal(Path("Pure.vi"), [], None, None, [], visited=3)
    assert "nothing to inject" in J.format_proposal(p)


def test_format_names_the_injection_point_and_asks(tmp_path):
    cls = _class(tmp_path / "Cfg", "Cfg", ["Open Config.vi", "Read Double.vi"])
    itf = J.Interface("Config Store", "config.llb",
                      [J.Method("Read Key (Double)", CFG + r"\Read Key (Double).vi", "file I/O",
                                ["Read Double.vi"])])
    p = J.Proposal(cls.parent / "Read Double.vi", [itf], cls, cls.parent / "Open Config.vi",
                   [tmp_path / "Main.vi"], visited=5)
    text = J.format_proposal(p, lambda c: ["in Config Data: refnum", "out value: DBL"])
    assert "Interface 'Config Store'" in text
    assert "no option is always right" in text
    assert "1. Constructor input on Cfg.lvclass:Open Config.vi" in text
    assert "2. Setter Set Config Store.vi on Cfg.lvclass" in text
    assert "3. Input of Cfg.lvclass:Read Double.vi itself" in text
    assert "private data: refnum" in text
    assert "Main.vi" in text
    assert "Only the class itself calls it" not in text
    assert text.endswith("ask before changing any code.")


def test_a_constructor_called_only_by_its_own_class_is_flagged(tmp_path):
    cls = _class(tmp_path / "Cfg", "Cfg", ["Open Config.vi", "Read Double.vi", "Commit.vi"])
    itf = J.Interface("Config Store", "config.llb", [J.Method("Read Key (Double)", "", "file I/O")])
    p = J.Proposal(cls.parent / "Read Double.vi", [itf], cls, cls.parent / "Open Config.vi",
                   [cls.parent / "Commit.vi"], visited=5)
    assert "Only the class itself calls it" in J.format_proposal(p)


def test_a_vi_outside_a_class_gets_only_the_input_option():
    itf = J.Interface("Clock", "timing", [J.Method("Wait (ms)", "", "timing")])
    text = J.format_proposal(J.Proposal(Path("Loop.vi"), [itf], None, None, [], visited=1))
    assert "1. Input of Loop.vi itself" in text
    assert "Setter" not in text and "Constructor" not in text
