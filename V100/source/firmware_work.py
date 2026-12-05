from pathlib import Path
import hashlib
import struct

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

ROOT = Path(__file__).resolve().parent
# File offsets. The five stock main images end before this range. The
# native auxiliary updater reads a separate 32 KiB window at 0xF0000.
V100_PATCH_START = 0xB5000
V100_PATCH_END = 0xB8000
SPECS = {
    "V100C": (0x08008000, V100_PATCH_START, "a3a3107a7198eca7a5b642b299f27e99ccb7f002c29e19f21b48f1b22def75cd"),
    "V100N": (0x08008000, V100_PATCH_START, "f0c033412ac92a062c59f664fb933203c93386da3c80f405988ff4d421ee7b00"),
    "V100S": (0x08008000, V100_PATCH_START, "f11908d90e71f53fa5cf19329d27b330bffbe12ed5172376b5f82a1b977ecd02"),
    "V100F": (0x08008000, V100_PATCH_START, "fe92fbacce29e2ec22784371900f73bbe3e5052c49cc7e66845c276ab5fc7787"),
    "V100O": (0x08008000, V100_PATCH_START, "ed75d761ba9ddc52f9bbc8855480a75298de539f2f48582d0157390e85c3b732"),
}
DIS = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
ASM = Ks(KS_ARCH_ARM, KS_MODE_THUMB)


class Image:
    def __init__(self, model):
        self.model = model
        self.base, self.free, expected = SPECS[model]
        self.original = (ROOT / (model + ".bin")).read_bytes()
        assert hashlib.sha256(self.original).hexdigest() == expected
        self.data = bytearray(self.original)
        self.changes = []

    def change(self, at, data, desc):
        old = self.data[at:at+len(data)]
        assert old != data, (self.model, hex(at), desc)
        self.data[at:at+len(data)] = data
        self.changes.append([hex(at), old.hex(), bytes(data).hex(), desc])

    def instruction(self, at):
        return next(DIS.disasm(self.data[at:at+4], self.base + at, 1))

    def imm(self, old, new, offsets, desc):
        for at in offsets:
            i = self.instruction(at)
            assert "#" + hex(old) in i.op_str, (self.model,hex(at),i.mnemonic,i.op_str,old)
            b = bytearray(i.bytes)
            k = 0 if i.size == 2 else 2
            assert b[k] == old, (self.model,hex(at),b.hex(),old)
            b[k] = new
            j = next(DIS.disasm(b, self.base + at, 1))
            assert j.mnemonic == i.mnemonic and j.op_str == i.op_str.replace("#" + hex(old), "#" + hex(new)), (i.op_str,j.op_str)
            self.change(at,b,desc)

    def assemble(self, at, source):
        return bytes(ASM.asm(source, self.base + at)[0])

    def reserve(self, payload, desc):
        at = self.free
        if at < V100_PATCH_START or at + len(payload) > V100_PATCH_END:
            raise ValueError(f"{self.model} patch exceeds the reserved application area: {desc}")
        assert self.data[at:at+len(payload)] == b"\xff"*len(payload)
        self.change(at,payload,desc)
        self.free = (at+len(payload)+3)&~3
        return at

    def inject(self, source, desc):
        return self.reserve(self.assemble(self.free,source),desc)

    def jump(self, at, dest, desc):
        code = self.assemble(at,f"b.w {self.base+dest}")
        assert len(code)==4
        i = next(DIS.disasm(code,self.base+at,1))
        assert int(i.op_str[1:],16)==self.base+dest
        self.change(at,code,desc)

    def addr(self, offset):
        return hex(self.base + offset)

    def ptr(self, offset, new, desc):
        self.change(offset,struct.pack("<I",self.base+new),desc)
