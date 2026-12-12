"""Isolated MENU callback tests, unicorn 2.1.4. No physical key scan."""
from pathlib import Path
import sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
from build import BASE, PORTS, original, patch


def press(data, p, page, home):
    key, cur, req = (int(p[k], 16) for k in ("key", "current", "requested"))
    vm = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    vm.mem_map(0x08000000, 0x200000)
    vm.mem_map(0x20000000, 0x40000)
    vm.mem_map(0x10000000, 0x10000)
    vm.mem_write(BASE, data)
    # No active pop-up in the fixture. This substitution is VM-only.
    vm.mem_write(key + 0x1a, bytes.fromhex("002000bf"))
    vm.mem_write(cur - 1, bytes([home, page]))
    if page == 5:
        # Provide an empty menu root for LVGL child lookup.
        vm.mem_write(cur + 0x5d, (0x10001000).to_bytes(4, "little"))
    vm.mem_write(req, bytes([page]))
    vm.reg_write(UC_ARM_REG_SP, 0x20030000)
    vm.reg_write(UC_ARM_REG_LR, 0x081ff001)
    if page == 5 and p["file"].startswith("V100N"):
        # Nikon can call navigate directly. Capture its argument before UI work.
        from unicorn import UC_HOOK_CODE
        from unicorn.arm_const import UC_ARM_REG_R0
        def capture(cpu, addr, size, user):
            cpu.emu_stop()
        vm.hook_add(UC_HOOK_CODE, capture, begin=0x0801c294, end=0x0801c294)
    vm.emu_start(key | 1, 0x081ff000, count=5000)
    if vm.reg_read(UC_ARM_REG_PC) == 0x0801c294:
        return vm.mem_read(cur, 1)[0], vm.reg_read(UC_ARM_REG_R0)
    assert vm.reg_read(UC_ARM_REG_PC) == 0x081ff000
    return vm.mem_read(cur, 1)[0], vm.mem_read(req, 1)[0]


for mount, port in PORTS.items():
    old = original(port)
    new = (Path(sys.argv[1]) / port["file"]).read_bytes()
    assert patch(old, port) == new
    diffs = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
    offset = int(port["literal"], 16) - BASE
    assert diffs and set(diffs) <= {offset, offset+1}
    for home in (0, 2):
        assert press(old, port, home, home) == (5, home)
        assert press(new, port, home, home) == (home, 5)
        assert press(new, port, 5, home) == (5, home)
    print(mount, "PASS on-camera / receiver open and return, changed bytes", *map(hex, diffs))
