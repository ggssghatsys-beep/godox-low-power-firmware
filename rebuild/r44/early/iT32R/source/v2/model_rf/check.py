"""Small R modeling smoke test. Run from it32r-port with python -B."""
from pathlib import Path
import sys,struct,subprocess,os
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_MCLASS,UC_MODE_THUMB,UC_HOOK_CODE
from unicorn.arm_const import *
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path.insert(0,str(ROOT/'upstream/iT32/source/link'))
import build_zoom_step as z
z.PATCH_RANGES=[('.text',0x80f0000,0x8100000)]
zig=os.environ.get('IT32_ZIG',str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe'))
subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,--no-gc-sections','-Wl,-e,model_rf_poll','-Wl,-T,check.ld','model_rf.c','-o','check.elf'],cwd=D,check=True)
payloads,sym=z.read_elf(D/'check.elf')
m=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
for a,n in [(0x8000000,0x120000),(0x20000000,0x20000),(0x10000000,0x10000),(0x40000000,0x30000)]:
    m.mem_map(a,n)
base=0x800c000
if len(sys.argv)>1:
    import json,hashlib
    path=Path(sys.argv[1])
    data=path.read_bytes()
    print('Combined',hashlib.sha256(data).hexdigest())
    m.mem_write(base,data)
    sym=json.loads((path.parent/'symbols.json').read_text())
else:
    m.mem_write(base,(ROOT/'engineering/link.bin').read_bytes())
    m.mem_write(0x80f0000,payloads[0x80f0000])
frames=[]
spi=[]
def stub(u,addr,size,_):
    lr=u.reg_read(UC_ARM_REG_LR)
    if addr==base+0x32468:
        v=u.reg_read(UC_ARM_REG_R0)
        if lr==base+0x24b57:
            assert v==0x7f
            spi.clear()
        elif lr==base+0x24b5f:
            spi.append(v)
            if len(spi)==4:frames.append(tuple(spi))
    u.reg_write(UC_ARM_REG_PC,lr)
for at in [0x32468,0x324ec,0x31926,0x2abe0]:
    m.hook_add(UC_HOOK_CODE,stub,begin=base+at,end=base+at)
def write(a,v):m.mem_write(a,bytes([v]))
def read(a):return m.mem_read(a,1)[0]
def call(name,*args):
    end=0x8100000
    m.reg_write(UC_ARM_REG_LR,end|1)
    m.reg_write(UC_ARM_REG_SP,0x2001fbc0)
    for reg,v in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2),args):m.reg_write(reg,v)
    m.emu_start(sym['model_rf_'+name]|1,end,count=4000)
    assert m.reg_read(UC_ARM_REG_PC)==end
    assert m.reg_read(UC_ARM_REG_SP)==0x2001fbc0
    return m.reg_read(UC_ARM_REG_R0)
def poll(t):
    m.mem_write(0x20001100,struct.pack('<I',t))
    call('poll')
call('init')
assert not call('busy')
assert call('set',0,1,88) and call('level')==90 and call('local')==1
call('preview',0)
assert read(0x20000aea)==0 and read(0x20001581)==1
assert not call('set',17,1,10) and not call('set',1,1,10)
for addr,v in [(0x20000be7,1),(0x20000afb,1),(0x20000828,3),(0x200000bc,2),(0x200000c9,1)]:write(addr,v)
assert call('set',1,1,70)
assert call('set',1,1,88)
assert call('set',16,0,0)
assert call('busy')
write(0x200000a5,128)
poll(10)
write(0x200000a5,0)
poll(14)
assert not frames
poll(15)
poll(20)
poll(25)
assert frames==[(169,9,211,0),(169,10,211,1),(169,10,209,88)],frames
assert not call('busy')
# Decode sent commands through the real R receive-side branch table.
for _,group,cmd,value in frames:
    m.reg_write(UC_ARM_REG_R0,cmd-0xb0)
    m.reg_write(UC_ARM_REG_R2,value)
    m.emu_start(0x8026913,0x8026f08,count=30)
    assert m.reg_read(UC_ARM_REG_PC)==0x8026f08
    assert read(0x20000aea if cmd==0xd3 else 0x20000aeb)==(value if cmd==0xd3 else 8)
assert call('set',1,1,10)
poll(30)
assert frames[-1]==(169,10,209,10)
assert call('set',1,0,0)
write(0x20000829,4)
poll(36)
assert not call('busy') and len(frames)==4
write(0x200000bc,1)
write(0x200000c9,0)
assert call('set',7,1,100)
poll(41)
poll(46)
assert frames[-2:]==[(169,0,211,1),(169,0,209,100)]
print('R body, preview, SPI D3/D1, receiver decode, coalescing, inhibit and identity OK',frames)
