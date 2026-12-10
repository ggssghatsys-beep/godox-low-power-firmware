"""Compile the menu ABI to Thumb and replay it alongside the five pinned RC1 ROMs."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[1]
WORK = PORT.parents[1] / '2026-12-08/gen/work'
sys.path[:0] = [str(WORK / 'toolchain'), str(PORT / 'radio')]
from test_radio import BASE, MASK, SP, STOP, Rig, frame
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP,
                               UC_ARM_REG_PC, UC_ARM_REG_PRIMASK)

RC1 = PORT / 'integration/ordinary-rc1'
CODE, SESSION = 0x081d0000, 0x20024000
# RC1 physical TEST's call to test_sync, followed by movs r0,#9 and BL fire.
TEST = dict(C=0x869a, F=0x9206, N=0x840a, O=0x85b2, S=0x91fe)


def compile_backend(mount):
    with tempfile.TemporaryDirectory() as name:
        t = Path(name)
        (t / 'layout.ld').write_text('SECTIONS { .text 0x081d0000 : { '
            '*(.text.select_light_enter) } .exit : { *(.text.select_light_exit) } '
            '.ready : { *(.text.select_light_ready) } .rest : { *(.text*) *(.rodata*) } '
            '/DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }')
        subprocess.run(['clang', '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4',
                        '-mthumb', '-Oz', '-ffreestanding', '-ffunction-sections', '-fno-builtin',
                        '-Wall', '-Wextra', '-Werror', '-DSELECT_LIGHT_MOUNT=' + str(ord(mount)),
                        '-c', HERE / 'backend.c', '-o', 'backend.o'], cwd=t, check=True)
        subprocess.run([WORK / 'toolchain/ziglang/zig', 'ld.lld', '-T', 'layout.ld',
                        '-e', 'select_light_enter', 'backend.o', '-o', 'backend.elf'], cwd=t, check=True)
        elf = (t / 'backend.elf').read_bytes()
    off, = struct.unpack_from('<I', elf, 32)
    stride, count, ns = struct.unpack_from('<3H', elf, 46)
    sections = [struct.unpack_from('<10I', elf, off+i*stride) for i in range(count)]
    names = elf[sections[ns][4]:][:sections[ns][5]]
    image, api = bytearray(), {}
    for i, _, flags, vma, off, size, *_ in sections:
        if flags & 2 and size:
            assert CODE <= vma < CODE+4096 and vma-CODE >= len(image)
            image.extend(bytes(vma-CODE-len(image)) + elf[off:off+size])
            api[names[i:names.index(0,i)].decode()] = vma
    return bytes(image), api


class Board(Rig):
    def __init__(self, m, image, code, api):
        super().__init__(image, m)
        self.api = api
        self.u.mem_write(CODE, code)
        self.shift = int(m != 'C')
        self.first = self.modes + self.shift
        self.en = self.first + (0x42 if m in 'CS' else 0x40)
        self.fec = self.modes + 0x2c - (m != 'C' and m != 'S')  # replaced by pinned layout below
        import json
        layouts = json.loads((PORT / 'ttl/fec.json').read_text())
        self.fec = int(next(row['fec_ram'] for row in layouts if row['model'] == m), 16)
        self.physical = BASE + TEST[m]
        # Derive the local-emission guard from the native literal after D5 09.
        site = TEST[m]+10
        ldr, = struct.unpack_from('<H', image, site)
        assert ldr >> 8 == 0x48
        self.local, = struct.unpack_from('<I', image, ((site+4)&~3) + 4*(ldr&255))
        self.modes16 = [self.first+i if i<5 else 0x1000ff88+i-5 for i in range(16)]
        self.powers16 = [self.powers+self.shift+i if i<5 else 0x1000ff98+i-5 for i in range(16)]
        self.original = [0,1,2,0,1,1,2,1,1,2,1,1,2,1,1,1]
        for i, addr in enumerate(self.modes16):
            self.put(addr, self.original[i]); self.put(self.powers16[i], 20+i)
        for i in range(5):
            self.put(self.en-self.shift+i, 1 if i!=2+self.shift else 0)
            self.put(self.fec+i, [0,8,232,3,239][i])
        self.put(self.local, 0)
        self.u.mem_write(SESSION-4,b'left'); self.u.mem_write(SESSION+28,b'next')

    def read(self, addr, size=1):
        return bytes(self.u.mem_read(addr,size))

    def call(self, key, mask=0, ptr=SESSION):
        self.u.reg_write(UC_ARM_REG_R0, ptr); self.u.reg_write(UC_ARM_REG_R1, mask)
        self.run(self.api[key]); assert self.read(SESSION-4,4)+self.read(SESSION+28,4)==b'leftnext'
        return struct.unpack('<i',struct.pack('<I',self.u.reg_read(UC_ARM_REG_R0)))[0]

    def snapshot(self):
        return ([self.read(a)[0] for a in self.modes16], [self.read(a)[0] for a in self.powers16],
                self.read(self.en-self.shift,5), self.read(self.fec,5), self.read(self.local))

    def expected(self, mask):
        out = []
        for i, base in enumerate(self.original):
            mode = base if mask & (1<<i) else 2
            wire = (10+i)%16
            ttl = mode==0 and i<5-self.shift
            out.extend(frame(wire,0xb1,int(not ttl)))
            if not ttl: out.extend(frame(wire,0xbc,20+i if mode==1 else 255))
        return out

    def key_test(self, active):
        # Execute the stock RC1 TEST sync and D5 sender and inspect the actual
        # local-tail decision. Stop at the branch target before lamp hardware.
        stop = self.physical+18 if active else self.physical+22
        self.stream.clear(); self.u.reg_write(UC_ARM_REG_SP, SP)
        self.u.emu_start(self.physical|1, stop, count=200000)
        assert self.u.reg_read(UC_ARM_REG_PC)==stop and self.u.reg_read(UC_ARM_REG_SP)==SP
        assert bytes(self.stream).count(bytes([0x7f,0xd5,9,0x35,0x3b]))==1, self.stream
        return self.stream[:]


def test(m, image, code, api):
    b = Board(m,image,code,api)
    orig = b.snapshot()
    assert b.call('.exit')==0 and b.call('.ready')==0
    assert b.call('.text',1<<16)==-1 and b.call('.text',1,ptr=0)==-1
    for role, control in [(0,0),(4,0),(3,2)]:
        b.put(b.role,role); b.put(b.modes-1,control)
        assert b.call('.text',1)==-2 and not b.stream and b.snapshot()==orig
    b.put(b.role,3); b.put(b.modes-1,0)
    for mask in [1<<i for i in range(16)]+[0,65535,0x856d]:
        assert b.call('.text',mask)==0 and b.stream==b.expected(mask), (m,mask,b.stream)
        modes,powers,enable,fec,local = b.snapshot()
        assert modes==[v if mask>>i&1 else 2 for i,v in enumerate(orig[0])]
        assert powers==orig[1] and fec==orig[3] and local==b'\1'
        assert enable==bytes(v if i<b.shift or mask>>(i-b.shift)&1 else 0 for i,v in enumerate(orig[2]))
        assert b.call('.ready')==1 and b.call('.text',mask)==0 and not b.stream
    # RF inhibit between B1 and BC. The retry advances at BC, without an extra B1.
    b.arm=frame(10,177,1)
    assert b.call('.text',2)==-3 and b.stream==frame(10,177,1)
    assert b.call('.ready')==0 and b.call('.text',2)==-3 and not b.stream
    b.put(MASK,0)
    assert b.call('.text',2)==0 and b.stream==b.expected(2)[7:]
    b.arm=frame(10,177,0)
    assert b.call('.exit')==-3 and b.stream==frame(10,177,0)
    assert b.snapshot()[:4]==orig[:4] and b.call('.ready')==0
    b.put(MASK,0)
    assert b.call('.exit')==0 and b.stream==b.expected(65535)[7:] and b.snapshot()==orig
    assert b.call('.exit')==0 and not b.stream
    for changed in [b.role,b.role+1,b.role+3,b.modes-1]:
        assert b.call('.text',1)==0
        before=b.read(changed)[0]; b.put(changed,4 if changed==b.role else 2)
        assert b.call('.ready')==0 and b.call('.exit')==-2 and not b.stream and b.snapshot()==orig
        b.put(changed,before)
    # Prime and restore with both All-Shoot states. Replay periodic polling
    # before physical TEST, and consume its real mode/power frames in wire order.
    for flag in [0,0x41534f4e]:
        b.u.mem_write(0x1000ffe4, struct.pack('<I',flag))
        for active,mask in [(True,0x8029),(False,65535)]:
            assert (b.call('.text',mask) if active else b.call('.exit'))==0
            stream=b.stream[:]+b.run()+b.key_test(active)
            raw=bytes(stream); last_d5=raw.index(bytes([127,213,9,53,59]))
            addr={}
            for i in range(last_d5):
                if raw[i:i+2]==b'\x7f\xa9' and raw[i+5:i+7]==b'\x35\x3b':
                    wire,cmd,value=raw[i+2:i+5]; addr[wire,cmd]=value
            ex=b.expected(mask)
            for i in range(0,len(ex),7):
                wire,cmd,v=ex[i+2:i+5]; assert addr[wire,cmd]==v,(m,flag,wire,cmd,v,addr)
        assert b.snapshot()==orig and b.read(0x1000ffe4,4)==struct.pack('<I',flag)
    b.u.reg_write(UC_ARM_REG_PRIMASK,1)
    assert b.call('.text',1)==0 and b.u.reg_read(UC_ARM_REG_PRIMASK)==1
    assert b.call('.exit')==0 and b.u.reg_read(UC_ARM_REG_PRIMASK)==1


def main():
    if not __debug__: raise RuntimeError('machine-code checks need assertions enabled')
    for line in (RC1/'SHA256SUMS.txt').read_text().splitlines():
        digest, filename=line.split(); m=filename[4]; image=(RC1/filename).read_bytes()
        assert sha256(image).hexdigest()==digest
        code,api=compile_backend(m)
        test(m,image,code,api)
        print(f'PASS {m} RC1={digest} Thumb={len(code)} B SHA256={sha256(code).hexdigest()}',flush=True)


if __name__=='__main__': main()
