"""Reduce rapid focus animation allocations in the exact iT32 preset build."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from pathlib import Path
from struct import pack
import re
from zipfile import ZipFile, ZIP_DEFLATED

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB


BASE = 0x0800C000
BUILD = "522b8860173d9a3e95e60f51e58c9a8d926ab5866d04b34ac3713dbcc2bcfa75"
CAVE = BASE + 0x965D0
STYLE = 0x0804FB6C
NATIVE_SCROLL = 0x0804CA0C
EXTENDED_SCROLL = 0x0809DDA0


def branch(address, target, link=False):
    delta = target - (address + 4)
    assert not delta & 1 and -(1 << 24) <= delta < 1 << 24
    s = (delta >> 24) & 1
    j1 = 1 ^ ((delta >> 23) & 1) ^ s
    j2 = 1 ^ ((delta >> 22) & 1) ^ s
    h1 = 0xF000 | (s << 10) | ((delta >> 12) & 0x3FF)
    h2 = (0xD000 if link else 0x9000) | (j1 << 13) | (j2 << 11) | ((delta >> 1) & 0x7FF)
    return pack("<HH", h1, h2)


def patch(original):
    assert sha256(original).hexdigest() == BUILD
    assert md5(original[:0xE1000]).digest() == original[0xE1000:0xE1010]
    code = """
        b.w on_state
        b.w on_native_focus
        b.w on_extended_focus

    on_state:
        @ The native routine has already applied the new state. Only skip
        @ constructing transitions when Focused/FocusKey alone change on a
        @ row of the current sender list. Native invalidation still follows.
        ldr r1, [sp, #0xc]
        ldr r2, [sp, #0x20]
        eors r1, r2
        cmp r1, #0x40
        beq on_scroll_state
        bics r1, r1, #6
        bne native_state
        ldr r0, [sp, #0x1c]
        bl sender_row
        cbz r0, native_state
    skip_transitions:
        b.w @0x0804fd4c
    on_scroll_state:
        @ Immediate wheel scrolling raises ScrollBegin/End on the list and
        @ on its screen. A background fade per edge would recreate the
        @ queue we are trying to remove. Keep touch-induced fades.
        bl active_wheel
        cbz r0, native_state
        ldr r1, =0x20000be3
        ldrb r1, [r1]
        cmp r1, #1
        bne native_state
        ldr r1, =0x200019e8
        ldr r1, [r1]
        cbz r1, native_state
        ldr r0, [sp, #0x1c]
        cmp r0, r1
        beq skip_transitions
        ldr r1, [r1, #4]
        cmp r0, r1
        beq skip_transitions
    native_state:
        mov.w r0, #0x280
        b.w @0x0804fb70

    on_native_focus:
        ldr r2, =0x0804f7cf
        b on_scroll
    on_extended_focus:
        ldr r2, =0x0804f7b1
    on_scroll:
        @ Leave touch and other pages on their original path.
        push {r0-r2, lr}
        bl sender_row
        cbz r0, restore_scroll
        bl active_wheel
        cbz r0, restore_scroll
        movs r1, #0
        str r1, [sp, #4]
    restore_scroll:
        pop.w {r0-r2, lr}
        bx r2

    active_wheel:
        push {r4, lr}
        bl @0x080494cc
        ldr r1, =0x20001050
        ldr r1, [r1]
        cmp r1, #0
        it ne
        cmpne r0, r1
        ite eq
        moveq r0, #1
        movne r0, #0
        cmp r1, #0
        it eq
        moveq r0, #0
        pop {r4, pc}

    sender_row:
        ldr r1, =0x20000be3
        ldrb r1, [r1]
        cmp r1, #1
        bne no
        ldr r1, =0x200019e8
        ldr r1, [r1]
        cbz r1, no
        ldr r0, [r0, #4]
        subs r0, r1, r0
        clz r0, r0
        lsrs r0, #5
        bx lr
    no:
        movs r0, #0
        bx lr
        .ltorg
    """
    # External Thumb branches use PC+4. Resolve them independently of
    # Keystone's handling of a halfword-aligned external branch source.
    refs = [(m == "bl", int(t, 16)) for m, t in re.findall(r"(bl|b\.w) @(0x[0-9a-f]+)", code)]
    placeholder = re.sub(r"(bl|b\.w) @0x[0-9a-f]+",
                         lambda found: ".word 0x%08x" % (0xd000f000 if found[1] == "bl" else 0x9000f000), code)
    payload = bytearray(Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(placeholder, CAVE)[0])
    decoder = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    instructions = iter(decoder.disasm(payload, CAVE))
    for link, destination in refs:
        expected = b"\x00\xf0" + (b"\x00\xd0" if link else b"\x00\x90")
        instruction = next(i for i in instructions if bytes(i.bytes) == expected)
        offset = instruction.address - CAVE
        encoded = branch(instruction.address, destination, link)
        assert int(next(decoder.disasm(encoded, instruction.address)).op_str[1:], 16) == destination
        payload[offset:offset+4] = encoded

    data = bytearray(original)
    offset = CAVE - BASE
    assert offset + len(payload) <= 0xA0000
    assert data[offset:offset+len(payload)] == b"\xff" * len(payload)
    data[offset:offset+len(payload)] = payload
    for site, target, before, link in (
        (STYLE, CAVE, bytes.fromhex("4ff42070"), False),
        (NATIVE_SCROLL, CAVE+4, branch(NATIVE_SCROLL, 0x0804F7CE, True), True),
        (EXTENDED_SCROLL, CAVE+8, branch(EXTENDED_SCROLL, 0x0804F7B0, True), True),
    ):
        start = site - BASE
        assert data[start:start+4] == before, (hex(site), data[start:start+4].hex(), before.hex())
        data[start:start+4] = branch(site, target, link)
    assert data[0xA0000:] == original[0xA0000:]
    data[0xE1000:0xE1010] = md5(data[:0xE1000]).digest()
    return bytes(data), len(payload)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline_zip", type=Path)
    parser.add_argument("output", type=Path)
    cli = parser.parse_args()
    with ZipFile(cli.baseline_zip) as archive:
        data, size = patch(archive.read("iT32_V1.18.bin"))
    digest = sha256(data).hexdigest()
    if cli.output.suffix == ".bin":
        with cli.output.open("xb") as f:
            f.write(data)
    else:
        with ZipFile(cli.output, "x", ZIP_DEFLATED) as archive:
            archive.writestr("iT32_V1.18.bin", data)
            archive.writestr("SHA256SUMS.txt", f"{digest}  iT32_V1.18.bin\n")
            archive.write(Path(__file__), "build_wheel_peak.py")
            archive.writestr("README.md", """# iT32 V1.18 高速滚轮切组测试版

主控组别的滚轮定位立即完成，跳过中间滚动动画和滚轮触发的背景渐变。组别的白框焦点直接更新。
在模拟的高频反转场景中验证过堆分配、原厂加速映射与最终焦点。实机刷写和表现待验证。

使用 Python 3、Capstone 和 Keystone Engine 重建。

```text
python build_wheel_peak.py Godox-iT32-V1.18-Presets-TTL14-X3Pro-Manual-Sync.zip wheel-peak-test.zip
```
""")
    print(digest, size, "patch bytes")


if __name__ == "__main__":
    main()
