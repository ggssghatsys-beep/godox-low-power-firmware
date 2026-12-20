"""Drive real LVGL touch and encoder timers in the built Cortex-M images."""
from suite_guard import run_suite

from pathlib import Path
import struct, sys, os, json, hashlib

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent))
os.environ.update(REPO=str(H.parent.parent), LAB=str(H / "output/lab"))
from uiscan import (
    board,
    drawer,
    UC_HOOK_CODE,
    UC_HOOK_MEM_WRITE,
    UC_ARM_REG_R0,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
)
from build import paths

W = 0x1000F5A0
Q = 0x1000F530


def launch(r, mode, sector=None, mount=3):
    path = H / "output/it" / paths[r]
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == json.loads(path.with_suffix(".json").read_text())["output"]
    )
    b = board(r, 1, mode, path=path, sector=sector, mount=mount)
    b.dir = path.parent / "screens"
    b.dir.mkdir(exist_ok=True)
    b.sym = json.loads(path.with_suffix(".json").read_text())["symbols"]
    b.frames = []
    b.writes = []

    def packet(cpu, access, a, size, v, _):
        b.frames.append(tuple(cpu.mem_read(a - 3, 3)) + (v,))

    b.u.hook_add(UC_HOOK_MEM_WRITE, packet, begin=0x20000866, end=0x20000866)
    prog = 0x8019D04 if r else 0x8019DBC

    def flash(cpu, pc, *args):
        if pc == prog:
            op, a, v = [cpu.reg_read(UC_ARM_REG_R0 + i) for i in range(3)]
            assert (
                op == 2 and 0x800A800 <= a < 0x800B5E0 and b.read(a, 4) == 0xFFFFFFFF
            ), (op, hex(a), hex(b.read(a, 4)))
            cpu.mem_write(a, struct.pack("<I", v))
            b.writes.append(a)
        cpu.reg_write(UC_ARM_REG_R0, 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for a in (prog, prog - 20, prog + 196):
        b.u.hook_add(UC_HOOK_CODE, flash, begin=a, end=a)
    b.u.ctl_remove_cache(0x08000000, 0x08120000)
    return b


def pick(b, i):
    b.tap(27 + i % 6 * 52, 24 + 42 * (i // 6))


def press(b):
    for k in (0x2002, 0x7002):
        b.u.mem_write(0x40020810, struct.pack("<I", k))
        b.poll(0)


def show(b, title):
    print(
        title,
        list(b.u.mem_read(W + 51, 22)),
        list(b.u.mem_read(W, 12)),
        hex(b.read(Q, 4)),
        "q",
        b.read(Q + 8),
        "page",
        b.read(0x1000FDA3),
    )
    b.capture(title)


def toggle_power(b):
    b.touch(170, 102, 1)
    b.touch(170, 102, 2)
    b.settle(2)


def act(b, name, *args):
    return b.call(b.sym[name + ("R" if b.r else "6")], *args, raw=True)


def sector(b):
    return bytes(b.u.mem_read(0x8008000, 0x4000))


def select(b, groups):
    b.tap(24, 77)
    assert b.read(Q + 8)
    pick(b, 17)
    for g in groups:
        pick(b, g)
    b.capture("chosen")
    b.tap(180, 148)
    assert not b.read(Q + 8)


def mask(*groups):
    return 0x1FFFF ^ sum(1 << g for g in groups)


def redraw(b):
    b.call(0x8053D5A, 0)
    b.settle(6)
    b.poll(0)


def visible(b):
    return b.read(Q, 4)


def params(b, i):
    return tuple(b.u.mem_read(W + 3 * i, 3))


def parity(r):
    # Same list with one letter and one numeric group. Enter through the two
    # respective gestures, then use the real + button for every focal step.
    frames = {}
    errors = []
    for mode, name in [(0, "Gr"), (2, "Multi")]:
        b = launch(r, mode)
        select(b, [1, 16])
        b.drag(310, 106, 152, 106)
        assert b.read(W + 69 if mode else 0x1000FDA3) == (2 if mode else 1)
        b.tap(150, 68)
        for z, mm in enumerate(["Auto", 24, 28, 35, 50, 70, 80, 105, 135, 200]):
            if z:
                b.tap(291, 65)
            b.capture(name + "Zoom" + str(mm))
            assert b.read(0x1000FD80) == z, (r, mode, z, b.read(0x1000FD80))
            pixels = memoryview(b.frame).cast("H")
            body = bytes(b.frame[30 * 320 * 2 :])
            colors = [pixels[y * 320 + 26] for y in (82, 153)]
            if colors != [0xF800, 0xFDCF]:
                errors.append((name, z, "colors", colors))
            if z:
                # The unit must contain two 26px advances in the text band only.
                x = 184 if z >= 7 else 174
                counts = [
                    sum(
                        pixels[y * 320 + i] == 65535
                        for i in range(x + j, x + j + 26)
                        for y in range(52, 82)
                    )
                    for j in (0, 26)
                ]
                if min(counts) < 20 or any(
                    pixels[y * 320 + i] == 65535
                    for i in range(x, x + 52)
                    for y in range(82, 101)
                ):
                    errors.append((name, z, "unit", counts))
            if mode:
                different = sum(
                    a != b
                    for a, b in zip(
                        memoryview(frames[z]).cast("H"), memoryview(body).cast("H")
                    )
                )
                print(
                    "PIXELS",
                    r,
                    mm,
                    "difference",
                    different,
                    "of",
                    len(body) // 2,
                    "badges",
                    list(map(hex, colors)),
                )
                if different:
                    errors.append((name, z, "different", different))
            else:
                frames[z] = body
        b.tap(290, 138)
        b.capture(name + "ZoomBoth")
        assert b.read(0x1000FD8F) == 1
        if not mode:
            both = bytes(b.frame[30 * 320 * 2 :])
        elif both != bytes(b.frame[30 * 320 * 2 :]):
            errors.append("second row")
        b.tap(22, 65)
        assert b.read(Q + 8)
        b.tap(20, 149)
        assert not b.read(Q + 8)
        if mode:
            press(b)
            assert b.read(W + 53) == 0
            b.poll(1)
            assert b.read(W + 52) == 1
            press(b)
            assert b.read(W + 53) == 4
            b.poll(1)
            assert b.read(0x1000FD80) == 8
            b.drag(122, 134, 257, 134)
            assert b.read(0x1000FD8F) == 9
            b.tap(22, 65)
            pick(b, 1)
            b.tap(180, 149)
            assert visible(b) == mask(16)
            b.capture("zoomOnly9")
            assert b.read(W + 52) == 16 and b.read(W + 69) == 2
            b.tap(195, 16)
            assert not b.read(W + 69) and b.read(W + 52) == 16
            toggle_power(b)
            assert not params(b, 16)[0] & 128
            b.frames.clear()
            b.call(0x8027230)
            assert (169, 9, 178, 200) in b.frames, b.frames
    assert not errors, errors
    print(
        "PASS",
        r,
        "Gr and Multi pixel parity, AUTO + 9 focal lengths, both rows, mm, badges, SET, dial, drag and quick",
    )


def palette(r):
    # Use real input to walk past each letter and number. Confirm the OEM color
    # appears even when the selected group is switched OFF in Multi.
    b = launch(r, 2)
    b.tap(272, 54)
    assert b.read(W + 69) == 2
    colors = [
        0xF800,
        0x07E0,
        0x001F,
        0x07FF,
        0xF81F,
        0xFFE0,
        0xFB20,
        0x060E,
        0x801F,
        0xF80E,
        0xDDBF,
        0x07F9,
        0x04DF,
        0xCFF5,
        0xFC10,
        0xFDCF,
    ]
    for i, color in enumerate(colors, 1):
        if i > 1:
            b.poll(1)
        assert b.read(W + 52) == i
        b.capture("mark" + "MABCDEF0123456789"[i])
        pixels = memoryview(b.frame).cast("H")
        y = 30 if b.read(W + 71) == i else 101
        assert pixels[(y + 52) * 320 + 26] == color, (
            i,
            hex(color),
            hex(pixels[(y + 52) * 320 + 26]),
        )
        assert any(
            pixels[dy * 320 + x] == 0xCE59
            for dy in range(y + 19, y + 45)
            for x in range(8, 43)
        ), ("missing glyph", i)
    b.poll(1)
    assert b.read(W + 52) == 1
    b.tap(205, 14)
    b.tap(268, 51)
    b.drag(22, 132, 22, 95)
    assert b.read(W + 52) == 2
    print("PASS", r, "all 16 remote badge colors and glyphs, dial wrap, vertical drag")


def run(r):
    b = launch(r, 2)
    b.set(0x20000115, 1)
    b.set(0x1000FDA2, 70)
    b.capture("multi")
    b.poll(-1)
    assert b.read(W + 52) == 2
    press(b)
    assert b.read(W + 53) == 1
    toggle_power(b)
    assert params(b, 2)[0] == 20
    b.drag(265, 150, 69, 150)
    show(b, "low")
    assert params(b, 2)[0] == 100 and b.read(W + 52) == 2
    b.tap(292, 102)
    show(b, "third")
    assert params(b, 2)[0] == 97
    toggle_power(b)
    show(b, "off")
    assert params(b, 2)[0] == 225
    toggle_power(b)
    assert params(b, 2)[0] == 97
    for f in [2, 3, 0]:
        press(b)
        assert b.read(W + 53) == f
    b.tap(118, 55)
    assert b.read(W + 69) == 1
    b.drag(104, 128, 104, 92)
    b.drag(218, 127, 218, 58)
    show(b, "times")
    assert params(b, 2)[1] > 1 and params(b, 2)[2] > 1
    b.tap(284, 20)
    assert not b.read(W + 69)
    b.u.mem_write(W + 9, bytes([90, 9, 10]))
    select(b, [1, 2, 5, 16])
    show(b, "apply")
    assert visible(b) == mask(1, 2, 5, 16) and params(b, 3) == (218, 9, 10)
    b.poll(-1)
    show(b, "skip")
    assert b.read(W + 52) == 5
    b.drag(308, 109, 143, 109)
    show(b, "zoom")
    assert b.read(W + 69) == 2
    b.tap(291, 69)
    assert b.read(0x1000FD84) == 1
    b.capture("zoom24")
    b.tap(25, 70)
    assert b.read(Q + 8)
    pick(b, 17)
    b.tap(25, 145)
    assert visible(b) == mask(1, 2, 5, 16) and not b.read(Q + 8)
    b.tap(200, 14)
    assert not b.read(W + 69)
    b.tap(263, 55)
    assert b.read(W + 69) == 2
    b.drag(12, 71, 145, 71)
    assert not b.read(W + 69)
    b.frames.clear()
    b.call(0x8027230)
    print("RADIO", b.frames[:25])
    power = {(f[1] + 6) % 16 + 1: f[3] for f in b.frames if f[2] == 189}
    assert (
        len(power) == 16
        and power[2] == 97
        and all(power[g] == 255 for g in power if visible(b) >> g & 1)
    )
    snapshot = bytes(b.u.mem_read(W, 51))
    assert not act(b, "save", 0, 3)
    assert not act(b, "save", 1, 1)
    sec = sector(b)
    drawer(b, 162)
    b.capture("drawerR2")
    b.tap(226, 40)
    b.capture("link")
    b.tap(122, 151)
    b.capture("value")
    assert b.read(W + 73) == 1
    b.tap(63, 150)
    assert params(b, 2)[0] == 100
    b.tap(35, 16)
    assert bytes(b.u.mem_read(W, 51)) == snapshot
    b.tap(155, 18)
    pick(b, 2)
    b.tap(107, 149)
    b.tap(245, 53)
    b.tap(62, 150)
    assert params(b, 2)[0] == 100 and params(b, 1)[0] == snapshot[3]
    b.tap(269, 106)
    b.tap(155, 18)
    b.tap(284, 105)
    assert params(b, 2)[0] == 100
    b.tap(70, 120)
    b.capture("preset")
    b.summary()
    b = launch(r, 0, sec)
    for i in [1, 0]:
        assert not act(b, "apply", i)
        redraw(b)
        show(b, "restored")
        assert (
            visible(b) == mask(1, 2, 5, 16) and bytes(b.u.mem_read(W, 51)) == snapshot
        )
    assert b.read(0x1000FD84) == 1
    b.summary()
    print(
        "PASS",
        r,
        "Multi, dial, SET, power, single tap, count/Hz, zoom, quick, RF, link, cold presets",
    )


def gr(r):
    b = launch(r, 0)
    b.capture("gr")
    select(b, [1, 3, 16])
    assert visible(b) == mask(1, 3, 16)
    b.capture("filtered")
    rows = b.rows()
    for d in [-1, -1, 1, 1]:
        b.poll(d)
        focus = b.call(0x804854C, b.group)
        ys = [
            struct.unpack("<h", b.u.mem_read(rows[j] + 22, 2))[0] for j in [1, 2, 3, 16]
        ]
        print("FOCUS", rows.index(focus), ys)
        assert rows.index(focus) in [1, 3, 16] and ys[1] < -100
    b.capture("dialGr")
    b.drag(310, 110, 140, 100)
    b.capture("grZoom")
    assert b.read(0x1000FDA3) == 1
    b.tap(22, 78)
    assert b.read(Q + 8)
    b.capture("grQuick")
    b.tap(21, 147)
    b.drag(8, 83, 166, 83)
    b.settle(4)
    b.capture("grBack")
    assert b.read(0x1000FDA3) == 0
    b.tap(22, 70)
    pick(b, 17)
    b.tap(156, 150)
    b.capture("reopen")
    assert visible(b) == 0
    b.tap(22, 70)
    pick(b, 17)
    b.tap(156, 150)
    assert visible(b) == 0x1FFFF
    b.capture("allOff")
    press(b)
    assert b.read(Q + 8)
    pick(b, 17)
    b.tap(155, 151)
    assert not visible(b)
    b.frames.clear()
    b.call(0x8027230)
    print("GR RADIO", b.frames[:30])
    b.summary()
    print(
        "PASS",
        r,
        "Gr focus and filtering, quick from zoom, cancel, back, ALL, no groups",
    )


def slots(r):
    b = launch(r, 0)
    select(b, [1, 3, 16])
    fields = [1, 3, 2, 5, 7, 4, 6]
    for i, m in enumerate(fields):
        rc = act(b, "save", i, m)
        print("SAVE", r, i, m, rc)
        assert not rc
    b.tap(25, 74)
    pick(b, 5)
    b.tap(218, 145)
    assert visible(b) == mask(1, 3, 5, 16)
    for i in [0, 2, 4]:
        n = len(b.writes)
        assert not act(b, "save", i, fields[i])
        print("SAME SLOT", r, i, len(b.writes) - n)
    sec = sector(b)
    b = launch(r, 0, sec)
    for i, m in enumerate(fields):
        rc = act(b, "apply", i)
        expected = mask(1, 3, 5, 16) if i in (0, 2, 4) else mask(1, 3, 16)
        print("LOAD", r, i, m, rc, hex(visible(b)), hex(expected))
        assert not rc and visible(b) == expected
    redraw(b)
    b.capture("grRestore")
    print("PASS", r, "Gr seven field masks, visibility-only overwrite and cold restore")


def small(r):
    b = launch(r, 2, mount=1)
    b.capture("noM")
    select(b, [1, 16])
    assert visible(b) == (mask(1, 16) & ~1)
    b.poll(-1)
    assert b.read(W + 52) == 16
    b.poll(-1)
    assert b.read(W + 52) == 1
    print("PASS", r, "16-row mount, A to 9 and wrap")


def main():
    import traceback

    failed = []
    for r in (0, 1):
        for fn in [parity, palette, run, gr, slots, small]:
            try:
                fn(r)
            except Exception:
                failed.append((r, fn.__name__))
                traceback.print_exc()
    if failed:
        raise SystemExit(f"Failed cases {failed}")


if __name__ == "__main__":
    run_suite(__file__, main)
