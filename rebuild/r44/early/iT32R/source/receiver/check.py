"""Run from it32r-port with python -B -m receiver.check [combined.bin]."""
import sys
from pathlib import Path
from hashlib import md5, sha256
from struct import pack, unpack_from
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import *
from power import manual_r
from . import install, BASE, MANUAL, MULTI, METERING

stock = (manual_r.ROOT/'stock/iT32R_V1.02.bin').read_bytes()
def build(manual):
    img = manual_r.RImage(stock)
    if manual:
        manual_r.install(img)
    prior = img.free
    install(img)
    print('RX start/end',hex(prior),hex(img.free))
    img.change(0xe1000,md5(img.data[:0xe1000]).digest(),'G3 MD5')
    return bytes(img.data)

def verify(rom):
    assert len(rom)==len(stock) and rom[0xe1010:]==stock[0xe1010:]
    assert md5(rom[:0xe1000]).digest()==rom[0xe1000:0xe1010]
    assert rom[0xa0000:0xe1000]==stock[0xa0000:0xe1000]
    assert rom[0x8f994:0x8fee4]==stock[0x8f994:0x8fee4]
    assert rom[:0x2c0]==stock[:0x2c0]
    for original, extended, count in [(0x20000b07,MANUAL,57),(0x20000b13,MULTI,45),
            (0x20000b4d,METERING,35),(0x2000098c,0x1000ff5c,3),(0x20000992,0x1000ff70,3)]:
        found=0
        for at in range(0x260,0x54500,4):
            n=unpack_from('<I',stock,at)[0]-original
            if 0<=n<6:
                assert unpack_from('<I',rom,at)[0]==extended+n,hex(at)
                found+=1
        assert found==count
    u=Uc(UC_ARCH_ARM,UC_MODE_MCLASS|UC_MODE_THUMB)
    u.mem_map(BASE,0x100000)
    u.mem_write(BASE,rom)
    u.mem_map(0x20000000,0x20000)
    u.mem_map(0x10000000,0x10000)
    write,read=u.mem_write,u.mem_read
    def byte(addr):return read(addr,1)[0]
    def setbyte(addr,n):write(addr,bytes([n]))
    def put(addr,n):write(addr,pack('<I',n))
    def get(addr):return unpack_from('<I',read(addr,4))[0]
    def reg(n):return u.reg_read(UC_ARM_REG_R0+n)
    sp=0x2001e000
    def run(start,end,**regs):
        u.reg_write(UC_ARM_REG_SP,sp)
        for key,v in regs.items():u.reg_write(UC_ARM_REG_R0+int(key[1:]),v)
        u.emu_start((BASE+start)|1,BASE+end,count=10000)
        assert u.reg_read(UC_ARM_REG_PC)==BASE+end,(hex(start),hex(u.reg_read(UC_ARM_REG_PC)))
    run(0x3f2ee,0x3f2f4)
    assert reg(0)==0x10000000 and reg(1) in (0xff20,0xff18,0xfdb8,0xfd30,0xfd28)
    write(MANUAL,b'\xaa'*100)
    run(0x9128,0x912c)
    assert reg(12)==0x20000ae2
    for ptr,default in [(MANUAL,70),(MULTI,70),(METERING,0)]:
        assert read(ptr,20)==b'\xaa'*6+bytes([default])*11+b'\xaa'*3
    for start,end in [(0x23900,0x23924),(0x24f84,0x24fa6)]:
        write(METERING-1,b'\xaa'*19)
        run(start,end)
        assert read(METERING-1,19)==b'\xaa'+bytes(17)+b'\xaa'
    # Real R child lookup and real R popup loop. Stub only the UI constructors,
    # graphics calls and event binding. Capture all labels, positions and borders.
    ui=0x20001bec
    root=0x20003000
    buttons=[0x20004000+0x100*i for i in range(16)]
    labels=[x+0x80 for x in buttons]
    def children(obj,items):
        put(obj+8,obj+16)
        put(obj+16,obj+32)
        put(obj+20,len(items))
        for i,val in enumerate(items):put(obj+32+4*i,val)
    children(root,[0,0]+buttons)
    for b,l in zip(buttons,labels):children(b,[l])
    put(ui+0x54,root)
    write(ui+0x58,b'\xcc'*112)
    positions={};chars={};border={};colors={};fonts={}
    def call(cpu,addr,size,_):
        if addr==0x80570b0:
            assert get(sp)==36 and get(sp+4)==42
            cpu.reg_write(UC_ARM_REG_R0,buttons[reg(4)])
        elif addr==0x80573e0:cpu.reg_write(UC_ARM_REG_R0,labels[reg(4)])
        elif addr==0x804ab92:chars[reg(0)]=chr(reg(2))
        elif addr==0x804fe8c:fonts[reg(0)]=reg(1)
        elif addr==0x804f9a2:positions[reg(0)]=(reg(1),reg(2))
        elif addr==0x804fd94:border[reg(0)]=reg(1)
        elif addr==0x804fd50:colors[reg(0),reg(2)]=reg(1)
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    for addr in (0x80570b0,0x80573e0,0x804ab92,0x804f9a2,0x804fd94,0x804fd50,
                 0x804fe60,0x804b678,0x8042b56,0x804fe8c,0x804fd72,0x804fe74):
        u.hook_add(UC_HOOK_CODE,call,begin=addr,end=addr)
    run(0x4e798,0x4e834,r4=0,r6=ui,r7=0)
    assert ''.join(chars[l] for l in labels)=='ABCDEF0123456789'
    # The OEM descriptor and bitmap callbacks read actual R font records.
    badge=get(BASE+0x49f58)
    for label in labels:
        code=ord(chars[label])
        for font in (fonts.get(label,0x807a348),badge if code>=65 else get(badge+20)):
            u.reg_write(UC_ARM_REG_LR,(BASE+0x100)|1)
            run((get(font)&~1)-BASE,0x100,r0=font,r1=0x20007000,r2=code,r3=0)
            assert reg(0)==1,(hex(font),code)
            u.reg_write(UC_ARM_REG_LR,(BASE+0x100)|1)
            run((get(font+4)&~1)-BASE,0x100,r0=font,r1=code)
            assert BASE<=reg(0)<BASE+0xa0000 and any(read(reg(0),48))
    assert [get(ui+0x58+4*i) for i in range(8)]==buttons[:4]+labels[:4]
    assert read(ui+0x78,80)==b'\xcc'*80
    assert [positions[b] for b in buttons]==[(5+39*(i%8),44+48*(i//8)) for i in range(16)]
    bias,slot,wire,saved=0x200000c9,0x20000b3d,0x2000082a,0x20001586
    for i in range(16):
        write(0x20000d70+i*2,pack('<H',0x9a37+173*i))
    extended=rom[0x1adc8]==100
    setbyte(0x20000828,4)
    setbyte(0x20000b37,0)
    for first in (0,1):
        setbyte(bias,first)
        for i,b in enumerate(buttons):
            code=(i+10)%16
            setbyte(slot,0xff)
            run(0x22c28,0x22c74,r4=b)
            assert (byte(slot),byte(wire),byte(saved))==(first+i,code,code)
            # Enter the factory RF property callback using the address
            # actually written by the touch callback. BD mirrors slot zero.
            for key,ptr,value,limit in [(0xb9,METERING,0xa7,0xa7),
                    (0xbc,MANUAL,100,100 if extended else 70),
                    (0xbc,MANUAL,255,255),(0xbd,MULTI,60,60)]:
                for target in range(16):
                    initial=b'\xbc'*20
                    write(ptr,initial)
                    u.reg_write(UC_ARM_REG_LR,(BASE+0x100)|1)
                    run(0x1a900,0x100,r0=target,r1=key,r2=value)
                    expected=bytearray(initial)
                    if target==code:
                        expected[first+i]=limit
                        if key==0xbd:expected[0]=limit
                    assert read(ptr,20)==expected,(i,first,code,target,key,read(ptr,20))
            run(0x84fa,0x850c,r5=0x20001570)
            assert byte(wire)==byte(saved)==code
            run(0x49dd8,0x49dfc)
            assert reg(4)==code
            for start,end,delta in [(0x8e5c,0x8e8c,-1),(0x11dd4,0x11dfc,1)]:
                setbyte(slot,i+first)
                run(start,end)
                assert byte(slot)==first+(i+delta)%16
                assert byte(wire)==byte(saved)==(code+delta)%16
            put(sp+28,(BASE+0x100)|1)
            border.clear();colors.clear()
            run(0x4d052,0x100,r5=code)
            assert len(colors)==32 and len(border)==16
            assert [item for item,n in border.items() if n]==[b] and border[b]==2
            for j,obj in enumerate(buttons):
                col=unpack_from('<H',read(0x20000d70+2*((j+10)%16),2))[0]
                assert colors[obj,0]==colors[obj,1]==(col if i==j else (col>>1)&0x7bef)
        for code in range(256):
            want=first+((code+6)%16 if code<16 else 0)
            run(0x17d0e,0x17d1c,r0=code,r1=first,r9=slot)
            assert byte(slot)==want
            run(0x4988c,0x49896,r0=first,r1=code)
            assert byte(slot)==want
    print('PASS RX selector, +/- wrap, restore, 2048 RF property calls, guarded widget slots, palette, arrays and seal',sha256(rom).hexdigest())

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions')
    if len(sys.argv)>1:verify(Path(sys.argv[1]).read_bytes())
    else:
        for manual in (False,True):verify(build(manual))
