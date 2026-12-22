"""Unicorn Cortex-M0 verification for Sony MI M/Multi power return clamp (<= 80 = 1/256)."""
from pathlib import Path
import struct
import sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R5, UC_ARM_REG_SP, UC_ARM_REG_LR
)

if not __debug__ or sys.flags.optimize:
    raise RuntimeError("Tests require normal Python execution without -O or -OO")

H = Path(__file__).resolve().parent
OUT = H / "output"
ROM_BASE = 0x08002000
RAM_BASE = 0x20000000
RAM_SIZE = 0x4000
BUF_ADDR = 0x20001000


def expected_pair(p):
    c = min(p, 80)
    q, rem = divmod(c, 10)
    if rem < 2:
        return (q << 3) & 0xFF, 0x20
    if rem < 7:
        return ((q << 3) + 0x80) & 0xFF, 0x2E
    return ((q << 3) + 0x80) & 0xFF, 0x2C


def test_image(name, slice_bytes, m_entry, multi_entry, stop_va, grp_idx_addr, m_arr_addr, multi_addr):
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    rom_size = (len(slice_bytes) + 0xFFF) & ~0xFFF
    mu.mem_map(ROM_BASE, rom_size)
    mu.mem_write(ROM_BASE, slice_bytes)
    mu.mem_map(RAM_BASE, RAM_SIZE)

    test_vals = list(range(0, 101)) + [127, 128, 200, 254, 255]
    count = 0
    # Test M mode across groups 0..4
    for grp in range(5):
        for p in test_vals:
            mu.mem_write(RAM_BASE, b"\x00" * 0x200)
            mu.mem_write(BUF_ADDR, b"\xAA" * 16)
            mu.mem_write(grp_idx_addr, bytes([grp]))
            mu.mem_write(m_arr_addr + grp, bytes([p]))
            mu.reg_write(UC_ARM_REG_SP, RAM_BASE + RAM_SIZE - 0x40)
            mu.reg_write(UC_ARM_REG_R5, BUF_ADDR)
            mu.reg_write(UC_ARM_REG_LR, stop_va | 1)
            mu.emu_start(m_entry | 1, stop_va, count=500)
            b1, b2 = mu.mem_read(BUF_ADDR + 1, 2)
            eb1, eb2 = expected_pair(p)
            if (b1, b2) != (eb1, eb2):
                raise RuntimeError(
                    f"{name} M grp={grp} p={p}: got ({b1:#04x}, {b2:#04x}), "
                    f"expected ({eb1:#04x}, {eb2:#04x})"
                )
            count += 1

    # Test Multi mode
    for p in test_vals:
        mu.mem_write(RAM_BASE, b"\x00" * 0x200)
        mu.mem_write(BUF_ADDR, b"\xAA" * 16)
        mu.mem_write(multi_addr, bytes([p]))
        mu.reg_write(UC_ARM_REG_SP, RAM_BASE + RAM_SIZE - 0x40)
        mu.reg_write(UC_ARM_REG_R5, BUF_ADDR)
        mu.reg_write(UC_ARM_REG_LR, stop_va | 1)
        mu.emu_start(multi_entry | 1, stop_va, count=500)
        b1, b2 = mu.mem_read(BUF_ADDR + 1, 2)
        eb1, eb2 = expected_pair(p)
        if (b1, b2) != (eb1, eb2):
            raise RuntimeError(
                f"{name} Multi p={p}: got ({b1:#04x}, {b2:#04x}), "
                f"expected ({eb1:#04x}, {eb2:#04x})"
            )
        count += 1

    print(f"PASS {name}: {count} M+Multi Sony MI return checks (0..100, 127..255 -> <= 0x40/0x20)")
    return count


def main():
    total = 0
    for rel in ("it/iT32/iT32_V1.18.bin", "it/iT32R/iT32R_V1.02.bin"):
        data = (OUT / rel).read_bytes()
        total += test_image(
            Path(rel).name + " X5S",
            data[0xC1000:0xCB000],
            m_entry=0x0800A2A2,
            multi_entry=0x0800A25E,
            stop_va=0x0800A288,
            grp_idx_addr=0x20000112,
            m_arr_addr=0x20000135,
            multi_addr=0x2000013B,
        )
    v100s = (OUT / "v100/V100S_V1.06.bin").read_bytes()
    total += test_image(
        "V100S_V1.06.bin sub-MCU",
        v100s[0xF0000:],
        m_entry=0x08008148,
        multi_entry=0x08008104,
        stop_va=0x0800812E,
        grp_idx_addr=0x2000010A,
        m_arr_addr=0x20000123,
        multi_addr=0x20000129,
    )
    print(f"ALL PASS: {total} Sony MI return clamp assertions across 3 images")


if __name__ == "__main__":
    from suite_guard import run_suite
    run_suite(__file__, main)
