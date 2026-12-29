"""Replay sender paths through native RF byte serialization, stopping at peripheral calls."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0 as R0, UC_ARM_REG_SP as SP, UC_ARM_REG_LR as LR, UC_ARM_REG_PC as PC
from stable import donor, BASE, ROOT

STACK = 0x2001f800
END = BASE + 0x51000
TX = 0x20000863
EXTRA = 0x1000ffa0
MIRROR = 0x1000ffc0
PEND = 0x1000fdc2
A = 0x1000ff20
ENABLE = 0x1000ff84


def verify(raw, r):
    # Keep the expected R offsets independent of the relocator.
    if r:
        sync,b6,test,tail,stock = 0xcff4,0x1d8d4,0x2438a,0x1b368,0x1b21c
        ui,mode,abc,body = 0x20000be7,0x20000afb,0x20000afc,0x20001464
        spi = 0x803e468
        skips = (spi,0x80224e0,0x803e4ec,0x803d926,0x8036be0,0x80224bc)
    else:
        sync,b6,test,tail,stock = 0xd054,0x1d91c,0x2442a,0x1b37c,0x1b230
        ui,mode,abc,body = 0x20000be3,0x20000af9,0x20000afa,0x20001420
        spi = 0x803e484
        skips = (spi,0x8022454,0x803e508,0x803d982,0x8036c28,0x8022430)
    u=Uc(UC_ARCH_ARM,UC_MODE_MCLASS|UC_MODE_THUMB)
    for start,size in [(BASE,0x100000),(0x10000000,0x10000),(0x20000000,0x20000)]:
        u.mem_map(start,size)
    u.mem_write(BASE,bytes(raw))
    wire=[]
    written=set()
    def stub(cpu,pc,n,unused):
        if pc==spi:
            wire.append(cpu.reg_read(R0)&255)
        for k in (0,1,2,3,12):
            cpu.reg_write(R0+k,0xa55a0000+k)
        cpu.reg_write(PC,cpu.reg_read(LR))
    for fn in skips:
        u.hook_add(UC_HOOK_CODE,stub,begin=fn,end=fn)
    def write(cpu,access,address,size,value,unused):
        if not (STACK-512<=address and address+size<=STACK):
            written.update(range(address,address+size))
    u.hook_add(UC_HOOK_MEM_WRITE,write)
    # Canaries on either side of both private group storage and native RF packet.
    u.mem_write(0x1000fd00,b'\xbd'*0x300)
    u.mem_write(TX-8,b'\xda'*20)
    # A freshly initialized Link state has no outstanding focal-length transfer.
    u.mem_write(0x1000fd80,bytes(64))
    regs=[0x71500000+i for i in range(13)]
    cases=packets=0
    for kind in ('sync','b6','test'):
        scenarios = [(m,e,c) for m in (1,2,3,4,5,7) for e in (0,1)
                     for c in ('mixed','manual','off','invalid')]
        scenarios += [(2,1,'multi'),(2,1,'inhibit'),(6,1,'invalid_mount'),(2,1,'rx')]
        # Exercise every legal M code at every private slot with distinct neighbours.
        scenarios += [(2,1,n) for n in range(101)]
        for mount,enabled,case in scenarios:
            c9=int(mount!=1)
            valid=case not in ('multi','inhibit','invalid_mount','rx')
            manual=[0,1,3,7,10,39,40,70,80,90,99,100]
            if isinstance(case,int):
                manual=[(case + i*7)%101 for i in range(12)]
            data=[(1,p) for p in manual]
            if case=='mixed':data=[(1 if i%2 else 255,p) for i,p in enumerate(manual)]
            if case=='off':data=[(255,p) for p in manual]
            if case=='invalid':data=[(1,101),(1,255),(0,12),(2,7)]*3
            for addr,val in [(ui,2 if case=='rx' else 1),(mode,2 if case=='multi' else 1),
                (0x200000bc,mount),(0x200000c9,c9),(0x20000828,3),
                (ENABLE,165 if enabled else 0),(0x200000a5,128 if case=='inhibit' else 0),
                (body+1,0x5c),(PEND,1)]:
                u.mem_write(addr,bytes([val]))
            u.mem_write(EXTRA,bytes(v for pair in data for v in pair))
            u.mem_write(abc+c9,bytes([0,1,255,1]))
            u.mem_write(A+c9,bytes([0,80,70,100]))
            u.mem_write(MIRROR,b'\xbd'*30)
            before=bytes(u.mem_read(EXTRA-8,40))
            wire.clear()
            written.clear()
            for i,v in enumerate(regs):
                u.reg_write(R0+i,v)
            u.reg_write(SP,STACK)
            u.reg_write(LR,END|1)
            if kind=='sync':
                entry,stop=sync,END
                u.reg_write(SP,STACK-32)
                u.mem_write(STACK-32,struct.pack('<8I',*regs[4:11],END|1))
                for i in range(4,11):
                    u.reg_write(R0+i,0x12340000+i)
            elif kind=='b6':
                entry,stop=b6,BASE+b6+4
            else:
                entry,stop=test,BASE+(tail if valid else stock)
            label=(kind,mount,enabled,case)
            try:
                u.emu_start((BASE+entry)|1,stop,count=25000)
            except Exception:
                print(label,hex(u.reg_read(PC)),wire[:20])
                raise
            assert u.reg_read(PC)==stop,(label,hex(u.reg_read(PC)))
            expected=[]
            def packet(idx,cmd,val):
                expected.extend([127,169,(idx+10)&15,cmd,val,53,59])
            if valid and (c9 if kind=='sync' else enabled):
                if kind!='sync':
                    packet(0,177,0)
                    for idx,power in enumerate((80,255,100),1):
                        packet(idx,177,1)
                        packet(idx,188,power)
                for idx,(state,power) in enumerate(data,4):
                    packet(idx,177,1)
                    value=255
                    if state==1:
                        value=(power if power<=100 else 255) if kind=='sync' else min(power,100)
                    packet(idx,188,value)
            assert wire==expected,(label,len(wire),len(expected),wire[:30],expected[:30])
            assert before==bytes(u.mem_read(EXTRA-8,40)),label
            allowed=set(range(TX,TX+4)) if expected else set()
            if valid and kind!='sync' and (enabled or kind=='b6'):
                if enabled:
                    allowed.add(PEND)
                    assert u.mem_read(PEND,1)[0]==0,label
                for i,m in enumerate([0,1,255,1]):
                    if (enabled and m==255) or (not enabled and c9 and i==3):continue
                    addr=MIRROR+(i+c9)*6
                    allowed.add(addr)
                    assert u.mem_read(addr,1)[0]==m,(label,hex(addr))
            assert written==allowed,(label,list(map(hex,written^allowed)))
            actual=[u.reg_read(R0+i) for i in range(13)]
            if kind=='test' and valid:
                assert u.reg_read(SP)==STACK-32
                assert u.mem_read(STACK-32,32)==struct.pack('<8I',*regs[4:11],(BASE+test+4)|1)
                assert actual[7]==mode
                actual[7]=regs[7]
            else:assert u.reg_read(SP)==STACK,label
            if kind=='sync':
                assert actual[4:12]==regs[4:12],label
            elif kind=='b6':
                assert actual==[body,0x5c]+regs[2:],(label,actual)
                assert u.reg_read(LR)==END|1
            else:
                assert actual==regs,label
                assert u.reg_read(LR)==(BASE+test+4)|1
            cases+=1
            packets+=len(wire)//7
    print('R' if r else 'donor',sha256(raw).hexdigest(),cases,'cases',packets,'serialized RF packets OK')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('file',nargs='?',type=Path,default=ROOT/'engineering/groups.raw')
    parser.add_argument('--donor-only',action='store_true')
    opts=parser.parse_args()
    if not __debug__:raise ValueError("Assertions must be enabled")
    verify(donor().data,False)
    if not opts.donor_only:verify(opts.file.read_bytes(),True)
