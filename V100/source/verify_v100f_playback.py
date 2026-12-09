"""Verify the Fuji playback hypothesis and the ordinary controls on the BIN."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

from build_v100f_hotshoe import build as build_extended_m
from build_v100f_playback import (
    BOOT, CLOCK_MS, DEFAULT_POWER, HOLD_MS, PHASE, ROLE_RESET, build, patch_plan,
)
from verify_v100f_hotshoe import (
    FRAME, POWER, REPLY_POWER, ROLE, UC_ARM_REG_R4, UC_ARM_REG_R5,
    UC_ARM_REG_R6, Flash, verify_local_controls,
    verify_scratch_registers,
)

DISPATCH = 0x080195AA
DISPATCH_DONE = 0x08019482
HOTSHOE_STATE = 0x200003CC
B7_FLAGS = (0x15, 0x1D, 0x1F, 0x24)
NATIVE_SEND = 0x080151A0
NATIVE_DELAY = 0x08025094


def set_clock(lamp, milliseconds):
    lamp.cpu.mem_write(CLOCK_MS, pack("<I", milliseconds & 0xFFFFFFFF))


def pause(lamp):
    calls = []

    def skip_hardware(cpu, address, size, data):
        calls.append(address)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for flag in B7_FLAGS:
        lamp.byte(HOTSHOE_STATE + flag, 1)
    lamp.cpu.mem_write(FRAME, b"\xb7" + b"\x00" * 23)
    lamp.cpu.reg_write(UC_ARM_REG_R4, 0)
    lamp.cpu.reg_write(UC_ARM_REG_R5, FRAME)
    lamp.cpu.reg_write(UC_ARM_REG_R6, HOTSHOE_STATE)
    hooks = [
        lamp.cpu.hook_add(UC_HOOK_CODE, skip_hardware, begin=address, end=address)
        for address in (NATIVE_SEND, NATIVE_DELAY)
    ]
    lamp.run(DISPATCH, DISPATCH_DONE)
    for hook in hooks:
        lamp.cpu.hook_del(hook)

    assert all(lamp.byte(HOTSHOE_STATE + flag) == 0 for flag in B7_FLAGS)
    if lamp.byte(ROLE) == 3:
        assert calls == [NATIVE_SEND, NATIVE_DELAY, NATIVE_SEND, NATIVE_DELAY, NATIVE_SEND]
    else:
        assert calls == []


def verify_image(baseline, patched):
    assert build(baseline) == patched
    unchanged = bytearray(patched)
    for offset, data in patch_plan(baseline):
        unchanged[offset:offset + len(data)] = baseline[offset:offset + len(data)]
    assert bytes(unchanged) == baseline


def verify_resumption(previous, patched):
    old = Flash(previous, 90)
    pause(old)
    assert old.b0(DEFAULT_POWER) == (DEFAULT_POWER, DEFAULT_POWER)

    for power in range(101):
        lamp = Flash(patched, power)
        timing = lamp.timing()
        writes = []

        def trace_write(cpu, access, address, size, value, data):
            writes.append(value & 0xFF)

        for address in (POWER, REPLY_POWER):
            lamp.cpu.hook_add(UC_HOOK_MEM_WRITE, trace_write, begin=address, end=address)

        set_clock(lamp, 1_000)
        pause(lamp)
        assert lamp.byte(PHASE) == 1
        set_clock(lamp, 121_000)  # A long playback does not use up the resume window.
        assert lamp.b0(DEFAULT_POWER, valid=False) == (power, power)
        assert lamp.b0(DEFAULT_POWER, gate=0) == (power, power)
        assert lamp.byte(PHASE) == 1
        for elapsed in (0, 40, 130, HOLD_MS - 1):
            set_clock(lamp, 121_000 + elapsed)
            assert lamp.b0(DEFAULT_POWER) == (power, power), (power, elapsed)
            assert lamp.timing() == timing
            status = lamp.d1()
            assert status[14] == power
            assert status[23] == (0xD1 + sum(status[:23])) & 0xFF

        assert writes and all(value == power for value in writes), (power, writes)
        # Existing extended-M precedence still applies past the window.
        restored = power if power > 90 else DEFAULT_POWER
        set_clock(lamp, 121_000 + HOLD_MS)
        assert lamp.b0(DEFAULT_POWER) == (restored, restored), power
        assert lamp.byte(PHASE) == 0
    print("PASS 101 M codes, long pause, repeated defaults, D1/timing, exact window expiry")


def verify_resume_echo(patched):
    for power in range(DEFAULT_POWER + 1, 101):
        for marker in ("B7", "B0 falling edge"):
            lamp = Flash(patched, power)
            if marker == "B7":
                pause(lamp)
            else:
                lamp.b0(power, gate=0)
                lamp.b0(power, valid=False)
            timing = lamp.timing()
            # The Fuji parser caps body input at 90; local extended M can reach 100.
            echo = min(power, 90)
            for elapsed, incoming in ((0, echo), (1, 80), (900, echo), (1199, 80)):
                set_clock(lamp, 5000 + elapsed)
                assert lamp.b0(incoming) == (power, power), (power, marker, elapsed)
                assert lamp.d1()[14] == power
                assert lamp.timing() == timing
            set_clock(lamp, 5000 + HOLD_MS)
            assert lamp.b0(echo) == (power, power)
            assert lamp.byte(PHASE) == 0
            expected = power if power > 90 else DEFAULT_POWER
            assert lamp.b0(DEFAULT_POWER) == (expected, expected)
    lamp = Flash(patched, 90)
    pause(lamp)
    lamp.b0(90)
    assert lamp.b0(87) == (87, 87)
    assert lamp.b0(80) == (80, 80)
    print("PASS all 20 M codes below 1/256, echo before default, timing, expiry and body edits")


def verify_ordinary_changes(previous, patched):
    for power in (0, 70, 80, *range(81, 101), 0xFF):
        for incoming in (0, 77, 80, 90, 100, 0xFF):
            assert Flash(previous, power).b0(incoming) == Flash(patched, power).b0(incoming)
    assert Flash(patched, 90).b0(DEFAULT_POWER) == (DEFAULT_POWER, DEFAULT_POWER)
    for power in (0, 70, 81, 87, 90):
        lamp = Flash(patched, power)
        pause(lamp)
        assert lamp.b0(77) == (77, 77)
        assert lamp.byte(PHASE) == 0
        assert lamp.b0(DEFAULT_POWER) == (DEFAULT_POWER, DEFAULT_POWER)

    lamp = Flash(patched, 90)
    pause(lamp)
    assert lamp.b0(DEFAULT_POWER) == (90, 90)
    assert lamp.local(brighter=True, step=3) == 87
    assert lamp.b0(DEFAULT_POWER) == (87, 87)
    assert lamp.d1()[14] == 87
    print("PASS ordinary camera edits, immediate non-default edits, lamp edits during guard")

    for settings in ({"mode": 0}, {"mode": 2}, {"flags": 5}, {"flags": 9}):
        lamp = Flash(patched, 90)
        pause(lamp)
        assert lamp.b0(DEFAULT_POWER, **settings) == Flash(previous, 90).b0(
            DEFAULT_POWER, **settings
        )
        assert lamp.byte(PHASE) == 0

    lamp = Flash(patched, 90)
    lamp.byte(ROLE, 2)
    pause(lamp)
    assert lamp.byte(PHASE) == 0
    lamp = Flash(patched, 90)
    lamp.byte(0x200004C3, 0)
    pause(lamp)
    assert lamp.byte(PHASE) == 0
    print("PASS camera TTL/Multi, grouped messages and role restrictions")


def verify_control_valid_edge(patched):
    fresh = Flash(patched, 90)
    assert fresh.b0(DEFAULT_POWER, valid=False) == (90, 90)
    assert fresh.byte(PHASE) == 0
    assert fresh.b0(DEFAULT_POWER) == (DEFAULT_POWER, DEFAULT_POWER)

    for power in (0, 70, 81, 87, 90, 91, 93, 97, 100):
        for gate in (0, 1):
            lamp = Flash(patched, power)
            set_clock(lamp, 100)
            assert lamp.b0(power, gate=0) == (power, power)
            assert lamp.b0(DEFAULT_POWER, valid=False, gate=gate) == (power, power)
            assert lamp.byte(PHASE) == 1
            set_clock(lamp, 1_000)
            assert lamp.b0(DEFAULT_POWER, gate=gate) == (power, power)
            set_clock(lamp, 1_600)
            assert lamp.b0(DEFAULT_POWER, gate=gate) == (power, power)
            set_clock(lamp, 1_000 + HOLD_MS - 1)
            assert lamp.b0(DEFAULT_POWER, gate=gate) == (power, power)
            set_clock(lamp, 1_000 + HOLD_MS)
            expected = DEFAULT_POWER if gate and power <= 90 else power
            assert lamp.b0(DEFAULT_POWER, gate=gate) == (expected, expected)

    # Repeated invalid control never starts the timer. A real new falling
    # edge during a previous window is a separate pause.
    lamp = Flash(patched, 87)
    lamp.b0(87)
    lamp.b0(DEFAULT_POWER, valid=False)
    set_clock(lamp, 100_000)
    lamp.b0(DEFAULT_POWER, valid=False)
    assert lamp.byte(PHASE) == 1
    assert lamp.b0(DEFAULT_POWER) == (87, 87)
    set_clock(lamp, 100_100)
    assert lamp.b0(DEFAULT_POWER, valid=False) == (87, 87)
    assert lamp.byte(PHASE) == 1
    assert lamp.b0(DEFAULT_POWER, valid=False) == (87, 87)
    set_clock(lamp, 101_350)
    assert lamp.b0(DEFAULT_POWER) == (87, 87)
    assert lamp.byte(PHASE) == 2
    assert lamp.b0(70) == (70, 70)
    assert lamp.byte(PHASE) == 0
    assert lamp.b0(DEFAULT_POWER) == (DEFAULT_POWER, DEFAULT_POWER)
    print("PASS lost/restored B0 control without B7, both step modes and late default writes")


def verify_reset_and_wrap(patched):
    for entry, continuation in ((BOOT, BOOT + 4), (ROLE_RESET - 4, ROLE_RESET + 4)):
        lamp = Flash(patched, 90)
        lamp.byte(PHASE, 2)
        lamp.run(entry, continuation)
        assert lamp.byte(PHASE) == 0

    lamp = Flash(patched, 90)
    pause(lamp)
    start = 0xFFFFFF80
    set_clock(lamp, start)
    assert lamp.b0(DEFAULT_POWER) == (90, 90)
    set_clock(lamp, start + HOLD_MS - 1)
    assert lamp.b0(DEFAULT_POWER) == (90, 90)
    set_clock(lamp, start + HOLD_MS)
    assert lamp.b0(DEFAULT_POWER) == (DEFAULT_POWER, DEFAULT_POWER)
    print("PASS cold/role reset and native millisecond counter wrap")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    baseline = args.baseline.read_bytes()
    previous = build_extended_m(baseline)
    candidate = args.candidate.read_bytes()
    verify_image(baseline, candidate)
    verify_resumption(previous, candidate)
    verify_resume_echo(candidate)
    verify_ordinary_changes(previous, candidate)
    verify_control_valid_edge(candidate)
    verify_reset_and_wrap(candidate)
    verify_local_controls(baseline, candidate)
    verify_scratch_registers(baseline, candidate)


if __name__ == "__main__":
    main()
