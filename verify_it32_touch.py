"""Exercise iT32's native Gr transition, touch reader and group-mode dispatch."""

import struct

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP


def verify_native_group_taps(vm, mount):
    cpu = vm.cpu
    packets = []

    def read(address, length=1):
        return int.from_bytes(cpu.mem_read(address, length), "little")

    def call(address, *args):
        return vm.call(address - vm.base, *args, count=30_000_000)

    def peripheral(cpu, address, size, data):
        if address == 0x08030b48:
            packets.append(bytes(cpu.mem_read(0x20000863, 4)))
        if address == 0x08036c88:
            cpu.reg_write(UC_ARM_REG_PC, 0x08042f49)  # Complete the LCD DMA transfer.
        else:
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def assertion(cpu, address, size, data):
        raise AssertionError(f"iT32 firmware assertion called from {cpu.reg_read(UC_ARM_REG_LR):#x}")

    for address in (0x08030b48, 0x08036c28, 0x08036c88):
        cpu.hook_add(UC_HOOK_CODE, peripheral, begin=address, end=address)
    cpu.hook_add(UC_HOOK_CODE, assertion, begin=0x0803b7cc, end=0x0803b7cc)
    cpu.mem_map(0x40020000, 0x10000)
    cpu.mem_write(0x40020810, struct.pack("<I", 0x1000))  # SET is active-low.
    cpu.reg_write(UC_ARM_REG_SP, 0x20030000)
    cpu.emu_start(0x0800c191, 0x0800c262, count=4_000_000)
    assert cpu.reg_read(UC_ARM_REG_PC) == 0x0800c262
    for address in (0x08049cd8, 0x08050320, 0x08050374):
        call(address)
    group = read(0x20001058, 4)
    encoder = read(0x20001050, 4)
    assert group and read(encoder + 0x54, 4) == group
    vm.byte(0x200000bc, mount)
    call(0x080557bc)
    for address, value in ((0x200000c9, 1), (0x200000cf, 3), (0x200000bd, 3),
                           (0x20000be5, 1), (0x20000828, 0), (0x20000af9, 1),
                           (0x20000be3, 255)):
        vm.byte(address, value)
    cpu.mem_write(0x2000160c, struct.pack("<I", 0x20028000))
    for role in (0, 1):
        call(0x0802d59c, role, 1)
        for _ in range(12):
            call(0x08053410, 100)
            call(0x08034a08, 0)
            call(0x0805348c)
        assert read(0x20000be3) == role and read(0x20000bde) == 0

    root = read(0x200019e8, 4)
    driver = read(read(0x2000104c, 4), 4)
    timer = read(driver + 20, 4)

    def touch(x, y, state):
        # Supply the controller's report. The native input callback performs
        # the conversion to pointer coordinates and press/release events.
        cpu.mem_write(0x20001338, struct.pack("<HHB", x, y, state))
        call(0x08053410, 30)
        call(0x08049588, timer)

    # Feed a detent to the stock encoder reader using its normal input
    # accumulator. It may consume the first detent to reveal the focus.
    encoder_timer = read(read(encoder, 4) + 20, 4)
    initial = call(0x0804854c, group)
    call(0x080486f4, group, 0)
    for _ in range(4):
        cpu.mem_write(0x20000094, struct.pack("<i", 1))
        call(0x08053410, 25)
        call(0x08049588, encoder_timer)
        focused = call(0x0804854c, group)
        if focused != initial:
            break
    assert focused and focused != initial and not call(0x08048540, group)
    native_rows = [read(0x200019ec + 4 * i, 4) for i in range(4)]
    index = native_rows.index(focused)
    call(0x0804f7b0, focused, 0)
    call(0x0805005c, root)
    pane = read(0x200019fc + 4 * index, 4)
    left, top, right, bottom = struct.unpack("<hhhh", cpu.mem_read(pane + 0x14, 8))
    x, y = (left + right) // 2, (top + bottom) // 2
    touch(0, 0, 2)
    before = read(0x20000afa + index)
    touch(x, y, 1)
    touch(x, y, 2)
    assert read(0x20000afa + index) == (before + 1) % 3
    call(0x08034a08, 0)

    for index in (2 if index != 2 else 3, 0, 3, 1):
        row = read(0x200019ec + 4 * index, 4)
        pane = read(0x200019fc + 4 * index, 4)
        other_row = read(0x200019ec + 4 * ((index + 1) % 4), 4)
        call(0x0804f7b0, row, 0)
        call(0x0805005c, root)
        left, top, right, bottom = struct.unpack("<hhhh", cpu.mem_read(pane + 0x14, 8))
        label_x, y = (left + right) // 2, (top + bottom) // 2
        assert 0 <= label_x < 320 and 0 <= y < 172

        for tap_x in (label_x, 160):
            if call(0x0804854c, group) == row:
                call(0x0804842c, other_row)
                call(0x08034a08, 0)
            for action in ("select", "repeat", "white_focus", "cycle_2", "cycle_0"):
                if action == "white_focus":
                    # This is the native focus primitive used by group navigation.
                    call(0x080486f4, group, 0)
                    call(0x0804842c, row)
                    assert not call(0x08048540, group)
                before = read(0x20000afa + index)
                focused = call(0x0804854c, group) == row
                assert focused == (action != "select")
                packets.clear()
                touch(tap_x, y, 1)
                assert read(0x20000afa + index) == before
                touch(tap_x, y, 2)
                assert call(0x0804854c, group) == row
                assert read(0x20000afa + index) == ((before + 1) % 3 if focused else before)
                if not focused:
                    assert not packets
                call(0x08034a08, 0)

    # Drive SET and the dial through the stock input reader. While a key is held,
    # the native long-press and repeat notifications must yield one mode change.
    row_count = call(0x0804cbe6, root)
    assert row_count == (16 if mount == 1 else 17)
    rows = [call(0x0804cbc0, root, i) for i in range(row_count)]

    def get_mode(i):
        if i < 4:
            return read(0x20000afa + i)
        rec = read(read(read(rows[i] + 8, 4) + 12, 4) + 4, 4)
        return read(read(rec + 28, 4))

    def poll(sample_count, gpio_state):
        cpu.mem_write(0x40020810, struct.pack("<I", gpio_state))
        for _ in range(sample_count):
            call(0x08053410, 25)
            call(0x08049588, encoder_timer)

    call(0x080486f4, group, 0)
    call(0x0804842c, rows[0])
    poll(1, 0x1000)
    for idx in range(row_count):
        if idx > 0:
            prev_f = call(0x0804854c, group)
            for _ in range(2):
                cpu.mem_write(0x20000094, struct.pack("<i", 1))
                poll(1, 0x1000)
                cur_f = call(0x0804854c, group)
                if cur_f != prev_f:
                    break
            assert call(0x0804854c, group) == rows[idx]
        before = [get_mode(j) for j in range(row_count)]
        poll(26, 0)
        assert get_mode(idx) == before[idx], (mount, idx, "early hold")
        poll(8, 0)
        m850 = get_mode(idx)
        poll(10, 0)
        m1100 = get_mode(idx)
        poll(1, 0x1000)
        call(0x08034a08, 0)
        after = [get_mode(j) for j in range(row_count)]
        if idx < 4:
            assert after[idx] == (before[idx] + 1) % 3
        else:
            assert after[idx] == (2 if before[idx] == 1 else 1), (mount, idx, before[idx], after[idx])
        assert m850 == m1100 == after[idx], (mount, idx, m850, m1100, after[idx])
        for j in range(row_count):
            if j != idx:
                assert after[j] == before[j]
