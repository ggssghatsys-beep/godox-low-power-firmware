"""Two RGB565 buffers, native LVGL refresh/flush/IRQ, explicit LTDC reload model."""
from suite_guard import run_suite
import json
import struct
import sys
from types import SimpleNamespace

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from unicorn import (Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS,
                     UC_HOOK_MEM_WRITE, UC_HOOK_CODE, UC_HOOK_MEM_READ)
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_PRIMASK,
                               UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP)
from testv import Board, H, S, cfg
from v100_abi import INVALID
from vsim import BASE, SP, STOP, swipe

SRCR, IER, ISR, ICR, CFBAR = (0x40016800 + n for n in (0x24, 0x34, 0x38, 0x3c, 0xac))
LINE, VBR, ERR, RR = 1, 2, 6, 8
SIZE = 480 * 360 * 2


def setup_ltdc(m, scene='Multi', with_touch=False, expect_vblank=True):
    """Build a clean Uc with real LTDC MMIO/IRQ hooks and shared helpers."""
    c = cfg[m]
    path = H / 'output/v100' / c['name']
    syms = json.loads(path.with_suffix('.json').read_text())['symbols']
    b = Board(m, path.read_bytes(), start_multi=scene != 'Gr')
    if scene == 'Gr':
        b.u.mem_write(c['role'], b'\3\1\0\7')
        b.u.mem_write(c['ctrl'], bytes(7))
        b.nav(5)
        b.nav(1)
    elif scene == 'lock':
        b.nav(5)
        b.u.mem_write(c['ctrl'] + (0x86 if m == 'N' else 0x88), b'\1')
        b.nav(1)
        assert b.rd(b.ui + 0x84)
    elif scene == 'Zoom':
        swipe(b, [(70, 332)])
        assert b.rd(b.rd(b.ui + 0x68) + 16) & 0xfe000000 == 0x5a000000
    elif scene == 'drawer':
        swipe(b, [(210, y) for y in (3, 55, 120, 200, 293, 353)])
        drawer = b.call(c['child'], b.rd(b.ui + 0x68), -1)
        assert not b.rd(b.rd(drawer + 8) + 18) & 65535
    rd = b.rd
    disp = b.call(c['ready'] + 14)
    driver = rd(disp)
    buf, flush = rd(driver + 12), rd(driver + 20) - 1
    irq = rd(BASE + 4 * (16 + 88)) - 1

    touch_read_fn = None
    if with_touch:
        _, touch_timer = b.devices['touch']
        touch_dev = rd(touch_timer + 12)
        touch_read_fn = rd(rd(touch_dev) + 4) & ~1

    # Copy boot state without vsim's synchronous flush->ready interception.
    boot = b.u
    b.u = u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for lo, hi, prot in boot.mem_regions():
        u.mem_map(lo, hi - lo + 1, prot)
        u.mem_write(lo, bytes(boot.mem_read(lo, hi - lo + 1)))

    if touch_read_fn is not None:
        def touch_read(cpu, *_):
            cpu.mem_write(cpu.reg_read(UC_ARM_REG_R1), b.sample)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        u.hook_add(UC_HOOK_CODE, touch_read, begin=touch_read_fn, end=touch_read_fn)

    assert rd(buf) - rd(buf + 4) == SIZE and rd(buf + 8) == rd(buf)
    state = {'front': rd(buf + 4), 'pending': None}
    submitted, scanned, ready = [], [], []
    masked = lambda: u.reg_read(UC_ARM_REG_PRIMASK)

    def word(addr, val):
        u.mem_write(addr, struct.pack('<I', val))

    word(CFBAR, state['front'])
    word(IER, LINE | ERR)  # Unrelated error enables must survive.

    def mmio(cpu, access, addr, size, val, _):
        if addr == ICR:
            assert not val & ~(LINE | ERR | RR)
            word(ISR, rd(ISR) & ~val)  # W1C
        if addr == CFBAR:
            assert masked() and state['pending'] is None and val != state['front']
            assert rd(buf + 16) == rd(buf + 20) == 1
            assert not rd(ISR) & RR
        if addr == SRCR:
            assert masked() and val == VBR and state['pending'] is None
            state['pending'] = rd(CFBAR)
            submitted.append(state['pending'])
            assert state['pending'] == rd(buf + 8) != state['front']
    u.hook_add(UC_HOOK_MEM_WRITE, mmio, begin=SRCR, end=CFBAR)

    def release(cpu, *_):
        assert cpu.reg_read(UC_ARM_REG_R0) == driver
        if expect_vblank:
            assert len(ready) + 1 == len(scanned) and state['pending'] is None
            assert rd(buf + 16) == 1
        assert not (rd(SRCR) & VBR or rd(IER) & RR)
        ready.append(state['front'])
    u.hook_add(UC_HOOK_CODE, release, begin=BASE + c['ready'], end=BASE + c['ready'])

    def irq_pair(flags):
        # While masked, only latch status. Otherwise run the real vector twice,
        # preserving the interrupted CPU context and sharing all RAM/MMIO.
        word(ISR, rd(ISR) | flags)
        if masked():
            return
        context = u.context_save()
        for i in range(2):
            u.reg_write(UC_ARM_REG_SP, SP - 0x8000)
            u.reg_write(UC_ARM_REG_LR, STOP | 1)
            u.emu_start(irq | 1, STOP, count=500)
            assert u.reg_read(UC_ARM_REG_PC) == STOP and not masked()
            assert rd(IER) & 7 == 7 and not rd(ISR) & LINE
            if not i:
                word(ISR, rd(ISR) | flags)
        u.context_restore(context)
        assert ready == scanned

    def vblank():
        assert state['pending'] == rd(CFBAR) != state['front'] and rd(SRCR) == VBR
        state['front'], state['pending'] = state['pending'], None
        scanned.append(state['front'])
        word(SRCR, 0)
        # Exercise both a combined interrupt and reload alone (no line match).
        irq_pair(RR | LINE if len(scanned) % 2 else RR)

    def resume(end, count=20000000):
        # A cached translation block may span a later breakpoint.
        u.ctl_remove_cache(end, end + 4)
        u.emu_start(u.reg_read(UC_ARM_REG_PC) | 1, end, count=count)
        return u.reg_read(UC_ARM_REG_PC)

    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    show = syms['display']
    ins = list(md.disasm(bytes(u.mem_read(show, 1024)), show))
    disable = next(i.address for i in ins if i.mnemonic == 'cpsid')
    restored = next(i.address + i.size for i in ins if i.mnemonic == 'msr' and 'primask' in i.op_str)

    return SimpleNamespace(
        c=c, syms=syms, b=b, u=u, rd=rd, disp=disp, driver=driver, buf=buf,
        flush=flush, irq=irq, state=state, submitted=submitted, scanned=scanned,
        ready=ready, masked=masked, word=word, irq_pair=irq_pair, vblank=vblank,
        resume=resume, show=show, disable=disable, restored=restored,
    )


