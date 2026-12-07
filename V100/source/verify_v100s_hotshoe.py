"""Check V100S status encoding, power writeback, and local flash timing."""

from argparse import ArgumentParser
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

from build_v100s_hotshoe import BASE, POWER, SHOE_LIMIT, build, patch_plan

RETURN = 0x0811F000
MODE = 0x20000513
ROLE = 0x2000038C


class SonyFlash:
    def __init__(self, image, power, mode=1, role=0):
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_MCLASS | UC_MODE_THUMB)
        self.cpu.mem_map(0x08000000, 0x120000)
        self.cpu.mem_map(0x20000000, 0x40000)
        self.cpu.mem_map(0x40000000, 0x40000)
        self.cpu.mem_map(0xE000E000, 0x1000)
        self.cpu.mem_write(BASE, image)
        self.cpu.mem_write(POWER, bytes([power]))
        self.cpu.mem_write(MODE, bytes([mode]))
        self.cpu.mem_write(ROLE, bytes([role]))
        self.cpu.mem_write(0x20001272, b"\x80")

    def call(self, entry, stop=RETURN):
        self.cpu.reg_write(UC_ARM_REG_SP, 0x20030000)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        self.cpu.emu_start(entry | 1, stop, count=50000)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == stop
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def power(self):
        return self.cpu.mem_read(POWER, 1)[0]

    def status(self):
        self.call(0x08018FD4, 0x080191DC)
        data = bytes(self.cpu.mem_read(self.cpu.reg_read(UC_ARM_REG_SP), 24))
        assert data[-1] == (0xD1 + sum(data[:-1])) & 255
        return data

    def b0(self, incoming, *, gate=1, sync=0, valid=True):
        frame = bytearray(23)
        frame[0] = frame[2] = frame[3] = 1
        frame[1] = 1 | sync
        frame[4] = 4
        frame[6] = gate
        frame[7] = 0x40 if valid else 0
        frame[14] = incoming
        self.cpu.mem_write(0x2000128D, bytes(frame))
        self.cpu.mem_write(0x2000043A, b"\x01")
        self.call(0x08010538)
        return self.power()

    def timings(self):
        return tuple(self.call(addr) for addr in (0x0800F814, 0x0800F840))


def verify_image(baseline, patched):
    assert build(baseline) == patched
    unchanged = bytearray(patched)
    for offset, data in patch_plan(baseline):
        unchanged[offset:offset + len(data)] = baseline[offset:offset + len(data)]
    assert bytes(unchanged) == baseline


def verify_extended_power(baseline, patched):
    for power in range(101):
        original = SonyFlash(baseline, power)
        lamp = SonyFlash(patched, power)
        previous = original.status()
        expected = min(power, SHOE_LIMIT)
        status = lamp.status()
        assert previous[14] == power and status[14] == expected
        assert status[:14] == previous[:14] and status[15:-1] == previous[15:-1]
        assert lamp.power() == power
        timings = original.timings()
        assert lamp.timings() == timings
        for sync in (0, 0x10, 0x20):
            assert lamp.b0(status[14], sync=sync) == power
            assert lamp.timings() == timings
        assert lamp.b0(80) == 80
        assert lamp.b0(SHOE_LIMIT) == SHOE_LIMIT
    print("PASS 101 local M settings, capped D1 report/checksum, B0 echoes and ordinary edits")


def verify_stock_paths(baseline, patched):
    for role, mode, power in ((0, 0, 100), (0, 2, 100), (1, 1, 100), (0, 1, 0xFF)):
        assert SonyFlash(baseline, power, mode, role).status() == SonyFlash(
            patched, power, mode, role
        ).status()
    for settings in ({"gate": 0}, {"valid": False}, {"sync": 0x20}):
        assert SonyFlash(baseline, 100).b0(85, **settings) == SonyFlash(
            patched, 100
        ).b0(85, **settings)
    assert SonyFlash(baseline, 100, role=1).b0(90) == SonyFlash(
        patched, 100, role=1
    ).b0(90)
    assert SonyFlash(baseline, 0xFF).b0(90) == SonyFlash(patched, 0xFF).b0(90)
    print("PASS unchanged auxiliary firmware, ordinary TTL/Multi/wireless report and reserved values")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    baseline = args.baseline.read_bytes()
    candidate = args.candidate.read_bytes()
    verify_image(baseline, candidate)
    verify_extended_power(baseline, candidate)
    verify_stock_paths(baseline, candidate)


if __name__ == "__main__":
    main()
