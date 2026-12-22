"""Check and install the LabVIEW-side dependencies with the VIPM CLI.

This runs before the LabVIEW side of the server can work (it is what makes
it work), so it lives in Python, not in the scripting library. Nothing here
changes anything except `install`, which the agent calls only after the
user said yes to the plan from `check` (docs/setup.md).
"""

from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import launcher

LABVIEW_YEAR = 2026

# (VIPM name, display name, minimum version or None)
PACKAGES = [
    ("astemes_lib_lunit", "LUnit", None),
    ("astemes_lib_lunit_parameterized_add_on", "LUnit Parameterized Test add-on", None),
    ("astemes_lib_lmock", "LMock", "1.4.18"),
    ("jdp_science_jsontext", "JSONtext", None),
]

_JKI = "JKI/VI Package Manager/support/vipm.exe"


def find_vipm() -> Path | None:
    """LUNIT_MCP_VIPM, else vipm on PATH, else the VIPM install folder."""
    env = os.environ.get("LUNIT_MCP_VIPM")
    if env:
        return Path(env) if Path(env).is_file() else None
    on_path = shutil.which("vipm")
    if on_path:
        return Path(on_path)
    for pf in (launcher._PF, launcher._PF86):
        p = pf / _JKI
        if p.is_file():
            return p
    return None


def bitness(labview_exe: Path) -> int:
    """32 or 64, from the machine type in the .exe; by its folder when the
    file cannot be read."""
    try:
        with labview_exe.open("rb") as f:
            head = f.read(64)
            f.seek(struct.unpack_from("<I", head, 60)[0])
            sig, machine = struct.unpack("<4sH", f.read(6))
        if head[:2] == b"MZ" and sig == b"PE\0\0":
            return 32 if machine == 0x14C else 64
    except (OSError, struct.error):
        pass
    return 32 if "(x86)" in str(labview_exe) else 64


def version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def at_least(v: str, minimum: str) -> bool:
    a, b = version_tuple(v), version_tuple(minimum)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) >= b + (0,) * (n - len(b))


def parse_installed(text: str) -> dict[str, str]:
    """`vipm list --installed`: lines like '  astemes_lib_lmock v1.4.19.15'."""
    out = {}
    for m in re.finditer(r"^\s+([A-Za-z0-9_]+) v(\d+(?:\.\d+)*)\s*$", text, re.M):
        out[m.group(1)] = m.group(2)
    return out


def parse_latest(text: str) -> str | None:
    """`vipm info <pkg>`: the 'Latest Version:' line, or None."""
    m = re.search(r"^Latest Version:\s*(\S+)", text, re.M)
    return m.group(1) if m else None


def read_ini(labview_exe: Path) -> dict[str, str]:
    ini = labview_exe.parent / "LabVIEW.ini"
    out: dict[str, str] = {}
    try:
        for line in ini.read_text(encoding="utf-8", errors="replace").splitlines():
            k, sep, v = line.partition("=")
            if sep:
                out[k.strip().lower()] = v.strip()
    except OSError:
        pass
    return out


@dataclass
class Package:
    name: str
    display: str
    minimum: str | None
    installed: str | None = None
    latest: str | None = None

    @property
    def action(self) -> str | None:
        """'install', 'upgrade' or None."""
        if self.latest is None:
            return None
        if self.installed is None:
            return "install"
        if version_tuple(self.installed) < version_tuple(self.latest):
            return "upgrade"
        return None

    @property
    def problem(self) -> str | None:
        """Why the package will not meet its minimum even after the plan."""
        if self.latest is None and self.installed is None:
            return "not found on the VIPM feeds"
        best = max((v for v in (self.installed, self.latest) if v), key=version_tuple)
        if self.minimum and not at_least(best, self.minimum):
            return (f"needs {self.minimum} or later, and the newest on the VIPM feeds "
                    f"is {self.latest or 'none'}")
        return None


@dataclass
class Check:
    labview: Path
    labview_found: bool
    other_labviews: list[Path]
    vipm: Path | None
    vipm_version: str = ""
    packages: list[Package] = field(default_factory=list)
    ini: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    @property
    def plan(self) -> list[Package]:
        return [p for p in self.packages if p.action]


def _run(vipm: Path, args: list[str], timeout: float) -> subprocess.CompletedProcess:
    env = dict(os.environ, VIPM_NONINTERACTIVE="1", NO_COLOR="1")
    return subprocess.run([str(vipm), "--color-mode", "never", *args], env=env,
                          capture_output=True, text=True, timeout=timeout, check=False,
                          encoding="utf-8", errors="replace")


def _lv_args(labview: Path) -> list[str]:
    return ["--labview-version", str(LABVIEW_YEAR), "--labview-bitness", str(bitness(labview))]


