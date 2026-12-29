"""Read back OFF from built images without executing the firmware."""

import json
from hashlib import md5, sha256
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / "build"
BASE = 0x08008000


def dictionary(blob):
    glyphs = [
        chr(int(line.split(":")[0], 16))
        for line in (HERE.parent / "subset.hex").read_text().splitlines()
    ]
    fields = blob.rstrip(b"\0").split(b"\0")
    pairs = []
    for key, encoded in zip(fields[::2], fields[1::2], strict=True):
        assert key and encoded and min(encoded) >= 36
        pairs.append((key.decode(), "".join(glyphs[x - 36] for x in encoded)))
    return pairs


def verify_it(old, new, offset):
    end = offset + 572
    assert old[:offset] == new[:offset] and old[end:0xE1000] == new[end:0xE1000]
    assert old[0xE1010:] == new[0xE1010:]
    assert new[0xE1000:0xE1010] == md5(new[:0xE1000]).digest()
    before, after = (dictionary(b[offset:end]) for b in (old, new))
    before.remove(("OFF", "关"))
    assert after == before and "OFF" not in dict(after) and ("ON", "开") in after
    assert after[:2] == [("All-Shoot OFF", "群拍"), ("All-Shoot ON", "群拍")]
    return dict(
        preserved_labels=len(after), native="OFF", x5_unchanged=True, md5_ok=True
    )


def verify_v100(old, new, mount):
    symbols = json.loads((WORK / "pre-off/v100" / f"{mount}.json").read_text())[
        "symbols"
    ]
    pos = {"S": 0xAF794, "C": 0xAFBC8, "F": 0xAFBB4, "O": 0xAEE70, "N": 0xAF0C0}[mount]
    assert old[:pos] == new[:pos] and old[pos + 20 :] == new[pos + 20 :]
    md = Cs(CS_ARCH_ARM, CS_MODE_MCLASS | CS_MODE_THUMB)
    code = [
        f"{i.mnemonic} {i.op_str}" for i in md.disasm(new[pos : pos + 16], BASE + pos)
    ]
    original_jump = next(md.disasm(old[pos + 16 : pos + 18], BASE + pos + 16))
    assert original_jump.mnemonic == "b"
    assert code == [
        "movs r0, #0x84",
        "adr r2, #0xc",
        "movs r3, #1",
        "str r5, [sp]",
        f"bl #{symbols['text']:#x}",
        "movs r7, #2",
        "b " + original_jump.op_str,
    ]
    literal = ((pos + 2 + 4) & ~3) + 12
    assert new[literal : literal + 4] == b"OFF\0"
    return dict(window=hex(pos), native="OFF", instructions=code)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions to check firmware")
    previous = json.loads((HERE / "pre_off.json").read_text())
    final = json.loads((HERE.parent / "expected.json").read_text())
    assert previous.keys() == final.keys() and len(final) == 8
    report = {}
    for path in final:
        if not path.startswith("it/"):
            continue
        old = (WORK / "pre-off" / path).read_bytes()
        new = (WORK / path).read_bytes()
        assert (
            sha256(old).hexdigest() == previous[path]
            and sha256(new).hexdigest() == final[path]
        )
        assert len(new) == len(old)
        if path.startswith("it/iT32R-stock/"):
            assert old == new
            result = dict(archived_unchanged=True)
        elif path.startswith("it/"):
            result = verify_it(
                old, new, 0x8547C if path.startswith("it/iT32/") else 0x90C30
            )
        else:
            result = verify_v100(old, new, Path(path).name[4])
        report[path] = dict(
            **result,
            sha256=final[path],
            changed_bytes=sum(a != b for a, b in zip(old, new)),
        )
    assert len(report) == 3
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
