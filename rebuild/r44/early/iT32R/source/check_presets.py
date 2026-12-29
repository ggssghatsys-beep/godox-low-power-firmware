"""python -B check_presets.py [engineering/groups.raw | full.bin]
Execute the stable preset/All-Shoot machine code. Only journal load/commit,
the native radio sender and its hardware delay are stubbed.
"""
from pathlib import Path
from hashlib import sha256
from sys import argv
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0 as R0,UC_ARM_REG_R1 as R1,
    UC_ARM_REG_R2 as R2,UC_ARM_REG_SP as SP,UC_ARM_REG_PC as PC,UC_ARM_REG_LR as LR)

BASE=0x800c000
P=0x1000fdc0
POWER,EXTRA,MIRROR=0x1000ff20,0x1000ffa0,0x1000ffc0
BRAND,IDX,TX,INHIBIT,EN=0x200000bc,0x200000c9,0x20000828,0x200000a5,0x1000ff84
PRESET=0x93ca4
END=0x9fffc
DONOR_BODY='d88c1cda9e27783cd23bc2f86a9e8faf3a36cb6bae546cdaa5d41b97e47aa7a1'

def check(image,is_r):
    assert __debug__ and len(image) in (0xa0000,921640,921641)
    # Fixed independently from R factory literals, not taken from the overlay.
    MODE,FEC,UI,ROLE=(0x20000afc,0x20000b28,0x20000be7,0x20000afb) if is_r else (0x20000afa,0x20000b26,0x20000be3,0x20000af9)
    SEND,DELAY,HSS,STOCK,B6=(0x16e80,0x2abe0,0x1b368,0x1b21c,0x1d8d8) if is_r else (0x16dbc,0x2ac28,0x1b37c,0x1b230,0x1d920)
    TEST,EARLY,SKIP,RESUME=(0x2438a,0x1d8d4,0x1d8ee,0x1d96e) if is_r else (0x2442a,0x1d91c,0x1d936,0x1d9b6)
    B1=(0x1d228,0x1d338,0x1d514,0x21a8c,0x21ab2) if is_r else (0x1d270,0x1d380,0x1d55c,0x21aa4,0x21aca)
    BC=(0x1d548,0x1dc26) if is_r else (0x1d590,0x1dc6e)
    m=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    for a,n in [(BASE,0xa0000),(0x20000000,0x20000),(0x10000000,0x10000)]:m.mem_map(a,n)
    m.mem_write(BASE,image[:0xa0000])
    read=lambda a,n=1:bytes(m.mem_read(a,n))
    def put(a,*values):m.mem_write(a,bytes(values))
    packets=[]
    commits=[]
    def stub(u,addr,size,user):
        a=addr-BASE
        x,y,z=[u.reg_read(r) for r in (R0,R1,R2)]
        if a==0x93864:pass
        elif a==0x93bd8:
            assert x<8
            data=read(y,40) if y else bytes(40)
            assert not y or data[39]==0xa5
            commits.append((x,data))
            m.mem_write(P+32+40*x,data)
        elif a==SEND:packets.append((x,y,z))
        elif a==DELAY:assert x==200
        u.reg_write(R0,0)
        u.reg_write(PC,u.reg_read(LR))
    for a in [0x93864,0x93bd8,SEND,DELAY]:
        m.hook_add(UC_HOOK_CODE,stub,begin=BASE+a,end=BASE+a)
    def run(at,*args,end=END):
        packets.clear()
        m.reg_write(SP,0x2001f000)
        m.reg_write(LR,BASE+END+1)
        for r,v in zip([R0,R1,R2],args):m.reg_write(r,v)
        m.emu_start(BASE+at+1,BASE+end,count=7000)
        assert m.reg_read(PC)==BASE+end,(hex(at),hex(m.reg_read(PC)))
        assert m.reg_read(SP)==0x2001f000-(32 if end==HSS else 0)
        return m.reg_read(R0)
    def action(a):return run(PRESET,a)
    def setup(brand):
        put(BRAND,brand)
        put(IDX,int(brand!=1))
        put(UI,1)
        put(TX,3)
        put(INHIBIT,0)
        put(ROLE,1)
        put(EN,0xa5)
    def expect(native,extra,idx):
        expected=[]
        for j,(mode,power) in enumerate([(mode,p) for mode,p,_ in native]+extra):
            group=(idx+j-(16 if j>=6 else 0))&0xffffffff
            ttl=mode==0 and (j<3 or (j==3 and not idx))
            expected.append((group,0xb1,0 if ttl else 1))
            if not ttl:expected.append((group,0xbc,min(power,100) if mode==1 else 255))
        assert packets==expected,(packets,expected)
    put(P+3,1)
    assert action(3)==0
    saved=[]
    for k in range(8):
        idx=k%2
        setup(idx+1)
        native=[(0,90,9+k),(1,100,15),(2,73,18),(0 if not idx else 1,97,20)]
        local=(1,87,21) if idx else (255,0,0)
        extra=[(1+(i+k)%2,(100-i*3-k)%101) for i in range(12)]
        saved.append((native,local,extra))
        for j,triplet in enumerate(([local] if idx else [])+native):
            for a,v in zip([MODE,POWER,FEC],triplet):put(a+j,v)
        flat=lambda groups:bytes(x for group in groups for x in group)
        m.mem_write(EXTRA,flat(extra))
        assert action(2)==8+k
        assert commits[-1]==(k,flat(native+[local]+extra)+b'\xa5')
        assert action(2)==24+k and action(4)==8+k
        assert action(0)==((k+1)%8)+(8 if k==7 else 0)
    assert len(commits)==8
    for k,(native,local,extra) in enumerate(saved):
        for idx in (0,1):
            setup(idx+1)
            put(EN,0)
            assert action(7)==8+k
            assert read(EXTRA,24)==bytes([2,70])*12
            assert read(MODE,4+idx)==bytes([2])*(4+idx)
            assert action(1)==8+k
            actual=native.copy()
            if idx and actual[3][0]==0:actual[3]=(2,)+actual[3][1:]
            expected=([(2,0,0) if local[0]==255 else local] if idx else [])+actual
            for j,t in enumerate(expected):
                assert tuple(read(a+j)[0] for a in [MODE,POWER,FEC])==t
                assert read(MIRROR+6*j)[0]==t[0]
            assert read(EXTRA,24)==flat(extra)
            expect(actual,extra,idx)
            put(INHIBIT,128)
            assert action(1)==8+k and not packets and read(P+2)==b'\1'
            put(INHIBIT,0)
            assert action(5)==8+k and read(P+2)==b'\0'
            expect(actual,extra,idx)
        action(0)
    print('8 slots, 16 same/cross mount applications, clear and deferred sync OK')
    native,local,extra=saved[0]
    for brand in [1,2,3,4,5,7]:
        idx=int(brand!=1)
        setup(brand)
        action(1)
        actual=native.copy()
        if idx:actual[3]=(2,)+actual[3][1:]
        for enabled in [0,0xa5]:
            put(EN,enabled)
            for at,end in [(TEST,HSS),(EARLY,B6)]:
                run(at,end=end)
                if enabled:expect(actual,extra,idx)
                else:assert not packets
            for flag in (0,1):
                put(0x20007005,flag)
                put(0x200009f7,42)
                run(SKIP,0,0x20007000,end=RESUME)
                assert packets==([(0x50,0xb2,42)] if flag else [])
            for site in B1+BC:
                cmd,val=(0xb1,1) if site in B1 else (0xbc,90)
                run(site,2,cmd,val,end=site+4)
                assert not packets
                if site in B1:
                    run(site,2,0xb1,0,end=site+4)
                    assert packets==[(2,0xb1,0)]
    for address,v in [(BRAND,0),(BRAND,6),(BRAND,8),(UI,0),(TX,0),(ROLE,2),(IDX,0),(INHIBIT,128)]:
        setup(2)
        put(address,v)
        run(TEST,end=STOCK)
        assert not packets
        run(SKIP,0,0x20007000,end=SKIP+4)
        assert not packets
        run(BC[0],2,0xbc,100,end=BC[0]+4)
        assert packets==[(2,0xbc,100)]
    assert action(6)==0 and commits[-1]==(0,bytes(40))
    print('TEST/B6, B1/BC gates, exclusion paths and deletion OK')

if __name__=='__main__':
    if len(argv)>1:
        image=Path(argv[1]).read_bytes()
    else:
        from stable import donor
        image=bytes(donor().data)
    print(sha256(image).hexdigest())
    check(image,sha256(image[:0xa0000]).hexdigest()!=DONOR_BODY)
