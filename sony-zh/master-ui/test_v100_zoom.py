"""V100 Multi power, type and native Zoom regression on the five ARM images."""
from suite_guard import run_suite
import json
import sys
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP
from testrx import RX
from testv import Board, H, S, cfg
from vsim import BASE, swipe

POWERS = (20, 40, 59, 70, 99, 100, 255)


def board(m):
    path = H / 'output/v100' / cfg[m]['name']
    b = Board(m, path.read_bytes(), start_multi=False)
    b.syms = json.loads(path.with_suffix('.json').read_text())['symbols']
    b.draws, b.raw, b.labels = [], [], []

    def record(cpu, pc, *_):
        arg = cpu.reg_read(UC_ARM_REG_R2)
        if pc == b.syms['display']:
            b.raw.append(bytes(cpu.mem_read(arg, 480*360*2)))
        elif pc == b.syms['text']:
            # Fifth argument is RGB565, or -1 for a width-only measurement.
            if b.rd(cpu.reg_read(UC_ARM_REG_SP)) != 0xffffffff:
                label = bytes(cpu.mem_read(arg, 12)).split(b'\0', 1)[0]
                b.labels.append((cpu.reg_read(UC_ARM_REG_R0), cpu.reg_read(UC_ARM_REG_R1), label))
        else:
            b.draws.append(arg)

    for name in ('power_body', 'display', 'text'):
        pc = b.syms[name]
        b.u.hook_add(UC_HOOK_CODE, record, begin=pc, end=pc)
    b.u.ctl_remove_cache(BASE, BASE + 0x100000)
    return b


def frame(b):
    b.draws.clear()
    b.raw.clear()
    b.labels.clear()
    root = b.rd(b.call(b.cfg['ready']+14)+16)
    b.call(dict(S=0x34D10, F=0x34CA0, C=0x34BC4, N=0x343F0, O=0x341A4)[b.m], root)
    b.take(None, None)
    assert len(b.raw) == len(b.frames) == 1
    return memoryview(b.frames[-1]).cast('H')


def tap(b, x, y):
    for state in (1, 0):
        b.call(b.cfg['tick'], 25)
        b.feed('touch', state, x, y)
    b.settle()


def check_power(b, v, top=42):
    if v == 255:
        return
    steps = (v+9)//10
    want = [b'1/', str(1 << steps).encode()]
    if v % 10:
        want.append(f'+0.{10*steps-v}'.encode())
    labels = [t for x, y, t in b.labels if x < 370 and top <= y < top+82]
    assert all(t in labels for t in want), (b.m, v, labels)


def local(m, mode):
    b = board(m)
    u, c = b.u, b.cfg
    _, slot, settings, *_ = RX[m]
    idx, group = (c['shift'], 10) if mode else (0, 0)
    p = c['power'] + idx
    update = dict(S=0x3A72C, C=0x3A5E0, F=0x3A6BC, N=0x39E0C, O=0x39BC0)[m]
    scene = dict(S=0x3E8, C=0x3EB, F=0x398, O=0x3E8, N=0x3A8)[m]
    b.nav(5)
    u.mem_write(c['role'], bytes([4 if mode else 0, 1, group, 7]))
    for a, v in [(slot, idx), (settings+23, group), (c['count'], 9), (c['hz'], 9),
                 (c['ctrl'], 2), (p, 20), (0x20000034, 2), (c['ctrl']+7, 3),
                 (0x20000000+scene, mode)]:
        u.mem_write(a, bytes([v]))
    b.nav(mode)
    root = b.rd(b.ui + (0x6c if mode else 0x40))
    children = b.rd(root+8)
    count = b.rd(children+4)
    tiles = set()
    powers = set()
    for j, v in enumerate(POWERS):
        u.mem_write(p, bytes([v]))
        b.call(c['tick'], 24)
        b.call(update)
        before = frame(b)
        assert u.mem_read(p, 1)[0] == v, (m, mode, v, u.mem_read(p, 1))
        assert b.draws == ([] if v == 255 else [v]), (m, mode, v, b.draws)
        check_power(b, v)
        powers.add(bytes(before[51*480:112*480]))
        tap(b, 70, 332)
        assert b.rd(children+4) == count+1
        zoom = frame(b)
        assert not b.draws and b.raw == b.frames, (m, mode, v)
        tiles.add(bytes(zoom[62*480:150*480]))
        if j < 3:
            x = 80 + 150*j
            b.feed('touch', 1, x, 83)
            assert u.mem_read(S+87, 1)[0] != 8
            b.feed('touch', 0, x, 83)
            b.settle()
        else:
            tap(b, 435, 22)
        assert b.rd(children+4) == count, (m, mode, v)
        after = frame(b)
        assert before[51*480:112*480] == after[51*480:112*480], (m, mode, v)
    assert len(powers) == 7 and len(tiles) >= 3, (m, mode, len(powers), len(tiles))
    print('PASS', m, mode, '7 local powers, 0 Zoom overlays, 3 top tiles')


def tx(m, mode, group_mode):
    b = board(m)
    c = b.cfg
    b.u.mem_write(c['role'], b'\3\1\0\7')
    b.u.mem_write(c['ctrl'], b'\0')
    b.nav(5)
    b.u.mem_write(c['ctrl'], bytes([mode]+[group_mode]*6))
    b.nav(1)
    return b


def area(p, left, top, width, height):
    return tuple(tuple(p[y*480+left:y*480+left+width]) for y in range(top, top+height))


