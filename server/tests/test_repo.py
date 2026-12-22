"""The repository agrees with itself: docs with tools, VIs with their AIXML,
links with files. Needs the whole checkout; in a container that holds only
server/, mount the repository and set LUNIT_MCP_REPO."""

import ast
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve()
REPO = Path(os.environ.get("LUNIT_MCP_REPO") or (HERE.parents[2] if len(HERE.parents) > 2 else "/"))
SCRIPTING = REPO / "source" / "Scripting"

pytestmark = pytest.mark.skipif(not (REPO / "docs" / "mcp-tools.md").is_file(),
                                reason="not in a full checkout")


def read(rel):
    return (REPO / rel).read_text(encoding="utf-8")


def pages():
    skip = {".venv", "field-log", ".git", "node_modules"}
    return [p for p in REPO.rglob("*.md") if not skip & set(p.relative_to(REPO).parts)]


def tools():
    """Tool name -> parameter names, for the functions server.py registers."""
    out = {}
    for f in ast.parse(read("server/src/lunit_mcp/server.py")).body:
        if isinstance(f, ast.FunctionDef) and any(
                isinstance(d, ast.Call) and getattr(d.func, "id", "") == "_tool" for d in f.decorator_list):
            out[f.name] = [a.arg for a in f.args.args]
    return out


def test_tool_catalog_lists_every_tool_with_its_parameters():
    listed = {m[1]: [a.strip() for a in m[2].split(",") if a.strip()]
              for m in re.finditer(r"^\| `(\w+)\(([^)]*)\)`", read("docs/mcp-tools.md"), re.M)}
    assert listed == tools()


def test_pages_name_only_tools_that_exist():
    known = set(tools())
    # Prefixes and names of other things: the MCP server, a package, a file.
    other = {"lunit_mcp", "lunit_"}
    bad = [f"{p.relative_to(REPO)}: {n}" for p in pages()
           for n in re.findall(r"`((?:lunit|lmock)_[a-z_]+)", p.read_text(encoding="utf-8"))
           if n not in known and n not in other and not n.endswith("_")]
    assert not bad


def test_every_tool_that_writes_tests_is_in_the_skill():
    text = "".join(p.read_text(encoding="utf-8") for p in (REPO / "skills").rglob("*.md"))
    for name in ("lunit_create_test", "lunit_write_test_methods", "lunit_add_test_methods",
                 "lunit_run_tests", "lunit_check_side_effects", "lmock_create_mock"):
        assert name in text


def slug(heading):
    """GitHub's anchor of a heading."""
    text = re.sub(r"[`*]|\[([^\]]*)\]\([^)]*\)", r"\1", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def test_links_between_pages_resolve():
    bad = []
    for p in pages():
        text = re.sub(r"```.*?```", "", p.read_text(encoding="utf-8"), flags=re.S)
        for url in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"[a-z]+:", url):
                continue
            file, _, anchor = url.partition("#")
            target = (p.parent / file).resolve() if file else p
            if not target.exists():
                bad.append(f"{p.relative_to(REPO)}: {url}")
            elif anchor and target.suffix == ".md":
                heads = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                if anchor not in {slug(h) for h in heads}:
                    bad.append(f"{p.relative_to(REPO)}: {url} (no such heading)")
    assert not bad


def test_server_commands_match_docs_and_vi():
    listed = set(re.findall(r"^\| `(\w+)` \|", read("docs/server.md"), re.M))
    xml = (SCRIPTING / "aixml" / "LUnit MCP Server.xml").read_text(encoding="utf-8")
    in_vi = set(re.findall(r'selector="&quot;(\w+)&quot;', xml))
    assert listed == in_vi
    sent = set(re.findall(r'_call\("(\w+)"', read("server/src/lunit_mcp/server.py")))
    assert sent <= in_vi


def test_scripting_vis_aixml_and_readme_match():
    vis = {p.stem for p in SCRIPTING.glob("*.vi")}
    assert {p.stem for p in (SCRIPTING / "aixml").glob("*.xml")} == vis
    rows = re.findall(r"^\| `([^`]+)\.(vi|ctl)` \|", read("source/Scripting/README.md"), re.M)
    assert sorted(f"{n}.{e}" for n, e in rows) == sorted(
        p.name for p in SCRIPTING.iterdir() if p.suffix in (".vi", ".ctl"))


@pytest.mark.parametrize("path", sorted((REPO / "source").rglob("aixml/*.xml")), ids=lambda p: p.stem)
def test_aixml_is_well_formed_and_holds_no_user_path(path):
    text = path.read_text(encoding="utf-8")
    ET.fromstring(re.sub(r"<\?lvmcp[^>]*\?>\s*$", "", text))
    assert not re.search(r"C(:|\\3A)[\\/]+(5C)?Users", text)
    if path.is_relative_to(SCRIPTING):
        assert text.rstrip().endswith('<?lvmcp pane="4815"?>')


def test_every_file_carries_the_same_version():
    plugin = json.loads(read(".claude-plugin/plugin.json"))["version"]
    assert re.search(r'^version = "([^"]+)"', read("server/pyproject.toml"), re.M)[1] == plugin
    assert re.search(r'name = "lunit-mcp"\r?\nversion = "([^"]+)"', read("server/uv.lock"))[1] == plugin
    assert f"preview, version {plugin}." in read("README.md")


def test_environment_variables_are_documented():
    used = set()
    for p in (REPO / "server" / "src").rglob("*.py"):
        used |= set(re.findall(r"LUNIT_MCP_[A-Z_]+", p.read_text(encoding="utf-8")))
    listed = set(re.findall(r"^\| `(LUNIT_MCP_[A-Z_]+)` \|", read("docs/install.md"), re.M))
    assert used - {"LUNIT_MCP_REPO"} == listed
