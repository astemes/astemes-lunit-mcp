"""Set the release version in every file that carries it.

    python .github/scripts/set_version.py 1.2.3

Fails, and writes nothing, if a file does not hold exactly one version to
replace.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# (file, pattern with the version as group 2, kept text in groups 1 and 3)
TARGETS = [
    (".claude-plugin/plugin.json", r'^(\s*"version":\s*")([^"]+)(")'),
    ("server/pyproject.toml", r'^(version\s*=\s*")([^"]+)(")'),
    ("server/uv.lock", r'(\[\[package\]\]\r?\nname = "lunit-mcp"\r?\nversion = ")([^"]+)(")'),
    ("README.md", r"^(\*\*Status:\*\* preview, version )(\d+\.\d+\.\d+)(\.)"),
]


def main(version: str) -> int:
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        print(f"not a version like 1.2.3: {version}", file=sys.stderr)
        return 1
    updated = {}
    for rel, pattern in TARGETS:
        path = ROOT / rel
        text = path.read_bytes().decode("utf-8")
        new, n = re.subn(pattern, rf"\g<1>{version}\g<3>", text, flags=re.M)
        if n != 1:
            print(f"{rel}: expected one version, found {n}", file=sys.stderr)
            return 1
        updated[path] = new
    for path, text in updated.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"{path.relative_to(ROOT).as_posix()}: {version}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
