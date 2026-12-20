"""Drive the packaged V100 firmware with native pointer and encoder samples."""
from suite_guard import run_suite

from pathlib import Path
import sys, json, hashlib, traceback

H = Path(__file__).resolve().parent
V = H.parent.parent / "V100/source/multi-layout02"
sys.path.insert(0, str(V))
from vsim import Board

cfg = json.loads((V / "mounts.json").read_text())
S = 0x1000FBC0


def last_groups(m):
    c = cfg[m]
    b = Board(m, (H / 'output/v100' / c['name']).read_bytes())
    folder = H / 'output/v100/screens' / m
    root = b.rd(b.ui + 0x68)

    def feed(x, y, state=1):
        b.call(c['tick'], 16)
        b.feed('touch', state, x, y)

    def gesture(points):
        for x, y in points:
            feed(x, y)
        feed(x, y, 0)
        b.settle()

    def shot(name):
        b.call(c['layout'], root)
        b.take(name, folder)
        return memoryview(b.frames[-1]).cast('H')

    shot('first-list')
    # Circular M <-> 9 roller: swipe down past M/A directly into 7/8/9, then align with wheel.
    target = 13 + c['shift']
    gesture([(198, 80), (198, 160), (198, 250), (198, 250)])
    for _ in range(30):
        feed(198, 250, 0)
    b.settle()
    assert b.u.mem_read(S + 73, 1)[0] >= 10, (m, b.u.mem_read(S + 73, 1)[0])
    for _ in range(24):
        if b.u.mem_read(S + 73, 1)[0] == target and b.u.mem_read(S + 80, 1)[0] == 0:
            break
        b.feed('wheel', diff=1)
    px = shot('last-list')
    assert b.u.mem_read(S + 73, 1)[0] == target and b.u.mem_read(S + 80, 1)[0] == 0
    for top in (42, 128, 214):
        assert sum(px[y*480+x] == 0x630c for y in range(top+10, top+56)
                   for x in range(6, 43)) > 45, (m, top)
    for enabled in (True, False, True):
        gesture([(190, 248)])
        assert bool(b.rd(S + 64) & 0x80000000) == enabled, m
    shot('last-on')
    gesture([(85, 332)])
    for _ in range(3):
        feed(0, 0, 0)
        b.call(b.refresh, b.timer)
    px = memoryview(b.frames[-1]).cast('H')
    assert px[250 * 480] == 65535, m
    gesture([(x, 245) for x in (90, 155, 215, 300)])
    px = shot('last-zoom-edit')
    assert b.u.mem_read(S + 63, 1)[0] > 0 and px[250 * 480] == 65535, m
    assert px[290 * 480 + 70] == 0xfd20, (m, hex(px[290*480+70]))  # Native Gr zoom bar
    print('PASS', m, '7/8/9 badges, direct OFF, native zoom focus and slider')


