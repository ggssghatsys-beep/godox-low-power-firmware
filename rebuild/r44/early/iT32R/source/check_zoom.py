"""R port of TEMP/it32-audit-presets/qa_presets_zoom.py.
Run from it32r-port. Flash programming/erase and the physical SPI peripherals
are emulated. Control, record packing, the idle loop and TX formatting execute
the supplied firmware. This verifies simulated cold reads, not device operation.
"""

from pathlib import Path
import struct
import sys

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

from integrate import BASE,loc,ram

def fn(absolute):
    return BASE+loc(absolute-BASE)

STOP = 0x0811F000
SECTOR = 0x08008000
SECTOR_SIZE = 0x4000

STATE_RAM = 0x1000FD80
PRESET_BASE = 0x1000FDC0
RAM_POWER_BASE = 0x1000FF20
RAM_EXTRA_BASE = 0x1000FFA0
RAM_MODE_MIRROR = 0x1000FFC0
RAM_MODE_BASE = ram(0x20000AFA)
RAM_FEC_BASE = ram(0x20000B26)
RAM_MOUNT_IDX = ram(0x200000C9)
RAM_BRAND = ram(0x200000BC)
RAM_WIRELESS = ram(0x20000BE3)
RAM_RF_STATE = ram(0x20000828)
RAM_MODE = ram(0x20000AF9)
RAM_AUTO_ZOOM = ram(0x200009F7)
RAM_NATIVE_SHADOW = ram(0x200011A8)

FN_PRESET_HANDLER = fn(0x0809FCA4)
FN_IDLE_LOOP = fn(0x080273D0)
FN_FACTORY_RESET = fn(0x0809FBE0)


def fnv1a_44(buf: bytes) -> int:
    assert len(buf) == 44
    h = 0x811C9DC5
    for b in buf:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return 0xFFFFFFFE if h == 0xFFFFFFFF else h


