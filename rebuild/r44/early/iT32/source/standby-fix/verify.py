"""Replay standby and inherited iT32 V1.18 behavior in Unicorn."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from inspect import getsource
from os import environ
from pathlib import Path
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys

sys.dont_write_bytecode = True
build_spec = spec_from_file_location("standby_build", Path(__file__).with_name("build.py"))
build = module_from_spec(build_spec)
build_spec.loader.exec_module(build)

HERE, IMAGE = build.HERE, build.IMAGE
ROOT = Path(environ.get('IT32_FIXTURE_ROOT', HERE.parent)).resolve()
HALF = HERE.parent / 'halfshutter-wake'
GODOX = HERE.parent / 'ttl-godox'
half = build.load('halfshutter_verify', HALF / 'verify.py')
half.IMAGE = IMAGE
wake, rtc, shoe, lock = half.wake, half.rtc, half.shoe, half.lock
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC, UC_ARM_REG_LR, UC_ARM_REG_PC,
    UC_ARM_REG_PRIMASK, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP, UC_ARM_REG_XPSR,
)

PROBE = 0x1000fa34
RTC_CARRY, PC13_SAMPLE = PROBE + 2, 0x1000fa67
GREEN, GPIOB_IDR = rtc.PC + 20, rtc.PB + 16
GPIO_EXTI = 40
NATIVE_STOP, NATIVE_RESTORE = rtc.DEEP + 2, wake.RESUME
OPTICAL = (0x0800ed1c, 0x08010888, 0x0803121c, 0x08031650)
NATIVE_RESET = 0x0802ede8


def package():
    image, parent = IMAGE.read_bytes(), build.PARENT.read_bytes()
    code, symbols = build.compile_overlay()
    assert image == build.overlay(parent, code, symbols)
    digest = sha256(image).hexdigest()
    assert IMAGE.with_name('SHA256SUMS.txt').read_text() == f'{digest}  {IMAGE.name}\n'
    assert len(image) == build.SIZE
    seal = image[build.SEAL:build.SEAL + 16]
    assert md5(image[:build.SEAL]).digest() == seal
    for path in (HALF / 'candidate' / IMAGE.name, build.previous.PARENT):
        earlier = path.read_bytes()
        start, limit = build.CAVE_START - build.BASE, build.CAVE_LIMIT - build.BASE
        assert earlier[start:limit] == b'\xff' * (limit - start), path
    assert image[build.APP_SIZE:build.SEAL] == parent[build.APP_SIZE:build.SEAL]
    assert image[build.SEAL + 16:] == parent[build.SEAL + 16:]
    assert image[0x08096B00 - build.BASE:0x08097020 - build.BASE] == parent[
        0x08096B00 - build.BASE:0x08097020 - build.BASE]
    assert image[0x080182d8 - build.BASE:0x080182dc - build.BASE] == bytes.fromhex('704700bf')
    assert image[0x08095948 - build.BASE:0x0809594c - build.BASE] == bytes.fromhex('002000bf')
    half.F.PINS[IMAGE] = digest
    print(f'PASS deterministic package, cave [{build.CAVE_START:#010x}, {build.CAVE_START + len(code):#010x}), '
          'embedded X5 image area, TTL strings/font, and trailer')
    print(f'SHA-256 {digest}\nMD5 {seal.hex()}')
    return digest, symbols


def cold_init():
    board = wake.shoe_bench(IMAGE, 0, dark=False)
    m = half.Memory(board)
    board.uc.mem_write(PROBE - 4, b'\xa5' * 20)
    board.call(0x0808e180, 0, 0x10dc, end=0x0808b0c8)
    assert board.uc.reg_read(UC_ARM_REG_R1) == 0xf00
    assert bytes(board.uc.mem_read(PROBE - 4, 20)) == (
        b'\xa5' * 4 + bytes(4) + b'\xff' * 6 + bytes(2) + b'\xa5' * 4)
    m.put(half.CAMERA + 5, 0)
    board.uc.mem_write(half.HISTORY, b'\x5a' * 5)
    m.put(rtc.ROLE, 3)
    board.call(half.TICK)
    assert bytes(board.uc.mem_read(half.HISTORY, 7)) == b'\xff' * 5 + b'\x03\x00'
    assert m.get(PROBE, 4) == 0
    print('PASS cold CCM reservation shrinks the heap by 12 bytes, clears probe, and preserves neighbors and role history')


def provenance(symbols):
    app = IMAGE.read_bytes()[:build.APP_SIZE]
    targets = (0x08017f24, 0x08095e3c, 0x080139dc, 0x080181f4,
               symbols['shoe_brand_fire'], symbols['shoe_single_fire'])
    refs = half.audit.direct_branches(app, build.BASE, targets)
    assert refs[0x08017f24] == [0x08095e54, 0x08095e5a], refs
    assert refs[0x08095e3c] == [0x08016894], refs
    assert refs[symbols['shoe_brand_fire']] == [0x08018054], refs
    assert refs[symbols['shoe_single_fire']] == [0x080180d2, 0x0801819e], refs
    for address in targets[:2]:
        assert all(pointer.to_bytes(4, 'little') not in app for pointer in (address, address | 1))
    print('PASS EXTI15-only shutter wrapper provenance')
    print('AUDIT other native shot callers', {hex(a): [hex(pc) for pc in refs[a]]
                                             for a in (0x080139dc, 0x080181f4)})
    half.audit.main_audit(half.PARENT.read_bytes(), IMAGE.read_bytes(),
                          build.BASE, build.APP_SIZE, build.previous.compile_overlay()[1])
    half.audit.x5_audit(build.PARENT.read_bytes(), IMAGE.read_bytes())
    x5_select_lines()


def x5_select_lines():
    audit = half.audit
    image = IMAGE.read_bytes()
    gpio = 0x48000000
    # Both Canon variants use the same transaction pin. Its X5-side name
    # does not establish the mapping or idle behavior of the iT32's PB15.
    for index in (0, 1, 3, 4, 6):
        profile = audit.SHOES[index]
        start, end = audit.SLOTS[index:index + 2]
        blob = image[start:end]
        entry = audit.ADDRESS_BASE + profile.io[0]
        core = audit.x5_cpu(blob)
        core.mem_map(gpio, 0x1000)
        init = audit.instruction(blob, audit.X5_BASE, entry + 2)
        assert init.mnemonic == 'bl'
        for target in (int(init.op_str[1:], 16), audit.ADDRESS_BASE + profile.io[2]):
            core.hook_add(half.UC_HOOK_CODE, lambda cpu, *_: cpu.reg_write(
                UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR)), begin=target, end=target)
        writes = []
        core.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: writes.append((a, v)),
                      begin=gpio + 0x18, end=gpio + 0x28)
        audit.run(core, entry)
        assert writes == [(gpio + 0x18, 0x8000), (gpio + 0x28, 0x8000)], (profile.name, writes)
        print(f'PASS X5 {profile.name} transaction select {entry:#010x}, PA15 set then reset')
    start, end = audit.SLOTS[4:6]
    sony = image[start:end]
    assert audit.instruction(sony, audit.X5_BASE, 0x080087ac).op_str == 'r1, #0x31'
    assert audit.instruction(sony, audit.X5_BASE, 0x080087b8).op_str == '#0x8009c6c'
    print('AUDIT X5S periodic B0 path reaches the builder at 0x080087b8')
    print('AUDIT PB15 remains masked in STOP. X5 transaction traces do not prove a shutter-only level on host PB15.')


def verify_wake(board, saved):
    m = half.Memory(board)
    assert saved[:2] != (0, 0)
    half.reset_ages(board)
    assert m.get(lock.JOB) == 0xa7 and m.get(lock.FLAGS) & 0x30 == 0x30
    assert m.get(PROBE, 2) == 0


def inject_shutter(board, *, pins=0x3000, pending=0x8000, pb15=0):
    m = half.Memory(board)
    m.put(GPIOB_IDR, pb15, 4)
    if isinstance(board, shoe.Bench):
        m.put(shoe.PINS, pins, 4)
        pr = [pending]
        board.uc.hook_add(UC_HOOK_MEM_READ, lambda *_: m.put(shoe.PR, pr[0], 4),
                          begin=shoe.PR, end=shoe.PR)
        board.uc.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: pr.__setitem__(0, pr[0] & ~v),
                          begin=shoe.PR, end=shoe.PR)
        board.call(shoe.EXTI)
        assert not pr[0]
    else:
        board.pc_pins = pins
        board.pending = pending
        wake.call(board, shoe.EXTI)
        assert not board.pending


def trace(board, addresses):
    output = []
    for address in addresses:
        if isinstance(board, shoe.Bench):
            board.at(address, lambda address=address: output.append(address))
        else:
            board.at(address, output.append)
    return output


def optical_boundary(board, addresses=OPTICAL):
    output = []
    for address in addresses:
        if isinstance(board, shoe.Bench):
            board.stub(address, lambda address=address: output.append(address))
        else:
            def capture(pc):
                output.append(pc)
                board.stub(pc)
            board.at(address, capture)
    return output


def stage_one():
    cases = (
        ('Nikon TTL', 2, 0, 0, None, 0x08018054, 0x08013c58),
        ('Nikon M', 2, 0, 1, None, 0x08018054, 0x08013c66),
        ('Nikon MULTI', 2, 0, 2, None, 0x08018054, 0x08013c46),
        ('Nikon Master local OFF', 2, 3, 1, 'local off', 0x08018054, 0x08013c6c),
        ('Sony TTL', 3, 0, 0, None, 0x08018054, 0x08013d7e),
        ('Sony M / PC13 low', 3, 0, 1, 'PC13 low', 0x08018054, 0x08013d8c),
        ('Sony M / pending EXTI13', 3, 0, 1, 'pending', 0x08018054, 0x08013d8c),
        ('Canon TTL', 1, 0, 0, None, 0x08018054, 0x08013b54),
        ('single-pin after STOP', 2, 0, 1, 'single', 0x080180d2, 0),
        ('manual shoe', 2, 0, 1, 'manual', 0x0801819e, 0),
    )
    for label, brand, role, mode, option, site, route in cases:
        board = wake.shoe_bench(IMAGE, role)
        m = half.Memory(board)
        half.configure_camera(board, role, brand, mode=mode)
        if option in ('single', 'manual'):
            m.put(0x20000ae3, 0)
            m.put(0x20000a23, 1)
            m.put(0x200009f2, int(option == 'manual'))
            m.put(0x20000b5c, 50, 2)
        else:
            board.wake_frame()
        if option == 'local off':
            m.put(0x20000b3c, 0)
            m.put(0x20000b4a, 0x1a)
            m.put(0x20000840, 0)
            m.put(0x20000ac4, 3)
        saved = half.seed_ages(board, role)
        sites = trace(board, (site, NATIVE_RESET) + ((route,) if route else ()))
        output = optical_boundary(board)
        if mode == 2 or option in ('local off', 'single', 'manual'):
            systick = 0xe000e010
            board.uc.hook_add(UC_HOOK_MEM_READ, lambda *_: m.put(systick, 0x10005, 4),
                              begin=systick, end=systick)
            board.uc.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: output.append(v) if v in (1, 0x10000) else None,
                              begin=rtc.PA + 24, end=rtc.PA + 24)
            if mode == 2:
                m.put(0x20000b4a, 0x0a)
        inject_shutter(board, pins=0x1000 if option == 'PC13 low' else 0x3000,
                       pending=0xa000 if option == 'pending' else 0x8000)
        assert sites == [site, *([route] if route else []), NATIVE_RESET], (label, sites, output)
        if mode == 2 or option in ('single', 'manual'):
            assert output == [1, 0x10000], (label, output)
        elif option == 'local off':
            assert not output and board.spi[-5:] == [0x7f, 0xd5, 0x19, 0x35, 0x3b]
            output = ['RF D5 19']
        else:
            assert len(output) == 1, (label, output)
        verify_wake(board, saved)
        wake.service(board)
        assert 41 in board.lcd and m.get(lock.PWM, 4) == 28, (label, board.lcd, m.get(lock.PWM, 4))
        print(f'PASS stage 1 {label}, native shot and one wake, output ' +
              ', '.join(hex(a) if isinstance(a, int) else a for a in output))


def optical_pulses(board):
    """Run the real output routines with a modeled SysTick COUNTFLAG."""
    m = half.Memory(board)
    pulses = []
    systick = 0xe000e010
    m.uc.hook_add(UC_HOOK_MEM_READ, lambda *_: m.put(systick, 0x10005, 4),
                  begin=systick, end=systick)
    m.uc.hook_add(UC_HOOK_MEM_WRITE,
                  lambda u,k,a,n,value,d: pulses.append(value) if value in (1, 0x10000) else None,
                  begin=rtc.PA + 24, end=rtc.PA + 24)
    return pulses


def native_nikon_output():
    """A/B actual Nikon TTL and M PA0 strobes, with both driver bodies live."""
    for mode, driver in ((0, 0x0800ed1c), (1, 0x08010888)):
        entry_state = []
        for path in (build.PARENT, IMAGE):
            board = wake.shoe_bench(path, 0)
            m = half.Memory(board)
            half.configure_camera(board, 0, 2, mode=mode)
            board.wake_frame()
            m.put(0x20000b4a, 0x0a)  # Native Nikon final sync command.
            m.put(0x20000b5c, 50, 2)  # Nonzero native firing time.
            board.at(0x080139dc, lambda: entry_state.append(tuple(board.uc.reg_read(reg) for reg in (
                UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_XPSR))))
            saved = half.seed_ages(board, 0)
            pulses = optical_pulses(board)
            calls = trace(board, (driver, NATIVE_RESET))
            inject_shutter(board)
            assert pulses == [1, 0x10000] and calls[0] == driver, (mode, path, pulses, calls)
            if path == IMAGE:
                assert calls == [driver, NATIVE_RESET]
                verify_wake(board, saved)
            else:
                assert calls == [driver] and half.ages(board) == saved
        assert entry_state[0] == entry_state[1] and entry_state[1][1] == 0x08018059, entry_state
        print(f'PASS Nikon native {["TTL", "M"][mode]} A/B, PA0 set/reset and identical native SP/LR/xPSR')
    board = wake.shoe_bench(IMAGE, 0)
    m = half.Memory(board)
    half.configure_camera(board, 0, 2)
    board.wake_frame()
    m.put(0x20000b44, 0)
    saved = half.seed_ages(board, 0)
    pulses = optical_pulses(board)
    inject_shutter(board)
    assert not pulses and m.get(lock.JOB) == 0 and half.ages(board) == saved
    print('PASS Nikon native unready shutter leaves PA0, LCD and both ages alone')


def stop_board(role, brand):
    board = wake.idle.deep.local.Board(IMAGE.read_bytes())
    board.u.reg_write(UC_ARM_REG_LR, rtc.RET | 1)
    assert board.run(rtc.BOOT_RTC, rtc.RET) == rtc.RET
    board.u.reg_write(UC_ARM_REG_C1_C0_2, 0xf << 20)
    board.u.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
    half.configure_camera(board, role, brand)
    board.put(rtc.FLAGS, 8)
    board.put(0x200000a4, 0x0c)
    board.put(lock.FLAGS, 0x10)
    board.put(rtc.B70, 1)
    board.put(half.CAMERA + 5, role)
    board.put(half.ACTIVE_TICKS, 73)
    def seed_pending_probe(pc):
        if not board.hits[rtc.DEEP]:
            board.put(PROBE, 0x0112, 2)

    board.at(0x0802ee4e, seed_pending_probe)
    board.put(GREEN, 0x0048, 2)
    board.put(0x40003800, 0x40, 4)
    board.put(0x40003804, 0x40, 4)
    board.enter_deep(rtc.DISPATCH)
    assert (board.get(half.ACTIVE_TICKS), board.get(PROBE, 2), board.get(GREEN, 2) & 0x40) == (0, 0, 0)
    assert board.get(rtc.EXTI, 4) & 0xe000 == 0x2000
    assert board.get(rtc.EXTI + 8, 4) & 0x2000 == 0
    assert board.get(rtc.EXTI + 12, 4) & 0x2000
    assert not board.get(0x1000fa65)
    assert not board.get(0x40003800, 4) & 0x40
    assert not board.get(0x40003804, 4) & 0x40
    # Keep the actual GPIO/EXTI and SPI2 restore route. Stub the other drivers
    # from the inherited restart model and the LCD panel setup in 0x08030f14.
    native_restart = {0x08030f14, 0x0803b9c4, 0x0803b9b8, 0x0804005c, 0x0801af0c}
    at = board.at
    with patch.object(board, 'at', lambda pc, fn: at(pc, fn) if pc not in native_restart else None):
        lcd, pwm = wake.observe_restart(board)
    for address in (0x0803e484, 0x0803e508, 0x08036c28, 0x0801839c, 0x08018674, 0x08014204,
                    0x0803d988, 0x08036884, 0x08036ce0, 0x080341d8, 0x0801979c,
                    0x080305d4, 0x08030740, 0x08030668, 0x080307d8, 0x080307d4,
                    0x0803052c, 0x0803cc88, 0x08030fb0, 0x0803e6b0):
        board.at(address, board.stub)
    half.seed_ages(board, role)
    board.put(half.AGE, 4749, 2)
    board.put(0x200000d4, 6)
    board.put(0x200000d6, 8)
    board.put(0x20001532, 0)
    board.put(0x20000b71, 1)
    return board, lcd, pwm


def short_burst(board, selected=True):
    """Deliver PC13 at ISR entry. The first transaction sees SPI2 disabled."""
    assert board.pc == NATIVE_STOP
    assert board.get(rtc.EXTI, 4) & 0xe000 == 0x2000
    assert not board.get(0x40003800, 4) & 0x40
    assert board.interrupt(irq=GPIO_EXTI, pins=0x1000 if selected else 0x3000) == int(not selected)
    assert board.get(PC13_SAMPLE) == (1 if selected else 2)
    board.pc_pins = 0x3000


def counters(board):
    return board.get(half.AGE, 2), board.get(half.IDLE, 4)


def no_wake(board, lcd, pwm):
    assert not lcd and not any(pwm)
    assert board.get(lock.JOB) != 0xa7 and board.get(lock.FLAGS) & 0x30 == 0x10
    assert not board.get(GREEN, 2) & 0x40


def pm(board, *, stop=False):
    board.u.reg_write(UC_ARM_REG_LR, rtc.RET | 1)
    assert board.run(rtc.WORKER, rtc.RET) == (NATIVE_STOP if stop else rtc.RET)
    assert board.u.reg_read(UC_ARM_REG_PRIMASK) == int(stop and board.get(RTC_CARRY) != 0)
    assert board.get(rtc.B70) == int(stop)


def ready_led(board, allowed):
    board.put(0x20000b44, 1)
    wake.call(board, 0x0801876c)
    assert bool(board.get(GREEN, 2) & 0x40) == allowed


def stage_two():
    master = wake.shoe_bench(IMAGE, 3, dark=True)
    m = half.Memory(master)
    m.put(half.AGE, 4749, 2)  # Standby threshold for the fixture's setting.
    m.put(PROBE, 0x0102, 2)  # Active probe with two ticks left.
    master.call(0x08095604)  # Native tick_camera tail after probe countdown.
    result = master.uc.reg_read(UC_ARM_REG_R0)
    assert result == 1 and m.get(rtc.B70) == 0, (result, m.get(rtc.B70))
    print('PASS Master standby threshold with two probe ticks left returns 1 and defers STOP')

    for role in (0, 3):
        for brand in (2, 3):
            events = ('active B0', 'full shutter', 'idle B0', 'key', 'touch', 'no frame', 'glitch')
            if role == 0 and brand == 2:
                events += ('single-pin sync during probe',)
            for event in events:
                board, lcd, pwm = stop_board(role, brand)
                old = half.ages(board)
                initial_wfi = board.hits[rtc.DEEP]
                short_burst(board, selected=event != 'glitch')
                restored = board.run(board.pc, NATIVE_RESTORE)
                assert not board.get(0x1000fa66)
                if event == 'glitch':
                    assert restored == NATIVE_STOP and board.get(PROBE, 2) == 0
                    assert half.ages(board) == old and board.hits[NATIVE_RESTORE] == 0
                    print(f'PASS stage 2 role={role} brand={brand} bare PC13 glitch returns to WFI')
                    continue
                assert restored == NATIVE_RESTORE
                assert board.get(PROBE, 2) == 0x011e and not board.get(half.GRANT)
                assert wake.restore_and_service(board) == 0
                assert board.get(rtc.EXTI, 4) & 0xe000 == 0xa000
                assert board.get(0x40003800, 4) & 0x40
                assert board.get(0x40003804, 4) & 0x40
                assert half.ages(board) == old and board.get(0x20000b71) == 0
                no_wake(board, lcd, pwm)
                ready_led(board, False)
                pm(board)
                ack = []
                board.u.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: ack.append(v & 255),
                                 begin=shoe.DR, end=shoe.DR)
                if event in ('active B0', 'idle B0'):
                    half.send(board, half.b0(brand=brand, active=event == 'active B0'))
                    assert ack == [0xb0]
                elif event == 'full shutter':
                    half.send(board, bytes.fromhex('b6010020212223003e'))
                    assert ack == [0xb6] and board.get(lock.JOB) != 0xa7
                    if brand == 2:
                        board.put(0x20000b4a, 0x0a)
                        board.put(0x20000b5c, 50, 2)
                        output = optical_pulses(board)
                    else:
                        output = optical_boundary(board)
                    fired = trace(board, (0x08016894, 0x08017f24, 0x08018054, 0x080180d2,
                                          0x0801819e, 0x080139dc, 0x08013b70, NATIVE_RESET))
                    inject_shutter(board)
                    assert output == ([1, 0x10000] if brand == 2 else [0x08010888]), (
                                              output, [hex(a) for a in fired],
                                              board.get(rtc.FLAGS), board.get(0x20000ae3),
                                              board.get(0x200009ec), board.get(0x20000b44))
                elif event == 'single-pin sync during probe':
                    assert board.get(0x20000ae3) == 0
                    board.put(0x20000a23, 1)
                    board.put(0x20000b5c, 50, 2)
                    systick = 0xe000e010
                    board.u.hook_add(UC_HOOK_MEM_READ, lambda *_: board.put(systick, 0x10005, 4),
                                     begin=systick, end=systick)
                    pulses = []
                    board.u.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: pulses.append(v),
                                     begin=rtc.PA + 24, end=rtc.PA + 24)
                    calls = trace(board, (0x080180d2, NATIVE_RESET))
                    inject_shutter(board)
                    assert calls == [0x080180d2, NATIVE_RESET] and pulses == [1, 0x10000], (brand, calls, pulses)
                elif event == 'key':
                    half.send(board, half.b0(brand=brand, active=False))
                    assert ack == [0xb0] and board.get(PROBE) == 4
                    wake.call(board, 0x0801e0f4)
                    board.pc_pins &= ~0x1000
                    wake.call(board, 0x0801e0f4)  # t=0, latch the changed sample
                    for sample in range(1, 4):
                        wake.call(board, half.TICK)
                        wake.call(board, 0x0801e0f4)
                        assert (board.get(lock.JOB) == 0xa7) == (sample == 3)
                        if sample < 3:
                            pm(board)
                elif event == 'touch':
                    board.frame = wake.PACKET
                    board.at(0x0803ee28, board.bus)
                    wake.call(board, 0x0803089c)
                if event in ('active B0', 'full shutter', 'key', 'touch', 'single-pin sync during probe'):
                    verify_wake(board, old)
                    ready_led(board, True)
                    for _ in range(32):
                        wake.call(board, lock.DISPLAY)
                    assert lcd == [41] and pwm[-1] == 28
                    assert board.hits[rtc.DEEP] == initial_wfi
                else:
                    assert half.ages(board) == old
                    ticks = 4 if event == 'idle B0' else 30
                    assert board.get(PROBE) == ticks
                    for elapsed in range(1, ticks + 1):
                        wake.call(board, half.TICK)
                        assert board.get(PROBE, 2) == ((ticks - elapsed) | (0x100 if elapsed < ticks else 0))
                        no_wake(board, lcd, pwm)
                        if elapsed < ticks:
                            ready_led(board, False)
                        pm(board, stop=elapsed == ticks)
                    assert board.hits[rtc.DEEP] == initial_wfi + 1
                    idle_increment = ticks if role == 0 else 0
                    assert counters(board) == (old[0], old[1] + idle_increment)
                    if role == 3:
                        assert board.get(0x20000abe, 2) == old[3] + ticks
                    assert board.hits[NATIVE_RESTORE] == 1
                print(f'PASS stage 2 role={role} brand={brand} {event}')


def repeated_idle():
    for role in (0, 3):
        board, lcd, pwm = stop_board(role, 3)
        ack = []
        board.u.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: ack.append(v & 255),
                         begin=shoe.DR, end=shoe.DR)
        completed = trace(board, (0x0802f038,))
        pause = False
        board.at(NATIVE_RESTORE, lambda _: board.u.emu_stop() if pause else None)
        for poll in range(1, 5):
            saved = counters(board)
            short_burst(board)
            pause = True
            assert board.run(board.pc, NATIVE_RESTORE) == NATIVE_RESTORE
            pause = False
            assert wake.restore_and_service(board) == 0
            frame = half.b0(brand=3, active=False, variant=poll)
            half.send(board, frame[:-1] + bytes([frame[-1] ^ 1]))
            assert len(ack) == poll - 1 and board.get(PROBE) == 30
            half.send(board, frame)
            assert ack == [0xb0] * poll and board.get(PROBE) == 4
            assert counters(board) == saved
            for ticks_left in (3, 2, 1, 0):
                wake.call(board, half.TICK)
                assert board.get(PROBE) == ticks_left
                no_wake(board, lcd, pwm)
                pm(board, stop=ticks_left == 0)
            assert board.hits[rtc.DEEP] == 1 + poll and len(completed) == poll
        print(f'PASS role={role} four consecutive Sony idle B0 polls, one restore and one WFI per ACK')


def rtc_heartbeat():
    for role in (0, 3):
        for brand in (2, 3):
            board, lcd, pwm = stop_board(role, brand)
            # Quiet STOP first, then two polls on one alarm period.
            old = len(board.writes)
            board.interrupt()
            board.enter_deep(board.pc)
            native_led = [(pc, value & 0x40) for pc, addr, value in board.writes[old:]
                          if addr == GREEN and pc in (0x0802efd2, 0x0802f02a)]
            assert native_led == [(0x0802efd2, 0x40), (0x0802f02a, 0)]
            rearm_count = board.hits[rtc.REARM]
            rtc_writes = len(board.rtc_writes)
            completed = trace(board, (0x0802f038,))
            pause = False
            board.at(NATIVE_RESTORE, lambda _: board.u.emu_stop() if pause else None)
            for poll in range(2):
                short_burst(board)
                pause = True
                assert board.run(board.pc, NATIVE_RESTORE) == NATIVE_RESTORE
                pause = False
                assert wake.restore_and_service(board) == 0
                assert board.get(RTC_CARRY) == 1
                assert board.get(rtc.BDCR, 4) & 0x8000 and not board.nvic[1] & (1 << 9)
                half.send(board, half.b0(brand=brand, active=False, variant=poll))
                for ticks_left in (3, 2, 1, 0):
                    wake.call(board, half.TICK)
                    pm(board, stop=ticks_left == 0)
                assert board.nvic[1] & (1 << 9)
                assert board.hits[rtc.REARM] == rearm_count and len(board.rtc_writes) == rtc_writes
            assert len(completed) == 2
            old = len(board.writes)
            board.interrupt()
            assert board.run(board.pc, NATIVE_STOP) == NATIVE_STOP
            assert board.hits[rtc.REARM] == rearm_count + 1 and not board.get(RTC_CARRY)
            assert [(pc, value & 0x40) for pc, addr, value in board.writes[old:]
                    if addr == GREEN and pc in (0x0802efd2, 0x0802f02a)] == [
                (0x0802efd2, 0x40), (0x0802f02a, 0)]
            no_wake(board, lcd, pwm)
            print(f'PASS role={role} brand={brand} RTC heartbeat and calendar carried across idle polls')


def rtc_pending_at_probe_exit():
    board, lcd, pwm = stop_board(0, 3)
    short_burst(board)
    assert board.run(board.pc, NATIVE_RESTORE) == NATIVE_RESTORE
    assert wake.restore_and_service(board) == 0
    half.send(board, half.b0(brand=3, active=False))
    for _ in range(4):
        wake.call(board, half.TICK)
    # RTC reached its previously armed match while NVIC IRQ41 was masked.
    board.rtc[rtc.TR] = 1
    board.alarm = 0x100
    board.pending = 1 << 17
    assert board.get(RTC_CARRY) == 1 and not board.nvic[1] & (1 << 9)
    board.u.reg_write(UC_ARM_REG_LR, rtc.RET | 1)
    pause = True
    board.at(0x0802ef2e, lambda _: board.u.emu_stop() if pause else None)
    end = board.run(rtc.WORKER, 0x0802ef2e)
    assert end == 0x0802ef2e, (hex(end), board.get(rtc.B70), board.get(PROBE, 4))
    pause = False
    assert board.pending == 1 << 17 and board.alarm == 0x100
    assert board.nvic[1] & (1 << 9) and board.u.reg_read(UC_ARM_REG_PRIMASK) == 0
    # Model hardware exception entry immediately after CPSIE, preserving
    # the suspended thread context and the pending alarm flags.
    context = board.u.context_save()
    board.u.reg_write(UC_ARM_REG_XPSR, (1 << 24) | (16 + 41))
    board.u.reg_write(UC_ARM_REG_SP, rtc.STACK - 0x1000)
    board.u.reg_write(UC_ARM_REG_LR, rtc.RET | 1)
    vector, = unpack_from('<I', board.image, (16 + 41) * 4)
    assert board.run(vector, rtc.RET) == rtc.RET
    assert not board.alarm and not board.pending and board.get(rtc.COUNT, 2) == 1
    board.u.context_restore(context)
    before = board.hits[rtc.DEEP]
    writes = len(board.writes)
    assert board.run(board.pc, NATIVE_STOP) == NATIVE_STOP
    assert board.hits[rtc.DEEP] == before + 1 and board.get(RTC_CARRY) == 0
    assert [(pc, val & 0x40) for pc, addr, val in board.writes[writes:]
            if addr == GREEN and pc in (0x0802efd2, 0x0802f02a)] == [
        (0x0802efd2, 0x40), (0x0802f02a, 0)]
    no_wake(board, lcd, pwm)
    print('PASS RTC alarm pending during idle probe reaches native heartbeat before the next WFI')


def compare_hardware_v1():
    delta = HERE / 'hardware-v1-delta.tsv'
    hardware = bytearray(build.PARENT.read_bytes())
    previous_end = 0
    for row in delta.read_text().splitlines()[1:]:
        lo, hi, _, before, after = row.split('\t')
        start, end = int(lo, 16), int(hi, 16)
        assert previous_end <= start < end <= len(hardware)
        assert hardware[start:end] == bytes.fromhex(before)
        replacement = bytes.fromhex(after)
        assert len(replacement) == end - start
        hardware[start:end] = replacement
        previous_end = end
    assert sha256(hardware).hexdigest() == 'b6ac8969a63872f263ebfa255bdfb548556ed0abc8aa7685773ed0ff24abea0c'
    with TemporaryDirectory(prefix='it32-hardware-replay-') as directory:
        image = Path(directory) / 'hardware-tested.bin'
        image.write_bytes(hardware)
        with patch.object(half, 'IMAGE', image):
            for mask in (0x4000, 0x6000):
                board, lcd, pwm = half.prepare_stop_camera(0)
                half.seed_ages(board, 0)
                board.put(half.AGE, 4749, 2)
                board.put(0x200000d4, 6)
                board.put(0x200000d6, 8)
                board.put(0x20001532, 0)
                initial_rearm = board.hits[rtc.REARM]
                wake.idle.deep.inject(board, mask, False)
                assert board.get(0x1000fa66) == int(mask == 0x6000)
                end = board.run(board.pc, NATIVE_RESTORE)
                if mask == 0x4000:
                    assert end == NATIVE_STOP and board.hits[rtc.REARM] == initial_rearm
                    print('PASS V1 PB14 alone with PC13 high retains the RTC deadline')
                    continue
                assert end == NATIVE_RESTORE and wake.restore_and_service(board) == 0
                half.send(board, half.b0(active=False))
                assert board.get(PROBE) == 4
                for _ in range(4):
                    wake.call(board, half.TICK)
                pm(board, stop=True)
                assert board.hits[rtc.REARM] == initial_rearm + 1 and not lcd and not any(pwm)
                print('PASS V1 coincident PC13/PB14 plus idle B0 restarts the RTC deadline')
        for path in (build.PARENT, image, IMAGE):
            board = wake.shoe_bench(path, 0)
            m = half.Memory(board)
            half.configure_camera(board, 0, 2)
            board.wake_frame()
            m.put(0x20000b44, 0)
            saved = half.seed_ages(board, 0)
            pulses = optical_pulses(board)
            inject_shutter(board)
            assert not pulses and (m.get(lock.JOB) == 0xa7) == (path == image)
            assert (half.ages(board) != saved) == (path == image)
    print('PASS exact hardware-tested V1 reproduces Nikon wake without PA0 at its native unready gate')


def shutdown_gate():
    board = wake.shoe_bench(IMAGE, 0)
    m = half.Memory(board)
    half.configure_camera(board, 0, 3)
    board.wake_frame()
    saved = half.seed_ages(board, 0)
    m.put(rtc.B73, 1)
    optical_boundary(board)
    calls = trace(board, (0x08018054, NATIVE_RESET))
    inject_shutter(board)
    assert calls == [0x08018054]
    assert half.ages(board) == saved and m.get(lock.JOB) != 0xa7
    for role, shutdown in ((4, False), (0, True), (3, True)):
        deep = wake.idle.deep.asleep(role, shutdown, IMAGE)
        assert deep.get(rtc.EXTI, 4) & 0xc000 == 0 and deep.get(0x1000fa65) == 0
    print('PASS shutdown and receiver STOP leave the camera data monitor and X-sync masked')


def rewrite(source, changes):
    for before, after in changes:
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    return source


def run_function(module, name, changes, *args):
    """Reuse an upstream test with case-specific fixture edits in memory."""
    source = rewrite(getsource(getattr(module, name)), changes)
    scope = dict(vars(module))
    exec(compile(source, module.__file__, 'exec'), scope)
    return scope[name](*args)


def inherited_shutter():
    run_function(half, 'shutter', (
        ("accepted = role in (0, 3) and case in ('TTL', 'M')",
         "sync = case not in ('unarmed', 'B6 only', 'PB15 high')\n"
         "                accepted = role in (0, 3) and sync and case != 'disabled'\n"
         "                driver = 0x08010888 if case == 'M' else 0x0800ed1c\n"
         "                assert output == ([driver] if sync and case != 'disabled' else []), output"),
        ("                    assert output == [0x0800ed1c if case == 'TTL' else 0x08010888], output\n", ""),
        ('lit/dark TTL, M and seven nonqualifying paths', 'lit/dark sync, optical gating and nonqualifying events'),
    ))


def residency_adapter():
    """Extend the old PC13-low replay to the new 30-tick return to WFI."""
    edits = (
        ('            call(b,shoe.TICK)\n            b.u.reg_write',
         '            assert b.get(PROBE, 2) == 0x011e\n'
         '            for _ in range(29):\n'
         '                call(b,shoe.TICK)\n'
         '                pm(b)\n'
         '            call(b,shoe.TICK)\n'
         '            b.u.reg_write'),
        ('partial+(50 if irq==41 else 1)', 'partial+(50 if irq==41 else 30)'),
        ('(0 if role==3 else 50 if irq==41 else 1)', '(0 if role==3 else 50 if irq==41 else 30)'),
    )
    source = rewrite(getsource(original_residency), edits)
    scope = dict(vars(wake), PROBE=PROBE, pm=pm)
    exec(compile(source, wake.__file__, 'exec'), scope)
    return scope['residency']


def inherited_stop_off():
    run_function(half, 'stop_auto_off', (
        ('b.put(0x20000abe, 2949, 2)', 'b.put(0x20000abe, 2946, 2)'),
        ('b.put(IDLE, 89949, 4)', 'b.put(IDLE, 89946, 4)'),
        ('send(b, b0())', 'send(b, b0(active=False))'),
        ('        wake.call(b, TICK)', '        for _ in range(4):\n            wake.call(b, TICK)'),
        ('PC13/dark B0 keepalive', 'PC13/dark idle B0'),
    ))


def godox_page(digest):
    source_path = GODOX / 'verify.py'
    with TemporaryDirectory(prefix='it32-standby-page-') as directory:
        source = rewrite(source_path.read_text(), (
            ('IMAGE = build.IMAGE', f'IMAGE = Path({str(IMAGE)!r})'),
            ('pool_end=0x1000FA38', 'pool_end=0x1000FA34'),
            ("IMAGE.parent / f'protocol-{suffix}.png'",
             f"Path({directory!r}) / f'protocol-{{suffix}}.png'"),
        ))
        scope = {'__file__': str(source_path), '__name__': 'standby_godox_verify'}
        exec(compile(source, str(source_path), 'exec'), scope)
        remember_build = build.load('standby_remember_build', ROOT / 'it32-remember/build.py')
        with patch.dict(sys.modules, {'build': remember_build}):
            scope['page_checks'](digest)


original_residency = wake.residency

REGRESSION_NAMES = ('role-cycle', 'home-step', 'home-step-standby', 'master-relight', 'home-step-legacy')


def source_regression(name, image=IMAGE):
    adapter = build.load('halfshutter_regressions', HALF / 'regressions.py')
    adapter.IMAGE = image
    if name == 'role-cycle':
        print('Role-cycle with the 12-byte heap reservation')
        remember_build = build.load('standby_remember_build', ROOT / 'it32-remember/build.py')
        with patch.dict(sys.modules, {'build': remember_build}):
            adapter.run_source('it32-role-cycle/test_cycle.py', [image],
                               [('pool_end=0x1000fa40', 'pool_end=0x1000fa34')])
        return
    if name == 'home-step-standby':
        # Supply the same 30-tick residency fixture to the imported regression.
        adapter.run_source('it32-home-step-standby/verify.py', changes=[
            ("fixed = here/'candidate/iT32_V1.18.bin'", f'fixed = Path({str(image)!r})'),
            ("pin = 'bad6c6f14dad4edacb6b87db6f61f4569c15b3610fc80e0c2dcd8c1e58f3508a'",
             f'pin = {sha256(image.read_bytes()).hexdigest()!r}'),
            ("spec.loader.exec_module(wake)", "spec.loader.exec_module(wake)\n"
             "from __main__ import residency_adapter\nwake.residency = residency_adapter()"),
        ])
        return
    try:
        adapter.run(name)
    except SystemExit as status:
        if status.code not in (None, 0):
            raise


def legacy_parity():
    args = [sys.executable, '-Bu', __file__, '--legacy-image']
    baseline = run([*args, str(build.PARENT)], capture_output=True, text=True)
    candidate = run([*args, str(IMAGE)], capture_output=True, text=True)
    witness = 'tap();wait(301);tap(); assert b.byte(mode)==1;wait(400)'
    assert baseline.returncode == candidate.returncode == 1
    for result in (baseline, candidate):
        assert witness in result.stderr and result.stderr.endswith('AssertionError\n'), result.stderr
    print('PASS historical Home Step parity. The raw 301 ms timing assertion fails on both images.')


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('section', nargs='*')
    parser.add_argument('--legacy-image', type=Path, help='run the historical Home Step fixture verbatim')
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    if args.legacy_image:
        source_regression('home-step-legacy', args.legacy_image)
        return
    digest, symbols = package()
    wake.residency = residency_adapter()
    tests = (
        ('cold', cold_init), ('audit', lambda: provenance(symbols)),
        ('stage1', stage_one), ('native-optical', native_nikon_output),
        ('stage2', stage_two), ('idle-polls', repeated_idle), ('heartbeat', rtc_heartbeat),
        ('rtc-pending', rtc_pending_at_probe_exit), ('hardware-v1', compare_hardware_v1),
        ('shutdown', shutdown_gate), ('page', lambda: godox_page(digest)),
        ('power', half.power_matrix), ('power-tail', half.downstream_power),
        ('camera', half.foreground_camera), ('silence', half.light_silence),
        ('spi', half.spi_chatter), ('shutter', inherited_shutter),
        ('inputs', half.foreground_inputs), ('stop', half.stop_inputs),
        ('stop-camera', half.stop_camera), ('stop-off', inherited_stop_off),
        ('dock', half.dock), ('rf', half.rf_packets), ('background', half.background_tails),
        ('deadline', half.deadline_with_traffic),
    )
    names = {name for name, _ in tests} | set(REGRESSION_NAMES)
    for name in args.section:
        if name not in names:
            parser.error(f'unknown section {name!r}')
    for name, test in tests:
        if not args.section or name in args.section:
            print(f'\nRunning {name}')
            test()
            print(f'PASS suite {name}')
    for name in REGRESSION_NAMES:
        if args.section == [name] and name != 'home-step-legacy':
            source_regression(name)
            print(f'PASS suite {name}')
        elif not args.section or name in args.section:
            print(f'\nRunning {name}')
            if name == 'home-step-legacy':
                legacy_parity()
                print(f'PASS suite {name}')
            else:
                run([sys.executable, '-Bu', __file__, name], check=True)


if __name__ == '__main__':
    main()