def check(run=_run) -> Check:
    """Read-only: the LabVIEW the server uses, VIPM, and each package."""
    lv = launcher._labview_exe()
    others = [p for p in launcher.LABVIEW_CANDIDATES if p.is_file() and p != lv]
    c = Check(labview=lv, labview_found=lv.is_file(), other_labviews=others, vipm=find_vipm())
    if c.labview_found:
        c.ini = read_ini(lv)
    c.packages = [Package(n, d, m) for n, d, m in PACKAGES]
    if c.vipm is None or not c.labview_found:
        return c
    try:
        c.vipm_version = run(c.vipm, ["version"], 60).stdout.strip()
        res = run(c.vipm, [*_lv_args(lv), "list", "--installed"], 300)
        installed = parse_installed(res.stdout)
        if res.returncode != 0:
            c.errors.append(f"vipm list: {(res.stderr or res.stdout).strip()[:300]}")
        for p in c.packages:
            p.installed = installed.get(p.name)
            info = run(c.vipm, [*_lv_args(lv), "info", p.name], 300)
            p.latest = parse_latest(info.stdout)
    except (OSError, subprocess.TimeoutExpired) as e:
        c.errors.append(f"vipm: {e}")
    return c


def format_check(c: Check) -> str:
    lines = []
    if c.labview_found:
        lines.append(f"LabVIEW: {c.labview} ({bitness(c.labview)}-bit), used by this server")
    else:
        lines.append(f"LabVIEW: not found at {c.labview}. Install LabVIEW {LABVIEW_YEAR} "
                     "or set LUNIT_MCP_LABVIEW to its LabVIEW.exe.")
    for o in c.other_labviews:
        lines.append(f"  also installed: {o} ({bitness(o)}-bit); "
                     "set LUNIT_MCP_LABVIEW to use it instead")
    if c.labview_found:
        tcp = c.ini.get("server.tcp.enabled", "").lower() == "true"
        scr = c.ini.get("server.viscripting.showscriptingoperationsineditor", "").lower() == "true"
        lines.append(f"VI Server TCP/IP: {'on' if tcp else 'OFF: turn on in Tools > Options > VI Server'}")
        lines.append("VI Scripting: " + ("on" if scr else
                     "OFF: turn on in Tools > Options > VI Server > Show VI Scripting functions"))
    if c.vipm is None:
        lines.append("VIPM: not found. Install VIPM 2026 or later from https://www.vipm.io/download/ "
                     "(its CLI, vipm.exe, comes with it), or set LUNIT_MCP_VIPM.")
        return "\n".join(lines)
    lines.append(f"VIPM CLI: {c.vipm} ({c.vipm_version or 'version unknown'})")
    if not c.labview_found:
        return "\n".join(lines)
    lines.append("Packages (installed / newest on the VIPM feeds):")
    for p in c.packages:
        need = f", needs {p.minimum}+" if p.minimum else ""
        state = p.action or "ok"
        if p.problem:
            state = f"PROBLEM: {p.problem}"
        lines.append(f"  {p.display} ({p.name}): {p.installed or 'not installed'} / "
                     f"{p.latest or '?'}{need} -> {state}")
    lines += [f"error: {e}" for e in c.errors]
    if c.plan:
        lines.append("")
        lines.append(plan_text(c))
    else:
        lines.append("Nothing to install.")
    return "\n".join(lines)


def plan_text(c: Check) -> str:
    lv = f"LabVIEW {LABVIEW_YEAR} {bitness(c.labview)}-bit"
    steps = [f"  {p.action} {p.display} {p.installed or ''}{' -> ' if p.installed else ''}{p.latest}"
             for p in c.plan]
    return ("Plan (nothing is installed until the user says yes):\n" + "\n".join(steps) + "\n"
            f"VIPM installs each package globally into {lv}: every project on that LabVIEW gets "
            "it, and an upgrade can affect other projects that use an older version. VIPM "
            "closes and restarts that LabVIEW without asking, so unsaved work is lost. Show "
            "this plan to the user; on an explicit yes call "
            "lunit_setup_install(confirm=True).")


def install(c: Check, run=_run) -> str:
    """Install or upgrade the planned packages in one VIPM call."""
    if not c.plan:
        return "Nothing to install."
    names = [p.name for p in c.plan]
    try:
        res = run(c.vipm, [*_lv_args(c.labview), "install", "--upgrade", "--yes", *names], 3600)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"vipm install failed: {e}"
    out = (res.stdout + res.stderr).strip()
    tail = "\n".join(out.splitlines()[-15:])
    if res.returncode != 0:
        return f"vipm install failed (exit {res.returncode}):\n{tail}"
    return tail
