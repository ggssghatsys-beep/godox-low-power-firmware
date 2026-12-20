"""Actual LVGL group, LCD and encoder input in Multi on the shoe and in RX."""
from suite_guard import run_suite
import struct
from testit import H, paths, board, press
from test_drawer import frame

OUT = H / 'output/phase2a'
OUT.mkdir(exist_ok=True)
POWER, COUNT, HZ = 0x1000ff34, 0x20000ae0, 0x20000ae2
FIELD, SLOT, CAP = 0x20000b1a, 0x20000b3b, 0x1000fda2


def local(model, rx, thirds):
    b = board(model, 0, 2, path=H / 'output/it' / paths[model])
    b.dir = OUT
    b.touch(0, 0, 2)
    slot = (2 if thirds else 1) if rx else 0
    cell = POWER + slot
    for a, v in [(0x20000828, 4 if rx else 0), (0x2000082a, 10), (SLOT, slot),
                 (POWER, 60), (cell, 70), (CAP, 100), (COUNT, 7), (HZ, 9),
                 (0x20000b44, 1), (0x20000115, thirds)]:
        b.set(a, v)
    if rx:
        b.scene(2)
    else:
        b.call(0x8053d5a, 0)
        b.settle(6)
    # Same post-CRT whitespace table as test_multi.local_controls.
    b.u.mem_write(0x20038000, bytes(int(i in b' \t\n\r\v\f') for i in range(256)))
    b.u.mem_write(b.read(0x800c7b8, 4) + 4, struct.pack('<I', 0x20038000))
    base = 0x20001ba8 if rx else 0x20001968
    objects = [b.get(base + i, 4) for i in (0, 36, 48)]
    name = f'{model}-rx{rx}-thirds{thirds}'
    def values():
        return [b.get(a) for a in (cell, COUNT, HZ)]

    def check(i, expected):
        assert values() == expected, (name, i, expected, values())
        assert not b.get(0x20000094, 4)
        assert b.get(FIELD) == (0, 4, 3)[i]
        assert b.call(0x804854c, b.group) == objects[i] and b.call(0x8048540, b.group) == 1
        assert not rx or b.get(POWER) == 60
        image = frame(b)
        for k, obj in enumerate(objects):
            assert b.read(obj + 32) & 14 == (14 if k == i else 0), (name, k, b.read(obj+32))
            x, y, r, d = struct.unpack('<4h', b.u.mem_read(obj + 20, 8))
            points = [((x+r)//2, y), ((x+r)//2, d), (x, (y+d)//2), (r, (y+d)//2)]
            for pt in points:
                assert (image.getpixel(pt) == (255,)*3) == (k == i), (name, i, k, pt)
        return image

    b.poll(0)
    start = [70, 7, 9]
    for turn in range(7):
        if turn:
            press(b)
        index = turn % 3
        img = check(index, start)
        if turn < 3:
            b.capture(f'{name}-field{index}')
            assert frame(b).tobytes() == img.tobytes(), (name, 'stale frame', turn)
        expected = start.copy()
        expected[index] += (3 if thirds else 1) if not index else -1
        b.poll(1)
        check(index, expected)
        b.poll(-1)
        check(index, start)
    print('PASS', name, '6 SET, +/-1, single focus and redraw')
    b.set(0x20000b86, 1)
    b.poll(1)
    press(b)
    assert values() == start and not b.get(FIELD)
    b.set(0x20000b86, 0)
    for power in (255, 70):
        b.u.mem_write(0x40020810, struct.pack('<I', 0x2002))
        for _ in range(3):
            b.poll(0)
        b.u.mem_write(0x40020810, struct.pack('<I', 0x7002))
        b.poll(0)
        check(0, [power, 7, 9])
        if power == 255:
            for i in (1, 2):
                press(b)
                b.poll(1)
                check(i, [255, 6, 9] if i == 1 else [255, 7, 8])
                b.poll(-1)
                check(i, [255, 7, 9])
            press(b)
            check(0, [255, 7, 9])
    for cap in (70, 80, 90, 100):
        b.set(CAP, cap)
        b.set(cell, 255)
        b.poll(1)
        check(0, [255, 7, 9])
        b.poll(-1)
        check(0, [cap, 7, 9])
        b.poll(1)
        check(0, [cap, 7, 9])
    b.set(cell, 20)
    b.poll(-1)
    check(0, [20, 2, 9])
    press(b)
    for power, hz, limit in ((20, 9, 2), (70, 9, 80), (70, 10, 70), (70, 100, 40)):
        b.set(cell, power)
        b.set(HZ, hz)
        b.set(COUNT, limit)
        b.poll(-1)
        check(1, [power, limit, hz])
    b.set(COUNT, 1)
    b.poll(1)
    check(1, [70, 1, 100])
    press(b)
    b.poll(-1)
    check(2, [70, 1, 100])
    b.set(HZ, 1)
    b.poll(1)
    check(2, [70, 1, 1])
    b.set(HZ, 9)
    b.set(COUNT, 80)
    b.poll(-1)
    check(2, [70, 70, 10])
    press(b)
    if rx:
        b.tap(28, 50)
        assert b.get(FIELD) == 255 and b.call(0x804854c, b.group) not in objects
        b.poll(1)
        assert values() == [70, 70, 10] and b.get(FIELD) == 255
        press(b)
        assert not b.get(FIELD) and b.call(0x804854c, b.group) == objects[0]
        # Change the live RX slot through the native group picker. The old
        # group index at 0x20000b18 may still lag behind on the first detent.
        if not thirds:
            b.set(POWER+2, 70)
            b.tap(28, 50)
            b.tap(61, 65)
            assert b.get(SLOT) == 2 and not b.get(FIELD)
            b.poll(1)
            assert list(b.u.mem_read(POWER, 3)) == [60, 70, 71]
    print('PASS', name, 'lock, hold, OFF, caps, count/Hz limits and modal routing')


def main():
    for r in (0, 1):
        for rx in (0, 1):
            for thirds in (0, 1):
                local(r, rx, thirds)


if __name__ == "__main__":
    run_suite(__file__, main)
