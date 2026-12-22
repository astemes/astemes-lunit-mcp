"""Setup check and plan, from measured VIPM CLI 2026.3 output (no VIPM needed)."""
import subprocess
from pathlib import Path

from lunit_mcp import setup as S

LIST = """Using LabVIEW 2026 (64-bit)
Listing installed packages
Installed packages (3):
  astemes_lib_lmock v1.4.14.15
  astemes_lib_lunit v2.0.13.6
  jdp_science_jsontext v1.9.1.125
"""

INFO_LMOCK = """Using LabVIEW 2026 (64-bit)
Name: astemes_lib_lmock
Display Name: LMock
Version: 1.4.14.15
Installed Version: 1.4.14.15
Latest Version: 1.4.14.15
"""

NOT_FOUND = """Using LabVIEW 2026 (64-bit)
error: package 'x' not found
"""


def test_parse_installed():
    assert S.parse_installed(LIST) == {
        "astemes_lib_lmock": "1.4.14.15",
        "astemes_lib_lunit": "2.0.13.6",
        "jdp_science_jsontext": "1.9.1.125",
    }


def test_parse_latest():
    assert S.parse_latest(INFO_LMOCK) == "1.4.14.15"
    assert S.parse_latest(NOT_FOUND) is None


def test_versions():
    assert S.at_least("1.4.18.0", "1.4.18")
    assert S.at_least("1.4.19.15", "1.4.18")
    assert not S.at_least("1.4.14.15", "1.4.18")
    assert S.version_tuple("1.10.0") > S.version_tuple("1.9.9")


def test_bitness():
    assert S.bitness(Path(r"C:\Program Files (x86)\National Instruments\LabVIEW 2026\LabVIEW.exe")) == 32
    assert S.bitness(Path(r"C:\Program Files\National Instruments\LabVIEW 2026\LabVIEW.exe")) == 64


def test_actions():
    P = S.Package
    assert P("a", "A", None, None, "1.0").action == "install"
    assert P("a", "A", None, "1.0", "1.1").action == "upgrade"
    assert P("a", "A", None, "2.0", "1.1").action is None  # never downgrade a newer build
    assert P("a", "A", None, "1.1", None).action is None


def test_problem_when_feed_lacks_minimum():
    p = S.Package("astemes_lib_lmock", "LMock", "1.4.18", "1.4.14.15", "1.4.14.15")
    assert "1.4.18" in p.problem
    assert S.Package("x", "X", "1.4.18", "1.4.19", "1.4.14").problem is None
    assert S.Package("x", "X", None, None, None).problem == "not found on the VIPM feeds"


def test_check_and_install(monkeypatch, tmp_path):
    lv = tmp_path / "Program Files" / "LabVIEW 2026" / "LabVIEW.exe"
    lv.parent.mkdir(parents=True)
    lv.write_text("")
    (lv.parent / "LabVIEW.ini").write_text(
        "[LabVIEW]\nserver.tcp.enabled=TRUE\nserver.viscripting.showScriptingOperationsInEditor=True\n")
    vipm = tmp_path / "vipm.exe"
    vipm.write_text("")
    monkeypatch.setenv("LUNIT_MCP_LABVIEW", str(lv))
    monkeypatch.setenv("LUNIT_MCP_VIPM", str(vipm))
    monkeypatch.setattr(S.launcher, "LABVIEW_CANDIDATES", [lv])

    def run(vipm_, args, timeout):
        if args == ["version"]:
            out = "2026.3.0 Free Edition"
        elif "list" in args:
            out = LIST
        elif "info" in args:
            name = args[-1]
            out = {"astemes_lib_lunit": "Latest Version: 2.0.13.6",
                   "astemes_lib_lunit_parameterized_add_on": "Latest Version: 1.1.10.8",
                   "astemes_lib_lmock": "Latest Version: 1.4.18.2",
                   "jdp_science_jsontext": "Latest Version: 1.9.1.125"}[name]
        else:
            out = "done"
        run.calls.append(args)
        return subprocess.CompletedProcess(args, 0, out, "")
    run.calls = []

    c = S.check(run)
    assert [(p.name, p.action) for p in c.plan] == [
        ("astemes_lib_lunit_parameterized_add_on", "install"),
        ("astemes_lib_lmock", "upgrade"),
    ]
    assert run.calls[1][:4] == ["--labview-version", "2026", "--labview-bitness", "64"]
    text = S.format_check(c)
    assert "VI Server TCP/IP: on" in text and "VI Scripting: on" in text
    assert "lunit_setup_install(confirm=True)" in text
    assert S.install(c, run) == "done"
    assert run.calls[-1][4:] == ["install", "--upgrade", "--yes",
                                 "astemes_lib_lunit_parameterized_add_on", "astemes_lib_lmock"]


def test_no_vipm(monkeypatch, tmp_path):
    lv = tmp_path / "LabVIEW.exe"
    lv.write_text("")
    monkeypatch.setenv("LUNIT_MCP_LABVIEW", str(lv))
    monkeypatch.setenv("LUNIT_MCP_VIPM", str(tmp_path / "missing.exe"))
    monkeypatch.setattr(S.launcher, "LABVIEW_CANDIDATES", [lv])
    c = S.check()
    assert c.vipm is None
    assert "VIPM: not found" in S.format_check(c)


def test_bitness_comes_from_the_exe(tmp_path):
    for machine, bits in ((0x14C, 32), (0x8664, 64)):
        exe = tmp_path / "LabVIEW.exe"
        exe.write_bytes(b"MZ".ljust(60, b"\0") + (64).to_bytes(4, "little") + b"PE\0\0"
                        + machine.to_bytes(2, "little"))
        assert S.bitness(exe) == bits
