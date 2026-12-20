"""Full seven-image Unicorn matrix. Pass 0, 1 or mount letters for a focused replay."""
from suite_guard import run_suite
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
from testit import H, Q, W, UC_HOOK_MEM_WRITE, act, board, drawer, launch, paths, pick, sector, select
from test_drawer import frame
from test_gestures import chinese, PANE, EDGE, UP
from testv import Board, S, cfg
from test_v100_selection import MENU, packets
from test_v100_ltdc import INVALID
from vsim import swipe
import test_phase4a
import test_local_focus
import test_link
import test_continuation
import testrx


def it_pick(r):
    b = launch(r, 2)
    b.set(0x1000ff84, 165)  # shoot_all10
    # C is live but never owned. Drain between *every* selection change.
    rows = bytes([60, 3, 5, 70, 4, 6, 80, 2, 7])
    b.u.mem_write(W+3, rows)
    b.drag(8, 82, 100, 82)
    assert b.read(W+74) == 4
    a = [(169, 10, 177, 2), (169, 10, 189, 60), (169, 10, 190, 3), (169, 10, 191, 5)]
    second = [(169, 11, 177, 2), (169, 11, 189, 70), (169, 11, 190, 4), (169, 11, 191, 6)]
    off = [(169, 10, 177, 2), (169, 10, 189, 255)]
    for key, mask, dirty, owned, expected in (
        (1, 2, 1, 1, a), (2, 6, 3, 3, a+second), (1, 4, 3, 3, off+second),
        (2, 0, 1, 3, a), (2, 4, 3, 3, off+second), (None, 0, 1, 0, a),
    ):
        b.frames.clear()
        if key is None:
            b.tap(283, 106)
        else:
            pick(b, key)
        assert b.read(W+76, 4) == mask and b.read(W+64, 2) == dirty
        assert b.read(W+66, 2) == owned
        b.call(b.sym['multi_rf'], 1, raw=True)
        assert b.frames == expected and not b.read(W+64, 2), (r, key, b.frames)
        assert b.u.mem_read(W+3, len(rows)) == rows
    assert not b.read(W+74)
    print('PASS', r, 'group A, AB, B, empty, B, back, exact OFF and restore with C untouched')


def it_masked(r, reenter):
    b = launch(r, 2)
    b.set(0x20000115, 0)  # THIRDS off on both models for exact one-tenth wire values.
    b.set(0x1000ff84, 165)
    b.u.mem_write(W+3, bytes([60, 3, 5, 70, 4, 6, 80, 2, 7]))

    def drain(expected):
        b.frames.clear()
        b.call(b.sym['multi_rf'], 0, raw=True)
        assert [(addr, value) for _, addr, cmd, value in b.frames if cmd == 189] == expected, b.frames
        assert not b.read(W+64, 2)

    drawer(b, 162)
    for xy in ((223, 40), (78, 24), (80, 150), (60, 57), (270, 150), (265, 101)):
        b.tap(*xy)  # LINK, A, VALUE, ALL, +, Apply
    assert b.read(W+76, 4) == 2 and b.read(W+66, 2) == 1
    values = list(b.u.mem_read(W+3, 9)[::3])
    assert values == [59, 69, 79], (r, values)
    drain([(10, 59), (11, 255), (12, 255)])
    b.drag(*EDGE)
    assert not b.read(W+73)
    assert b.read(Q+12, 2) == b.read(W+64, 2) == 6
    if reenter:
        # Re-mask B/C before the first restore gets any radio time.
        b.drag(8, 82, 100, 82)
        pick(b, 1)
        drain([(10, 59), (11, 255), (12, 255)])
        b.tap(283, 106)
    else:
        # Pause TX after the first restored power byte, before count and Hz.
        # Same packet write as testit.launch and busy bit as wheel.h tx10().
        busy = 0x200000a5
        def pause(cpu, access, addr, size, value, data):
            if value == 69:
                b.set(busy, b.read(busy) | 128)
        hook = b.u.hook_add(UC_HOOK_MEM_WRITE, pause, begin=0x20000866, end=0x20000866)
        b.frames.clear()
        b.call(b.sym['multi_rf'], 0, raw=True)
        b.u.hook_del(hook)
        assert b.frames == [(169, 11, 177, 2), (169, 11, 189, 69)]
        assert b.read(Q+12, 2) == b.read(W+64, 2) == 6
        b.set(busy, b.read(busy) & 127)
    drain([(11, 69), (12, 79)])
    assert not b.read(Q+12, 2)
    assert [(a, k, v) for _, a, k, v in b.frames] == [
        (a, k, v) for a, row in ((11, (69, 4, 6)), (12, (79, 2, 7)))
        for k, v in zip((177, 189, 190, 191), (2, *row))]
    drain([])
    print('PASS', r, 'masked ALL Apply restores B/C after', 'fast re-entry' if reenter else 'exit')


