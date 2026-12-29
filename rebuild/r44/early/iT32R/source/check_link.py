"""Execute the R Link machine code, substituting only UI and radio side effects."""
from pathlib import Path
from hashlib import sha256
import json
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC as PC,UC_ARM_REG_R0 as R0,UC_ARM_REG_SP as SP,UC_ARM_REG_LR as LR

ROOT=Path(__file__).resolve().parent/'engineering'
rom=(ROOT/'link.bin').read_bytes()
symbols=json.loads((ROOT/'link-source/symbols.json').read_text())
BASE=0x800c000
END=BASE+0x51000
L=0x1000fd38
S=0x1000fd80
ALL,SEL,DOWN,UP,CLEAR,RESET,APPLY=19,20,21,22,24,25,27
u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
for start,size in [(BASE,0x100000),(0x10000000,0x10000),(0x20000000,0x20000)]:
    u.mem_map(start,size)
u.mem_write(BASE,rom)
calls=[]
def stub(uc,pc,size,ctx):
    calls.append(pc)
    uc.reg_write(R0,int(pc==0x0809f5fc))
    uc.reg_write(PC,uc.reg_read(LR))
for addr in (0x08042edc,0x0802a180,0x0809f5fc):
    u.hook_add(UC_HOOK_CODE,stub,begin=addr,end=addr)

def w(addr,value):u.mem_write(addr,bytes([value]))
def r(addr,size=1,signed=False):return int.from_bytes(u.mem_read(addr,size),'little',signed=signed)
def mode(g):return (0x20000afc+g-1+mount if g else 0x20000afc) if g<5 else 0x1000ffa0+2*(g-5)
def power(g):return (0x1000ff20+g-1+mount if g else 0x1000ff20) if g<5 else mode(g)+1
def fec(g):return 0x20000b28+g-1+mount if g else 0x20000b28
def selected():return r(L+4,4)&0x1ffff
def offsets():
    all_ev=(r(L,4)>>17)&8191
    return (all_ev-8192 if all_ev>=4096 else all_ev,r(L+46,2,True))
def init(c9,thirds=0):
    global mount
    mount=c9
    calls.clear()
    u.mem_write(0x10000000,bytes(65536))
    u.mem_write(0x20000000,bytes(131072))
    # Distinct synthetic FEC values; real R raw-to-index function is executed.
    u.mem_write(0x200000de,bytes(range(41,60)))
    for addr,val in [(0x200000c9,c9),(0x20000be7,1),(0x20000afb,1),
                     (0x200000bc,2 if c9 else 1),(0x20000115,thirds),
                     (S+34,100),(S+35,3),(L+11,255),(L-1,0xac),(S,0x51)]:
        w(addr,val)
    for g in range(1-c9,17):
        w(mode(g),1)
        w(power(g),50)
        if g<=4:w(fec(g),50)

actions=0
def click(*ids):
    global actions
    for idx in ids:
        actions+=1
        u.reg_write(R0,idx)
        u.reg_write(SP,0x2001fbc0)
        u.reg_write(LR,END|1)
        for k in range(4,12):u.reg_write(R0+k,0x71100000+k)
        try:u.emu_start(symbols['link_activate']|1,END,count=100000)
        except Exception:
            print('idx',idx,'PC',hex(u.reg_read(PC)))
            raise
        assert u.reg_read(PC)==END and u.reg_read(SP)==0x2001fbc0
        assert all(u.reg_read(R0+k)==0x71100000+k for k in range(4,12))
        assert r(L-1)==0xac and r(S)==0x51

def values(**overrides):
    actual={g:r(power(g)) for g in range(1-mount,17)}
    expected={g:overrides.get(str(g),50) for g in actual}
    assert actual==expected,(actual,expected,offsets(),hex(selected()))

