"""Check the seven distribution images and preserved ranges without simulation."""

from pathlib import Path
import hashlib
import json
import sys

if not __debug__ or sys.flags.optimize:
    raise RuntimeError("Firmware checks require normal Python execution without -O or -OO")


def require(condition, detail):
    if not condition:
        raise RuntimeError(f"Firmware check failed for {detail}")


from provenance import manifest, pinned, check_glyphs, source_digest
from v100_abi import TEST, STROBE

H = Path(__file__).resolve().parent
BASE = H.parent / "build"
OUTPUT = H / "output"
sys.path.insert(0, str(H.parent))
from elf import branch
sys.path.insert(0, str(H.parent / "diagnostics"))
from it32r_standby_check import check_code, WINDOWS


def digest(b):
    return hashlib.sha256(b).hexdigest()


def verify(name, expected):
    data = (OUTPUT / name).read_bytes()
    parent = (BASE / name).read_bytes()
    meta = json.loads((OUTPUT / name).with_suffix(".json").read_text())
    require(digest(data) == expected == meta["output"], f"{name} output SHA-256")
    parents = pinned()
    baseline, protected = manifest(name)
    require(meta["source_sha256"] == source_digest(), f"{name} source SHA-256")
    require(len(data) == len(parent), f"{name} image length")
    require(digest(parent) == meta["parent"] == parents[name], f"{name} parent SHA-256")
    it = name.startswith("it/")
    limit = 0xA0000 if it else 0xB8000
    pos = 0
    for i, j, reason in sorted(meta["edits"]):
        require(pos <= i < j <= limit, (name, reason, i, j))
        require(data[pos:i] == parent[pos:i], (name, "undeclared changes", pos, i))
        pos = j
    require(data[pos:limit] == parent[pos:limit], (name, "undeclared changes", pos, limit))
    report = dict(
        size=len(data),
        sha256=expected,
        source_sha256=meta["source_sha256"],
        changed=sum(a != b for a, b in zip(data, parent)),
        protected=[],
    )

    def intact(i, j, tag):
        require(0 <= i < j <= len(data) and parent[i:j] == data[i:j], (name, tag, i, j))
        report["protected"].append([tag, hex(i), hex(j)])

    if it:
        require(hashlib.md5(data[:0xE1000]).digest() == data[0xE1000:0xE1010], name)
        intact(0xA8000, 0xC1000, "X5_pre_S")
        intact(0xCB000, 0xE1000, "X5_post_S")
        intact(0xE1010, len(data), "container footer")
        require(digest(data[limit:0xA8000]) == meta["x5n_sha256"], f"{name} X5N SHA-256")
        require(digest(data[0xC1000:0xCB000]) == meta["x5s_sha256"], f"{name} X5S SHA-256")
        for lo, hi in ((0xC1000, 0xC9264), (0xC9268, 0xCAE50), (0xCAE60, 0xCB000)):
            intact(lo, hi, "X5S_unpatched")
        report["x5_sha256"] = digest(data[limit:0xE1000])
        report["x5n_sha256"] = meta["x5n_sha256"]
        report["x5s_sha256"] = meta["x5s_sha256"]
        report["md5"] = data[0xE1000:0xE1010].hex()
        check_glyphs(name, meta["edits"])
        for i, j, tag in meta["edits"]:
            if tag in ("glyph_read", "large_glyph"):
                target = (meta["symbols"][tag] | 1).to_bytes(4, "little")
                require(i % 4 == 0 and data[i:j] == target, (name, tag, i, "reader pointer"))
        for i, j, tag in baseline["edits"]:
            if tag in protected:
                intact(int(i, 16) - 0x800C000, int(j, 16) - 0x800C000, tag)
        if name.startswith("it/iT32R/"):
            for offset, size in WINDOWS[:-1]:
                intact(offset, offset + size, "standby code")
            require(check_code(data), name)
        require("zoom_list" in meta["symbols"], name)
        require(b"mm\x00" in data and b"AUTO\x00" in data, name)
    else:
        mount = Path(name).name[4]
        if mount == "S":
            intact(limit, 0xF0000, "container tail pre-sub")
            require(digest(data[0xF0000:]) == meta["v100s_sub_sha256"], f"{name} V100S sub-MCU SHA-256")
            for lo, hi in ((0xF0000, 0xF0010), (0xF0020, 0xF610A), (0xF610E, len(data))):
                intact(lo, hi, "V100S_sub_unpatched")
            report["v100s_sub_sha256"] = meta["v100s_sub_sha256"]
        else:
            intact(limit, len(data), "container tail")
        # TEST is relative to the V100 application base (vsim.BASE).
        site = TEST[mount] + 34
        pc = 0x08008000 + site
        require(parent[site:site+4] == branch(pc, STROBE[mount], True), (name, "native TEST"))
        require(data[site:site+4] == branch(pc, meta["symbols"]["multi_test_strobe"], True),
                (name, "TEST +34"))
        for i, j, tag in baseline["edits"]:
            if tag in protected:
                intact(i, j, tag)
        require(("body_multi" in meta["symbols"]) == (mount in "CF"), name)
        for prefix, count in (
            ("Separate M index", 0 if mount == "C" else 11),
            ("Multi slider writeback", 2),
            ("Multi bar complement", 2),
        ):
            actual = sum(tag.startswith(prefix) for _, _, tag in meta["edits"])
            require(actual == count, f"{name} {prefix} expected {count}, got {actual}")
    return report


def verify_all():
    expected = json.loads((H / "expected.json").read_text())
    parents = pinned()
    distribution = {name for name in parents if "stock" not in name}
    require(len(expected) == 7 and expected.keys() == distribution, "distribution image set")
    return {name: verify(name, v) for name, v in expected.items()}


if __name__ == "__main__":
    result = verify_all()
    (OUTPUT / "checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print("PASS seven master images, digests, X5, Sony/standby and V100 guard ranges")