def run(m, scene):
    ctx = setup_ltdc(m, scene=scene)
    u, rd, buf, state = ctx.u, ctx.rd, ctx.buf, ctx.state
    writes = waits = 0

    def pixel(cpu, access, addr, size, val, _):
        nonlocal writes
        assert state['pending'] is None and (addr + size <= state['front'] or addr >= state['front'] + SIZE), (m, hex(addr))
        writes += 1
        if writes == 256:
            assert val == 0 and not ctx.masked(), (m, hex(val))
            cpu.emu_stop()  # Interrupt the actual black background fill.
    u.hook_add(UC_HOOK_MEM_WRITE, pixel, begin=rd(buf + 4), end=rd(buf) + SIZE - 1)

    def wait(cpu, *_):
        nonlocal waits
        if state['pending'] is not None:
            waits += 1
            if waits == 16:
                cpu.emu_stop()
    u.hook_add(UC_HOOK_MEM_READ, wait, begin=buf + 16, end=buf + 16)

    for k in range(4):
        ctx.b.call(INVALID[m], rd(ctx.disp + 16))
        u.reg_write(UC_ARM_REG_R0, ctx.b.timer)
        u.reg_write(UC_ARM_REG_SP, SP)
        u.reg_write(UC_ARM_REG_LR, STOP | 1)
        u.reg_write(UC_ARM_REG_PC, BASE + ctx.b.refresh | 1)
        writes = waits = 0
        if state['pending'] is not None:
            ctx.resume(STOP)
            assert waits == 16 and not writes, (m, k, waits, writes)
            ctx.irq_pair(LINE | RR)  # Even stale reload status cannot bypass VBR.
            ctx.resume(STOP, 512)
            assert waits > 16 and not writes and rd(buf + 16) == 1
            ctx.vblank()
            assert rd(buf + 16) == rd(buf + 20) == 0
        ctx.resume(STOP)
        assert writes == 256, (m, k, writes, hex(u.reg_read(UC_ARM_REG_PC)))
        ctx.irq_pair(LINE | RR)
        middle = ctx.syms['power_body' if scene in ('Multi', 'lock') else 'multi_child_draw']
        assert ctx.resume(middle) == middle and not ctx.masked()
        ctx.irq_pair(LINE)
        assert ctx.resume(ctx.show) == ctx.show and rd(buf + 16) == rd(buf + 20) == 1
        ctx.irq_pair(LINE | RR)
        assert rd(buf + 16) == rd(buf + 20) == 1
        if k == 3:
            u.reg_write(UC_ARM_REG_PRIMASK, 1)  # Caller already masked.
        assert ctx.resume(ctx.disable) == ctx.disable
        ctx.irq_pair(LINE)
        assert ctx.resume(ctx.flush) == ctx.flush and ctx.masked()
        ctx.irq_pair(LINE)
        assert ctx.resume(ctx.flush + 14) == ctx.flush + 14 and rd(CFBAR) != state['front'] and not rd(SRCR)
        ctx.irq_pair(LINE)
        after_flush = u.reg_read(UC_ARM_REG_LR) & ~1
        assert ctx.resume(after_flush) == after_flush
        assert ctx.masked() and state['pending'] and rd(SRCR) == VBR
        ctx.irq_pair(LINE)
        if k == 1:
            ctx.vblank()  # Reload between the request and RRIE enable.
        assert ctx.resume(ctx.restored) == ctx.restored and ctx.masked() == int(k == 3)
        ctx.irq_pair(LINE)
        if k == 3:
            assert rd(buf + 16) == 1
            u.reg_write(UC_ARM_REG_PRIMASK, 0)
            ctx.irq_pair(LINE)
        assert ctx.resume(STOP) == STOP and u.reg_read(UC_ARM_REG_SP) == SP
        assert rd(buf + 16) == rd(buf + 20) == int(state['pending'] is not None)
    ctx.irq_pair(0)  # NVIC pending with no remaining peripheral cause.
    assert rd(buf + 16) == rd(buf + 20) == 1
    ctx.vblank()
    ctx.irq_pair(RR | LINE)
    assert ctx.submitted == ctx.scanned == ctx.ready == [rd(buf), rd(buf + 4)] * 2
    assert rd(buf + 16) == rd(buf + 20) == 0 and not rd(IER) & RR
    print('PASS', m, scene, hex(ctx.irq), '4 native submits/reloads/ready, wait, late/duplicate IRQ, PRIMASK', flush=True)


