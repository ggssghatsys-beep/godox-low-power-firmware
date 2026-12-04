"""Rebuild each verified image and exercise timing and rotary code in Unicorn."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_LR

from firmware_work import DIS, SPECS
from build_other_r3 import V100_UI_SHIFTS
from verify_ad200_display import verify_display
from it32_receiver_e import MANUAL, MULTI
from patch import MODELS, patch, read_original
from verify_it32_memory import verify_sender_memory
from verify_it32_touch import verify_native_group_taps


INPUTS = {
    "it32": ("Godox_iT32_V1.18.zip", "5f4eabbd7860d8e6715512c229786fd5a685d54e1cbfaf7051476423f10d1935"),
    "v100c": ("Godox_Firmware_V100C_V1.11.zip", "2c13b9dc3e4e487bd31696c99436c3b22e52b0b318c346ec1e7a6888ea6e0321"),
    "v100n": ("Godox_Firmware_V100N_V1.05.zip", "f4136cedc0b3fb0cc0faa48b0a0560b26e71dc7663c4d4c5a5b19cf97c67c092"),
    "v100s": ("Godox_Firmware_V100S_V1.06.zip", "12a3e4934e54f84f4b53beff97a1daefe60a902309f92dda4e4873bb98d66d0c"),
    "v100f": ("Godox_Firmware_V100F_V1.03.zip", "495177170cbdd9d9417f84529e6e386af369d2a510d6b95781c91986ee71126c"),
    "v100o": ("Godox_Firmware_V100O_V1.04.zip", "8088e604548b55c03c5501976aa163788e3f50e5935aec3e3483758360b3e524"),
    "ad200proii": ("Godox_AD200ProII_V1.05.zip", "fe51e4785d025568df29958f54a13371efaed2c814fcdc2436dbccbdec16eabc"),
}
STOP = 0x0811f000

# Native auxiliary-update entry, acknowledgement state and accessory ID.
V100_AUX_UPDATE = {
    "C": (0x0802d0b0, 0x20000460, 0x20000580),
    "N": (0x0802c8e0, 0x20000420, 0x20000540),
    "S": (0x0802d27c, 0x20000460, 0x20000582),
    "F": (0x0802d21c, 0x20000410, 0x20000532),
    "O": (0x0802c720, 0x2000045c, 0x2000057c),
}


def verify_ad200_group_reference(original):
    """Read the address-indexed RGB565 table and verify the full group font."""
    vm = ThumbImage("AD200", original)
    vm.cpu.reg_write(UC_ARM_REG_SP, 0x1000f000)
    vm.cpu.emu_start(0x0800c191, 0x0800c248, count=3_000_000)
    assert vm.cpu.reg_read(UC_ARM_REG_PC) == 0x0800c248
    palette = struct.unpack("<16H", vm.cpu.mem_read(0x200004dc, 32))
    assert palette == (0xfb20, 0x060e, 0x801f, 0xf80e, 0xddbf, 0x07f9, 0x04df, 0xcff5,
                       0xfc10, 0xfdcf, 0xf800, 0x07e0, 0x001f, 0x07ff, 0xf81f, 0xffe0)
    font = 0x080499f0
    glyph_callback = int.from_bytes(vm.cpu.mem_read(font, 4), "little") & ~1
    for char in "ABCDEF0123456789":
        assert vm.call(glyph_callback - vm.base, font, 0x20028000, ord(char), 0)


class ThumbImage:
    def __init__(self, model, data):
        self.base = SPECS[model][0]
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.cpu.mem_map(0x08000000, 0x120000)
        self.cpu.mem_map(0x20000000, 0x40000)
        self.cpu.mem_map(0x10000000, 0x10000)
        self.cpu.mem_write(self.base, data)

    def byte(self,address,value):
        self.cpu.mem_write(address,bytes([value]))

    def call(self, offset, *args, count=50000):
        for register, value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args):
            self.cpu.reg_write(register,value)
        self.cpu.reg_write(UC_ARM_REG_SP,0x20030000)
        self.cpu.reg_write(UC_ARM_REG_LR,STOP | 1)
        self.cpu.emu_start((self.base+offset) | 1,STOP,count=count)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == STOP
        return self.cpu.reg_read(UC_ARM_REG_R0)


def verify_v100_auxiliary(mount, original, candidate):
    """Capture the actual ARM updater's 512 packets, including erased padding."""
    entry, state, accessory_id = V100_AUX_UPDATE[mount]
    expected = original[0xf0000:].ljust(0x8000, b"\xff")
    vm = ThumbImage("V100" + mount, candidate)
    # Flash beyond the physical BIN is erased. Unicorn maps it as zeros.
    vm.cpu.mem_write(vm.base + len(candidate), b"\xff" * (0xf8000 - len(candidate)))
    vm.byte(accessory_id, 0x7b)
    vm.byte(state, 1)
    packets = []
    page_sums = []
    declarations = []
    completions = []

    def receive(cpu):
        address = cpu.reg_read(UC_ARM_REG_R0)
        length = cpu.reg_read(UC_ARM_REG_R1)
        packet = bytes(cpu.mem_read(address, length))
        if packet[0] == 0xc8:
            declarations.append(packet[1:])
            vm.byte(state + 2, 1)
            vm.byte(state + 3, 0)
        elif packet[0] == 0xc0:
            assert length == 70 and packet[3] == 64
            assert int.from_bytes(packet[1:3], "little") == len(packets)
            assert int.from_bytes(packet[-2:], "little") == (sum(packet[:-2]) + 1) & 0xffff
            packets.append(packet[4:-2])
        elif packet[0] == 0xc1:
            page_sums.append(int.from_bytes(packet[1:5], "little"))
            vm.byte(state + 3, 0)
        elif packet[0] == 0xc3:
            completions.append(packet)
        elif packet[0] == 0xc5:
            vm.byte(state + 1, 1)
        else:
            raise AssertionError(packet.hex())

    def peripheral(cpu, address, size, transmit):
        if transmit:
            receive(cpu)
        cpu.reg_write(UC_ARM_REG_R0, 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    # Only stub external I/O, UI progress and delays. The real checksum,
    # length, address, packet formatting and copy loops all execute.
    for delta in (0x16, 0x54, 0x62, 0x13c, 0x150, 0x260, 0x288, 0x28c, 0x290, 0x294):
        at = entry + delta
        ins = next(DIS.disasm(bytes(vm.cpu.mem_read(at, 4)), at))
        assert ins.mnemonic == "bl"
        target = int(ins.op_str[1:], 16)
        vm.cpu.hook_add(UC_HOOK_CODE, peripheral, delta == 0x54, begin=target, end=target)
    assert vm.call(entry - vm.base, count=5_000_000) == 0
    assert declarations == [sum(expected).to_bytes(4, "little") + b"\x00\x80"]
    assert page_sums == [sum(expected[i:i+1024]) for i in range(0, len(expected), 1024)]
    assert len(completions) == 1 and b"".join(packets) == expected


def verify(originals):
    with TemporaryDirectory() as tmp:
        for key, (name, digest) in INPUTS.items():
            model = MODELS[key][0]
            source = originals / name
            built = patch(key, source, Path(tmp) / key).read_bytes()
            assert sha256(built).hexdigest() == digest, key
            original = read_original(source,SPECS[model][2])
            before = ThumbImage(model, original)
            after = ThumbImage(model, built)
            if key == "it32" or key.startswith("v100"):
                address, stock_limit = (0x22504, 70) if key == "it32" else (0x14e48 + V100_UI_SHIFTS[model[-1]][8], 80)
                for direction, code, step in product(range(2),range(101),(1,3,10)):
                    result = after.call(address, direction, code, step, 0x20000000)
                    assert after.cpu.reg_read(UC_ARM_REG_R3) == 0x20000000
                    assert 0 <= result <= 100
                    if (not direction and code <= stock_limit) or code + step < stock_limit:
                        assert result == before.call(address,direction,code,step)
                assert after.call(address,1,97,3) == 100
                assert after.call(address,0,100,3) == 97
            if key == "it32":
                verify_sender_memory(lambda: ThumbImage(model, built))
                compare_timing(before,after,0xce04,0x20000b05,80,after_address=MANUAL)
                compare_timing(before,after,0xce44,0x20000b11,80,after_address=MULTI)
                # C/Cm share ID 1. N, S, O, F and L each use a distinct ID.
                for accessory in (1, 2, 3, 4, 5, 7):
                    verify_native_group_taps(ThumbImage(model, built), accessory)
            if key.startswith("v100"):
                verify_v100_auxiliary(model[-1], original, built)
            if key == "ad200proii":
                # OFF can reach the duration callback while the M label is absent.
                assert after.call(0x1ea4, 0xff) == before.call(0x1ea4, 0xff) == 0
                verify_display(original, built)
                verify_ad200_group_reference(original)
                for head in range(5):
                    for vm in (before,after):
                        vm.byte(0x20000093,head)
                        vm.byte(0x20000004,1)
                    compare_timing(before,after,0x3fc4,0x20000010,90)
                    compare_timing(before,after,0x4078,0x20000011,90)
            print(f"Verified {key}")


def compare_timing(before,after,entry,address,cap,*,after_address=None):
    if after_address is None:
        after_address = address
    last = None
    for code in range(101):
        after.byte(after_address,code)
        duration = after.call(entry)
        if code <= cap:
            before.byte(address,code)
            assert duration == before.call(entry)
        else:
            assert last >= duration > 0
        last = duration


if __name__ == "__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("originals",type=Path,help="Directory containing the seven official ZIP files")
    verify(parser.parse_args().originals)
