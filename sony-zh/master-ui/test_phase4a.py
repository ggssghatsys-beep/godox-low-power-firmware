"""Exercise the compiled Cortex-M code, including malformed data and OOM paths."""
from suite_guard import run_suite
import json
import sys
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_CONTROL, UC_ARM_REG_IPSR, UC_ARM_REG_MSP, UC_ARM_REG_PSP
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP, UC_ARM_REG_R8, UC_ARM_REG_R10
from testit import H, W, launch
from testv import Board, S, cfg
from vsim import BASE
from test_v100_selection import packets


def limits(name, cpu, call, table):
    # Exercise each ROM cell, the first value in the next band and the two clamps.
    ends = (1, 2, 3, 4, 5, 7, 9, 10, 11, 14, 19, 59, 100)
    for p in (0, 20, 30, 40, 50, 60, 70, 100):
        row = min(7, max(2, p // 10)) - 2
        for col, end in enumerate(ends):
            for hz in (end, end + 1):
                addr = table + 13 * row + min(12, col + (hz > end))
                assert call(p, hz) == cpu.mem_read(addr, 1)[0], (name, p, hz)
    print('PASS', name, '6 x 13 ROM limits and clamps')


def power_steps(name, cpu, power, step, turn):
    # Invoke the two products' actual editor entry points. Compare against
    # an explicit .0/.3/.7 grid, including values received off the grid.
    for thirds in (0, 1):
        cpu.mem_write(step, bytes([thirds]))
        for raw in range(20, 101):
            for delta in (-1, 1):
                cpu.mem_write(power, bytes([raw]))
                turn(delta)
                if thirds:
                    whole, fraction = divmod(raw, 10)
                    k = 3 * whole + (fraction >= 2) + (fraction >= 5) + (fraction >= 9)
                    stop, trim = divmod(k - delta, 3)
                    target = stop * 10 + (0, 3, 7)[trim]
                else:
                    target = raw - delta
                assert cpu.mem_read(power, 1)[0] == max(20, min(100, target)), (name, raw, delta)
    print('PASS', name, '81 input powers, both directions, thirds and tenths')


def stack(b):
    # Inject the allocator result. Keep actual Thumb guard, SP and vector reads.
    import lcd
    u = b.u
    free = []
    allocated = 0

    def heap(cpu, pc, *_):
        if pc == 0x804b18c:
            cpu.reg_write(UC_ARM_REG_R0, allocated)
        else:
            free.append(cpu.reg_read(UC_ARM_REG_R0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for pc in (0x804b18c, 0x804b33c):
        u.hook_add(UC_HOOK_CODE, heap, begin=pc, end=pc)
    u.ctl_remove_cache(0x8000000, 0x8120000)

    def alloc(n, sp):
        u.reg_write(UC_ARM_REG_SP, sp)
        u.reg_write(UC_ARM_REG_LR, lcd.STOP | 1)
        u.reg_write(UC_ARM_REG_R0, n)
        u.emu_start(b.sym['glyph_alloc_fb'] | 1, lcd.STOP, count=500)
        assert u.reg_read(UC_ARM_REG_PC) == lcd.STOP and u.reg_read(UC_ARM_REG_SP) == sp
        return u.reg_read(UC_ARM_REG_R0)

    assert b.read(0x800c000, 4) == 0x2001fb80
    assert alloc(1280, 0x2001f680) == 0x2001d380
    assert not alloc(1281, 0x2001f680) and not alloc(0, 0x2001f680)
    assert not alloc(8, 0x2001e000) and not alloc(8, 0x2001fd00)
    # A valid address is still unsafe in exception mode or on PSP.
    saved = u.context_save()
    u.reg_write(UC_ARM_REG_IPSR, 15)
    assert u.reg_read(UC_ARM_REG_IPSR) == 15 and not alloc(8, 0x2001f680)
    u.context_restore(saved)
    u.reg_write(UC_ARM_REG_MSP, 0x2001fb80)
    u.reg_write(UC_ARM_REG_PSP, 0x2001f680)
    u.reg_write(UC_ARM_REG_CONTROL, 2)
    assert u.reg_read(UC_ARM_REG_SP) == 0x2001f680 != u.reg_read(UC_ARM_REG_MSP)
    assert not alloc(8, 0x2001f680)
    u.context_restore(saved)
    assert not alloc(8, 0x2001d380 + 1280 + 2048 - 8)
    allocated = 0x10004200
    assert alloc(1281, 0x2001e000) == allocated
    for ptr in (0x2001d380, allocated):
        b.call(b.sym['glyph_decode_free'], ptr, raw=True)
    assert free == [allocated]
    print('PASS iT32 native allocation, OOM stack bounds and error cleanup')


def it(r):
    name = 'iT32R' if r else 'iT32'
    b = launch(r, 0)
    limits(name, b.u, lambda p, h: b.call(b.sym['ceiling'], p, h, raw=True),
           0x8061d8a if r else 0x8061ff6)
    press, pending = W + 57, W + 63
    mode = 0x20000afa + 2 * r

    def tap():
        b.touch(150, 65, 1)
        b.touch(150, 65, 2)
        assert not b.read(press)

    assert b.call(b.sym['gr_row_at'], 65, raw=True) == 0
    initial = b.read(mode)
    tap()
    assert b.read(pending) == 1
    b.call(0x8053410, 4096 - 40)
    tap()
    assert b.read(mode) == initial and b.read(pending) == 1
    tap()
    assert b.read(mode) == b.read(0x1000ffc0) == (initial + 1) % 3 and not b.read(pending)
    b.touch(150, 65, 2)
    assert not b.read(pending)
    print('PASS', name, '4096 ms alias, genuine double tap and idle release')

    def sample(down):
        b.call(b.sym['gr_touch'], 150, 65, down, raw=True)

    for delay in (513, 512):
        sample(1)
        sample(0)
        before = b.read(mode)
        b.call(0x8053410, delay)
        sample(1)
        sample(0)
        assert (b.read(mode) != before) == (delay == 512)
        b.set(0x1000fda3, 1)
        sample(0)
        assert not b.read(pending) and not b.read(press)
        b.set(0x1000fda3, 0)
    sample(1)
    b.set(0x1000fda3, 1)
    sample(1)
    assert not b.read(press)
    b.set(0x1000fda3, 0)
    sample(0)
    assert not b.read(pending)
    print('PASS', name, '512/513 ms expiry and leaving Gr while pressed')

    # A first release at tick zero must also be representable. Start with a
    # new board afterwards so no native animation timer sees the clock jump.
    tick = 0x8053384 if r else 0x80533fc
    for start in (0xfffffff0, 0):
        b.call(0x8053410, (start - b.call(tick, raw=True)) & 0xffffffff)
        sample(1)
        sample(0)
        before = b.read(mode)
        assert b.read(pending) == 1 and b.read(W + 92, 4) == start
        b.call(0x8053410, 32)
        sample(1)
        sample(0)
        assert not b.read(pending) and b.read(mode) == b.read(0x1000ffc0) == (before + 1) % 3
    print('PASS', name, 'zero tick and 32-bit rollover')
    b = launch(r, 0)
    b.scene(0)
    initial = b.read(mode)
    for x in (162, 280):
        b.touch(150, 85, 1)
        b.touch(x, 85, 1)
        b.touch(150, 85, 1)
        assert b.read(press) == 3
        b.touch(150, 85, 2)
        assert not b.read(press) and b.read(mode) == initial
    b.touch(150, 85, 1)
    b.touch(150, 85, 2)
    assert b.read(mode) == (initial + 1) % 3 and not b.read(press)
    print('PASS', name, 'body cancel, leave target, re-enter and retry')
    if not r:
        stack(b)

    for mount in (1, 3):
        b = launch(r, 0, mount=mount)
        local = int(mount != 1)
        for g in range(1 - local, 17):
            addr = mode + g + local - 1 if g < 5 else 0x1000ffa0 + 2 * (g - 5)
            ttl = g <= 3 or (g == 4 and not local)
            b.u.mem_write(addr, b'\x02')
            for expected in ((0, 1, 2) if ttl else (1, 2, 1, 2)):
                b.call(b.sym['cycle_gr_mode'], g, raw=True)
                assert b.read(addr) == expected, (name, mount, g, expected, b.read(addr))
                if g < 5:
                    assert b.read(0x1000ffc0 + 6 * (g + local - 1)) == expected
                else:
                    assert b.read(0x1000ff90, 2) & (1 << (g - 5))
            if not ttl:
                b.call(b.sym['set_mode'], g, 0, raw=True)
                assert b.read(addr) == 1
        print('PASS', name, mount, 'D mount rule, E..9 M/OFF, mirror and restore')

    b = launch(r, 2)
    b.u.mem_write(W + 52, bytes([1, 1]))  # A, power field
    power_steps(name, b.u, W + 3, 0x20000115,
                lambda delta: b.call(b.sym['change10'], delta, 0, raw=True))


# VPM2 journal range from vsim.Board and preset_commit literals. Emulate
# FLASH_SR as idle after W1C. Native program, readback and checksum code run.
JOURNAL, CACHE = 0x081fd000, 0x1000fe90
FLASH_SR = 0x40023c0c


def cold_preset(m):
    path = H / 'output/v100' / cfg[m]['name']
    image = path.read_bytes()
    action = json.loads(path.with_suffix('.json').read_text())['symbols']['preset_action'] - BASE
    writes = []

    def program(cpu, access, addr, size, value, _):
        assert size == 4 and not addr % 4 and cpu.mem_read(addr, size) == b'\xff' * size
        writes.append(addr)

    def boot(saved=None):
        b = Board(m, image)
        if saved is not None:
            b.u.mem_write(JOURNAL, saved)
            # Board booted with blank pages. Invalidate the entire native cache.
            b.u.mem_write(CACHE, bytes(232))
        b.u.hook_add(UC_HOOK_MEM_READ, lambda u, *_: u.mem_write(FLASH_SR, bytes(4)),
                     begin=FLASH_SR, end=FLASH_SR)
        b.u.hook_add(UC_HOOK_MEM_WRITE, program, begin=JOURNAL, end=JOURNAL+8191)
        b.call(b.refresh, b.timer)
        return b

    b = boot()
    rows = bytes([60, 5, 8, 4]) * 16
    b.u.mem_write(S, rows)
    b.u.mem_write(S+66, b'\x05\0')
    assert b.call(action, 2, 3) == 8
    assert len(writes) == 127 and writes[-1] == JOURNAL + 0x1fc
    saved = bytes(b.u.mem_read(JOURNAL, 8192))
    assert saved[0x1fc:0x200] == b'TMOC'
    b = boot(saved)
    u = b.u
    assert u.mem_read(S, 64) != rows and b.call(action, 1, 3) == 8
    assert u.mem_read(S, 64) == rows and b.rd(S+66) & 65535 == 5
    u.mem_write(0x1000ffe4, b'NOSA')

    def flush(targets):
        b.wire.clear()
        b.call(b.cfg['sync'], 0)
        got = packets(bytes(b.wire))
        assert [(p[1], p[3]) for p in got if p[0] == 169 and p[2] == 189] == targets, (m, got)
        assert all(p[0] == 169 and p[1] in dict(targets) for p in got)
        assert not b.rd(S+68) & 65535

    flush([])  # Group-shoot entry discards single-shooter broadcast state.
    for live, changed, owned, targets in [(5, 0, 0, []), (6, 3, 3, [(10, 60), (11, 255)]), (5, 0, 3, [])]:
        u.mem_write(S+66, live.to_bytes(2, 'little'))
        assert b.call(action, 1, 3) == 8 and u.mem_read(S, 64) == rows
        assert b.rd(S+66) & 65535 == 5 and b.rd(S+68) & 65535 == changed
        assert b.rd(S+102) & 65535 == owned
        flush(targets)
    u.mem_write(S+8, b'\x46')
    assert b.call(action, 1, 3) == 8 and u.mem_read(S, 64) == rows
    assert b.rd(S+68) & 65535 == 4 and b.rd(S+102) & 65535 == 7
    flush([(12, 60)])
    u.mem_write(b.cfg['role']+1, b'\x02')
    flush([])
    assert not b.rd(S+102) & 65535
    assert b.call(action, 6, 0) == 0 and writes[-1] == JOURNAL + 0x3fc
    flush([])
    erased = boot(bytes(u.mem_read(JOURNAL, 8192)))
    assert erased.call(action, 1, 3) == 32
    assert b.call(action, 7, 3) == 8 and not b.rd(S+66) & 65535
    assert b.rd(S+102) & 65535 == 65535  # every row changed to defaults
    flush([((10+i) % 16, 255) for i in range(16)])
    print('PASS', m, 'native commit, cold restore, enable-only, parameters, unchanged, channel, erase')


def v100(m):
    c = cfg[m]
    path = H / 'output/v100' / c['name']
    meta = json.loads(path.with_suffix('.json').read_text())
    syms = meta['symbols']
    b = Board(m, path.read_bytes())
    u = b.u

    def call(symbol, *args):
        return b.call(syms[symbol] - BASE, *args)

    limits(m, u, lambda p, h: call('max_count', p, h), BASE + c['limit'])

    def tap(y, release=None):
        b.feed('touch', 1, 200, y)
        b.feed('touch', 0, 200, y if release is None else release)

    tap(295)
    state = bytes(u.mem_read(S + 66, 2) + u.mem_read(S + 72, 4))
    assert state[2] == 2 - c['shift']
    for y in range(296, 302):
        for start in (y, 295):
            tap(start, y)
            assert u.mem_read(S + 66, 2) + u.mem_read(S + 72, 4) == state, (m, start, y)
    tap(302)
    assert u.mem_read(S + 72, 1)[0] != state[2]
    print('PASS', m, 'row 295, separator 296..301, release across edge and footer 302')

    ext = 0x200e0000
    u.mem_write(0x1000fe90, b'\x07')
    u.mem_write(ext, b'\xff' * 248)
    for i in range(16):
        u.mem_write(S + 4 * i + 3, b'\x05')
    call('preset_pack', ext, 1)
    assert u.mem_read(ext + 56, 8) == b'\xff' * 8
    assert u.mem_read(ext + 244, 4) == b'\xff' * 4
    assert u.mem_read(ext + 233, 11) != b'\xff' * 11
    call('preset_pack', ext, 3)
    assert u.mem_read(ext + 56, 8) == b'\x55' * 8
    for flip in (0, 1):
        codes = [i ^ flip for i in range(16)]
        u.mem_write(ext + 56, bytes(codes[i] | codes[i + 1] << 4 for i in range(0, 16, 2)))
        call('preset_rows', ext, 2, 0)
        assert list(u.mem_read(S, 64))[3::4] == [v if v < 10 else 5 for v in codes]
    print('PASS', m, 'slot 7, extension end, both nibbles 0..15 and unsaved zoom')

    u.mem_write(S + 66, b'\xff\xff')
    for i in range(6):
        u.mem_write(S + 4 * i + 3, bytes([10 + i]))
        assert call('zoom_read', i) == 0
    b.wire.clear()
    b.call(c['sync'], 0)
    sent = [(p[1], p[3]) for p in packets(bytes(b.wire)) if p[0] == 169 and p[2] == 0xb2]
    focal = (0, 24, 28, 35, 50, 70, 80, 105, 135, 200)
    head = u.mem_read(S + 83, 1)[0]
    assert 1 <= head <= 9
    # A..F use head, 0..3 retain their swapped nibbles, 4..9 keep index 5.
    zoom = [head]*6 + [7, 6, 9, 8] + [5]*6
    assert sent == [((i+10) % 16, focal[z]) for i, z in enumerate(zoom)], (m, head, sent)
    print('PASS', m, 'invalid live indices 10..15 use head zoom on B2')
    u.mem_write(S + 72, bytes([0, 0, 1]))  # A, first row, power field
    power_steps(m, u, S, 0x2000005a, lambda delta: call('change', delta))

    # Run the installed Gr-save branch up to its displaced native continuation.
    # R10 holds the stack-local extension, R8 the native save flags.
    [(start, end)] = [(a, z) for a, z, tag in meta['edits'] if tag == 'preset_store']
    for slot in range(8):
        u.mem_write(0x1000fe90, bytes([slot | 0x80]))
        u.mem_write(ext, bytes(248))
        u.reg_write(UC_ARM_REG_R8, 0)
        u.reg_write(UC_ARM_REG_R10, ext)
        u.emu_start((BASE + start) | 1, BASE + end, count=100)
        assert u.reg_read(UC_ARM_REG_PC) == BASE + end
        assert u.reg_read(UC_ARM_REG_R0) == (slot | 0x80)
        expected = bytearray(248)
        offset = 156 + 11 * slot
        expected[offset:offset + 11] = b'\xff' * 11
        assert u.mem_read(ext, 248) == expected
    # A stub for the checksum callback returns its length argument.
    u.mem_write(ext + 256, bytes.fromhex('08467047'))
    for index, expected in ((244, 156), (243, 244), (156, 244)):
        u.mem_write(ext, b'\xff' * 248)
        u.mem_write(ext + index, b'\x00')
        assert call('preset_hash', ext, 156, ext + 257) == expected
    print('PASS', m, 'eight ASM slot erases and 156/244 checksum length')
    cold_preset(m)


def main():
    for model in sys.argv[1:] or '01CFNOS':
        if model in ('0', '1'):
            it(int(model))
        else:
            v100(model)


if __name__ == "__main__":
    run_suite(__file__, main)
