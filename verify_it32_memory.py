"""Exercise iT32's native settings journal across independent cold boots."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

from it32_receiver_e import MANUAL
from it32_sender_memory import COMP_JOURNAL, NATIVE_JOURNAL, RAM_PAIRS

SECTOR = 0x08008000
SECTOR_SIZE = 0x4000
SETTINGS = 0x2000081C
STOCK_BOOT = 0x080239B0
STOCK_SAVE = 0x0801FEBC
DEFAULTS = bytes((2, 70)) * 12
GROUPS = bytes((1, 0, 2, 100, 1, 90, 2, 19, 1, 86, 2, 31,
                1, 58, 2, 75, 1, 62, 2, 46, 1, 24, 2, 9))


def verify_sender_memory(make_vm):
    def cold_boot(sector, mount):
        vm = make_vm()
        cpu = vm.cpu
        operations = []

        def read(address, size=1):
            return int.from_bytes(cpu.mem_read(address, size), "little")

        def call(address):
            return vm.call(address - vm.base, count=3_000_000)

        def flash(cpu, entry, size, userdata):
            # Emulate only the chip operations below the OEM settings writer.
            first = cpu.reg_read(UC_ARM_REG_R0)
            second = cpu.reg_read(UC_ARM_REG_R1)
            if entry == 0x08019DBC:
                assert first == 2
                assert (COMP_JOURNAL <= second < COMP_JOURNAL + 400 or
                        NATIVE_JOURNAL <= second < NATIVE_JOURNAL + 2000)
                word = cpu.reg_read(UC_ARM_REG_R2)
                assert word & read(second, 4) == word
                cpu.mem_write(second, struct.pack("<I", word))
                operations.append(second)
            if entry == 0x08019CA4:
                assert read(first, 4) == 0 and read(first + 8, 4) == 2
                cpu.mem_write(SECTOR, b"\xff" * SECTOR_SIZE)
                operations.append("erase")
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        cpu.mem_write(SECTOR, sector)
        cpu.mem_map(0x40020000, 0x10000)
        cpu.mem_map(0x40000000, 0x10000)
        cpu.mem_write(0x2000160C, struct.pack("<I", 0x20028000))
        for entry in (0x08019DBC, 0x08019CA4, 0x08019E80, 0x08019DA8):
            cpu.hook_add(UC_HOOK_CODE, flash, begin=entry, end=entry)
        cpu.reg_write(UC_ARM_REG_SP, 0x20030000)
        cpu.emu_start(0x0800C191, 0x0800C262, count=4_000_000)
        assert cpu.reg_read(UC_ARM_REG_PC) == 0x0800C262
        vm.byte(0x200000BC, mount)
        call(STOCK_BOOT)
        return vm, call, operations

    def saved_sector(vm):
        return bytes(vm.cpu.mem_read(SECTOR, SECTOR_SIZE))

    def commit(vm, call):
        # Normal shutdown sets the same pending-save byte before calling this.
        vm.byte(SETTINGS + 4, 1)
        call(STOCK_SAVE)

    for mount in (1, 2):
        vm, call, writes = cold_boot(b"\xff" * SECTOR_SIZE, mount)
        assert vm.cpu.mem_read(RAM_PAIRS, 24) == DEFAULTS
        writes.clear()
        commit(vm, call)
        assert not writes

        vm.cpu.mem_write(RAM_PAIRS, GROUPS)
        vm.byte(0x200009F6, mount)
        vm.byte(0x20000AFE, 1)
        vm.byte(MANUAL + 4, 100)
        commit(vm, call)
        assert writes[-4:] == list(range(COMP_JOURNAL + 16, COMP_JOURNAL + 32, 4))

        sector = saved_sector(vm)
        vm, call, writes = cold_boot(sector, mount)
        assert vm.cpu.mem_read(RAM_PAIRS, 24) == GROUPS
        if mount == 2:
            assert vm.cpu.mem_read(0x20000AFE, 1) == b"\x01"
            assert vm.cpu.mem_read(MANUAL + 4, 1) == b"\x64"

        # Change extended groups alone. The stock 80-byte snapshot comparison
        # must still schedule a write even after the native fields stabilize.
        commit(vm, call)
        writes.clear()
        vm.byte(RAM_PAIRS + 1, 11)
        commit(vm, call)
        assert len(writes) == 24
        assert vm.cpu.mem_read(RAM_PAIRS + 1, 1) == b"\x0b"
        writes.clear()
        commit(vm, call)
        assert not writes

        # A legacy settings record or torn sidecar must fall back to OFF/70.
        damaged = bytearray(sector)
        tag = COMP_JOURNAL - SECTOR + 16 + 12
        damaged[tag:tag + 4] = b"\xff" * 4
        fresh, _, _ = cold_boot(bytes(damaged), mount)
        assert fresh.cpu.mem_read(RAM_PAIRS, 24) == DEFAULTS

        vm, call, writes = cold_boot(sector, mount)
        writes.clear()
        for power in range(1, 25):
            vm.byte(RAM_PAIRS + 1, power)
            commit(vm, call)
        assert writes.count("erase") == 1
        fresh, fresh_call, _ = cold_boot(saved_sector(vm), mount)
        assert fresh.cpu.mem_read(RAM_PAIRS + 1, 1) == b"\x18"
        fresh_call(0x08015144)
        assert fresh.cpu.mem_read(RAM_PAIRS, 24) == DEFAULTS
