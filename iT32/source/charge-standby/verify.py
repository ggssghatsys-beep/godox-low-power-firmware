"""Replay the charging, optical standby, menu and wake behavior of the sealed BIN."""
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from struct import unpack_from
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True


def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = load('charge_build', Path(__file__).with_name('build.py'))
v2 = load('standby_verify', build.FIXTURE_ROOT / 'it32-standby-fix/verify.py')
half, wake, rtc, lock = v2.half, v2.wake, v2.rtc, v2.lock
fw = half.F
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R4, UC_ARM_REG_SP, UC_ARM_REG_XPSR,
)

PH0 = rtc.PH + 16
CHARGE_FLAG, OPTICAL_MODE = 0x200000a1, 0x20000b83
NATIVE_MINUTES, NATIVE_TICKS, OFF_REQUEST = 0x20000ab1, 0x20000abe, 0x20000ab2
MENU_OFF, MENU_SCREEN = 0x20001533, 0x20001534
RTC_OFF, STOP_RESTORE = 0x08095a0a, 0x0802f034


def check_package():
    parent, image = build.PARENT.read_bytes(), build.IMAGE.read_bytes()
    code, symbols = build.compile_overlay()
    assert image == build.overlay(parent, code, symbols)
    assert image[build.APP_SIZE:build.SEAL] == parent[build.APP_SIZE:build.SEAL]
    assert image[build.SEAL + 16:] == parent[build.SEAL + 16:]
    assert md5(image[:build.SEAL]).digest() == image[build.SEAL:build.SEAL + 16]
    digest = sha256(image).hexdigest()
    assert build.IMAGE.with_name('SHA256SUMS.txt').read_text() == f'{digest}  {build.IMAGE.name}\n'
    fw.PINS[build.IMAGE] = digest
    print(f'PASS deterministic package, embedded X5 binaries, and seals {digest}')


def foreground(role, standby=True, setting=2):
    board = fw.prepare(build.IMAGE, False, standby, setting)
    board.put(rtc.ROLE, role)
    board.put(0x20000ad6, 770, 2)
    board.put(fw.DRIVER + 48, 0x0808eef3, 4)
    board.put(lock.PWM, 28, 4)
    return board


def advance(board, ticks):
    # The unmodified WFI and the probe wrapper can leave different saved PCs.
    board.u.reg_write(UC_ARM_REG_SP, fw.STACK)
    board.u.reg_write(UC_ARM_REG_R4, ticks)
    board.u.emu_start(fw.DRIVER | 1, fw.DRIVER + 28, count=ticks * 4500 + 15000000)
    pc = board.u.reg_read(UC_ARM_REG_PC)
    return pc


def limits(board, role, setting):
    if role == 3:
        board.put(NATIVE_MINUTES, setting * 30 - 1)
        board.put(NATIVE_TICKS, 2999, 2)
    else:
        board.put(half.OWNER, role + 1)
        board.put(half.SETTING, setting)
        board.put(half.IDLE, setting * 90000 - 1, 4)


def charging():
    for role in (0, 3, 4):
        for screen in (0, 4):
            board = foreground(role)
            board.put(MENU_SCREEN, screen)
            board.put(PH0, 0, 4)
            assert advance(board, 5000) == fw.DRIVER + 28
            assert board.get(CHARGE_FLAG) & 8
            assert board.get(lock.PWM, 4) == 0 and not board.get(rtc.B70)
            assert not board.get(half.AGE, 2) and not board.get(half.IDLE, 4)
            assert board.get(MENU_OFF) == 2
        # A raw attachment just before STOP also cancels an already queued auto-off.
        board = foreground(role)
        assert advance(board, 4748) == fw.DRIVER + 28
        limits(board, role, 2)
        board.put(OFF_REQUEST, 1)
        board.put(PH0, 0, 4)
        assert advance(board, 1) == fw.DRIVER + 28
        assert not board.get(OFF_REQUEST) and not board.get(rtc.B70)
        assert board.get(MENU_OFF) == 2
        # Release the actual input and exercise the debounce exit.
        assert advance(board, 40) == fw.DRIVER + 28
        board.put(PH0, 1, 4)
        assert advance(board, 30) == fw.DRIVER + 28
        assert not board.get(CHARGE_FLAG) & 8
        assert board.get(half.IDLE, 4) < 30 and board.get(NATIVE_TICKS, 2) < 30
    print('PASS USB while awake: raw attach, debounce, screen off, no STOP or auto-off, fresh age on unplug')


def optical():
    for mode in (0, 1, 2):
        board = foreground(0)
        board.put(0x200000d2, 4)
        board.put(0x20001530, mode)
        board.put(OPTICAL_MODE, mode)
        board.call(0x0802ed94)
        assert advance(board, 4748) == fw.DRIVER + 28
        assert board.get(lock.PWM, 4) == 0
        result = advance(board, 1)
        if mode:
            assert result == fw.DRIVER + 28 and not board.get(rtc.B70)
            assert board.get(OPTICAL_MODE) == mode
            assert board.get(0x40013c00, 4) & 4, 'optical EXTI2 stays enabled'
            # Optical standby protection leaves the menu auto-off active.
            limits(board, 0, 2)
            assert advance(board, 1) == fw.OFF
        else:
            assert result in (fw.WFI, fw.WFI + 2)
    print('PASS S1/S2 keep EXTI2 live after the display and STOP deadlines, and respect automatic off')


