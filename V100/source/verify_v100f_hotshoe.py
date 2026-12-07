"""Regression checks for the V100F group of hotshoe power-update cases."""

from pathlib import Path
from struct import pack
from sys import argv

from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_APSR, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6,
    UC_ARM_REG_SB, UC_ARM_REG_SP,
)

from build_v100f_hotshoe import BASE, STUB, STUB_OFFSET, WRITEBACK, assemble, build

RETURN = 0x0811F000
PARSED = 0x08010814
APPLY_SETTINGS = 0x080100E8
D1_REPLY = 0x08018F78
D1_READY = 0x0801913E
POWER = 0x200004D0
REPLY_POWER = 0x20001220
GROUP_MODE = 0x200004C4
ROLE = 0x2000033C
FRAME = 0x20002100


class Flash:
    def __init__(self, image, value=100):
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.cpu.mem_map(0x08000000, 0x120000)
        self.cpu.mem_map(0x20000000, 0x40000)
        self.cpu.mem_map(0x10000000, 0x10000)
        self.cpu.mem_write(BASE, image)
        for address, value in (
            (POWER, value), (REPLY_POWER, value), (0x200004c3, 1),
            (GROUP_MODE, 1), (ROLE, 3), (0x20000503, 0), (0x200004B4, 0),
        ):
            self.byte(address, value)

    def byte(self, addr, val=None):
        if val is not None:
            self.cpu.mem_write(addr, bytes([val]))
        return self.cpu.mem_read(addr, 1)[0]

    def run(self, addr, end, stack_frame=False):
        self.cpu.reg_write(UC_ARM_REG_SP, 0x2002FFF8 if stack_frame else 0x20030000)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        if stack_frame:
            self.cpu.mem_write(0x2002FFF8, pack("<II", 0, RETURN | 1))
        self.cpu.emu_start(addr | 1, end, count=50000)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == end, hex(self.cpu.reg_read(UC_ARM_REG_PC))

    def b0(self, value, gate=1, valid=True, mode=1, flags=1, context=0):
        packet = bytearray(24)
        packet[0] = 0xB0
        packet[1] = flags
        packet[2] = mode
        packet[3] = 1
        packet[5] = 4
        packet[8] = 0x40 if valid else 0
        packet[12] = context
        packet[15] = value
        self.cpu.mem_write(FRAME, bytes(packet))
        self.byte(0x2000005A, gate)
        self.cpu.reg_write(UC_ARM_REG_R5, FRAME)
        self.cpu.reg_write(UC_ARM_REG_R6, 0x200003CC)
        self.cpu.reg_write(UC_ARM_REG_SB, 1)
        self.cpu.reg_write(UC_ARM_REG_R4, 0)
        self.run(0x080195AA, PARSED)
        self.run(APPLY_SETTINGS, RETURN)
        return self.byte(POWER), self.byte(REPLY_POWER)

    def d1(self):
        self.byte(REPLY_POWER + 2, 0x80)  # Status field present in the D1 reply.
        self.run(D1_REPLY, D1_READY)
        stack = self.cpu.reg_read(UC_ARM_REG_SP)
        return bytes(self.cpu.mem_read(stack, 24))

    def timing(self):
        self.run(0x0800F96C, RETURN)
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def local(self, brighter, step=1):
        self.byte(0x2000005A, 0 if step == 1 else 1)
        self.run(0x080109B0 if brighter else 0x0800BAFE, RETURN, stack_frame=True)
        return self.byte(POWER)


def verify_image(original, patched):
    assert patched == build(original), "Test BIN is not reproducible"
    hook = WRITEBACK - BASE
    stub_size = len(assemble(STUB, BASE + STUB_OFFSET))
    assert len(original) == len(patched)
    assert original[:hook] == patched[:hook]
    assert original[hook + 4:STUB_OFFSET] == patched[hook + 4:STUB_OFFSET]
    assert original[STUB_OFFSET + stub_size:] == patched[STUB_OFFSET + stub_size:]
    assert original[0xF0000:] == patched[0xF0000:]