def it_preset_rf(r):
    b = launch(r, 2)
    b.set(0x1000ff84, 165)
    b.u.mem_write(W+3, bytes([60, 3, 5, 70, 4, 6]))
    assert not act(b, 'save', 0, 3)

    def check(op, bits):
        b.frames.clear()
        assert not act(b, op, 0)
        assert b.read(W+64, 2) == bits, (op, b.read(W+64, 2), bits)
        b.call(b.sym['multi_rf'], 1, raw=True)
        assert not b.read(W+64, 2)
        assert {a for _, a, _, _ in b.frames} == {10+i for i in range(2) if bits >> i & 1}, b.frames

    check('apply', 0)
    b.set(W+4, 2)  # A count only
    check('apply', 1)
    b.set(W+64, 1)  # Do not lose an unrelated pending A edit on a no-op restore.
    check('apply', 1)
    b.set(0x1000fda0, 2)  # B managed AUTO only
    check('apply', 2)
    check('clear', 3)
    assert [v for _, _, k, v in b.frames if k == 189] == [255, 255]
    check('clear', 0)
    check('apply', 3)
    check('apply', 0)
    b.set(0x1000ff84, 0)
    for op in ('apply', 'clear'):
        b.frames.clear()
        assert not act(b, op, 0) and b.read(W+64, 2) == 65535
        b.call(b.sym['multi_rf'], 0, raw=True)
        assert len({a for _, a, k, _ in b.frames if k == 189}) == 16
    print('PASS', r, 'group preset no-op, count, zoom ownership, repeat clear and solo full sync')


# Native delete entries in the pinned applications. Ordinary Test7's fourth
# preset jump (B.W 0x80948fe) and R's slot action BL at 0x809ace0 both
# commit a tombstone via the stock journal writer with r1 = r2 = 0.
DELETE_SLOT = (0x809400c, 0x80aa514)