def off_at_boundary():
    for role in (0, 3, 4):
        for setting in range(5):
            board = foreground(role, standby=False, setting=setting)
            for usb in (False, True):
                if setting:
                    limits(board, role, setting)
                else:
                    board.put(half.IDLE, 400000, 4)
                    board.put(NATIVE_MINUTES, 120)
                board.put(PH0, int(not usb), 4)
                result = advance(board, 1)
                assert result == (fw.OFF if setting and not usb else fw.DRIVER + 28), (role, setting, usb, hex(result))
                assert board.get(MENU_OFF) == setting
    print('PASS foreground menu OFF, 30, 60, 90 and 120 min, roles 0/3/4, with and without USB')


def interrupt_usb(board):
    line, irq = 1, 6
    assert board.get(rtc.EXTI, 4) & line and board.nvic[0] & (1 << irq)
    board.ph_high = False
    board.pending = line
    saved = board.u.context_save()
    vector = unpack_from('<I', board.image, (16 + irq) * 4)[0]
    board.u.reg_write(UC_ARM_REG_XPSR, (1 << 24) | (irq + 16))
    board.u.reg_write(UC_ARM_REG_SP, rtc.STACK - 0x1000)
    board.u.reg_write(UC_ARM_REG_LR, rtc.RET | 1)
    assert board.run(vector, rtc.RET) == rtc.RET and not board.pending
    board.u.context_restore(saved)


def stop_charge():
    for role in (0, 3):
        board = wake.idle.deep.asleep(role, image=build.IMAGE)
        lcd, pwm = wake.observe_restart(board)
        half.seed_ages(board, role)
        board.put(MENU_OFF, 2)
        interrupt_usb(board)
        assert board.run(board.pc, STOP_RESTORE) == STOP_RESTORE
        assert wake.restore_and_service(board) == 0
        assert not lcd and not any(pwm) and not board.get(rtc.B70)
        assert not board.get(half.AGE, 2) and not board.get(half.IDLE, 4)
        assert board.get(MENU_OFF) == 2

        # Simultaneous SET and USB must take the existing user-wake route.
        board = wake.idle.deep.asleep(role, image=build.IMAGE)
        lcd, pwm = wake.observe_restart(board)
        board.pc_pins &= ~0x1000
        interrupt_usb(board)
        assert board.run(board.pc, STOP_RESTORE) == STOP_RESTORE
        assert wake.restore_and_service(board) == 0xa7
        assert lcd == [41] and pwm[-1] == 28

        # Model attachment after RTC arbitration and before its off dispatcher.
        for usb in (False, True):
            board = wake.idle.deep.asleep(role, image=build.IMAGE)
            board.put(0x200000d5, 7)
            board.put(MENU_OFF, 2)
            board.put(half.SETTING, 2)
            board.put(half.IDLE, 180000 - 50, 4)
            board.put(NATIVE_MINUTES, 59)
            board.put(NATIVE_TICKS, 2950, 2)
            board.interrupt(irq=41, pins=0x3000)
            halt = board.u.hook_add(UC_HOOK_CODE, lambda u, *_: u.emu_stop(), begin=RTC_OFF, end=RTC_OFF)
            result = board.run(board.pc, RTC_OFF)
            board.u.hook_del(halt)
            assert result == RTC_OFF, (role, usb, hex(result), board.get(rtc.COUNT, 2), board.hits)
            board.ph_high = not usb
            result = board.run(RTC_OFF, rtc.OFF)
            assert result == (rtc.DEEP + 2 if usb else rtc.OFF), (role, usb, hex(result))
    print('PASS USB insertion during STOP restores in darkness, SET still grants LCD, RTC off respects menu and USB')


def inherit_wake():
    original_shoe_bench = wake.shoe_bench

    def with_usb_disconnected(*args, **kwargs):
        bench = original_shoe_bench(*args, **kwargs)
        bench.put(PH0, 'I', 1)
        return bench

    with patch.object(v2, 'IMAGE', build.IMAGE), patch.object(half, 'IMAGE', build.IMAGE), \
            patch.object(wake, 'shoe_bench', with_usb_disconnected), \
            patch.object(wake, 'residency', v2.residency_adapter()):
        half.foreground_camera()
        v2.inherited_shutter()
        half.foreground_inputs()
        half.stop_inputs()
        half.stop_camera()
        v2.inherited_stop_off()
        half.deadline_with_traffic()
        v2.rtc_heartbeat()
    print('PASS release regressions for camera, local input, display, RTC and auto-off policy')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    check_package()
    tests = (charging, optical, off_at_boundary, stop_charge, inherit_wake)
    selected = sys.argv[1:]
    if set(selected) - {test.__name__ for test in tests}:
        raise SystemExit('Unknown test name')
    for test in tests:
        if not selected or test.__name__ in selected:
            test()
