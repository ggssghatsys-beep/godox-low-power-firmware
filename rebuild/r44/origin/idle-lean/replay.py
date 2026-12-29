"""Measure four awake groups over a complete native channel/ID sync interval."""
from pathlib import Path
from hashlib import sha256
from struct import pack
import sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_SP,UC_ARM_REG_R0

def replay(path,history,sync):
    fw=Path(path).read_bytes()
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    for address,length in ((0x08000000,0x100000),(0x20000000,0x30000),(0x10000000,0x10000),(0x40000000,0x30000)):
        u.mem_map(address,length)
    u.mem_write(0x0800c000,fw)
    for address,value in ((0x20000828,3),(0x20000829,5),(0x2000082b,17),(0x20000832,5),(0x20000833,17),
      (0x2000083f,3),(0x200000cf,4),(0x200000c9,1),(0x200000bc,3),(0x20000be3,1),(0x1000fd1a,1),
      (0x200000a5,0x80 if sync else 0)):
        u.mem_write(address,bytes([value]))
    if history:
        u.mem_write(0x1000fc90,bytes([5,17,3,1]))
        u.mem_write(0x1000fcf8,b'\1')
    code=[]
    spi=[]
    u.hook_add(UC_HOOK_CODE,lambda _,pc,*unused:code.append(pc))
    def write_spi(u,*unused):
        spi.append(u.reg_read(UC_ARM_REG_R0)&255)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,write_spi,begin=0x803e484,end=0x803e484)
    for address in (0x803e508,0x803d982,0x8036c28):
        u.hook_add(UC_HOOK_CODE,lambda u,*unused:u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR)),begin=address,end=address)
    counts=[]
    events=[]
    states=[]
    for i in range(40):
        code.clear()
        spi.clear()
        u.mem_write(0x20001104,pack('<I',100+i*20))
        u.reg_write(UC_ARM_REG_SP,0x2002f000)
        u.reg_write(UC_ARM_REG_LR,0x08001001)
        u.emu_start(0x8055d6f,0x8055d72,count=100000)
        assert u.reg_read(UC_ARM_REG_PC)==0x8055d72
        counts.append(len(code))
        if spi: events.append((i+1,bytes(spi).hex()))
        states.append((bytes(u.mem_read(0x20000000,0x2000)),bytes(u.mem_read(0x1000fac0,0x540))))
    return counts,events,states
if __name__=='__main__':
    old,new=sys.argv[1:]
    for history,sync in [(False,False),(True,False),(True,True)]:
        a,tx,states=replay(old,history,sync)
        b,tx2,states2=replay(new,history,sync)
        assert tx2==tx==([(40,'7fb4a00511353b')] if sync else [])
        assert states==states2
        print('history',history,'sync',sync,'first',a[0],b[0],'40-tick totals',sum(a),sum(b),'frames',tx)
