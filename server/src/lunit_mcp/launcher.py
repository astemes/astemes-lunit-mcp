"""Start and stop LUnit MCP Server.vi through LabVIEWCLI (see docs/server.md).

LabVIEWCLI's RunVI operation runs `Start LUnit MCP Server.vi`, which opens
the project and runs the server VI in the project's application instance
without waiting for it. The start VI returns once the server reports Ready,
because LabVIEW stays in unattended mode (no IDE dialogs) for as long as a
LabVIEWCLI operation runs. LabVIEWCLI is started detached and we poll `ping`
until the server answers; a CLI exit with code 0 is the normal end.

Command line:  lunit-mcp-server start <project.lvproj> [--port N]
               lunit-mcp-server stop | status
"""

from __future__ import annotations

import argparse
import errno
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .labview import DEFAULT_PORT, ConnectionLost, LabVIEW, LabVIEWError, NotRunning

REPO = Path(__file__).resolve().parents[3]
START_VI = Path(os.environ.get(
    "LUNIT_MCP_START_VI", REPO / "source" / "Scripting" / "Start LUnit MCP Server.vi"))
_PF86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
_PF = Path(os.environ.get("ProgramW6432", os.environ.get("ProgramFiles", r"C:\Program Files")))
DEFAULT_CLI = _PF86 / "National Instruments" / "Shared" / "LabVIEW CLI" / "LabVIEWCLI.exe"
# 32-bit first (where the server was developed), then 64-bit.
LABVIEW_CANDIDATES = [pf / "National Instruments" / "LabVIEW 2026" / "LabVIEW.exe"
                      for pf in (_PF86, _PF)]
DEFAULT_LABVIEW = next((p for p in LABVIEW_CANDIDATES if p.is_file()), LABVIEW_CANDIDATES[0])


def _labview_exe() -> Path:
    return Path(os.environ.get("LUNIT_MCP_LABVIEW", DEFAULT_LABVIEW))


def _vi_server_port(lv: Path) -> int:
    """VI Server port LabVIEWCLI must use: env, else LabVIEW.ini, else 3363."""
    if os.environ.get("LUNIT_MCP_VISERVER_PORT"):
        return int(os.environ["LUNIT_MCP_VISERVER_PORT"])
    try:
        ini = (lv.parent / "LabVIEW.ini").read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^server\.tcp\.port\s*=\s*(\d+)", ini, re.M)
        if m:
            return int(m.group(1))
    except OSError:
        pass
    return 3363


def status(port: int = DEFAULT_PORT) -> str | None:
    """Server version text, or None when nothing answers."""
    lv = LabVIEW(port=port, timeout=5)
    try:
        return lv.call("ping")
    except (NotRunning, ConnectionLost, OSError, LabVIEWError):
        return None
    finally:
        lv.close()


def port_problem(port: int, wait_s: float = 3.0) -> str | None:
    """Why LabVIEW could not listen on the port, or None. A listener that has
    just stopped gets wait_s to let go of it."""
    t0 = time.monotonic()
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
            return None
        except OSError as e:
            code = getattr(e, "winerror", None) or e.errno
            if code in (10013, errno.EACCES):
                why = ("Windows has reserved it or another program holds it (Hyper-V, WSL and Docker reserve ranges; "
                       "`netsh int ipv4 show excludedportrange protocol=tcp` lists them)")
            elif time.monotonic() - t0 < wait_s:
                time.sleep(0.25)
                continue
            else:
                why = ("something listens on it that does not answer as the LUnit MCP server: another "
                       "program, or the server busy with another client's call (then wait and try again)")
            return (f"port {port} is not available: {why}. Set LUNIT_MCP_PORT to a free port "
                    "below 49152 for this MCP server and start it again")


def start(project: str, port: int = DEFAULT_PORT, wait_s: float = 120.0,
          idle_stop_ms: int = 0) -> str:
    """Start the server in `project` unless one already answers on `port`.
    Returns a one-line status. Raises RuntimeError on failure."""
    running = status(port)
    if running:
        return f"already running on port {port} ({running})"
    proj = Path(project).expanduser().resolve()
    if proj.suffix.lower() != ".lvproj" or not proj.is_file():
        raise RuntimeError(f"not a .lvproj file: {proj}")
    cli = Path(os.environ.get("LUNIT_MCP_LABVIEWCLI", DEFAULT_CLI))
    if not cli.is_file():
        raise RuntimeError(f"LabVIEWCLI not found at {cli}; set LUNIT_MCP_LABVIEWCLI")
    if (problem := port_problem(port)):
        raise RuntimeError(problem)
    lv = _labview_exe()
    log = Path(tempfile.gettempdir()) / f"lunit-mcp-cli-{port}.log"
    cmd = [str(cli), "-OperationName", "RunVI", "-VIPath", str(START_VI),
           "-LabVIEWPath", str(lv), "-PortNumber", str(_vi_server_port(lv)),
           "-LogFilePath", str(log),
           str(proj), str(port), str(idle_stop_ms)]
    flags = 0
    if sys.platform == "win32":
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
                 | subprocess.CREATE_NO_WINDOW)
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=flags,
                            close_fds=True)
    t0 = time.monotonic()
    while time.monotonic() - t0 < wait_s:
        v = status(port)
        if v:
            return f"started in {proj.name} on port {port} ({v}, {time.monotonic() - t0:.0f} s)"
        if proc.poll() not in (None, 0):
            why = ("The server VI is broken, usually because a package is missing or too old: "
                   "lunit_setup_check lists them. " if proc.returncode == 1003 else "")
            raise RuntimeError(f"LabVIEWCLI exited with code {proc.returncode} before the "
                               f"server answered. {why}Log: {_tail(log)}")
        time.sleep(0.5)
    raise RuntimeError(f"server did not answer within {wait_s:.0f} s. Log: {_tail(log)}")


def stop(port: int = DEFAULT_PORT) -> str:
    lv = LabVIEW(port=port, timeout=10)
    try:
        return "stopped" if lv.call("shutdown") == "bye" else "?"
    except NotRunning:
        return "not running"
    finally:
        lv.close()


def _tail(log: Path, n: int = 600) -> str:
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return f"(no log at {log})"
    return " ".join(text.split())[-n:]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lunit-mcp-server",
                                 description="Start or stop LUnit MCP Server.vi via LabVIEWCLI.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="start the server in a project")
    s.add_argument("project", help=".lvproj that holds the test classes")
    s.add_argument("--wait", type=float, default=120.0, help="seconds to wait for it to answer")
    s.add_argument("--idle-stop-ms", type=int, default=0,
                   help="stop after this long without a connection (0: never)")
    for name in ("start", "stop", "status"):
        p = s if name == "start" else sub.add_parser(name)
        p.add_argument("--port", type=int,
                       default=int(os.environ.get("LUNIT_MCP_PORT", DEFAULT_PORT)))
    a = ap.parse_args(argv)
    try:
        if a.cmd == "start":
            print(start(a.project, a.port, a.wait, a.idle_stop_ms))
        elif a.cmd == "stop":
            print(stop(a.port))
        else:
            v = status(a.port)
            print(v or "not running")
            return 0 if v else 1
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