def verify_hotshoe(original, previous, patched):
    for initial in (93, 97, 100):
        old = Flash(previous, initial)
        assert old.b0(0) == (0, 0)
        assert old.b0(80) == (80, 80)
    print("Previous build reproduces extended M -> 1/1 -> 1/256 through valid B0 frames")

    # Reuse the real parser, its settings commit, and the SPI reply formatter.
    commands = (0, 80, 83, 87, 90, 93, 97, 100, 0xFF)
    for initial in range(91, 101):
        flash = Flash(patched, initial)
        ticks = flash.timing()
        before = flash.d1()
        assert before[14] == initial and before[23] == (0xD1 + sum(before[:23])) & 0xFF
        assert flash.b0(0, valid=False) == (initial, initial)
        for incoming in commands:
            assert flash.b0(incoming) == (initial, initial)
            assert flash.timing() == ticks
            reply = flash.d1()
            assert reply[14] == initial and reply[23] == (0xD1 + sum(reply[:23])) & 0xFF
    print("PASS codes 91..100 hold through B0 update/reset sequences and retain D1 power and M timing")

    for initial in (0, 70, 80, 90, 101, 255):
        for incoming in (0, 70, 80, 90, 100):
            assert Flash(original, initial).b0(incoming) == Flash(patched, initial).b0(incoming)
    for settings in ({"gate": 0}, {"valid": False}, {"mode": 0}, {"flags": 5}, {"flags": 9}):
        assert Flash(original).b0(80, **settings) == Flash(patched).b0(80, **settings)
    print("PASS original B0 writes outside expanded M, plus TTL, rejected and group frames")


def verify_local_controls(original, patched):
    for step, expected in ((1, 99), (3, 97)):
        old, new = Flash(original), Flash(patched)
        assert new.b0(90) == (100, 100)
        assert new.local(brighter=True, step=step) == old.local(brighter=True, step=step) == expected
        assert new.local(brighter=False, step=step) == old.local(brighter=False, step=step) == 100
        assert new.b0(80) == (100, 100)
        assert new.local(brighter=True, step=step) == expected
        assert new.b0(0) == (expected, expected)
        print(f"PASS lamp adjustment at step {step}: 100 -> {expected} holds against B0")

    flash = Flash(patched)
    assert flash.b0(80) == (100, 100)
    for expected in (97, 93, 90, 87, 83, 80):
        assert flash.local(brighter=True, step=3) == expected
        if expected > 90:
            assert flash.b0(0) == (expected, expected)
            assert flash.b0(80) == (expected, expected)
    assert flash.timing() == 53
    assert flash.b0(80) == (80, 80)
    print("Native lamp can still deliberately select 1/512 and 1/256")
    assert flash.b0(90) == (90, 90)
    print("Body B0 power 1/512 still accepted after leaving the protected 1/1024")


def verify_scratch_registers(original, patched):
    for image in (original, patched):
        lamp = Flash(image)
        lamp.cpu.reg_write(UC_ARM_REG_APSR, 0xA8000000)
        lamp.cpu.reg_write(UC_ARM_REG_R0, 80)
        lamp.cpu.reg_write(UC_ARM_REG_R1, 0x11223344)
        lamp.cpu.reg_write(UC_ARM_REG_R2, 0x55667788)
        lamp.cpu.reg_write(UC_ARM_REG_R3, POWER)
        lamp.cpu.reg_write(UC_ARM_REG_R4, REPLY_POWER - 1)
        lamp.run(WRITEBACK, 0x08010750)
        assert lamp.cpu.reg_read(UC_ARM_REG_APSR) & 0xF8000000 == 0xA8000000
        assert lamp.cpu.reg_read(UC_ARM_REG_R1) == 0x11223344
        assert lamp.cpu.reg_read(UC_ARM_REG_R2) == 0x55667788
        assert lamp.cpu.reg_read(UC_ARM_REG_SP) == 0x20030000
    print("Writeback hook preserves scratch registers, stack and APSR flags")


if __name__ == "__main__":
    baseline, previous, candidate = (Path(name).read_bytes() for name in argv[1:])
    verify_image(baseline, candidate)
    verify_hotshoe(baseline, previous, candidate)
    verify_local_controls(baseline, candidate)
    verify_scratch_registers(baseline, candidate)
