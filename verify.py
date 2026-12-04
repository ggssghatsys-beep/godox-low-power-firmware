"""Rebuild each verified image and exercise timing and rotary code in Unicorn."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_LR

from firmware_work import SPECS
from patch import MODELS, patch, read_original


INPUTS = {
    "it32": ("Godox_iT32_V1.18.zip", "dc02c6709f61fc6f3d8dbe20f7fb46c585d53877931ae4d6dc6c0205cd6bcbdf"),
    "v100n": ("Godox_Firmware_V100N_V1.05.zip", "7889d15cad951615614614f61e3eb74d0f305d6b2a58959e9ee972617e285529"),
    "ad200proii": ("Godox_AD200ProII_V1.05.zip", "804059f9b2c13ab68420bd52174744866699885ee3ee7aad7b220aa85d9319bb"),
}
STOP = 0x0811f000


class ThumbImage:
    def __init__(self, model, data):
        self.base = SPECS[model][0]
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.cpu.mem_map(0x08000000, 0x120000)
        self.cpu.mem_map(0x20000000, 0x40000)
        self.cpu.mem_write(self.base, data)

    def byte(self,address,value):
        self.cpu.mem_write(address,bytes([value]))

    def call(self, offset, *args):
        for register, value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args):
            self.cpu.reg_write(register,value)
        self.cpu.reg_write(UC_ARM_REG_SP,0x20030000)
        self.cpu.reg_write(UC_ARM_REG_LR,STOP | 1)
        self.cpu.emu_start((self.base+offset) | 1,STOP,count=50000)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == STOP
        return self.cpu.reg_read(UC_ARM_REG_R0)


def verify(originals):
    with TemporaryDirectory() as tmp:
        for key, (name, digest) in INPUTS.items():
            model = MODELS[key][0]
            source = originals / name
            built = patch(key, source, Path(tmp) / key).read_bytes()
            assert sha256(built).hexdigest() == digest, key
            before = ThumbImage(model, read_original(source,SPECS[model][2]))
            after = ThumbImage(model, built)
            if key in ("it32","v100n"):
                address, stock_limit = (0x22504,70) if key == "it32" else (0x14e48,80)
                for direction, code, step in product(range(2),range(101),(1,3,10)):
                    result = after.call(address, direction, code, step, 0x20000000)
                    assert after.cpu.reg_read(UC_ARM_REG_R3) == 0x20000000
                    assert 0 <= result <= 100
                    if (not direction and code <= stock_limit) or code + step < stock_limit:
                        assert result == before.call(address,direction,code,step)
                assert after.call(address,1,97,3) == 100
                assert after.call(address,0,100,3) == 97
            if key == "it32":
                compare_timing(before,after,0xce04,0x20000b05,80)
                compare_timing(before,after,0xce44,0x20000b11,80)
            if key == "ad200proii":
                for head in range(5):
                    for vm in (before,after):
                        vm.byte(0x20000093,head)
                        vm.byte(0x20000004,1)
                    compare_timing(before,after,0x3fc4,0x20000010,90)
                    compare_timing(before,after,0x4078,0x20000011,90)
            print(f"Verified {key}")


def compare_timing(before,after,entry,address,cap):
    last = None
    for code in range(101):
        after.byte(address,code)
        duration = after.call(entry)
        if code <= cap:
            before.byte(address,code)
            assert duration == before.call(entry)
        else:
            assert last >= duration > 0
        last = duration


if __name__ == "__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("originals",type=Path,help="Directory containing the three official ZIP files")
    verify(parser.parse_args().originals)
