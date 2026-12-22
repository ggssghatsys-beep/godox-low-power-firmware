"""Phase 6C close-out guards spanning source invariants, V100 and iT32/iT32R runtime state."""
from suite_guard import run_suite
import json
import struct

from testit import launch as launch_it
from testv import Board, H, S, cfg

LIVE = H / 'live.c'
PANEL = H / 'panel.c'
SELECTION = H / 'test_v100_selection.py'
LAYERS = H / 'test_v100_layers.py'
MATRIX = H / 'test_full_matrix.py'


def _func_body(text, signature):
    start = text.index(signature)
    brace = text.index('{', start)
    depth = 0
    for i in range(brace, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[brace + 1:i]
    raise AssertionError(f'Unclosed function body for {signature}')


def _if_body(text, cond):
    start = text.index(cond)
    j = start + len(cond)
    while j < len(text) and text[j].isspace():
        j += 1
    if j >= len(text) or text[j] != '{':
        end = text.index(';', j)
        return text[start:end + 1]
    depth = 0
    for i in range(j, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[j + 1:i]
    raise AssertionError(f'Unclosed block for {cond}')


def source_guards():
    live = LIVE.read_text()
    # IS_R leave_lamp(): Q->reservedTap = 0; must live inside if (group == 0xff)
    leave_r = _func_body(live, 'void leave_lamp(unsigned group)')
    if_ff = _if_body(leave_r, 'if (group == 0xff)')
    assert 'Q->reservedTap = 0;' in if_ff, 'leave_lamp(IS_R): reservedTap reset must be inside if (group == 0xff)'
    # Non-R naked leave_lamp() clears reservedTap, gx and gy in assembly.
    leave_6 = _func_body(live, 'void leave_lamp(void)')
    assert 'strb r0, [ip, #10]' in leave_6
    assert 'strh r0, [ip, #20]' in leave_6 and 'strh r0, [ip, #22]' in leave_6

    # liveTouch() must clear stale MOD drag state (Q->reservedTap >= 3) before gr_touch(.
    touch = _func_body(live, 'void liveTouch(void *data)')
    gr_pos = touch.index('gr_touch(')
    clear_pos = touch.index('Q->reservedTap >= 3')
    assert clear_pos < gr_pos, 'liveTouch(): Q->reservedTap >= 3 cleanup must run before gr_touch('

    # LINK right-edge guard must require !W->moved, and release must latch carry and clear press.
    edge_idx = touch.index('W->x >= 280')
    edge_line = touch[touch.rfind('\n', 0, edge_idx) + 1:touch.find('{', edge_idx)]
    assert ('W->moved != 3' in edge_line or '!W->moved' in edge_line) and 'edge_ok(-dx, dy)' in edge_line, (
        'liveTouch(): LINK right-edge guard must block vertical drag (W->moved == 3)'
    )
    moved3 = _if_body(touch, 'if (W->moved == 3)')
    before_down = moved3[:moved3.index('if (down)')]
    release_branch = moved3[moved3.index('} else {'):]
    assert 'Q->carry = pos;' in before_down or 'Q->carry = pos;' in release_branch, (
        'liveTouch(): LINK release must update Q->carry = pos;'
    )
    assert 'W->press = 0;' in release_branch, 'liveTouch(): LINK release must clear W->press = 0;'
    assert 'Q->carry >= base + 36' in release_branch
    assert 'W->moved = 4;' in release_branch

    # panel.c must reference the LANGUAGE macro instead of the hardcoded 0x2000152c address.
    panel = PANEL.read_text()
    assert 'U(LANGUAGE' in panel, 'panel.c must use U(LANGUAGE...) instead of hardcoded address'
    assert '0x2000152c' not in panel, 'panel.c must not hardcode 0x2000152c'

    # Native clipping and the five-mount matrix remain registered in the
    # dedicated Unicorn suites instead of silently falling back to screenshots.
    assert 'clipped context and compact destination' in LAYERS.read_text()
    assert "for mount in sys.argv[1:] or 'CFNOS'" in SELECTION.read_text()
    assert 'for lang, mode in ((0, None), (1, None), (0, 0), (1, 2))' in MATRIX.read_text()
    print('PASS source guards leave_lamp, liveTouch ordering, LINK release, panel LANGUAGE, clip, five mounts, CN/EN matrix', flush=True)


def mod_page_leave(m):
    """Verify V100 lamp_check() clears lamp_touch and pending lamp bytes on leaving MOD."""
    c = cfg[m]
    path = H / 'output/v100' / c['name']
    syms = json.loads(path.with_suffix('.json').read_text())['symbols']
    b = Board(m, path.read_bytes())
    u = b.u
    brightness = 77
    u.mem_write(c['power'], bytes([brightness]))
    # Panel.flags is at S + 100 (panel.c _Static_assert); lamp_touch is bit 5 (0x20).
    flags = u.mem_read(S + 100, 1)[0]
    u.mem_write(S + 100, bytes([flags | 0x20]))
    u.mem_write(0x1000fff8, struct.pack('<I', 0x00050003))
    u.mem_write(0x1000ffff, b'\x07')
    # Leave the MOD screen (page != 5) and trigger refresh + lamp_check().
    b.nav(1)
    b.call(b.refresh, b.timer)
    b.call(syms['lamp_check'] - 0x08008000)
    assert (u.mem_read(S + 100, 1)[0] & 0x20) == 0, (m, 'S->lamp_touch not cleared')
    assert int.from_bytes(u.mem_read(0x1000fff8, 4), 'little') == 0, (m, 'WORD(0x1000fff8) not cleared')
    assert u.mem_read(0x1000ffff, 1)[0] == 0, (m, 'U(0x1000ffff) not cleared')
    assert u.mem_read(c['power'], 1)[0] == brightness, (m, 'brightness mutated')
    print('PASS', m, 'V100 MOD leave clears lamp_touch/0x1000fff8/0x1000ffff and keeps brightness', flush=True)


def it_mod_leave(r):
    """Verify iT32/iT32R liveTouch() clears stale Quick.reservedTap before gr_touch()."""
    name = 'iT32R' if r else 'iT32'
    b = launch_it(r, 0)  # TX Gr scene, ML_PAGE != 11
    u = b.u
    u.mem_write(0x1000f53a, b'\x04')  # Quick.reservedTap = 4
    u.mem_write(0x1000f544, struct.pack('<hh', 0x40, 0x40))  # Quick.gx/gy sentinel
    # Down event inside TX gr_touch hit box (x >= 48 && y >= 30 && y < 160).
    b.touch(120, 80, 1)
    assert u.mem_read(0x1000f53a, 1)[0] == 0, (name, 'Quick.reservedTap not strictly cleared to 0')
    gx, gy = struct.unpack('<hh', u.mem_read(0x1000f544, 4))
    assert (gx, gy) == (120, 80), (name, 'gr_touch coordinates clobbered', (gx, gy))
    b.touch(120, 80, 0)
    assert u.mem_read(0x1000f53a, 1)[0] == 0, (name, 'Quick.reservedTap non-zero after release')
    print('PASS', name, 'stale Quick.reservedTap==4 strictly cleared before gr_touch coords', flush=True)


def it_master_mod_no_hijack(r):
    """Verify Master 16-group MOD panel is not hijacked by local ML_PAGE==11 drag/wheel."""
    name = 'iT32R' if r else 'iT32'
    b = launch_it(r, 0)
    u = b.u
    ml_page = 0x20000be7 if r else 0x20000be3
    ml_level = 0x20000aeb if r else 0x20000ae9
    ml_master = 0x1000fcda if r else 0x1000fce8
    ml_ui = 0x20001ef4 if r else 0x20001eb0
    # Clear LVGL widget pointers so ml_set_level() only touches ML_LEVEL if invoked.
    u.mem_write(ml_ui + 0x24, b'\x00' * 4)
    u.mem_write(ml_ui + 0x30, b'\x00' * 4)
    u.mem_write(ml_page, bytes([1 if r else 11]))
    u.mem_write(ml_level, bytes([3]))
    u.mem_write(ml_master, bytes([2 if r else 1]))
    if r:
        u.mem_write(0x1000fce1, bytes([1]))  # iT32R master MOD runs on scene 1
    u.mem_write(0x1000f53a, b'\x00')  # Quick.reservedTap = 0
    # 1. Master MOD active: horizontal drag must NOT change ML_LEVEL (group M) or latch reservedTap.
    b.touch(80, 90, 1)
    b.touch(160, 90, 1)
    b.touch(160, 90, 0)
    assert u.mem_read(ml_level, 1)[0] == 3, (name, 'master MOD drag mutated local ML_LEVEL')
    assert u.mem_read(0x1000f53a, 1)[0] == 0, (name, 'master MOD drag latched Quick.reservedTap')
    # 2. Master MOD active: wheel delta must NOT change ML_LEVEL.
    u.mem_write(0x20000094, struct.pack('<i', 2))
    b.poll(2)
    assert u.mem_read(ml_level, 1)[0] == 3, (name, 'master MOD wheel mutated local ML_LEVEL')
    # 2b. Local MOD page with drawer open or lock screen active: drag/wheel must be blocked by shared guard.
    drawer_addr = 0x20000db0 if r else 0x20000db4
    lock_addr = 0x20000be2 if r else 0x20000bde
    u.mem_write(ml_page, bytes([11]))
    u.mem_write(ml_master, b'\x00')
    for guard_name, guard_addr in (('drawer', drawer_addr), ('lock', lock_addr)):
        u.mem_write(guard_addr, b'\x01')
        b.touch(80, 90, 1)
        b.touch(140, 90, 1)
        b.touch(140, 90, 0)
        b.poll(2)
        assert u.mem_read(ml_level, 1)[0] == 3, (name, guard_name, 'mutated local ML_LEVEL')
        assert u.mem_read(0x1000f53a, 1)[0] == 0, (name, guard_name, 'latched Quick.reservedTap')
        u.mem_write(guard_addr, b'\x00')
    # 3. Local MOD active (ML_PAGE == 11, ML_MASTER == 0): horizontal drag and wheel MUST still update ML_LEVEL.
    u.mem_write(ml_page, bytes([11]))
    u.mem_write(ml_master, b'\x00')
    b.touch(80, 90, 1)
    b.touch(120, 90, 1)  # dx = 40 -> +2 steps (3 -> 5)
    b.touch(120, 90, 0)
    assert u.mem_read(ml_level, 1)[0] == 5, (name, 'local MOD drag failed to update ML_LEVEL', u.mem_read(ml_level, 1)[0])
    u.mem_write(0x20000094, struct.pack('<i', 1))
    b.poll(1)
    assert u.mem_read(ml_level, 1)[0] == 6, (name, 'local MOD wheel failed to update ML_LEVEL', u.mem_read(ml_level, 1)[0])
    print('PASS', name, 'master MOD drag/wheel not hijacked; local MOD drag/wheel intact', flush=True)


def menu_state(m):
    c = cfg[m]
    path = H / 'output/v100' / c['name']
    b = Board(m, path.read_bytes())
    u = b.u
    # Both language paths must build a populated drawer and leave the mode
    # selector unchanged.  Rendering is checked by the existing full matrix.
    before = u.mem_read(c['ctrl'], 1)[0] & 3
    hashes = []
    for lang in (0, 1):
        b.nav(5)
        u.mem_write(c['language'], bytes([lang]))
        b.nav(1)
        root = b.rd(b.ui + 0x68)
        drawer = b.call(c['child'], root, -1)
        scroll = b.rd(drawer + 8) + 18
        for y in (3, 55, 120, 200, 293, 353):
            b.feed('touch', 1, 210, y)
        b.feed('touch', 0, 210, 353)
        b.settle()
        b.take(None, None)
        frame = b.frames[-1]
        assert len(set(frame)) > 16 and u.mem_read(c['language'], 1)[0] == lang
        assert int.from_bytes(u.mem_read(scroll, 2), 'little', signed=True) == 0
        hashes.append(frame)
        b.nav(5)
    assert hashes[0] != hashes[1]
    assert u.mem_read(c['ctrl'], 1)[0] & 3 == before
    print('PASS', m, 'drawer CN/EN populated, disabled-state frame, mode preserved', flush=True)


def main():
    source_guards()
    for m in 'CFNOS':
        mod_page_leave(m)
        menu_state(m)
    for r in (0, 1):
        it_mod_leave(r)
        it_master_mod_no_hijack(r)


if __name__ == '__main__':
    run_suite(__file__, main)