def scroll_irq_interleave(m):
    """Pair real scroll inertia frames with the real LTDC MMIO and IRQ model.

    Disables vsim's synchronous flush->ready interception, mounts real LTDC
    MMIO hooks (CFBAR/SRCR/IER/ISR/ICR), drives a real touch swipe into
    inertia, advances tick/anim across multiple frames while interleaving
    VBR/RELOAD/LINE (including late, duplicate, and PRIMASK=1 delivery),
    and asserts:
      (a) zero front-buffer writes while pending;
      (b) scroll position advances and final frame is non-black;
      (c) submitted == scanned == ready.
    """
    ctx = setup_ltdc(m, scene='Multi', with_touch=True)
    b, c, u, rd, buf, state = ctx.b, ctx.c, ctx.u, ctx.rd, ctx.buf, ctx.state
    pending_front_writes = 0

    def position():
        return 86 * u.mem_read(S + 73, 1)[0] + u.mem_read(S + 80, 1)[0]

    def pixel(cpu, access, addr, size, val, _):
        nonlocal pending_front_writes
        if state['pending'] is not None and not (addr + size <= state['front'] or addr >= state['front'] + SIZE):
            pending_front_writes += 1
        assert state['pending'] is None and (addr + size <= state['front'] or addr >= state['front'] + SIZE), (m, hex(addr))
    u.hook_add(UC_HOOK_MEM_WRITE, pixel, begin=rd(buf + 4), end=rd(buf) + SIZE - 1)

    # Initiate a real touch swipe to produce live scroll inertia.
    positions = [position()]
    for y in (292, 200, 116, 44):
        b.call(c['tick'], 16)
        b.feed('touch', 1, 222, y)
    b.call(c['tick'], 16)
    b.feed('touch', 0, 222, 44)
    positions.append(position())

    # Advance tick/anim across multiple inertia frames while interleaving
    # VBR / RELOAD / LINE (late, duplicate, and PRIMASK=1).
    for k in range(4):
        b.call(c['tick'], 16)
        b.feed('touch', 0, 222, 44)
        b.call(c['anim'], 0)
        positions.append(position())
        if state['pending'] is not None:
            # Late/duplicate reload status cannot bypass an active VBR.
            ctx.irq_pair(LINE | RR)
            ctx.vblank()
            assert rd(buf + 16) == rd(buf + 20) == 0
        b.call(INVALID[m], rd(ctx.disp + 16))
        u.reg_write(UC_ARM_REG_R0, b.timer)
        u.reg_write(UC_ARM_REG_SP, SP)
        u.reg_write(UC_ARM_REG_LR, STOP | 1)
        u.reg_write(UC_ARM_REG_PC, BASE + b.refresh | 1)
        if k == 2:
            # Caller already masked around flush submission.
            assert ctx.resume(ctx.show) == ctx.show and rd(buf + 16) == rd(buf + 20) == 1
            ctx.irq_pair(LINE | RR)
            u.reg_write(UC_ARM_REG_PRIMASK, 1)
            assert ctx.resume(ctx.disable) == ctx.disable
            ctx.irq_pair(LINE)
            assert ctx.resume(ctx.flush) == ctx.flush and ctx.masked()
            ctx.irq_pair(LINE)
            assert ctx.resume(ctx.flush + 14) == ctx.flush + 14 and rd(CFBAR) != state['front'] and not rd(SRCR)
            after_flush = u.reg_read(UC_ARM_REG_LR) & ~1
            assert ctx.resume(after_flush) == after_flush and ctx.masked() and state['pending'] and rd(SRCR) == VBR
            ctx.irq_pair(LINE)
            assert ctx.resume(ctx.restored) == ctx.restored and ctx.masked()
            u.reg_write(UC_ARM_REG_PRIMASK, 0)
            ctx.irq_pair(LINE)
        elif k == 1:
            assert ctx.resume(ctx.flush) == ctx.flush and ctx.masked()
            after_flush = u.reg_read(UC_ARM_REG_LR) & ~1
            assert ctx.resume(after_flush) == after_flush and state['pending'] and rd(SRCR) == VBR
            ctx.vblank()  # Reload between request and RRIE enable.
        assert ctx.resume(STOP) == STOP and u.reg_read(UC_ARM_REG_SP) == SP
        assert rd(buf + 16) == rd(buf + 20) == int(state['pending'] is not None)
        ctx.irq_pair(LINE)

    # Drain final pending VBR with NVIC-only spurious check first.
    ctx.irq_pair(0)
    if state['pending'] is not None:
        assert rd(buf + 16) == rd(buf + 20) == 1
        ctx.vblank()
    ctx.irq_pair(RR | LINE)

    # (a) Zero front-buffer writes while pending.
    assert pending_front_writes == 0, (m, pending_front_writes)
    # (b) Scroll position genuinely advanced and final scanned image is non-black.
    assert positions[-1] != positions[0] and len(set(positions)) >= 2, (m, positions)
    final_frame = bytes(u.mem_read(state['front'], SIZE))
    assert len(set(memoryview(final_frame).cast('H')[42 * 480:296 * 480])) > 16, m
    # (c) Exact 1:1 submitted == scanned == ready with clean flags.
    assert len(ctx.submitted) == 4 and ctx.submitted == ctx.scanned == ctx.ready, (
        m, len(ctx.submitted), len(ctx.scanned), len(ctx.ready)
    )
    assert rd(buf + 16) == rd(buf + 20) == 0 and not rd(IER) & RR
    print('PASS', m, 'scroll_irq_interleave, real LTDC MMIO/IRQ, zero pending writes, pos', positions[0], '->', positions[-1], flush=True)