class BoardVM:
    def __init__(self, image: bytes, sector: bytes, brand: int = 1):
        self.image = image
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.cpu.mem_map(0x08000000, 0x120000)
        self.cpu.mem_map(0x20000000, 0x20000)
        self.cpu.mem_map(0x10000000, 0x10000)
        self.cpu.mem_map(0x40020000, 0x10000)
        self.cpu.mem_map(0x40000000, 0x10000)

        self.cpu.mem_write(BASE, image)
        self.cpu.mem_write(SECTOR, sector)
        self.cpu.mem_write(ram(0x2000160C), struct.pack("<I", 0x2001a000))

        self.flash_ops = []
        self.rf_frames = []

        def flash_hook(cpu, addr, size, _):
            if addr == fn(0x08019DBC):
                ptype = cpu.reg_read(UC_ARM_REG_R0)
                dest = cpu.reg_read(UC_ARM_REG_R1)
                word = cpu.reg_read(UC_ARM_REG_R2)
                assert ptype == 2
                assert SECTOR <= dest < SECTOR + SECTOR_SIZE, f"dest={dest:#x} lr={cpu.reg_read(UC_ARM_REG_LR):#x}"
                old = struct.unpack("<I", cpu.mem_read(dest, 4))[0]
                assert (word & old) == word, f"Flash bit 0->1 violation at {dest:#x}: old={old:#x} new={word:#x}"
                cpu.mem_write(dest, struct.pack("<I", word))
                self.flash_ops.append(("prog", dest, word))
            elif addr == fn(0x08019CA4):
                cfg = cpu.reg_read(UC_ARM_REG_R0)
                assert self.u32(cfg) == 0 and self.u32(cfg + 8) == 2
                cpu.mem_write(SECTOR, b"\xff" * SECTOR_SIZE)
                self.flash_ops.append(("erase", SECTOR))
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        # Run the actual TX observer, register setup and four-byte SPI loop.
        # Capture bytes only at the R hardware transfer boundary.
        spi=[]
        def rf_tx_hook(cpu, addr, size, _):
            value=cpu.reg_read(UC_ARM_REG_R0)
            if cpu.reg_read(UC_ARM_REG_LR)==BASE+0x24b57:
                assert value==0x7f
                spi.clear()
            elif cpu.reg_read(UC_ARM_REG_LR)==BASE+0x24b5f:
                spi.append(value)
                if len(spi)==4:
                    assert bytes(spi)==bytes(cpu.mem_read(ram(0x20000863), 4))
                    self.rf_frames.append(bytes(spi))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        def return_hook(cpu, addr, size, _):
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        for a in (fn(0x08019DBC), fn(0x08019CA4), fn(0x08019E80), fn(0x08019DA8)):
            self.cpu.hook_add(UC_HOOK_CODE, flash_hook, begin=a, end=a)
        self.cpu.hook_add(UC_HOOK_CODE, rf_tx_hook, begin=BASE+0x32468, end=BASE+0x32468)
        for a in (BASE+0x324ec, BASE+0x31926, fn(0x08036C28), fn(0x08023128), fn(0x08026890), fn(0x0802EAC8)):
            self.cpu.hook_add(UC_HOOK_CODE, return_hook, begin=a, end=a)

        # Boot stock init up to main loop setup
        self.cpu.reg_write(UC_ARM_REG_SP, 0x2001fbc0)
        self.cpu.emu_start(0x0800C191, 0x0800C262, count=4_000_000)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == 0x0800C262

        # Initialize stock settings & native journal pointer (ram(0x2000081C))
        self.w8(RAM_BRAND, brand)
        self.call(fn(0x080239B0), count=3_000_000)
        self.w8(RAM_MOUNT_IDX, 0 if brand == 1 else 1)
        self.w8(ram(0x200000CF), 4 if brand == 1 else 5)
        self.w8(RAM_WIRELESS, 1)  # Master
        self.w8(RAM_RF_STATE, 3)  # RF ready
        self.w8(RAM_MODE, 0)      # Multi-group master
        self.w8(RAM_AUTO_ZOOM, 35)

        # Zero STATE
        self.cpu.mem_write(STATE_RAM, b"\x00" * 64)
        self.w8(STATE_RAM + 34, 100)
        # Zero PRESET_BASE
        self.cpu.mem_write(PRESET_BASE, b"\x00" * 352)

    def u8(self, addr: int) -> int:
        return self.cpu.mem_read(addr, 1)[0]

    def u16(self, addr: int) -> int:
        return struct.unpack("<H", self.cpu.mem_read(addr, 2))[0]

    def u32(self, addr: int) -> int:
        return struct.unpack("<I", self.cpu.mem_read(addr, 4))[0]

    def w8(self, addr: int, val: int):
        self.cpu.mem_write(addr, bytes([val & 0xFF]))

    def w16(self, addr: int, val: int):
        self.cpu.mem_write(addr, struct.pack("<H", val & 0xFFFF))

    def call(self, addr: int, *args, count: int = 500_000) -> int:
        for reg, val in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            self.cpu.reg_write(reg, val)
        self.cpu.reg_write(UC_ARM_REG_SP, 0x2001fbc0)
        self.cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        self.cpu.emu_start(addr | 1, STOP, count=count)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == STOP, f"PC={self.cpu.reg_read(UC_ARM_REG_PC):#x}"
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def preset(self, action: int) -> int:
        return self.call(FN_PRESET_HANDLER, action)

    def sector_bytes(self) -> bytes:
        return bytes(self.cpu.mem_read(SECTOR, SECTOR_SIZE))

    def set_zoom_state(self, zoom_map: dict[int, int]):
        """Set STATE->zoom[i] and STATE->managed for specified groups."""
        managed = 0
        for i in range(16):
            if i in zoom_map:
                self.w8(STATE_RAM + i, zoom_map[i])
                managed |= 1 << i
            else:
                self.w8(STATE_RAM + i, 0)
            self.w8(STATE_RAM + 16 + i, 0)
        self.w16(STATE_RAM + 32, managed)

    def get_zoom_state(self):
        zooms = [self.u8(STATE_RAM + i) for i in range(16)]
        managed = self.u16(STATE_RAM + 32)
        return zooms, managed

    def set_groups(self, mount: int, ad_m: list[tuple[int, int, int]], extra: list[tuple[int, int]]):
        """Set A..D, M (5 entries) and 12 extra (E, F, 0..9)."""
        self.w8(RAM_MOUNT_IDX, mount)
        for i in range(4):
            m, p, f = ad_m[i]
            idx = i + mount
            self.w8(RAM_MODE_BASE + idx, m)
            self.w8(RAM_MODE_MIRROR + idx * 6, m)
            self.w8(RAM_POWER_BASE + idx, p)
            self.w8(RAM_FEC_BASE + idx, f)
        if mount != 0:
            m, p, f = ad_m[4]
            self.w8(RAM_MODE_BASE, m)
            self.w8(RAM_MODE_MIRROR, m)
            self.w8(RAM_POWER_BASE, p)
            self.w8(RAM_FEC_BASE, f)
        for i, (m, p) in enumerate(extra):
            self.w8(RAM_EXTRA_BASE + i * 2, m)
            self.w8(RAM_EXTRA_BASE + i * 2 + 1, p)

    def pump_zoom_rf(self, ticks: int = 20):
        self.rf_frames.clear()
        for _ in range(ticks):
            self.call(0x08053398, 5)  # R native LVGL tick, advance 5 ms
            self.call(FN_IDLE_LOOP)
        return [f for f in self.rf_frames if f[0] == 0xA9 and f[2] == 0xB2]


