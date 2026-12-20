"""Exercise native clipping, outgoing screens, drawer, Zoom and lock composition."""
from suite_guard import run_suite
import json
import struct
import sys

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2
from testv import Board, H, cfg
from test_v100_ltdc import INVALID
from vsim import BASE, swipe

FULL = (0, 0, 479, 359)


def run(m):
    c = cfg[m]
    path = H / 'output/v100' / c['name']
    syms = json.loads(path.with_suffix('.json').read_text())['symbols']
    b = Board(m, path.read_bytes())
    u, rd = b.u, b.rd
    disp = b.call(c['ready']+14)
    root = rd(disp+16)
    listing, buttons = (b.call(c['child'], root, i) for i in (13, 17))
    locked = c['ctrl'] + (0x86 if m == 'N' else 0x88)
    ctxs, draws, raw = {}, [], []
    def record(cpu, pc, *_):
        if pc == syms['display']:
            raw.append(bytes(cpu.mem_read(cpu.reg_read(UC_ARM_REG_R2), 345600)))
        elif pc == syms['paint_multi']:
            draws.append('footer' if cpu.reg_read(UC_ARM_REG_R1) else 'body')
        else:
            obj = cpu.reg_read(UC_ARM_REG_R1)
            if obj in (listing, buttons):
                ctxs[obj] = bytes(cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0), 128))
            if obj == rd(b.ui+0x84):
                draws.append('lock')
    for name in ('multi_child_draw', 'paint_multi', 'display'):
        pc = syms[name]
        u.hook_add(UC_HOOK_CODE, record, begin=pc, end=pc)
        u.ctl_remove_cache(pc, pc+4)

    def frame():
        draws.clear()
        raw.clear()
        b.call(INVALID[m], rd(disp+16))
        b.take(None, None)
        assert len(raw) == len(b.frames) == 1
        return b.frames[0]
    initial = frame()
    assert draws == ['body', 'footer'] and raw == [initial]
    # Invoke the real child loop with its captured draw functions, guard
    # pixels on both sides, and either a clipped or compact destination.
    ctx = 0x200c0000
    u.mem_map(0x20100000, 0x60000)
    pixels = 0x20100020
    original = dict(ctxs)
    def clipped(obj, buf, clip, outgoing=False):
        draws.clear()
        u.mem_write(ctx, original[obj])
        u.mem_write(ctx, struct.pack('<III', pixels, ctx+128, ctx+136))
        u.mem_write(ctx+128, struct.pack('<8h', *buf, *clip))
        sentinel = b'\x55\xaa' * (480*360+32)
        u.mem_write(pixels-32, sentinel)
        if outgoing:
            u.mem_write(disp+16, struct.pack('<I', rd(disp+28)))
        b.call(syms['multi_child_draw']-BASE, ctx, obj)
        if outgoing:
            u.mem_write(disp+16, struct.pack('<I', root))
        assert not draws, (m, draws)
        result = bytes(u.mem_read(pixels-32, len(sentinel)))
        assert result[:32] == sentinel[:32]
        stride = (buf[2]-buf[0]+1)*2
        changed = bytearray(sentinel)
        content = bytearray()
        for y in range(clip[1], clip[3]+1):
            a = 32 + (y-buf[1])*stride + (clip[0]-buf[0])*2
            z = a + (clip[2]-clip[0]+1)*2
            changed[a:z] = result[a:z]
            content.extend(result[a:z])
        assert changed == result and result != sentinel, (m, buf, clip)
        return content
    for obj, clip in [(listing, (3, 54, 357, 199)), (buttons, (180, 311, 467, 352))]:
        full = clipped(obj, FULL, FULL, True)
        if obj == listing:
            flags = u.mem_read(buttons+28, 1)[0]
            u.mem_write(buttons+28, bytes([flags | 1]))
            assert clipped(listing, FULL, FULL) == full
            u.mem_write(buttons+28, bytes([flags]))
        expected = b''.join(full[960*y+2*clip[0]:960*y+2*(clip[2]+1)]
                            for y in range(clip[1], clip[3]+1))
        assert clipped(obj, FULL, clip) == clipped(obj, clip, clip) == expected
    assert frame() == initial
    print('PASS', m, 'outgoing root, clipped context and compact destination', flush=True)
    # Open the drawer incrementally over Multi before switching to Zoom.
    # Below the drawer the list must remain intact without a second paint.
    drawer = b.call(c['child'], root, -1)
    seen = 0
    for y in (3, 55, 120, 200, 293, 353):
        b.call(c['tick'], 16)
        b.feed('touch', 1, 210, y)
        b.call(c['anim'], 0)
        moving = frame()
        edge = 360 + int.from_bytes(u.mem_read(rd(drawer+8)+18, 2), 'little', signed=True)
        if 0 < edge < 295:
            assert draws == ['body', 'footer'] and raw == [moving]
            assert moving[(edge+6)*960:] == initial[(edge+6)*960:], (m, edge)
            seen += 1
    assert seen
    # Reverse while the drawer is still transitioning. Every intermediate
    # frame must remain a real composed frame with the native list underneath.
    edges, rev_seen = [], 0
    for y in (320, 260, 300, 240):
        b.call(c['tick'], 16)
        b.feed('touch', 1, 210, y)
        b.call(c['anim'], 0)
        moving = frame()
        edge = 360 + int.from_bytes(u.mem_read(rd(drawer+8)+18, 2), 'little', signed=True)
        edges.append(edge)
        assert len(set(moving)) > 16 and raw == [moving], (m, y)
        if 0 < edge < 295:
            assert moving[(edge+6)*960:] == initial[(edge+6)*960:], (m, y, edge)
            rev_seen += 1
    assert rev_seen, (m, 'no half-open reversal frames', edges)
    deltas = [b_ - a_ for a_, b_ in zip(edges, edges[1:]) if b_ != a_]
    assert any(d < 0 for d in deltas) and any(d > 0 for d in deltas), (m, 'no drawer reversal', edges)
    b.feed('touch', 0, 210, 240)
    b.settle()
    swipe(b, [(210, y) for y in (333, 255, 150, 80, 15)])
    b.feed('touch')
    assert frame() == initial
    for dest in (0, 2):
        swipe(b, [(70, 332)])
        zoom = frame()
        assert not draws and zoom != initial and raw == [zoom]
        for y in (3, 55, 120, 200, 293, 353):
            b.call(c['tick'], 16)
            b.feed('touch', 1, 210, y)
            b.call(c['anim'], 0)
            partial = frame()
            assert not draws and raw == [partial] and len(set(partial)) > 16
        b.feed('touch', 0, 210, 353)
        b.settle()
        opened = frame()
        assert not draws and opened != zoom
        swipe(b, [(385, 220)])
        swipe(b, [(210, y) for y in (333, 255, 150, 80, 15)])
        b.feed('touch')
        main = frame()
        assert rd(c['ctrl']) & 3 == dest and len(set(main)) > 16
        assert draws == (['body', 'footer'] if dest == 2 else [])
        if dest == 0:
            gr_base = main
            gr_root = rd(disp+16)
            gr_drawer = b.call(c['child'], gr_root, -1)
            gr_edges, gr_seen = [], 0
            for y in (3, 55, 120, 200, 293, 220, 280, 210):
                b.call(c['tick'], 16)
                b.feed('touch', 1, 210, y)
                b.call(c['anim'], 0)
                moving = frame()
                edge = 360 + int.from_bytes(u.mem_read(rd(gr_drawer+8)+18, 2), 'little', signed=True)
                gr_edges.append(edge)
                assert not draws and len(raw) == 1 and len(set(moving)) > 16, (m, 'Gr', y)
                if 0 < edge < 295:
                    assert moving[(edge+6)*960:] == gr_base[(edge+6)*960:], (m, 'Gr', y, edge)
                    gr_seen += 1
            assert gr_seen, (m, 'no Gr half-open reversal frames', gr_edges)
            gr_deltas = [b_ - a_ for a_, b_ in zip(gr_edges, gr_edges[1:]) if b_ != a_]
            assert any(d < 0 for d in gr_deltas) and any(d > 0 for d in gr_deltas), (m, 'no Gr drawer reversal', gr_edges)
            b.feed('touch', 0, 210, 210)
            b.settle()
            swipe(b, [(210, y) for y in (333, 255, 150, 80, 15)])
            b.feed('touch')
            assert frame() == gr_base
            print('PASS', m, 'Gr half-open drawer reversal without ghosting', flush=True)
    print('PASS', m, 'Zoom, drawer transition and both mode switches', flush=True)
    b.nav(5)
    u.mem_write(locked, b'\1')
    b.nav(1)
    assert rd(b.ui+0x84)
    dimmed = frame()
    assert draws == ['body', 'footer', 'lock'] and raw == [dimmed], (m, draws)
    assert dimmed != main
    for y in (42, 128, 214, 304):
        assert len(set(memoryview(dimmed).cast('H')[480*y:480*(y+54)])) > 4
    assert frame() == dimmed
    print('PASS', m, 'native lock above list and footer', flush=True)


def main():
    for mount in sys.argv[1:] or 'CFNOS':
        run(mount)


if __name__ == "__main__":
    run_suite(__file__, main)