def test_err_and_timeout(m):
    """Verify LTDC ERR W1C cleanup and 120 ms refresh_tick timeout recovery on Multi and LINK."""
    ctx = setup_ltdc(m, scene='Multi', expect_vblank=False)
    b, c, u, rd, word = ctx.b, ctx.c, ctx.u, ctx.rd, ctx.word

    # 1. LTDC FIFO underrun / transfer error bits (ERR = 6) must be cleared via ICR
    #    without touching IER error enables or triggering native_ready.
    word(ISR, ERR)
    u.reg_write(UC_ARM_REG_SP, SP - 0x8000)
    u.reg_write(UC_ARM_REG_LR, STOP | 1)
    u.emu_start(ctx.irq | 1, STOP, count=500)
    assert u.reg_read(UC_ARM_REG_PC) == STOP and not ctx.masked(), m
    assert (rd(ISR) & ERR) == 0 and (rd(IER) & 7) == 7, (m, hex(rd(ISR)), hex(rd(IER)))
    assert len(ctx.ready) == 0, (m, ctx.ready)

    # 2. Dynamically resolve LCD_FLAGS from the original IRQ literal pool (no hardcoding).
    flags = rd(ctx.irq + 48)
    assert rd(flags + 4) == ctx.driver, (m, hex(flags), hex(ctx.driver))
    refresh_tick_off = ctx.syms['refresh_tick'] - BASE
    sentinel_addr = S + 108 + 10  # Old Travel.flush_tick offset inside LinkEdits.
    sentinel = b'\x5a\xa5'

    for page in (0, 3):  # Multi main page and LINK page
        ctx.ready.clear()
        u.mem_write(S + 75, bytes([page]))
        u.mem_write(sentinel_addr, sentinel)
        u.mem_write(flags, b'\x00\x00')
        word(SRCR, 0)
        word(IER, rd(IER) | RR)
        word(ISR, rd(ISR) | RR)

        # Initial observation arms FLUSH_TICK without releasing early.
        b.call(refresh_tick_off)
        assert u.mem_read(flags, 2) == b'\x00\x00' and len(ctx.ready) == 0, (m, page)

        # +100 ms: still below 120 ms threshold.
        b.call(c['tick'], 100)
        b.call(refresh_tick_off)
        assert u.mem_read(flags, 2) == b'\x00\x00' and len(ctx.ready) == 0, (m, page)

        # +21 ms (total 121 ms; FLUSH_TICK uses t|1 to avoid 0 sentinel): timeout recovery fires.
        b.call(c['tick'], 21)
        b.call(refresh_tick_off)
        assert u.mem_read(flags, 2) == b'\x01\x01', (m, page, u.mem_read(flags, 2))
        assert (rd(IER) & RR) == 0 and (rd(ISR) & RR) == 0, (m, page, hex(rd(IER)), hex(rd(ISR)))
        assert len(ctx.ready) == 1, (m, page, ctx.ready)
        assert u.mem_read(sentinel_addr, 2) == sentinel, (m, page)
    print('PASS', m, 'err_w1c_and_timeout_recovery (page 0 & LINK, LinkEdits intact)', flush=True)


def main():
    for mount in sys.argv[1:] or 'CFNOS':
        for scene in ('Multi', 'Gr', 'Zoom', 'lock', 'drawer'):
            run(mount, scene)
        scroll_irq_interleave(mount)
        test_err_and_timeout(mount)


if __name__ == "__main__":
    run_suite(__file__, main)
