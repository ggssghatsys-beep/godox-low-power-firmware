"""Check every visible pixel against aligned rows while LVGL owns the throw."""
from suite_guard import run_suite
import json
import struct
import sys

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R2
from testv import Board, H, S, cfg
from v100_abi import INVALID, SCROLL_BY
from vsim import BASE

PITCH = 960


def run(m):
    c = cfg[m]
    path = H / 'output/v100' / c['name']
    data = path.read_bytes()
    syms = json.loads(path.with_suffix('.json').read_text())['symbols']
    b = Board(m, data)
    rd, u = b.rd, b.u
    root = rd(b.ui+0x68)
    listing = rd(json.loads((H / 'zoom_mounts.json').read_text())[m]['gr_list'])
    sy = rd(listing+8)+18
    n = 16+c['shift']
    span = n*86
    def byte(addr):
        return u.mem_read(addr, 1)[0]
    def index(i):
        return (i-c['shift']) % 17
    def position():
        return 86*byte(S+73)+byte(S+80)
    def force():
        b.call(INVALID[m], root)
        b.take(None, None)
        return b.frames[-1]

    # Capture both focus states of each row at rest. Every frame of the
    # unforced touch sequence must be their exact crop, including the seams.
    force()
    u.mem_write(S, bytes([70, 9, 9, 0])*16)
    u.mem_write(S+66, b'\xff\xff')
    for key, value in [('power', 70), ('count', 9), ('hz', 9)]:
        u.mem_write(c[key], bytes([value]))
    tiles = {}
    for top in range(n):
        u.mem_write(S+72, bytes([index(top), top, 0]))
        p = force()
        for j in (0, 1):
            y = 42+86*j
            tile = p[y*PITCH:(y+86)*PITCH]
            px = memoryview(tile).cast('H')
            for line in range(2, 80):
                for l, r in [(2, 368), (370, 478)]:
                    assert 0 not in px[line*480+l:line*480+r], (m, top, line)
            for l, r in [(5, 42), (105, 310), (372, 477)]:
                assert any(0xffff in px[t*480+l:t*480+r] for t in range(15, 60)), (m, top, l)
            tiles[(top+j) % n, not j] = tile
    assert len({tiles[i, False] for i in range(n)}) == n
    u.mem_write(S+72, bytes([index(0), 0, 0]))
    first = force()
    footer = memoryview(first).cast('H')[304*480:]
    assert all(0xffff in footer[27*480+x:27*480+x+4] for x in (185, 311, 430))
    assert len(set(footer[:])) > 4
    raw = []
    def before(cpu, *_):
        raw.append(bytes(cpu.mem_read(cpu.reg_read(UC_ARM_REG_R2), 360*PITCH)))
    pc = syms['display']
    u.hook_add(UC_HOOK_CODE, before, begin=pc, end=pc)
    u.ctl_remove_cache(pc, pc+4)
    count = 0
    def check(frame):
        nonlocal count
        pos = position()
        assert 0 <= pos < span and not byte(S+75)
        expected = bytearray(first)
        for y in range(42, 296):
            i, dy = divmod(pos+y-42, 86)
            tile = tiles[i % n, index(i % n) == byte(S+72)]
            expected[y*PITCH:(y+1)*PITCH] = tile[dy*PITCH:(dy+1)*PITCH]
        if frame != expected:
            k = next(k for k, pair in enumerate(zip(frame, expected)) if pair[0] != pair[1])
            raise AssertionError((m, count, pos, divmod(k//2, 480), frame[k], expected[k]))
        count += 1
    check(first)
    def sample(y, down, verify=True):
        b.call(c['tick'], 16)
        b.feed('touch', down, 222, y)
        b.call(c['anim'], 0)
        raw.clear()
        b.frames.clear()
        b.call(b.refresh, b.timer)
        assert raw == b.frames
        for frame in raw:
            assert len(set(frame)) > 16
            if verify:
                check(frame)
    reversals = 0
    travel = {1: 0, -1: 0}
    for i in range(100):
        direction = 1 if i % 2 == 0 else -1
        points = (292, 200, 116, 44) if direction == 1 else (44, 136, 220, 292)
        tail = i % 5  # Cover tail=0..4 mid-inertia re-press
        for y, down in [(y, 1) for y in points] + [(points[-1], 0)] * tail:
            old = position()
            sample(y, down)
            delta = (position()-old+span//2) % span-span//2
            assert abs(delta) < 200 and (not delta or raw), (m, i, tail, old, delta)
            travel[direction] += direction*delta
        reversals += 1
    assert reversals >= 100
    assert travel[1] > 0 and travel[-1] > 0, (m, travel)
    # Edge rebasing with LVGL's signed scroll coordinate beyond four turns.
    for d in (1, -1):
        old = position()
        last = int.from_bytes(u.mem_read(sy, 2), 'little', signed=True)
        u.mem_write(sy, struct.pack('<h', last+d*(6*span+29)))
        check(force())
        assert position() == (old-d*29) % span
        assert abs(int.from_bytes(u.mem_read(sy, 2), 'little', signed=True)) < span
    check(force())
    # Re-arm with zero, one and two repeated samples with full pixel and
    # coordinate invariant verification.
    for repeat in range(3):
        old = position()
        sample(44, 1, False)
        assert 0 <= position() < span and not byte(S+75)
        for _ in range(repeat):
            sample(44, 1, False)
            assert 0 <= position() < span and not byte(S+75)
        sample(44, 0, False)
        assert 0 <= position() < span and not byte(S+75)
        delta = (position()-old+span//2) % span-span//2
        assert abs(delta) < 200, (m, repeat, old, delta)
        assert byte(c['power']) == 255 or u.mem_read(S+66, 2) != b'\xff\xff', (m, repeat, 'tap did not toggle')
        u.mem_write(S+66, b'\xff\xff')
        u.mem_write(c['power'], bytes([70]))
        check(force())
    # Active SCROLL_Y_CB animation rebase beyond 4*span must preserve visual
    # continuity across the next frame and rebase anim start/current/end too.
    anim_get_pat = bytes.fromhex("70b505460c460a48")
    scroll_cb_pat = bytes.fromhex("826812b1528a524212b211440ab20021")
    assert data.count(anim_get_pat) == 1 and data.count(scroll_cb_pat) == 1, m
    anim_get = data.index(anim_get_pat)
    scroll_y_cb = (BASE + data.index(scroll_cb_pat)) | 1
    scroll_by = SCROLL_BY[m] - 0x8000
    rebased_anim = 0
    for d in (1, -1):
        b.call(scroll_by, listing, 0, d * 120, 1)
        anim = b.call(anim_get, listing, scroll_y_cb)
        assert anim != 0, (m, d, 'expected live SCROLL_Y_CB animation')
        before_pos = position()
        before_sy = int.from_bytes(u.mem_read(sy, 2), 'little', signed=True)
        a_start, a_cur, a_end = struct.unpack('<3i', u.mem_read(anim + 32, 12))
        shift = d * (6 * span)
        u.mem_write(sy, struct.pack('<h', before_sy + shift))
        u.mem_write(anim + 32, struct.pack('<3i', a_start + shift, a_cur + shift, a_end + shift))
        b.call(c['tick'], 16)
        b.call(c['anim'], 0)
        check(force())
        after_sy = int.from_bytes(u.mem_read(sy, 2), 'little', signed=True)
        assert abs(after_sy) < span, (m, d, after_sy)
        anim_after = b.call(anim_get, listing, scroll_y_cb)
        if d == -1:
            # Negative-direction >4*span rebase lands inside the middle band without recenter.
            assert anim_after != 0, (m, d)
        if anim_after:
            vals = struct.unpack('<3i', u.mem_read(anim_after + 32, 12))
            assert all(abs(v) < 2 * span for v in vals), (m, d, vals)
            rebased_anim += 1
        delta = (position() - before_pos + span // 2) % span - span // 2
        assert abs(delta) < 200, (m, d, before_pos, position(), delta)
    assert rebased_anim >= 1, (m, rebased_anim)
    print('PASS', m, 'active SCROLL_Y_CB >4*span rebase continuous', flush=True)
    print('PASS', m, count, 'full frames, 100 alternating reversals, tail=0..4, latch verified, rebasing', flush=True)


def main():
    for mount in sys.argv[1:] or 'CFNOS':
        run(mount)


if __name__ == "__main__":
    run_suite(__file__, main)
