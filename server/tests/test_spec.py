"""Offline tests of the method spec builder (spec.py) with made-up terminal reports."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from lunit_mcp import spec as S

RS = "\x1e"


def ERRROWS(lab):
    return (f"{lab}\tCluster\t\t\n{lab}.status\tBoolean\t\t\n"
            f"{lab}.code\tI32\t\t\n{lab}.source\tString\t\t\n")


def term(idx, d, rule, label, rows):
    return f"{RS}T\t{idx}\t{d}\t{rule}\t{label}\n{rows}"


def cls(label):
    return f"{label}\tLabVIEW Class Instance\t\t\n"


def scalar(label, t):
    return f"{label}\t{t}\t\t\n"


def report(name, *terms):
    return name + "\n" + "".join(terms)


VILIB = Path("C:/vilib")
D = "C:/p/Driver/"
MK = "C:/p/Mock Serial/"
REPORTS = {
    MK + "Create.vi": report("Mock Serial.lvclass:Create.vi",
                             term(0, "out", 2, "error out", ERRROWS("error out")),
                             term(3, "out", 2, "Mock Class Generator out", cls("Mock Class Generator out")),
                             term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)"))),
    str(VILIB / "Astemes/LMock/One Identical Inputs.vi"): report(
        "LMock One.lvlib:One Identical Inputs.vi",
        term(0, "out", 2, "error out", ERRROWS("error out")),
        term(3, "out", 2, "Mock out", cls("Mock out")),
        term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
        term(11, "in", 1, "Mock in", cls("Mock in"))),
    MK + "Write.vi": report("Mock Serial.lvclass:Write.vi",
                            term(0, "out", 2, "error out", ERRROWS("error out")),
                            term(2, "out", 2, "return count", scalar("return count", "I32")),
                            term(3, "out", 2, "Serial out", cls("Serial out")),
                            term(7, "in", 2, "write buffer", scalar("write buffer", "String")),
                            term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
                            term(11, "in", 1, "Serial in", cls("Serial in"))),
    MK + "When Read.vi": report("Mock Serial.lvclass:When Read.vi",  # as measured: no error chain
                                term(3, "out", 2, "Mock out", cls("Mock out")),
                                term(5, "in", 2, "error out", ERRROWS("error out")),
                                term(7, "in", 2, "read buffer", scalar("read buffer", "String")),
                                term(11, "in", 1, "Mock in", cls("Mock in"))),
    D + "Create.vi": report("Driver.lvclass:Create.vi",
                            term(0, "out", 2, "error out", ERRROWS("error out")),
                            term(3, "out", 2, "Driver out", cls("Driver out")),
                            term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
                            term(9, "in", 1, "Serial", cls("Serial"))),
    D + "Read Voltage.vi": report("Driver.lvclass:Read Voltage.vi",
                                  term(0, "out", 2, "error out", ERRROWS("error out")),
                                  term(2, "out", 2, "Voltage", scalar("Voltage", "Double Float")),
                                  term(3, "out", 2, "Driver out", cls("Driver out")),
                                  term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
                                  term(11, "in", 1, "Driver in", cls("Driver in"))),
    D + "Destroy.vi": report("Driver.lvclass:Destroy.vi",
                             term(0, "out", 2, "error out", ERRROWS("error out")),
                             term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
                             term(11, "in", 1, "Driver in", cls("Driver in"))),
}


def read(path):
    return S.parse_terminals(REPORTS[str(Path(path)) if str(Path(path)) in REPORTS else path])


@pytest.fixture(autouse=True)
def _lmock_exists(monkeypatch):
    orig = Path.is_file
    monkeypatch.setattr(Path, "is_file", lambda p: "LMock" in str(p) or orig(p))


def build(spec, fields=None):
    b = S.Builder(lambda p: S.parse_terminals(REPORTS[p.replace("\\", "/")] if p.replace("\\", "/") in REPORTS
                                              else REPORTS[str(Path(p))]), fields, VILIB)
    return b, b.build(spec)


def calls(xml):
    root = ET.fromstring(xml)
    return [(c.get("target"), c.get("inputs"), c.get("outputs")) for c in root.iter("Call")]


VERIFY = {
    "name": "Test Read Voltage Sends Measure Command",
    "description": "Read Voltage sends MEASURE:VOLTAGE? (instrument manual 4.2).",
    "mock": {"class": MK + "Mock Serial.lvclass",
             "expect": {"vi": "Write.vi", "in": {"write buffer": "MEASURE:VOLTAGE?"}},
             "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
    "steps": [{"vi": D + "Create.vi", "in": {"Serial": "@mock"}},
              {"vi": D + "Read Voltage.vi"}, {"vi": D + "Destroy.vi"}],
    "assert": {"kind": "verify", "description": "Read Voltage writes MEASURE:VOLTAGE? once (manual 4.2)"},
}


def test_parse_terminals():
    vi = S.parse_terminals(REPORTS[D + "Read Voltage.vi"])
    assert vi.name == "Driver.lvclass:Read Voltage.vi"
    assert vi.term("Voltage").type == "double"
    assert vi.term("Driver in").type == S.CLASS
    assert vi.err_in().label == "error in (no error)"
    assert vi.target == "Driver.lvclass\\3ARead Voltage.vi"


def test_when_vi_error_input_is_not_the_chain():
    vi = S.parse_terminals(REPORTS[MK + "When Read.vi"])
    assert vi.err_in() is None


def test_verify_spec_wires_the_chains():
    b, xml = build(VERIFY)
    cs = calls(xml)
    targets = [c[0] for c in cs]
    assert targets == ["Mock Serial.lvclass\\3ACreate.vi", "LMock.lvlib\\3AOne.vi",
                       "Mock Serial.lvclass\\3AWrite.vi", "Mock Serial.lvclass\\3AWhen Read.vi",
                       "Driver.lvclass\\3ACreate.vi", "Driver.lvclass\\3ARead Voltage.vi",
                       "Driver.lvclass\\3ADestroy.vi",
                       "LMock.lvlib\\3ALMock Verifier.lvclass\\3AVerify.vi"]
    root = ET.fromstring(xml)
    one = [c for c in root.iter("Call") if c.get("target") == "LMock.lvlib\\3AOne.vi"][0]
    assert one.get("instance") == "LMock One.lvlib\\3AOne Identical Inputs.vi"
    # the mock created first is passed into One, Write, When, and the driver's Create
    create_out = re.search(r"Mock Class Generator out:([\w.]+)", cs[0][2]).group(1)
    assert f"Mock in:{create_out}" in cs[1][1]
    drv_create = cs[4][1]
    when_out = re.search(r"Mock out:([\w.]+)", cs[3][2]).group(1)
    assert f"Serial:{when_out}" in drv_create
    assert f"Mock:{when_out}" in cs[-1][1]
    # the driver object flows Create -> Read Voltage -> Destroy
    drv = re.search(r"Driver out:([\w.]+)", cs[4][2]).group(1)
    assert f"Driver in:{drv}" in cs[5][1]
    # the first call's error in is unwired (a test method has no error in);
    # every later call's error in is the previous call's error out
    prev = ""
    for t, ins, outs in cs:
        m = re.search(r"error in \(no error\):([\w.]*)", ins)
        if "When" in t:
            assert m is None and "error out:" not in outs, t
            continue
        assert m.group(1) == prev, t
        prev = re.search(r"error out:([\w.]+)", outs).group(1)
    consts = {c.get("_name"): c.get("value") for c in root.iter("Constant")}
    assert consts["write buffer"] == "MEASURE:VOLTAGE?"
    assert consts["Description"].startswith("Read Voltage writes")
    assert len(b.loaded) == 7


def test_equal_spec_types_expected_from_actual():
    spec = {"name": "Test Voltage Is Parsed", "description": "d",
            "mock": {"class": MK + "Mock Serial.lvclass",
                     "when": [{"vi": "Read.vi", "in": {"read buffer": "+0.1234V"}}]},
            "steps": [{"vi": D + "Create.vi", "in": {"Serial": "@mock"}},
                      {"vi": D + "Read Voltage.vi"}, {"vi": D + "Destroy.vi"}],
            "assert": {"kind": "equal", "actual": "@Voltage",
                       "expected": {"value": 0.1234, "label": "Expected voltage (V)"},
                       "description": "Voltage is parsed from +0.1234V"}}
    _, xml = build(spec)
    root = ET.fromstring(xml)
    exp = [c for c in root.iter("Constant") if c.get("_name") == "Expected voltage (V)"][0]
    assert exp.get("type") == "double" and exp.get("value") == "0.1234"
    pie = [c for c in root.iter("Call") if "Pass If Equal" in c.get("target")][0]
    assert re.search(r"Actual:\d+\.o2", pie.get("inputs"))


def test_error_assert_goes_after_the_act_step():
    spec = {"name": "Test Error Reply", "description": "d",
            "mock": {"class": MK + "Mock Serial.lvclass",
                     "when": [{"vi": "Read.vi", "in": {"error out": {"status": True, "code": 56,
                                                                    "source": "timeout"}}}]},
            "steps": [{"vi": D + "Create.vi", "in": {"Serial": "@mock"}},
                      {"vi": D + "Read Voltage.vi"}, {"vi": D + "Destroy.vi"}],
            "assert": {"kind": "error", "codes": [56], "description": "a timeout is passed on"}}
    _, xml = build(spec)
    cs = calls(xml)
    targets = [c[0] for c in cs]
    i = next(i for i, t in enumerate(targets) if "Pass If Specific Error" in t)
    assert targets[i - 1].endswith("Read Voltage.vi") and targets[i + 1].endswith("Destroy.vi")
    assert "error in (no error):4190.e" in cs[i + 1][1]
    assert re.search(r"error in \(no error\):(,|$)", cs[i][1])
    root = ET.fromstring(xml)
    when = [c for c in root.iter("Constant") if c.get("_name") == "error out"][0]
    assert when.get("value") == "[true,56,timeout]"


def _no_error_in(xml):
    root = ET.fromstring(xml)
    assert not [c for c in root.iter("Control") if c.get("_name", "").lower().startswith("error in")]
    assert "4101" not in xml


def test_spec_method_has_no_error_in():
    _, xml = build(VERIFY)
    _no_error_in(xml)


def test_spec_method_pins_pane_4815():
    _, xml = build(VERIFY)
    assert xml.rsplit("</VI>", 1)[1].strip() == '<?lvmcp pane="4815"?>'


@pytest.mark.parametrize("assertion", ["equal", "error", "verify"])
def test_skeleton_has_no_error_in(assertion):
    from lunit_mcp import methods as M
    _no_error_in(M.skeleton("Test X", "d", None, assertion))


def test_parameterized_fields_are_unbundled():
    fields = ("Scenario\tString\t\t\nParameters\tCluster\t\t\n"
              "Parameters.Command\tString\t\t\nParameters.Reply\tString\t\t\n")
    spec = dict(VERIFY, mock={"class": MK + "Mock Serial.lvclass",
                              "expect": {"vi": "Write.vi", "in": {"write buffer": "@Command"}},
                              "when": [{"vi": "Read.vi", "in": {"read buffer": "@Reply"}}]})
    _, xml = build(spec, fields)
    root = ET.fromstring(xml)
    unb = [n for n in root.iter("Node") if n.get("_name") == "Unbundle By Name"][0]
    assert unb.get("fields") == "Parameters.Command,Parameters.Reply"
    assert "write buffer:4110.Parameters.Command" in calls(xml)[2][1]


@pytest.mark.parametrize("change, msg", [
    (lambda s: s["steps"].__setitem__(1, {"vi": D + "Read Voltage.vi", "in": {"Volts": 1}}), "no input 'Volts'"),
    (lambda s: s["assert"].pop("description"), "needs a description"),
    (lambda s: s.__setitem__("name", "Read"), "start with Test"),
    (lambda s: s["steps"][0].__setitem__("in", {"Serial": "x"}), "class input takes a wire"),
])
def test_spec_errors(change, msg):
    import copy
    s = copy.deepcopy(VERIFY)
    change(s)
    with pytest.raises(ValueError, match=re.escape(msg)):
        build(s)


def test_unknown_case_field():
    fields = "Scenario\tString\t\t\nParameters\tCluster\t\t\nParameters.Command\tString\t\t\n"
    s = dict(VERIFY, mock={"class": MK + "Mock Serial.lvclass",
                           "expect": {"vi": "Write.vi", "in": {"write buffer": "@Cmd"}}})
    with pytest.raises(ValueError, match="not a field"):
        build(s, fields)


def test_literals():
    assert S.literal("cluster{bool.status,int32.code,string.source}",
                     {"status": False, "code": 1, "source": "a,b"}) == "[false,1,a\\2Cb]"
    assert S.literal("array{int32}", [1, 2]) == "[1,2]"
    assert S.literal("uint16{Off,On}", "On") == "1"
    assert S.literal("string", "a\nb") == "a\\0Ab"


STATUS_ROWS = ("Status\tCluster\t\t\nStatus.ok\tBoolean\t\t\nStatus.channels\tArray\t\t\n"
               "Status.channels[].ch\tCluster\t\t\nStatus.channels[].ch.output\tCluster\t\t\n"
               "Status.channels[].ch.output.voltage\tDouble Float\t\t\n"
               "Status.channels[].ch.output.current\tDouble Float\t\t\n")
REPORTS[D + "Status.vi"] = report("Driver.lvclass:Status.vi",
                                  term(0, "out", 2, "error out", ERRROWS("error out")),
                                  term(2, "out", 2, "Status", STATUS_ROWS),
                                  term(3, "out", 2, "Driver out", cls("Driver out")),
                                  term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
                                  term(11, "in", 1, "Driver in", cls("Driver in")))


def test_equal_on_an_element_of_a_cluster_output():
    spec = {"name": "Test Status Voltage", "description": "d",
            "steps": [{"vi": D + "Create.vi"}, {"vi": D + "Status.vi"}],
            "assert": {"kind": "equal", "actual": "@Status.channels[1].output.voltage",
                       "expected": 4.0, "description": "voltage of channel 1"}}
    _, xml = build(spec)
    root = ET.fromstring(xml)
    nodes = [(n.get("_name"), n.get("fields")) for n in root.iter("Node")]
    assert nodes == [("Unbundle By Name", "channels"), ("Index Array", None),
                     ("Unbundle By Name", "output"), ("Unbundle By Name", "voltage")]
    idx = [c for c in root.iter("Constant") if c.get("_name") == "Index"][0]
    assert idx.get("value") == "1"
    exp = [c for c in root.iter("Constant") if c.get("_name") == "Expected voltage"][0]
    assert exp.get("type") == "double" and exp.get("value") == "4.0"


def test_select_names_the_fields_on_a_typo():
    spec = {"name": "Test Status Voltage", "description": "d",
            "steps": [{"vi": D + "Create.vi"}, {"vi": D + "Status.vi"}],
            "assert": {"kind": "equal", "actual": "@Status.channels[1].outptu.voltage",
                       "expected": 4.0, "description": "x"}}
    with pytest.raises(ValueError, match="no field 'outptu'; fields: output"):
        build(spec)


def test_hex_string_literal():
    assert S.literal("string", {"hex": "FF D8 00"}) == "\\FF\\D8\\00"


REPORTS[str(VILIB / "Astemes/LMock/One Matching String Inputs.vi")] = REPORTS[
    str(VILIB / "Astemes/LMock/One Identical Inputs.vi")]


def test_json_body_becomes_a_pattern():
    s = dict(VERIFY, mock={"class": MK + "Mock Serial.lvclass",
                           "expect": {"vi": "Write.vi",
                                      "in": {"write buffer": {"json": {"action": "set", "voltage": 2}}}}})
    _, xml = build(s)
    root = ET.fromstring(xml)
    one = [c for c in root.iter("Call") if c.get("target") == "LMock.lvlib\\3AOne.vi"][0]
    assert one.get("instance").endswith("One Matching String Inputs.vi")
    pat = [c for c in root.iter("Constant") if c.get("_name") == "write buffer (JSON pattern)"][0]
    assert pat.get("value").startswith("^") and "voltage" in pat.get("value")


def test_json_pattern_matches_any_spacing():
    import re as _re
    pat = S.json_pattern({"json": {"a": "x.y", "n": 2, "f": 0.25, "l": [1, True]}})
    # Match Pattern syntax is close enough to Python's for these constructs
    rx = _re.compile(pat)
    assert rx.search('{"a":"x.y","n":2,"f":0.25,"l":[1,true]}')
    assert rx.search('{ "a" : "x.y", "n": 2.000, "f": 0.250000, "l": [ 1, true ] }\r\n')
    assert not rx.search('{"a":"xzy","n":2,"f":0.25,"l":[1,true]}')
    assert not rx.search('{"a":"x.y","n":3,"f":0.25,"l":[1,true]}')


REPORTS[D + "Screenshot.vi"] = report("Driver.lvclass:Screenshot.vi",
                                      term(0, "out", 2, "error out", ERRROWS("error out")),
                                      term(2, "out", 2, "PNG", scalar("PNG", "String")),
                                      term(1, "out", 2, "Status", STATUS_ROWS),
                                      term(3, "out", 2, "Driver out", cls("Driver out")),
                                      term(8, "in", 2, "error in (no error)", ERRROWS("error in (no error)")),
                                      term(11, "in", 1, "Driver in", cls("Driver in")))


@pytest.mark.parametrize("actual, node, out", [
    ("@PNG#size", "String Length", "length"),
    ("@Status.channels#size", "Array Size", "size(s)"),
    ("@1.PNG#size", "String Length", "length"),
])
def test_size_of_an_output(actual, node, out):
    spec = {"name": "Test Size", "description": "d",
            "steps": [{"vi": D + "Create.vi"}, {"vi": D + "Screenshot.vi"}],
            "assert": {"kind": "equal", "actual": actual, "expected": 3, "description": "x"}}
    _, xml = build(spec)
    root = ET.fromstring(xml)
    n = [n for n in root.iter("Node") if n.get("_name") == node][0]
    net = n.get("outputs").split(":")[1]
    assert n.get("outputs") == f"{out}:{net}"
    eq = [c for c in root.iter("Call") if "Actual:" in c.get("inputs")][0]
    assert f"Actual:{net}" in eq.get("inputs")
    exp = [c for c in root.iter("Constant") if c.get("_name", "").startswith("Expected")][0]
    assert exp.get("type") == "int32" and exp.get("value") == "3"


def test_size_of_a_number_is_refused():
    spec = {"name": "Test Size", "description": "d",
            "steps": [{"vi": D + "Create.vi"}, {"vi": D + "Status.vi"}],
            "assert": {"kind": "equal", "actual": "@Status.ok#size", "expected": 1, "description": "x"}}
    with pytest.raises(ValueError, match="counts an array or a string"):
        build(spec)


JSON_FIELDS = ("Scenario\tString\t\t\nParameters\tCluster\t\t\n"
               "Parameters.Voltage\tDouble Float\t\t\nParameters.Channel\tI32\t\t\n"
               "Parameters.On\tBoolean\t\t\nParameters.Name\tString\t\t\n"
               "Parameters.Mode\tEnum U16\tOff;On\t\n")


def json_spec(body, **extra):
    return dict(VERIFY, mock={"class": MK + "Mock Serial.lvclass",
                              "expect": {"vi": "Write.vi", "in": {"write buffer": body}}}, **extra)


def test_case_fields_in_a_json_body_build_the_pattern_at_run_time():
    _, xml = build(json_spec({"json": {"voltage": "@Voltage", "ch": "@Channel", "on": "@On",
                                       "name": "@Name", "unit": "V"}}), JSON_FIELDS)
    root = ET.fromstring(xml)
    unb = [n for n in root.iter("Node") if n.get("_name") == "Unbundle By Name"][0]
    assert unb.get("fields") == "Parameters.Channel,Parameters.Name,Parameters.On,Parameters.Voltage"
    names = [n.get("_name") for n in root.iter("Node")]
    assert names.count("Format Into String") == 2 and names.count("Select") == 1
    # the whole pattern is one Concatenate Strings, wired to the expected call
    write = [c for c in root.iter("Call") if c.get("target") == r"Mock Serial.lvclass\3AWrite.vi"][0]
    pat_net = re.search(r"write buffer:([^,]+)", write.get("inputs")).group(1)
    cat = [n for n in root.iter("Node") if n.get("outputs") == f"concatenated string:{pat_net}"]
    assert cat and cat[0].get("inputs").count("string:") == 9
    fmts = [c.get("value") for c in root.iter("Constant") if c.get("_name") == "format string"]
    assert sorted(fmts) == ["%.;%#.12f", "%d"]


def test_matching_without_json_passes_inputs_as_given():
    s = dict(VERIFY, mock={"class": MK + "Mock Serial.lvclass",
                           "expect": {"vi": "Write.vi", "in": {"write buffer": "@Name"}}})
    s["mock"]["expect"]["match"] = "Matching String Inputs"
    REPORTS[str(VILIB / "Astemes/LMock/One Matching String Inputs.vi")]  # exists
    # a JSON body elsewhere switches to patterns; here the plain field is used directly
    _, xml = build(s, JSON_FIELDS)
    assert "write buffer:4110.Parameters.Name" in calls(xml)[2][1]


def test_enum_field_in_a_json_body_is_refused():
    with pytest.raises(ValueError, match="cannot be matched as a pattern"):
        build(json_spec({"json": {"mode": "@Mode"}}), JSON_FIELDS)


def test_unknown_field_in_a_json_body():
    with pytest.raises(ValueError, match="not a field of the case"):
        build(json_spec({"json": {"v": "@Volts"}}), JSON_FIELDS)


def test_at_text_in_a_plain_class_json_body_is_literal():
    _, xml = build(json_spec({"json": {"user": "@admin"}}))
    pat = [c for c in ET.fromstring(xml).iter("Constant")
           if c.get("_name") == "write buffer (JSON pattern)"][0]
    assert "@admin" in pat.get("value")


def test_runtime_escape_covers_every_special_character():
    b = S.Builder(lambda p: None, JSON_FIELDS, VILIB)
    b._field_pattern("Name", False)
    finds = [c.get("value") for c in ET.fromstring("<r>" + "\n".join(b.lines) + "</r>").iter("Constant")
             if c.get("_name") == "special character"]
    assert finds[0] == r"\5C"          # the backslash first
    assert len(finds) == len(S._MP_SPECIAL)


@pytest.mark.parametrize("change, msg", [
    (lambda s: s["steps"][1].__setitem__("inputs", {}), "steps[1]: unknown 'inputs'"),
    (lambda s: s["steps"].append({"in": {}}), 'steps[3]: needs "vi"'),
    (lambda s: s["steps"].append("Read.vi"), "steps[3]: needs an object"),
    (lambda s: s["mock"]["expect"].__setitem__("time", "One"), "mock.expect: unknown 'time'"),
    (lambda s: s.__setitem__("asserts", {}), "unknown 'asserts'"),
    (lambda s: s["assert"].__setitem__("after", 9), "assert.after: 9 is no step"),
    (lambda s: s.__setitem__("name", None), "start with Test"),
])
def test_a_misspelled_spec_is_refused(change, msg):
    import copy
    s = copy.deepcopy(VERIFY)
    change(s)
    with pytest.raises(ValueError, match=re.escape(msg)):
        build(s)


@pytest.mark.parametrize("typ, value, msg", [
    ("int32", 1.7, "not a whole number"), ("int32", True, "not a whole number"),
    ("uint8", 256, "does not fit"), ("int8", -129, "does not fit"), ("uint16{Off,On}", 2, "no item"),
    ("bool", "yes", "not true or false"), ("double", "high", "not a number"),
    ("string", {"contains": "x"}, "expect.in"), ("int32", float("nan"), "not a whole number"),
])
def test_a_constant_that_does_not_fit_is_refused(typ, value, msg):
    with pytest.raises(ValueError, match=msg):
        S.literal(typ, value)


@pytest.mark.parametrize("typ, value, want", [
    ("int32", 2.0, "2"), ("int64", 2**62, str(2**62)), ("uint8", "7", "7"), ("bool", 1, "true"),
    ("bool", False, "false"), ("double", 3, "3.0")])
def test_a_constant_that_fits(typ, value, want):
    assert S.literal(typ, value) == want


def test_skeleton_escapes_a_colon_in_a_field_name():
    from lunit_mcp import methods as M
    xml = M.skeleton("Test A", "", "Ratio 1:2\tDouble Float\t\t\n")
    assert 'outputs="Parameters.Ratio 1\\3A2:4110.Parameters.Ratio 1_2"' in xml


def test_brackets_in_a_text_inside_a_cluster_round_trip():
    from lunit_mcp import respec as R
    typ, v = "cluster{string.a,array{string}.b}", {"a": "x[1], y", "b": ["]", "p"]}
    text = S.literal(typ, v)
    assert text == "[x\\5B1\\5D\\2C y,[\\5D,p]]"
    assert R.value(typ, text) == v
    with pytest.raises(ValueError, match="one empty text"):
        S.literal("array{string}", [""])


def test_setup_is_an_override_with_steps_only():
    spec = {"name": "Setup", "description": "d", "steps": [{"vi": D + "Create.vi", "in": {"Serial": "@mock"}}]}
    with pytest.raises(ValueError, match="Setup takes steps only, no mock or assert"):
        build(dict(spec, mock=VERIFY["mock"], **{"assert": VERIFY["assert"]}))
    _, xml = build({"name": "Setup", "steps": [{"vi": MK + "Create.vi"}]})
    root = ET.fromstring(xml.split("<?lvmcp")[0])
    panes = {(e.tag, e.get("conIdx")): e for e in root if e.get("conIdx")}
    assert set(panes) == {("Control", "11"), ("Control", "8"), ("Indicator", "3"), ("Indicator", "0")}
    assert panes["Indicator", "3"].get("inputs") == "value:4100.value"
    assert "error in (no error):4101.value" in root.find("Call").get("inputs")
    assert "Pass If" not in xml


def test_a_fixture_reads_the_case_and_keeps_one_type_on_the_class_wire():
    _, xml = build({"name": "Setup", "steps": [{"vi": MK + "When Read.vi", "in": {
        "Mock in": {"net": "1.v"}, "read buffer": "@Reply"}}]}, "Reply\tString\t\t\n")
    root = ET.fromstring(xml.split("<?lvmcp")[0])
    a, b = (next(e for e in root if e.get("conIdx") == i) for i in ("11", "3"))
    assert (a.get("type"), a.get("value")) == (b.get("type"), b.get("value"))
    assert "read buffer:4110.Parameters.Reply" in xml


@pytest.mark.parametrize("name", ["setup", "SetUp.vi", "Set Up"])
def test_a_fixture_name_must_be_spelled_as_lunit_does(name):
    with pytest.raises(ValueError, match="or be Setup or Teardown"):
        build({"name": name, "steps": [{"vi": MK + "Create.vi"}]})


def _expecting(times=None, match=None, given=None):
    """VERIFY with another expectation, on a Write whose write buffer is required."""
    reports = dict(REPORTS)
    reports[MK + "Write.vi"] = REPORTS[MK + "Write.vi"].replace(
        term(7, "in", 2, "write buffer", scalar("write buffer", "String")),
        term(7, "in", 1, "write buffer", scalar("write buffer", "String")))
    assert reports[MK + "Write.vi"] != REPORTS[MK + "Write.vi"]
    for name in ("Never Ignore Inputs", "One Ignore Inputs", "Never Identical Inputs"):
        reports[str(VILIB / f"Astemes/LMock/{name}.vi")] = REPORTS[
            str(VILIB / "Astemes/LMock/One Identical Inputs.vi")]
    exp = {"vi": "Write.vi", "times": times, "match": match, "in": given}
    spec = {**VERIFY, "mock": {"class": MK + "Mock Serial.lvclass",
                               "expect": {k: v for k, v in exp.items() if v is not None}}}
    b = S.Builder(lambda p: S.parse_terminals(reports.get(p.replace("\\", "/")) or reports[str(Path(p))]),
                  None, VILIB)
    root = ET.fromstring(b.build(spec))
    call = next(c for c in root.iter("Call") if c.get("target").endswith("AWrite.vi"))
    one = next(c for c in root.iter("Call") if c.get("instance"))
    return one.get("instance").rsplit("3A", 1)[-1], call.get("inputs"), root


def test_never_without_inputs_means_no_call_at_all():
    instance, inputs, root = _expecting(times="Never")
    assert instance == "Never Ignore Inputs.vi"
    net = re.search(r"write buffer:([\w.]+)", inputs).group(1)
    assert any(c.get("outputs") == f"value:{net}" and c.get("value") == "" for c in root.iter("Constant"))


def test_never_with_an_input_compares_it():
    assert _expecting(times="Never", given={"write buffer": "x"})[0] == "Never Identical Inputs.vi"


def test_an_ignored_required_input_may_be_left_out_and_a_compared_one_may_not():
    assert _expecting(match="Ignore Inputs")[0] == "One Ignore Inputs.vi"
    with pytest.raises(ValueError, match="required input 'write buffer'"):
        _expecting(match="Identical Inputs")