def typography(m):
    gr, multi = tx(m, 0, 2), tx(m, 2, 2)
    top = 42 + cfg[m]['shift']*86
    a, b = frame(gr), frame(multi)
    for p, center in ((a, 250), (b, 207)):
        ink = [(x, y) for y in range(top+8, top+74) for x in range(100, 350)
               if p[y*480+x] != 0x2945]
        xs, ys = zip(*ink)
        assert (min(xs), max(xs), min(ys), max(ys)) == (center-40, center+40, top+23, top+55)
    assert area(a, 150, top+8, 200, 66) == area(b, 107, top+8, 200, 66)
    assert area(a, 2, top+2, 44, 78) == area(b, 2, top+2, 44, 78), m

    def border(p, y, color):
        for x, dy, w, h in [(0,0,480,2), (0,80,480,2), (0,2,2,78), (478,2,2,78)]:
            assert all(set(row) == {color} for row in area(p, x, y+dy, w, h)), (m, x, dy)

    for p in (a, b):
        border(p, 42, 0xffff)
    for board_ in (gr, multi):
        tap(board_, 24, top+40)
        border(frame(board_), top, 0xfce1)
    print('PASS', m, 'OFF 81x33 RGB565, disabled badge, focus and badge borders')


def zoomed(b):
    return b.rd(b.rd(b.ui+0x68)+16) & 0xfe000000 == 0x5a000000


def zoom_controls(m):
    # Compare native Zoom from row A through the footer after identical contacts.
    gr, multi = tx(m, 0, 1), tx(m, 2, 1)
    y = 72 + 86*cfg[m]['shift']
    for b in gr, multi:
        frame(b)
        tap(b, 70, 332)
    for action, expected in [('auto', 0), ('plus', 1), ('minus', 0), ('slider', 5),
                             ('bottom-', 5), ('bottom-set', 5), ('bottom+', 5)]:
        for b in gr, multi:
            if action == 'slider':
                swipe(b, [(x, y) for x in (90, 155, 215, 300)])
            elif action.startswith('bottom'):
                tap(b, {'bottom-': 230, 'bottom-set': 319, 'bottom+': 441}[action], 332)
            elif action != 'auto':
                tap(b, 444 if action == 'plus' else 92, y)
            assert zoomed(b), (m, action)
        a, p = frame(gr), frame(multi)
        assert p[302*480:] == a[302*480:], (m, action, 'footer')
        assert p[42*480:302*480] == a[42*480:302*480], (m, action, 'rows')
        assert multi.u.mem_read(S+3, 1)[0] == expected, (m, action, multi.u.mem_read(S, 4))
    for b in gr, multi:
        tap(b, 70, 332)
        assert not zoomed(b)
    assert multi.u.mem_read(S+72, 1)[0] == 0
    print('PASS', m, 'Gr Zoom +/- AUTO slider and footer')

    # Exercise an asynchronous close immediately after an edit. No touch
    # between the last row change and the native switch back to Gr paint.
    tap(multi, 70, 332)
    tap(multi, 444, 158)
    switch = json.loads((H / 'zoom_mounts.json').read_text())[m]['switch']
    multi.call((switch & ~1) - BASE, multi.rd(multi.ui+0x68), 0)
    multi.feed('touch')
    assert not zoomed(multi) and frame(multi)[168*480] == 65535

    for b, dest in ((multi, 0), (gr, 2)):
        tap(b, 70, 332)
        assert zoomed(b)
        tap(b, 444, 158)
        swipe(b, [(210, y) for y in (3, 55, 120, 200, 293, 353)])
        tap(b, 385, 220)
        swipe(b, [(210, y) for y in (333, 255, 150, 80, 15)])
        b.feed('touch')
        assert b.rd(b.cfg['ctrl']) & 3 == dest and not zoomed(b), (m, dest)
        p = frame(b)
        assert p[168*480] == 65535, (m, dest, hex(p[168*480]))
    print('PASS', m, 'native cancel and both drawer switches restore second row')


def tx_powers(m):
    b = tx(m, 2, 2)
    c, u = b.cfg, b.u
    top = 42 + 86*c['shift']
    frame(b)
    for v in POWERS:
        u.mem_write(S, bytes([min(v, 100), 100, 100, 0]))
        u.mem_write(S+66, bytes([int(v != 255), 0]))
        p = frame(b)
        assert b.draws[c['shift']] == (v if v < 255 else 0xffffffff), (m, v, b.draws)
        tile = area(p, 370, top+2, 108, 78)
        if v < 255:
            check_power(b, v, top)
            right = [t for x, y, t in b.labels if x >= 370 and top <= y < top+82]
            assert right == [b'100', b'100', b'Hz'], b.labels
            assert all(any(0xffff in r[l:h] for r in tile[:41]) for l, h in [(1, 43), (65, 107)])
            assert any(0xce59 in r for r in tile[41:])
        else:
            assert all(set(r) == {0x2945} for r in tile)
        tap(b, 70, 332)
        assert zoomed(b)
        frame(b)
        assert not b.draws and b.raw == b.frames
        tap(b, 70, 332)
        assert not zoomed(b)
        assert frame(b)[42*480:296*480] == p[42*480:296*480], (m, v)
    print('PASS', m, '7 TX powers, Times/Hz and native Zoom return')


def main():
    for mount in sys.argv[1:] or 'CFNOS':
        typography(mount)
        zoom_controls(mount)
        tx_powers(mount)
        for role in (0, 2):
            local(mount, role)


if __name__ == "__main__":
    run_suite(__file__, main)