def it_presets(r):
    b = launch(r, 2)
    select(b, [1, 16])
    b.drag(310, 106, 152, 106)
    assert b.read(W+69) == 2
    b.tap(150, 68)
    b.tap(291, 65)
    b.drag(12, 71, 145, 71)
    assert b.read(0x1000fd80) == 1 and not b.read(W+69)
    before = bytes(b.u.mem_read(W, 51))
    assert act(b, 'save', 0, 3) == 0 and b.writes
    b = launch(r, 0, sector(b))
    assert b.get(0x20000af9) & 3 == 0 and act(b, 'apply', 0) == 0
    assert b.get(0x20000af9) & 3 == 2 and b.u.mem_read(W, 51) == before
    # slots.h and rslots.h store the zoom nibbles in distinct record layouts.
    addr = 0x1000fde0 + (27 if r else 25)
    original = b.read(addr)
    for shift in (0, 4):
        # Seed two distinct managed zoom values through the real restore path.
        b.set(addr, 0x21)
        assert not act(b, 'apply', 0)
        for nibble in range(10, 16):
            managed = b.read(0x1000fda0, 2)
            bit = 1 << (shift // 4)
            assert managed & 3 == 3 and b.read(0x1000fd80, 2) == 0x0201
            b.set(addr, (0x21 & ~(15 << shift)) | nibble << shift)
            assert act(b, 'apply', 0) == int(nibble != 15)
            assert b.u.mem_read(W, 51) == before
            if nibble == 15:
                assert b.read(0x1000fda0, 2) == managed & ~bit
                assert b.read(0x1000fd80, 2) == (1 if shift else 0x0200)
    b.set(addr, original)
    assert not act(b, 'clear')
    assert all(v & 128 for v in b.u.mem_read(W, 51)[::3]) and not b.read(0x1000fda0, 2)
    assert not act(b, 'apply', 0) and b.u.mem_read(W, 51) == before
    assert b.call(DELETE_SLOT[r], 0, raw=True) == 0 and b.writes
    b = launch(r, 2, sector(b))
    assert not b.read(0x1000fdc6) & 1 and act(b, 'apply', 0) == 1
    print('PASS', r, 'Zoom, cold Gr to Multi, both invalid/unsaved nibbles, clear, reload and cold erase')


def it_drawers(r):
    images = []
    for lang in (0, 1):
        b = board(r, 1, 2, lang=lang, path=H/'output/it'/paths[r])
        drawer(b, 162)
        assert b.get(0x20000db4)
        if not lang:
            chinese(b, f'matrix-{r}-mid', [('联调', 165, 45), ('预设', 10, 126)])
            b.call(0x804f844, b.get(0x20000c88, 4), 400, 0)
            b.settle(4)
            chinese(b, f'matrix-{r}-bottom', [('群拍', 10, 71), ('步长', 10, 135)])
            b.call(0x804f844, b.get(0x20000c88, 4), 162, 0)
            b.settle(4)
        card = frame(b).crop((180, 25, 295, 65))
        assert card.histogram()[255] > 50
        images.append(card.tobytes())
        b.tap(223, 40)
        assert b.read(W+73) and not b.read(PANE)
        b.drag(*UP)
        assert b.read(PANE) == 1
        if lang:
            b.drag(*EDGE)
        else:
            # Installed hardware MENU path, as in test_gestures.run.
            b.call(0x8097c66 if r else 0x80ab422, raw=True)
            b.poll(0)
        b.settle(5)
        assert not b.read(W+73) and not b.get(0x20000db4)
    assert images[0] != images[1]
    print('PASS', r, 'CN/EN drawer, Link up, right edge and MENU')


def v_board(m):
    b = Board(m, (H/'output/v100'/cfg[m]['name']).read_bytes())
    b.call(b.refresh, b.timer)
    b.u.mem_write(S+66, b'\x03\0')
    b.u.mem_write(S, bytes([60, 5, 8, 1])*2)
    return b


def v_set(m):
    b = v_board(m)
    y = 82 + 86*b.cfg['shift']
    b.u.mem_write(0x2000005a, b'\0')  # THIRD off, nine pixels per detent

    def sample(dt, state, x=None):
        b.call(b.cfg['tick'], dt)
        if x is None:
            b.feed('wheel', state)
        else:
            b.feed('touch', state, x, y)

    # Travel.key_tick follows the 108-byte panel and aligned travel fields.
    sample(65536, 1)
    start = b.rd(S+120)
    assert start > 65535
    sample(10, 1, 150)
    sample(101, 1, 166)
    assert b.rd(S+92) >> 16 == 7 and b.u.mem_read(S, 1) == b'\x3b'
    sample(20, 1)
    assert b.rd(S+120) == start and b.rd(S+82) & 255 == 1
    sample(110, 1, 168)
    assert b.rd(S+92) >> 16 == 0 and b.u.mem_read(S, 1) == b'\x3a'
    sample(1, 0, 168)
    sample(1, 0)
    assert b.rd(S+74) & 65535 == 0
    # Reverse input order. Pressing SET must preserve a partially moved slider.
    sample(1, 1, 120)
    sample(101, 1, 133)
    remainder = b.rd(S+92)
    sample(1, 1)
    assert remainder >> 16 == 4 and b.rd(S+92) == remainder
    for dt in (65537, 100):
        sample(dt, 1)
        assert b.rd(S+74) & 65535 == 0x102 and b.rd(S+82) & 255 == 2
        assert b.rd(S+92) == remainder
    snapshot = b.u.mem_read(S, 64)
    for state, x in ((1, 205), (1, 245), (0, 280)):
        sample(16, state, x)
        assert b.u.mem_read(S, 64) == snapshot and b.rd(S+74) & 65535 == 0x102

    sample(1, 0)
    assert b.rd(S+74) & 65535 == 0x102 and not b.rd(S+82) & 255
    # The first fresh contact must work. Short SET leaves PAIR during a vertical drag.
    b.feed('touch', 1, 130, 160)
    b.feed('touch', 1, 130, 124)
    assert b.u.mem_read(S, 64) != snapshot
    snapshot = b.u.mem_read(S, 64)
    sample(1, 1)
    sample(16, 0)
    for state, y2 in ((1, 190), (1, 230), (0, 270)):
        b.feed('touch', state, 130, y2)
        assert b.u.mem_read(S, 64) == snapshot and not b.rd(S+74) & 65535
    print('PASS', m, 'SET cancels held power and parameter drags through release')
    print('PASS', m, 'SET short and >65536 ms hold concurrent with slider, exact remainder')


def v_link(m):
    b = v_board(m)
    u, c = b.u, b.cfg
    pane = S + 108 + 76  # Panel + LinkEdits.pane
    rows = bytes(u.mem_read(S, 8))
    u.mem_write(0x1000ffe4, b'NOSA')  # shoot_all, shared channel
    b.wire.clear()

    def tap(x, y):
        for state in (1, 0):
            b.call(c['tick'], 16)
            b.feed('touch', state, x, y)
        b.layout_now()

    def enter(first=False):
        tap(330, 18)
        b.settle()
        b.feed('touch')
        b.layout_now()
        assert b.rd(S+75) & 255 == 3
        owned = 0 if first else 3
        for x, mask in ((130, 1), (205, 3), (130, 2), (130, 3), (205, 1)):
            owned |= mask
            tap(x, 53)
            assert b.rd(S+104) == mask and b.rd(S+102) & 65535 == owned
            b.wire.clear()
            b.call(c['sync'], 0)
            stream = packets(bytes(b.wire))
            assert all(p[0] == 169 and p[1] in (10, 11) for p in stream)
            assert [(p[1], p[3]) for p in stream if p[2] == 189] == [
                (10+i, 60 if mask & (1 << i) else 255) for i in range(2)
                if owned & (1 << i)
            ], (m, mask, stream)
        tap(165, 295)
        assert b.rd(pane) & 255 == 1

    def restored():
        b.feed('touch')
        b.settle()
        assert not b.rd(S+75) & 255 and b.rd(b.ui+7) & 255 == 1
        assert not b.rd(S+104) and u.mem_read(S, 8) == rows

    enter(first=True)
    for x in (447, 448, 452, 459):
        for y, field in ((100, 2), (237, 4)):
            tap(210, 47)
            assert b.rd(pane) & 255 == 2
            tap(x, y)
            assert b.rd(pane) & 255 == 1 and b.rd(S+74) & 65535 == 0x300+field
            assert u.mem_read(S, 8) == rows and b.rd(S+104) == 1
            b.feed('wheel', diff=1)
            expected = bytearray(rows)
            expected[field-1] += 1
            assert u.mem_read(S, 8) == expected, (m, x, y, u.mem_read(S, 8))
            b.feed('wheel', diff=-1)
            assert u.mem_read(S, 8) == rows
    tap(210, 47)
    for far in ((380, 100), (452, 118), (434, 100)):
        swipe(b, [(452, 100), far, (452, 100)])
        assert b.rd(pane) & 255 == 2 and b.rd(S+74) & 65535 == 0x304
    # The internal PARAM cancellation cases start from a clean main page.
    # The preceding fold-back swipes intentionally leave the editor open.
    b.nav(1)
    restored()
    # An internal PARAM press that reaches the native 18 px limit must stay
    # cancelled when the release sample folds back. Repeat the same check in
    # VALUE where the horizontal editor shares the owner state.
    for y in (100, 237):
        enter()
        tap(210, 47)
        b.feed('touch', 1, 200, y)
        b.feed('touch', 1, 218, y)
        b.feed('touch', 0, 200, y)
        assert b.rd(pane) & 255 == 2, (m, y, b.rd(pane))
        tap(200, y)
        assert b.rd(pane) & 255 == 1
        b.feed('touch', 1, 200, y)
        b.feed('touch', 1, 218, y)
        b.feed('touch', 0, 200, y)
        assert b.rd(pane) & 255 == 1, (m, y, b.rd(pane))
        b.nav(1)
        restored()
    print('PASS', m, 'LINK edge bounce, internal 18 px cancel and exact tap tolerance')
    for x in (447, 448, 452, 459):
        enter()
        tap(210, 47)
        swipe(b, [(x, 100), (320, 100), (240, 100)])
        if x == 447:
            assert b.rd(pane) & 255 == 2 and b.rd(S+75) & 255 == 3
            b.nav(1)
            restored()
        else:
            restored()
    for how in ('menu', 'back'):
        enter()
        if how == 'menu':
            b.call(MENU[m])
        else:
            tap(55, 47)
            tap(430, 200)
        restored()
    print('PASS', m, 'LINK right-column taps vs swipes, linked wheel, deselect, back, MENU')


def v_modes(m):
    b = v_board(m)
    u, c = b.u, b.cfg
    # Two quick taps toggle OFF/on. Moving 20 px on the badge cancels a
    # tap without reaching the 28 px entry threshold for the left swipe.
    y = 82 + 86*c['shift']
    for x, release, live in ((200, 200, 2), (200, 200, 3), (24, 44, 3)):
        for down, pos in ((1, x), (0, release)):
            b.call(c['tick'], 22)
            b.feed('touch', down, pos, y)
        assert b.rd(S+66) & 65535 == live and b.rd(b.ui+7) & 255 == 1
    for pos, zoom, active in (((70, 332), 1, True), ((444, y), 2, True),
                              ((92, y), 1, True), ((70, 332), 1, False)):
        swipe(b, [pos])
        root = b.rd(b.ui+0x68)
        assert ((b.rd(root+16) & 0xfe000000) == 0x5a000000) == active
        assert u.mem_read(S+3, 1)[0] == zoom
    swipe(b, [(x, 165) for x in (3, 30, 80, 160, 220)])
    assert b.rd(b.ui+7) & 255 == 5
    swipe(b, [(390, 297)])
    assert b.rd(S+75) & 255 == 4
    swipe(b, [(439, 22)])
    b.feed('touch')
    b.settle()
    assert b.rd(b.ui+7) & 255 == 1 and not b.rd(S+75) & 255
    # Reconstruct the same native menu for each language. CN must be stable
    # across a round trip through EN, with no mode changes between captures.
    def topbar_link(frame):
        px = memoryview(frame).cast('H')
        return b''.join(px[yy * 480 + 290:yy * 480 + 374].tobytes() for yy in range(5, 35))
    menu, topbar = [], []
    for lang, mode in ((0, None), (1, None), (0, 0), (1, 2)):
        b.nav(5)
        u.mem_write(c['language'], bytes([lang]))
        b.nav(1)
        b.call(INVALID[m], b.rd(b.ui+0x68))
        b.take(None, None)
        chip = topbar_link(b.frames[-1])
        assert len(set(memoryview(chip).cast('H'))) > 1, (m, lang, 'blank topbar link')
        topbar.append(chip)
        root = b.rd(b.ui+0x68)
        scroll = b.rd(b.call(c['child'], root, -1)+8)+18
        swipe(b, [(210, y) for y in (3, 55, 120, 200, 293, 353)])
        assert int.from_bytes(u.mem_read(scroll, 2), 'little', signed=True) == 0
        b.take(None, None)
        assert len(set(b.frames[-1])) > 16 and u.mem_read(c['language'], 1)[0] == lang
        menu.append(b.frames[-1])
        if mode is not None:
            swipe(b, [(385, 220)])
        swipe(b, [(210, y) for y in (333, 255, 150, 80, 15)])
        b.feed('touch')
        assert b.rd(c['ctrl']) & 3 == (2 if mode is None else mode)
        assert int.from_bytes(u.mem_read(scroll, 2), 'little', signed=True) == -360
        if mode == 0:
            for expected in (1, 2, 0):
                swipe(b, [(24, 82)])
                assert u.mem_read(c['ctrl']+1, 1)[0] == expected
    assert menu[0] == menu[2] and menu[0] != menu[1]
    assert topbar[0] == topbar[2] and topbar[0] != topbar[1], (m, 'topbar CN/EN mismatch')
    print('PASS', m, 'topbar x=290..373 y=5..34 CN/EN switch non-blank and distinct', flush=True)
    print('PASS', m, 'double tap, cancel, native Zoom, left edge, CN/EN/CN, up, Multi/Gr, M/OFF/TTL')


def main():
    if len(sys.argv) == 1:
        # Both LCD harnesses mutate module globals. Isolate each model and
        # enforce its own PASS floor even if another model gains new cases.
        def replay(model):
            return subprocess.run([sys.executable, '-B', '-u', __file__, model],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

        failed = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for result in pool.map(replay, '01CFNOS'):
                print(result.stdout, end='', flush=True)
                if result.returncode:
                    failed.append(result.args[-1])
        if failed:
            raise SystemExit(f'Failed matrix models {failed}')
        return
    for model in sys.argv[1:]:
        if model in ('0', '1'):
            r = int(model)
            it_pick(r)
            for reenter in (False, True):
                it_masked(r, reenter)
            it_preset_rf(r)
            it_presets(r)
            it_drawers(r)
            test_phase4a.it(r)
            test_link.run(r)
            for rx in (0, 1):
                test_local_focus.local(r, rx, 1)
        else:
            v_set(model)
            v_link(model)
            v_modes(model)
            test_phase4a.v100(model)
            test_continuation.transmit(model)
            print('PASS', model, 'TEST +34, native launch, KEEP, times 1/2/9, exclusion, OFF')
            for role in (0, 2):
                testrx.run(model, role)
        print('PASS', model, 'interactive matrix complete', flush=True)


if __name__ == '__main__':
    run_suite(__file__, main)
