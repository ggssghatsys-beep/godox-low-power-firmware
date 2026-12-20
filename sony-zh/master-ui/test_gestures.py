"""Compare the same TX touch streams and MENU dispatch in Gr and Multi."""
from suite_guard import run_suite
from testit import H, W, Q, launch, drawer, toggle_power, press
from test_drawer import frame

OUT = H / 'output/phase2a'
OUT.mkdir(exist_ok=True)
PAGE, FLAGS, PANE = 0x1000fda3, 0x1000fda9, 0x1000f59c
UP = (144, 138, 144, 28)
EDGE = (311, 86, 165, 86)


def chinese(b, name, labels):
    img = frame(b)
    img.save(OUT / (name + '.png'))
    # Compare every foreground pixel, including dimmed All-Shoot. Trim only
    # blank margins and exclude the moving white focus frame.
    glyphs = {chr(int(k, 16)): bytes.fromhex(v) for k, v in
              (line.split(':') for line in (H / 'subset.hex').read_text().splitlines())}
    def normalize(points):
        x0, y0 = map(min, zip(*points))
        return {(x-x0, y-y0) for x, y in points}
    for text, x, y in labels:
        actual = {(i, j) for i in range(x+15, x+130) for j in range(y-20, y+20)
                  if img.getpixel((i, j))[0] > 50}
        expected = set()
        for k, ch in enumerate(text):
            bitmap = glyphs[ch]
            assert len(bitmap) == 113
            expected.update((30*k + i % 30, i // 30) for i in range(900)
                            if bitmap[i//8] & (128 >> (i % 8)))
        assert normalize(actual) == normalize(expected), (name, text, len(actual), len(expected))
        print('PASS', name, text, len(actual), 'ink pixels')


def run(model, mode):
    name = f'{model}-mode{mode}'
    def start():
        b = launch(model, mode)
        if mode:
            toggle_power(b)
        return b

    def selected():
        return b.read(W+74) == 4 if mode else b.read(0x1000fcda if model else PAGE) == 4

    def link():
        return b.read(W+73) != 0 if mode else b.read(PAGE) == 3

    def value():
        assert link()
        return b.read(PANE) if mode else b.read(FLAGS) & 1

    def state():
        return (b.call(0x804854c, b.group), b.read(Q, 4), bytes(b.u.mem_read(W, 54)) if mode else None)

    def menu():
        # Original push + BL + branch in the hardware MENU key path.
        b.call(0x8097c66 if model else 0x80ab422, raw=True)
        b.poll(0)
        b.settle(5)

    def restored():
        assert not link() and not selected() and not b.read(Q+8)
        if mode:
            assert state() == before, (name, route, state(), before)
            assert not b.read(W+76, 4) and not b.read(W+75) and not b.read(PANE)
            assert b.get(0x200009fa) == 3 and not b.get(0x20000db4), (name, route)
            assert not b.read(b.get(0x20001854, 4)+28) & 1

    b = start()
    b.tap(22, 78)
    assert b.read(Q+8) and not selected() and not link()
    b.tap(21, 147)
    b.drag(310, 83, 156, 83)
    assert b.read(W+69) == 2 if mode else b.read(PAGE) == 1
    print('PASS', name, 'badge, Zoom')
    for route in ('swipe', 'drawer', 'back') + (('edge',) if mode else ()):
        b = start()
        before = state()
        if route == 'drawer':
            drawer(b, 162)
            chinese(b, name+'-mid', [('联调', 165, 45), ('预设', 10, 126)])
            b.call(0x804f844, b.get(0x20000c88, 4), 400, 0)
            b.settle(4)
            chinese(b, name+'-bottom', [('群拍', 10, 71), ('步长', 10, 135)])
            b.tap(240, 70)
        else:
            b.drag(8, 82, 39, 82)
            assert not selected() and not link()
            b.drag(8, 82, 40, 82)
        assert selected() and not link(), (name, route)
        frame(b).save(OUT / (name+'-select.png'))
        b.tap(27, 23)
        if mode:
            assert b.read(W+76, 4) == 1
            b.frames.clear()
            b.call(b.sym['multi_rf'], 1, raw=True)
            power = {i:v for _,i,k,v in b.frames if k == 189}
            assert len(power) == 16 and set(power.values()) == {255}
            assert b.get(0x200009fa) == 1
            press(b)
            b.poll(-1)
            press(b)
            assert b.read(W+76, 4) == 2 and b.get(0x200009fa) == 2
            b.frames.clear()
            b.call(b.sym['multi_rf'], 1, raw=True)
            assert [i for _,i,k,v in b.frames if k == 189 and v != 255] == [10]
            b.drag(*UP)
            assert selected() and not link() and not b.read(PANE)
        if route == 'back':
            b.tap(283, 106)
        elif route == 'edge':
            b.drag(*EDGE)
        else:
            menu()
        restored()
        print('PASS', name, 'select', route)

    for route in ('up', 'back', 'menu', 'edge', 'value-menu', 'value-edge', 'value-back'):
        b = start()
        before = state()
        drawer(b, 162)
        b.tap(223, 40)
        assert link() and not selected() and not value()
        b.tap(27, 23)
        if mode:
            assert b.read(W+76, 4) == 1
        if route == 'up':
            # Reject a diagonal which crosses 10 px horizontally first.
            b.touch(100, 110, 1)
            b.touch(110, 101, 1)
            b.touch(110, 40, 1)
            b.touch(110, 40, 2)
            b.settle(5)
            assert not value()
            frame(b).save(OUT / (name+'-pick.png'))
            b.drag(144, 138, 144, 103)
            assert not value()
            b.touch(144, 138, 1)
            b.touch(144, 102, 1)
            b.touch(144, 102, 2)
            # A second press during animation must not activate Back.
            b.touch(284, 19, 1)
            b.touch(284, 19, 2)
            b.settle(6)
            assert value()
            b.drag(144, 28, 144, 138)
            assert not value()
        if route.startswith('value') or route == 'up':
            b.drag(*UP)
            assert value()
            if mode:
                b.tap(60, 150)
                assert b.read(W) > 20
        if route == 'up':
            frame(b).save(OUT / (name+'-value.png'))
            b.touch(144, 138, 1)
            b.touch(144, 60, 1)
            b.settle(1)
            if mode:
                assert b.read(b.get(0x20001854, 4)+28) & 1
            frame(b).save(OUT / (name+'-reveal.png'))
            b.touch(144, 103, 1)
            b.touch(144, 103, 2)
            b.settle(6)
            assert value()
            b.drag(144, 138, 144, 102)
        elif route.endswith('menu'):
            menu()
        elif route.endswith('edge'):
            b.drag(*EDGE)
        elif route == 'back':
            b.tap(285, 106)
        else:
            b.tap(284, 19)
        b.settle(5)
        restored()
        if not mode:
            assert b.get(0x20000db4) == int(route.endswith('back'))
        print('PASS', name, 'link', route, 'drawer after exit', b.get(0x20000db4))
    if mode:
        # Re-enter on a different group and focus, with a hidden group.
        from testit import select
        select(b, [0, 1, 5, 16])
        b.poll(-1)
        b.settle(3)
        assert b.read(W+52) == 5 and not b.read(W+53)
        before = state()
        for _ in range(2):
            drawer(b, 162)
            b.tap(223, 40)
            assert link()
            b.tap(27, 23)
            menu()
            restored()
        b.set(0x20000b86, 1)
        b.drag(8, 82, 166, 82)
        assert not selected() and not link()
        print('PASS', name, 'repeat, hidden groups, focus and lock')


def thresholds(model, mode):
    b = launch(model, mode)
    def active():
        return b.read(W+73) if mode else b.read(PAGE) == 3
    for delay, expect in ((181, True), (180, False)):
        drawer(b, 162)
        b.tap(223, 40)
        assert active()
        # 9 px drift still taps the pane button, 10 px horizontal cancels.
        for dx in (10, 9):
            b.touch(123, 150, 1)
            b.touch(123+dx, 150, 1)
            b.touch(123+dx, 150, 2)
            b.settle(5)
            pane = b.read(PANE) if mode else b.read(FLAGS) & 1
            assert pane == (dx == 9), (model, mode, dx, pane)
        b.touch(311, 86, 1)
        # LCD.touch advances the native tick by 20 ms on each sample.
        b.call(0x8053410, delay-20)
        b.touch(285, 86, 1)
        b.touch(285, 86, 2)
        b.settle(6)
        assert bool(active()) == expect, (model, mode, delay, active())
        if expect:
            b.drag(*EDGE)
        assert not active()
    print('PASS', model, mode, '9/10 px tap and 180/181 ms right edge')


def main():
    for r in (0, 1):
        for m in (0, 2):
            run(r, m)
            thresholds(r, m)


if __name__ == "__main__":
    run_suite(__file__, main)