def run(m):
    c = cfg[m]
    out = H / "output/v100"
    path = out / c["name"]
    image = path.read_bytes()
    b = Board(m, image)
    u = b.u
    digest = hashlib.sha256(image).hexdigest()
    assert digest == json.loads(path.with_suffix(".json").read_text())["output"]
    folder = out / "screens" / m
    folder.mkdir(parents=True, exist_ok=True)
    root = b.rd(b.ui + 0x68)
    nav = json.loads((H / "zoom_mounts.json").read_text())[m]
    listing = b.rd(nav["gr_list"])
    count = b.rd(b.rd(listing + 8) + 4)
    assert count in (16, 17)
    print(m, digest, "rows", count)

    def feed(x, y, down=1, dt=16):
        b.call(c["tick"], dt)
        b.feed("touch", down, x, y)

    def tap(x, y):
        feed(x, y)
        feed(x, y, 0)
        if byte(75) == 3 and not u.mem_read(b.ui + 2, 1)[0]:
            b.layout_now()

    def drag(points):
        for x, y in points:
            feed(x, y)
        feed(x, y, 0)

    def row(i):
        return list(u.mem_read(S + 4 * i, 4))

    def byte(k):
        return u.mem_read(S + k, 1)[0]

    def shot(tag):
        root = b.rd(b.ui + (0x64 if byte(75) == 3 else 0x68))
        print(
            m,
            tag,
            "root",
            hex(b.rd(root + 16)),
            "sel top field page",
            list(u.mem_read(S + 72, 4)),
            "A",
            row(0),
            "B",
            row(1),
            flush=True,
        )
        b.call(c["layout"], root)
        b.call(dict(S=0x34D10, F=0x34CA0, C=0x34BC4, N=0x343F0, O=0x341A4)[m], root)
        b.take(tag, folder)
        pixels = memoryview(b.frames[-1]).cast("H")
        assert len(set(pixels[480 * 42 : 480 * 300])) > 8
        return pixels

    def zoom_state(on):
        assert ((b.rd(root + 16) & 0xFE000000) == 0x5A000000) == on
        assert (b.rd(listing + 28) & 1) == 0 and (
            b.rd(b.call(c["child"], root, 15) + 28) & 1
        ) == 1

    def sync():
        b.wire.clear()
        b.call(c["sync"], 0)
        w = b.wire
        a = [
            tuple(w[i + 2 : i + 5])
            for i in range(len(w) - 6)
            if w[i : i + 2] == b"\x7f\xa9" and w[i + 5 : i + 7] == b"\x35\x3b"
        ]
        print(m, "sync", a[:12])
        return a

    shift = c["shift"]
    y = 82 + 86 * shift
    assert count == 16 + shift
    pix = shot("first")
    assert len(set(pix[480 * 68 : 480 * 94])) > 8
    if shift:
        tap(24, 82)
        assert u.mem_read(c["power"], 1)[0] == 255
        tap(24, 82)
        assert u.mem_read(c["power"], 1)[0] == 20
    for yy in (y, y + 86):
        tap(24, yy)
        if not (b.rd(S + 64) >> 16 & 1 << (int(yy != y))):
            tap(24, yy)
    if not u.mem_read(0x2000005A, 1)[0]:
        tap(103, 20)
    assert u.mem_read(0x2000005A, 1)[0]

    def check_badges(pixels):
        for row_id in range(1 + shift):
            top = 42 + 86 * row_id
            assert (
                sum(
                    pixels[y * 480 + x] == 65535
                    for y in range(top + 10, top + 59)
                    for x in range(4, 45)
                )
                > 70
            ), (m, row_id)

    check_badges(shot("start"))
    assert b.rd(S + 64) >> 16 == 3
    for x in [249, 230, 211, 192]:
        feed(x, y + 86, 1, 85)
    feed(192, y + 86, 0)
    shot("slow")
    assert row(1)[0] == 33
    for x, dt in [
        (300, 16),
        (283, 90),
        (270, 95),
        (224, 24),
        (180, 20),
        (121, 20),
        (73, 20),
    ]:
        feed(x, y, 1, dt)
    feed(73, y, 0)
    pix = shot("low")
    assert row(0)[0] == 100 and pix[(y + 36) * 480 + 48] == 0xFD00
    tap(105, 20)
    assert not u.mem_read(0x2000005A, 1)[0]
    for x, dt in [
        (80, 16),
        (95, 90),
        (107, 95),
        (165, 20),
        (234, 20),
        (321, 20),
        (360, 20),
    ]:
        feed(x, y, 1, dt)
    assert row(0)[0] == 20
    feed(351, y, 1, 100)
    assert row(0)[0] == 21
    feed(351, y, 0)
    drag([(330, y), (241, y), (135, y), (60, y)])
    assert row(0)[0] == 100
    tap(105, 20)
    tap(428, y)
    assert byte(75) == 1
    drag([(360, 203), (360, 155)])
    drag([(115, 203), (115, 179)])
    pix = shot("frequency")
    assert row(0)[:3] == [100, 3, 5]
    assert pix[118 * 480 + 48] != 0xFD00
    tap(242, 330)
    assert byte(75) == 0
    shot("pair")
    trace = []
    for y in [253, 233, 216, 190, 179, 162, 145]:
        feed(233, y)
        if trace:
            b.take("slide" + str(y), folder)
        assert len(set(memoryview(b.frames[-1]).cast("H")[480 * 42 : 480 * 296])) > 8
        trace.append(byte(73) * 86 + byte(80))
    feed(233, 145, 0)
    assert (
        trace[0] == 0
        and all(a < b for a, b in zip(trace, trace[1:]))
        and trace[-1] >= 128
    ), trace
    b.settle()
    print(m, "scroll", trace)
    shot("settled")
    assert b.rd(root + 16) == 0, (m, hex(b.rd(root + 16)))
    # Return to top = 0, then verify circular wrap-around (M <-> 9) in both directions.
    for _ in range(8):
        if byte(73) == 0:
            break
        drag([(230, 120), (230, 180), (230, 230)])
        b.settle()
    assert byte(73) == 0, (m, byte(73))
    drag([(230, 65), (230, 164), (230, 268), (230, 332)])
    b.settle()
    assert byte(73) >= 10, (m, "circular wrap down failed", byte(73))
    for _ in range(12):
        if byte(73) == 0:
            break
        drag([(230, 220), (230, 200), (230, 180), (230, 160), (230, 160), (230, 160)])
        for _ in range(40):
            feed(230, 160, 0)
        b.settle()
    assert byte(73) == 0, (m, "circular wrap back to top failed", byte(73))
    assert b.rd(root + 16) == 0, (m, hex(b.rd(root + 16)))
    shot("top")
    tap(84, 328)
    shot("zoom")
    zoom_state(True)
    y = 164 if count == 17 else 81
    tap(399, y)
    for _ in range(3): b.call(b.refresh, b.timer)
    zoom_pixels = shot("zoomA")
    assert zoom_pixels[(118 + 86 * shift) * 480 + 70] == 0xfd20
    assert row(0)[3] == 1 and row(1)[3] == 0
    tap(417, y)
    assert row(0)[3] == 2
    drag([(16, 199), (48, 199), (85, 199), (131, 199), (194, 199)])
    b.settle()
    shot("back")
    zoom_state(False)
    assert byte(72) == 0  # A was edited, even when the edge drag crossed B.
    drag([(x, 100) for x in [465, 415, 350, 295, 203]])
    shot("zoomSwipe")
    zoom_state(True)
    tap(237, 330)
    zoom_state(True)
    tap(80, 330)
    zoom_state(False)
    a = sync()
    assert (
        all((10, k, v) in a for k, v in [(189, 100), (190, 3), (191, 5), (178, 28)])
        and (11, 189, 33) in a
    )
    original = bytes(u.mem_read(S, 64))

    def link():
        tap(332, 18)
        b.settle()
        feed(0, 0, 0)  # Open native tile 11 after the menu transition.
        b.layout_now()
        assert byte(75) == 3 and u.mem_read(b.ui + 7, 1)[0] == 5

    def close_link():
        nonlocal root
        tap(430, 200)
        feed(0, 0, 0)
        b.settle()
        feed(0, 0, 0)
        b.layout_now()
        root = b.rd(b.ui + 0x68)
        assert u.mem_read(b.ui + 7, 1)[0] == 1

    link()
    assert byte(75) == 3
    pick = shot("linkPick")
    for i in range(1 - shift, 3):
        assert any(
            pick[480 * y + x] == 65535
            for y in range(40, 68)
            for x in range(35 + 75 * i, 75 + 75 * i)
        )

    def selected():
        return b.rd(S + 104)

    def test_key(local):
        from strobe import replay_test
        b.wire.clear()
        replay_test(b, not local)
        assert b.wire.count(bytes.fromhex("7fd509353b")) == 1
        return {
            b.wire[i + 2]: b.wire[i + 4]
            for i in range(len(b.wire) - 6)
            if b.wire[i : i + 2] == b"\x7f\xa9" and b.wire[i + 3] == 189
        }

    # Gr-aligned LINK layout: j=17 (430,200) is Back, bottom-right (394,299) is Clear,
    # VALUE top-left (55,47) is Back->PICK, top-right (400,47) is Reset, Select (358,116), Apply (400,204).
    tap(55, 53)
    assert selected() == shift << 16
    if shift:
        powers = test_key(True)
        assert len(powers) == 16 and set(powers.values()) == {255}, powers
        tap(169, 295)
        tap(127, 295)
        assert (
            u.mem_read(c["power"], 1)[0] == 23 and bytes(u.mem_read(S, 64)) == original
        )
        tap(400, 47)
        assert u.mem_read(c["power"], 1)[0] == 20
        tap(55, 47)
        tap(394, 299)
        assert not selected()
    tap(130, 53)
    powers = test_key(False)
    assert powers[10] == 100 and powers[11] == 255, powers
    tap(394, 299)
    assert not selected()
    close_link()
    assert not byte(75) and (11, 189, 33) in sync()
    link()
    tap(169, 295)
    shot("linkValue")
    b.feed("wheel", diff=1)
    assert row(0)[0] == 97 and row(1)[0] == 30
    tap(400, 47)
    assert bytes(u.mem_read(S, 64)) == original
    tap(55, 47)
    tap(124, 52)
    tap(169, 295)
    tap(358, 116)
    tap(358, 295)
    assert row(0) == [97, 3, 5, 2] and row(1)[0] == 33
    tap(400, 204)
    tap(55, 47)
    close_link()
    assert not byte(75) and row(0) == [97, 3, 5, 2] and row(1)[0] == 33
    link()
    tap(169, 295)
    tap(212, 47)
    tap(95, 251)
    assert byte(74) == 3
    tap(358, 295)
    assert row(0)[2] == 6
    tap(400, 47)
    assert row(0) == [97, 3, 5, 2]
    tap(55, 47)
    close_link()
    assert not byte(75)
    b.nav(5)
    u.mem_write(c["ctrl"], b"\0")
    b.nav(1)
    root = b.rd(b.ui + 0x68)
    gr = shot("Gr")
    check_badges(gr)
    # Zoom leaves A focused. Select M first on mounts with a local row,
    # so the following badge tap changes mode on the focused first row.
    if shift and gr[82 * 480] != 65535:
        tap(24, 82)
        b.settle()
        assert shot("GrM")[82 * 480] in (65535, 0xfce1)

    def gr_power():
        return u.mem_read(c["ctrl"] + 13, 1)[0]

    if u.mem_read(0x2000005A, 1)[0]:
        tap(109, 19)
    tap(24, 82)
    b.settle()
    tap(82, 82)
    assert gr_power() == 1, gr_power()
    tap(109, 19)
    assert u.mem_read(0x2000005A, 1)[0] == 1
    tap(82, 82)
    assert gr_power() == 3, gr_power()
    for path, check in [
        ([365, 350, 340, 290, 220, 160, 110, 70], lambda v: v == 100),
        # R20 restored 1:1 native drag on Gr (no 2x owner=8 hijack), so dragging
        # 130->409 lowers power smoothly along the native bar instead of jumping to 0.
        ([130, 145, 160, 210, 270, 320, 380, 409], lambda v: 0 <= v < 80),
    ]:
        for j, x in enumerate(path):
            feed(x, 82, 1, 90 if j < 3 else 20)
            b.call(c["anim"], 0)
        feed(path[-1], 82, 0)
        b.settle()
        assert check(gr_power()), (path[-1], gr_power())
        tap(109, 19)
    tap(333, 19)
    b.settle()
    feed(0, 0, 0)
    b.settle()
    assert u.mem_read(b.ui + 7, 1)[0] == 5
    assert b.rd(b.rd(b.rd(b.ui + 0x8C) + 8) + 4) == 12
    b.take("GrLink", folder)
    print(
        "PASS", m, "relative drag, minimum, frequency, scroll, native zoom, RF and link"
    )


def main():
    failed = []
    for m in sys.argv[1:] or cfg:
        try:
            run(m)
            last_groups(m)
        except Exception:
            failed.append(m)
            traceback.print_exc()
    if failed:
        raise SystemExit(f"Failed cases {failed}")


if __name__ == "__main__":
    run_suite(__file__, main)
