"""Print the LabVIEW version each VI or control is saved in, and check it.

    python .github/scripts/lv_version.py [--expect 20.0] <file or folder> ...

Reads the 'vers' block of the file's resource fork (RSRC). With --expect,
exits 1 if any file is saved in another major.minor version.
"""
import struct
import sys
from pathlib import Path

EXTS = {".vi", ".ctl", ".vit", ".ctt", ".vim"}


def _bcd(b: int) -> int:
    return (b >> 4) * 10 + (b & 0xF)


def saved_version(path: Path) -> str:
    b = path.read_bytes()
    if b[:4] != b"RSRC":
        raise ValueError("not a LabVIEW resource file")
    info_off, _info_size, data_off, _data_size = struct.unpack(">IIII", b[16:32])
    # Block info header after the 32-byte copy of the file header:
    # dataset int1, int2, unknown, blockinfo offset, blockinfo size.
    blockinfo_off = struct.unpack(">I", b[info_off + 44:info_off + 48])[0]
    base = info_off + blockinfo_off
    count = struct.unpack(">I", b[base:base + 4])[0] + 1
    for i in range(count):
        e = base + 4 + i * 12
        ident = b[e:e + 4]
        sections = struct.unpack(">I", b[e + 8:e + 12])[0]
        if ident != b"vers":
            continue
        s = base + sections  # first section: index, name offset, unknown, data offset
        data = data_off + struct.unpack(">I", b[s + 12:s + 16])[0]
        v = b[data + 4:data + 8]  # after the u32 size
        return f"{_bcd(v[0])}.{v[1] >> 4}.{v[1] & 0xF}"
    raise ValueError("no vers block")


def main(argv: list[str]) -> int:
    expect = None
    if argv[:1] == ["--expect"]:
        expect, argv = argv[1], argv[2:]
    files: list[Path] = []
    for a in argv:
        p = Path(a)
        files += sorted(f for f in p.iterdir() if f.suffix.lower() in EXTS) if p.is_dir() else [p]
    bad = 0
    for f in files:
        try:
            v = saved_version(f)
        except (ValueError, struct.error, IndexError) as e:
            print(f"{f}: {e}")
            bad += 1
            continue
        ok = expect is None or v.split(".")[:2] == expect.split(".")[:2]
        bad += not ok
        print(f"{'ok  ' if ok else 'BAD '}{v}  {f}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