def exercise(c9):
    init(c9)
    click(SEL,UP)
    values()
    assert offsets()==(0,0)
    for g in range(1-c9,17):
        init(c9)
        click(SEL,g,UP)
        assert selected()==1<<g and offsets()==(0,3)
        values(**{str(g):49})
        click(g)
        values()
        assert selected()==0 and offsets()==(0,3)
        click(g,CLEAR)
        values()
        assert selected()==0 and offsets()==(0,3)
        click(g,APPLY,RESET)
        values(**{str(g):49})
        assert offsets()==(0,0)
    for scope in (ALL,SEL):
        init(c9)
        click(SEL,5,16,UP,ALL,UP,scope,APPLY)
        assert r(power(5))==48 and r(power(16))==48 and r(power(1))==49
        assert offsets()==((0,3) if scope==ALL else (3,0))
        click(RESET)
        values(**({str(g):49 for g in range(1-c9,17)} if scope==ALL else {'5':49,'16':49}))
    init(c9)
    w(mode(8),255)
    click(SEL,8,6,UP,ALL,UP,CLEAR)
    assert selected()==0 and offsets()==(3,3)
    values(**{str(g):49 for g in range(1-c9,17) if g!=8})
    click(RESET)
    values()
    init(c9)
    click(SEL,1,5,16,UP)
    w(power(5),24)
    w(mode(16),255)
    click(CLEAR,RESET)
    values(**{'5':24,'16':49})
    init(c9)
    click(SEL,5,UP)
    w(0x200000c9,1-c9)
    click(RESET)
    assert r(power(5))==49
    init(c9)
    w(0x2000010b,1)
    w(0x20000b32,1)
    click(ALL,UP)
    assert r(0x1000ff20)==50 and r(power(16))==49
    for cap in (70,80,90,100):
        for edge,key in ((0,UP),(cap,DOWN)):
            init(c9)
            w(S+34,cap)
            w(power(16),edge)
            click(ALL,key,SEL,1,16,key)
            values(**{'16':edge})
            assert offsets()==(0,0)
    init(c9,1)
    w(mode(1),0)
    click(SEL,1,16,UP)
    assert r(fec(1))==51 and r(power(16))==47 and offsets()==(0,10)
    assert r(0x1000ffc0+6*c9+2)==51 and r(0x20000e1c+c9)==10
    assert 0x0802a180 in calls and 0x0809f5fc in calls
    click(UP,UP)
    assert r(fec(1))==53 and r(power(16))==40
    click(CLEAR)
    assert r(fec(1))==50 and r(power(16))==50
    init(c9)
    w(mode(1),0)
    click(SEL,1,UP)
    assert r(fec(1))==50
    click(UP)
    assert r(fec(1))==51
    click(RESET)
    assert r(fec(1))==50

def cancellation():
    # The final value initially equals the unmodified value. Apply commits
    # one contribution and Reset must remove ONLY the other one.
    from itertools import product
    failures=[]
    count=0
    for c9,scope,step,up_first,sel_first,group in product(
            (0,1),(ALL,SEL),(0,1),(0,1),(0,1),('A','E','9','TTL')):
        init(c9,step)
        g={'A':1,'E':5,'9':16,'TTL':1}[group]
        ttl=group=='TTL'
        addr=fec(g) if ttl else power(g)
        if ttl:w(mode(g),0)
        # For decimal TTL use a full EV so the raw FEC remains exact.
        n=10 if ttl and not step else 1
        direction=1 if up_first else -1
        sel_key=(UP if up_first else DOWN,)*n
        all_key=(DOWN if up_first else UP,)*n
        delta=(1 if step else 3) if ttl else (-3 if step else -1)
        click(SEL,g)
        if sel_first:
            click(*sel_key,ALL,*all_key)
        else:
            click(ALL,*all_key,SEL,*sel_key)
        assert selected()==1<<g and r(addr)==50
        units=direction*(10 if step else 3)*n
        assert offsets()==(-units,units)
        click(scope,APPLY)
        assert offsets()==((0,units) if scope==ALL else (-units,0))
        assert r(addr)==50
        click(RESET)
        assert offsets()==(0,0)
        expected=50+delta*direction*(1 if scope==SEL else -1)
        if r(addr)!=expected:
            failures.append((c9,scope,step,up_first,sel_first,group,expected,r(addr)))
        assert r(power(8))==(50+(3 if step else n)*direction if scope==ALL else 50)
        count+=1
    print(count,'cancellation scenarios',len(failures),'failures')
    assert not failures,failures[:6]


if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(sha256(rom).hexdigest())
    for c9 in (0,1):exercise(c9)
    print(actions,'ordinary actions passed')
    cancellation()
    print(actions,'total actions passed')