def run_tests(bin_path: Path):
    assert __debug__, "Assertions must remain enabled"
    image = bin_path.read_bytes()
    blank_sector = b"\xff" * SECTOR_SIZE

    # 1. Save & Go on Canon (mount=0) + cold reboot + B2 RF sync
    vm = BoardVM(image, blank_sector, brand=1)
    ad_m = [(1, 30, 0x12), (0, 50, 0x15), (2, 70, 0x12), (1, 90, 0x18), (2, 70, 0x12)]
    extra = [(1 if i % 2 == 0 else 2, 10 + i * 5) for i in range(12)]
    zoom_cfg = {
        0: 9,   # A: 200 mm (M, active)
        1: 0,   # B: explicit AUTO (TTL, active)
        2: 5,   # C: 70 mm (OFF, inactive -> must NOT emit B2!)
        # 3 (D) unconfigured (0xF)
        4: 3,   # E: 35 mm (M, active)
        5: 7,   # F: 105 mm (OFF, inactive)
        6: 1,   # 0: 24 mm (M, active)
        15: 8,  # 9: 135 mm (OFF, inactive)
    }
    vm.set_groups(0, ad_m, extra)
    vm.set_zoom_state(zoom_cfg)
    status = vm.preset(2)  # Save slot 0
    assert (status & 0x3F) == 0x08, f"Expected slot 0 occupied, got {status:#x}"
    sector_after_save = vm.sector_bytes()
    # Verify the 48B v2 record at 0x0800B010
    assert sector_after_save[0x3000:0x3004] == b"1PTI"  # 0x49545031 LE
    rec_hdr = struct.unpack_from("<I", sector_after_save, 0x3010)[0]
    assert rec_hdr == 0x53540200, f"Expected v2 header 0x53540200, got {rec_hdr:#x}"

    record=sector_after_save[0x3010:0x3040]
    assert fnv1a_44(record[:44])==int.from_bytes(record[44:],"little")
    for n in range(1,12):
        interrupted=bytearray(sector_after_save)
        interrupted[0x3010+4*n:0x3040]=b"\xff"*(48-4*n)
        partial=BoardVM(image,bytes(interrupted),brand=1)
        assert not partial.preset(3)&8
    # Cold reboot into fresh VM with saved sector
    vm2 = BoardVM(image, sector_after_save, brand=1)
    vm2.w8(RAM_AUTO_ZOOM, 50)
    st = vm2.preset(1)  # Go slot 0
    assert (st & 0x3F) == 0x08
    zooms, managed = vm2.get_zoom_state()
    assert managed == sum(1 << k for k in zoom_cfg), f"managed={managed:#x}"
    for i in range(16):
        assert zooms[i] == zoom_cfg.get(i, 0), (i, zooms[i], zoom_cfg.get(i, 0))
    # Verify groups A..D + extra
    for i in range(4):
        assert vm2.u8(RAM_MODE_BASE + i) == ad_m[i][0]
        assert vm2.u8(RAM_POWER_BASE + i) == ad_m[i][1]
        assert vm2.u8(RAM_FEC_BASE + i) == ad_m[i][2]
    for i, (m, p) in enumerate(extra):
        assert vm2.u8(RAM_EXTRA_BASE + i * 2) == m
        assert vm2.u8(RAM_EXTRA_BASE + i * 2 + 1) == p

    # Verify B2 RF sync only for active managed groups (A=200, B=AUTO->50, E=35, 0=24)
    b2 = vm2.pump_zoom_rf(20)
    expected_b2 = [
        bytes((0xA9, 10, 0xB2, 200)),  # A
        bytes((0xA9, 11, 0xB2, 50)),   # B (AUTO -> 50)
        bytes((0xA9, 14, 0xB2, 35)),   # E
        bytes((0xA9, 0, 0xB2, 24)),    # 0
    ]
    assert b2 == expected_b2, f"B2 mismatch: {b2} != {expected_b2}"
    print("[PASS] 1. Canon Save/Go + cold reboot + B2 RF sync (active only, AUTO & manual)")

    # 2. Non-Canon (Nikon, mount=1) cross-mount Go: D TTL->OFF, M restored
    vm_n = BoardVM(image, sector_after_save, brand=2)
    vm_n.preset(1)  # Go slot 0
    assert vm_n.u8(RAM_MODE_BASE + 0) == 2  # M was Canon sentinel -> OFF
    assert vm_n.u8(RAM_MODE_BASE + 1) == 1  # A
    assert vm_n.u8(RAM_MODE_BASE + 2) == 0  # B
    assert vm_n.u8(RAM_MODE_BASE + 3) == 2  # C
    assert vm_n.u8(RAM_MODE_BASE + 4) == 1  # D (M in ad_m[3])
    print("[PASS] 2. Non-Canon (Nikon) Go restore + cross-mount mapping")

    # 3. Clear semantics: local zoom clear without B2 + full reset + other slots preserved
    # Save slot 1 with different zoom first
    vm2.preset(0)  # cycle to slot 1
    vm2.set_zoom_state({0: 4, 15: 9})
    vm2.preset(2)  # Save slot 1
    vm2.preset(0)  # cycle to slot 2 (empty)
    # Set live state: A=200mm (active M), B=AUTO (active TTL), C=70mm (OFF), D=unconfigured, E=35mm (active M)
    vm2.set_groups(0, [(1, 30, 0x12), (0, 50, 0x12), (2, 70, 0x12), (2, 70, 0x12), (2, 70, 0x12)],
                   [(1, 40)] + [(2, 70)] * 11)
    vm2.set_zoom_state({0: 9, 1: 0, 2: 5, 4: 3})
    vm2.w8(RAM_AUTO_ZOOM, 35)
    vm2.rf_frames.clear()
    vm2.preset(7)  # ACT_CLEAR_GROUPS
    b2_clear = [f for f in vm2.rf_frames if f[0] == 0xA9 and f[2] == 0xB2]
    # link/it32_zoom_step.c:3891 clears local zoom without a B2 burst.
    assert not b2_clear
    assert vm2.rf_frames == [bytes((0xa9,(10+i)%16,cmd,value))
        for i in range(16) for cmd,value in [(0xb1,1),(0xbc,255)]]

    # No firing packets (0xB3/0xB4/etc.) - only 0xB2, 0xB1, 0xBC
    assert all(f[2] in (0xB1, 0xB2, 0xBC) for f in vm2.rf_frames), vm2.rf_frames
    assert not vm2.pump_zoom_rf(40)
    zooms_c, managed_c = vm2.get_zoom_state()
    assert managed_c == 0 and all(z == 0 for z in zooms_c)
    assert all(vm2.u8(STATE_RAM + 16 + i) == 0 for i in range(16))
    for i in range(4):
        assert vm2.u8(RAM_MODE_BASE + i) == 2 and vm2.u8(RAM_POWER_BASE + i) == 70
    for i in range(12):
        assert vm2.u8(RAM_EXTRA_BASE + i * 2) == 2 and vm2.u8(RAM_EXTRA_BASE + i * 2 + 1) == 70
    # Verify slot 0 and slot 1 are still intact!
    vm2.preset(0)  # -> slot 3..
    for _ in range(6):
        vm2.preset(0)
    assert (vm2.preset(3) & 7)==1
    vm2.preset(1)  # Go slot 1
    zooms_s1, managed_s1 = vm2.get_zoom_state()
    assert managed_s1 == ((1 << 0) | (1 << 15)) and zooms_s1[0] == 4 and zooms_s1[15] == 9
    print("[PASS] 3. Clear sends no B2, resets zoom+power, preserves saved slots")

    # 4. Legacy v1 compatibility (record 0x53540102 at slot 2)
    legacy_payload = bytearray(40)
    for i in range(4):
        legacy_payload[i * 3 : i * 3 + 3] = bytes((1, 20 + i * 10, 0x12))
    legacy_payload[12:15] = bytes((0xFF, 0, 0))
    for i in range(12):
        legacy_payload[15 + i * 2 : 15 + i * 2 + 2] = bytes((1, 50))
    legacy_payload[39] = 0xA5
    v1_body = struct.pack("<I", 0x53540102) + bytes(legacy_payload)
    v1_rec = v1_body + struct.pack("<I", fnv1a_44(v1_body))
    sec_v1 = bytearray(blank_sector)
    sec_v1[0x3000:0x3004] = struct.pack("<I", 0x49545031)
    sec_v1[0x3010:0x3040] = v1_rec
    vm_v1 = BoardVM(image, bytes(sec_v1), brand=1)
    vm_v1.set_zoom_state({0: 6, 7: 2})
    vm_v1.preset(0); vm_v1.preset(0)  # slot 2
    assert (vm_v1.preset(1) & 0xF) == (2 | 8)  # Go slot 2
    assert vm_v1.u8(RAM_POWER_BASE + 0) == 20
    # Zoom must remain untouched (documented no-op for legacy v1)
    z_v1, m_v1 = vm_v1.get_zoom_state()
    assert m_v1 == ((1 << 0) | (1 << 7)) and z_v1[0] == 6 and z_v1[7] == 2
    print("[PASS] 4. Legacy v1 preset Go restores powers/modes and leaves zoom untouched")

    # 5. Invalid v2 encoding (zoom nibble = 11) must be rejected on Go
    bad_payload = bytearray(40)
    bad_payload[25] = 0x0B  # group 0 zoom nibble = 11 (invalid)
    bad_payload[39] = 0xA5
    bad_body = struct.pack("<I", 0x53540203) + bytes(bad_payload)
    bad_rec = bad_body + struct.pack("<I", fnv1a_44(bad_body))
    sec_bad = bytearray(blank_sector)
    sec_bad[0x3000:0x3004] = struct.pack("<I", 0x49545031)
    sec_bad[0x3010:0x3040] = bad_rec
    vm_bad = BoardVM(image, bytes(sec_bad), brand=1)
    vm_bad.set_zoom_state({0: 2})
    vm_bad.w8(RAM_POWER_BASE + 0, 88)
    for _ in range(3):
        vm_bad.preset(0)
    vm_bad.preset(1)  # Go slot 3 (invalid)
    z_b, m_b = vm_bad.get_zoom_state()
    assert m_b == 1 and z_b[0] == 2 and vm_bad.u8(RAM_POWER_BASE + 0) == 88
    print("[PASS] 5. Invalid v2 zoom nibble rejected safely on Go")

    # 6. Del + repeated reuse + rollover compaction preserving v1 + v2 + native 0x0800B800..
    sec_mix = bytearray(sec_v1)
    # The native writer rebuilds its 80-byte shadow from live settings.
    # Note: OEM_ERASE erases the whole 16KB sector, and OEM_WRITE writes NATIVE_SHADOW -> NATIVE_JOURNAL
    vm_r = BoardVM(image, bytes(sec_mix), brand=1)
    vm_r.w8(RAM_POWER_BASE,97)
    # Slot 0: save 35 versions to force sector rollover compaction
    for k in range(35):
        vm_r.set_zoom_state({0: (k % 9) + 1, 15: 0})
        st = vm_r.preset(2)  # Save (or arm confirm)
        if st & 16:
            st=vm_r.preset(2)   # Confirm overwrite
        assert st==8
    assert any(op[0] == "erase" for op in vm_r.flash_ops), "Expected sector rollover erase!"
    assert vm_r.sector_bytes()[0x3800:0x3850] == bytes(vm_r.cpu.mem_read(RAM_NATIVE_SHADOW,80))
    assert vm_r.sector_bytes()[0x3810]==97
    # Cold reboot after rollover: verify slot 0 (v2) AND slot 2 (legacy v1) both survived!
    vm_after = BoardVM(image, vm_r.sector_bytes(), brand=1)
    vm_after.preset(1)  # Go slot 0
    z_a, m_a = vm_after.get_zoom_state()
    assert m_a == ((1 << 0) | (1 << 15)) and z_a[0] == (34 % 9) + 1 and z_a[15] == 0
    # Delete slot 0
    vm_after.preset(6)  # ACT_DELETE
    vm_del = BoardVM(image, vm_after.sector_bytes(), brand=1)
    assert (vm_del.preset(3) & 8) == 0, "Deleted slot 0 should be empty after reboot"
    # Slot 2 (legacy v1) still present!
    vm_del.preset(0); vm_del.preset(0)
    assert (vm_del.preset(3) & 8) == 8, "Legacy slot 2 should survive rollover and slot 0 delete"
    # Factory reset clears cache
    vm_del.call(FN_FACTORY_RESET)
    assert (vm_del.preset(3) & 8) == 0
    print("[PASS] 6. Del, 35x rollover compaction (v1+v2 preserved), and factory reset")


    # 7. Full address and zoom-code matrix, using a fresh VM for each readback.
    mm=(52,24,28,35,50,70,80,105,135,200)  # AUTO follows the simulated lens.
    for brand in (1,2,3,4,5,7):
        mount=int(brand!=1)
        vm=BoardVM(image,blank_sector,brand)
        native=[(1,100-i,18+i) for i in range(5)]
        extra=[(1,80-i) for i in range(12)]
        vm.set_groups(mount,native,extra)
        for offset in range(10):
            zoom={i:(i+offset)%10 for i in range(16)}
            vm.set_zoom_state(zoom)
            if offset:assert vm.preset(2)==24
            assert vm.preset(2)==8
            reload=BoardVM(image,vm.sector_bytes(),brand)
            reload.w8(RAM_AUTO_ZOOM,mm[0])
            assert reload.preset(1)==8
            assert reload.get_zoom_state()==(list(zoom.values()),65535)
            assert not reload.pump_zoom_rf(1)
            reload.call(0x08053398,4)
            reload.call(FN_IDLE_LOOP)
            assert not any(f[2]==0xb2 for f in reload.rf_frames)
            wanted=[bytes((0xa9,(10+i)%16,0xb2,mm[z])) for i,z in zoom.items()]
            assert reload.pump_zoom_rf(64)==wanted,(brand,offset,reload.rf_frames,wanted)
            assert not reload.pump_zoom_rf(4)
    print("[PASS] 7. Six mounts x 16 groups x 10 zoom codes, cold load and SPI B2 bytes")


if __name__ == "__main__":
    run_tests(Path(sys.argv[1] if len(sys.argv)>1 else "engineering/link.bin"))
