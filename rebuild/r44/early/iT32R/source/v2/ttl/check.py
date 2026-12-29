"""Short CPU replay only. Run python -B v2/ttl/check.py in it32r-port."""
from pathlib import Path
import sys
from hashlib import sha256
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0 as R0, UC_ARM_REG_LR as LR, UC_ARM_REG_PC as PC, UC_ARM_REG_SP as SP
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from power.manual_r import RImage
from v2.ttl import BASE, ROOT, install, TX, RX

if not __debug__:raise ValueError("assertions required")
stock=(ROOT/'stock/iT32R_V1.02.bin').read_bytes()
first=(ROOT/'engineering/link.bin').read_bytes()
img=RImage(stock)
img.data[:]=first
img.free=start=0x902e0
syms=install(img)
assert img.free<=0x90574
allowed=set(range(start,img.free))
for at in (*TX,RX):allowed.update(range(at,at+4))
assert all(i in allowed for i,(a,b) in enumerate(zip(first,img.data)) if a!=b)
assert first[0xa0000:]==img.data[0xa0000:]
print('Base',sha256(first).hexdigest(),'reservation',img.free-start)
u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
for addr,n in [(BASE,0x100000),(0x20000000,0x20000),(0x10000000,0x10000)]:
    u.mem_map(addr,n)
if len(sys.argv)>1:
    final=Path(sys.argv[1]).read_bytes()
    assert all(final[i]==img.data[i] for i in allowed)
    print('Combined',sha256(final).hexdigest())
    img.data=bytearray(final)
u.mem_write(BASE,bytes(img.data))
spi=[]
def stub(cpu,pc,n,unused):
    if pc==0x803e468:spi.append(cpu.reg_read(R0)&255)
    for k in (0,1,2,3,12):cpu.reg_write(R0+k,0xabcd0000+k)
    cpu.reg_write(PC,cpu.reg_read(LR))
for pc in (0x803e468,0x80224e0,0x803e4ec,0x803d926,0x8036be0,0x80224bc):
    u.hook_add(UC_HOOK_CODE,stub,begin=pc,end=pc)

def call(entry,*args,stop=BASE+0x51000):
    for k,x in enumerate(args):u.reg_write(R0+k,x)
    for k in range(4,12):u.reg_write(R0+k,0x77770000+k)
    u.reg_write(SP,0x2001fbc0)
    u.reg_write(LR,stop|1)
    u.emu_start(entry|1,stop,count=5000)
    assert u.reg_read(PC)==stop and u.reg_read(SP)==0x2001fbc0
    assert all(u.reg_read(R0+k)==0x77770000+k for k in range(4,12))
    return u.reg_read(R0)

def w(p,v):u.mem_write(p,bytes([v]))
def r(p):return u.mem_read(p,1)[0]
def cfg(x):
    call(syms['ttl_set'],x)
    assert call(syms['ttl_get'])==x

brand=0x20000b89
energy=0x1000ff4a
u.mem_write(0x1000fbfc,b'ABCD')
u.mem_write(0x1000fc40,b'EFGH')
assert call(syms['ttl_get'])==1
w(0x2000082a,10)
w(0x20000828,4)
w(0x20000b3d,2)
w(brand,3)
w(energy,0x44)

def rx(group,key,value,want_brand,want_energy):
    call(BASE+0x1a900,group,key,value)
    assert (r(brand),r(energy))==(want_brand,want_energy),(group,key,value,r(brand),r(energy))
rx(11,0xe5,0x77,3,0x44)
rx(80,0xe0,0x31,3,0x44)
rx(80,0xe1,0x2f,3,0x44)
rx(80,0xe5,0x25,3,0x44)
assert u.mem_read(0x1000fc03,3)==bytes([0x31,0x2f,0x25])
rx(10,0xe5,0x90,1,0x90)
rx(10,0xe5,0x91,1,0x91)
rx(10,0xb9,0x33,3,0x33)
rx(10,0xe5,0x81,1,0x81)
rx(10,0xc0,4,4,0x81)
rx(10,0xe5,0x83,1,0x83)
cfg(0)
assert r(brand)==4
rx(10,0xe5,0x99,4,0x83)
rx(10,0xb9,0x64,4,0x64)
print('12 RX property calls OK')

def tx(site,g,mount,hss,b9,frames):
    spi.clear()
    w(0x200009f6,mount)
    w(0x200000c9,int(mount!=1))
    w(0x20000b4c,26 if hss else 0)
    call(BASE+site,g,0xb9,b9,stop=BASE+site+4)
    expected=[byte for a,b,c in frames for byte in (127,169,a,b,c,53,59)]
    assert spi==expected,(mount,spi,expected)
    assert r(0x20000b4c)==(26 if hss else 0)

w(0x20000828,3)
tx(TX[3],1,2,0,59,[(10,185,59)])
cfg(2)
for i in TX[:3]:
    tx(i,80,3,0,17,[(80,224,32),(80,185,17)])
cfg(3)
w(0x1000ff48,152)
w(0x20000b28,3)
for m,hs,b9,head,expected in [(1,0,75,16,149),(2,1,203,49,112),(3,0,22,32,116),
                             (4,1,4,81,108),(5,0,16,64,116),(7,1,15,97,120)]:
    tx(TX[3],int(m!=1),m,hs,b9,[(80,224,head),(10,185,b9),(10,229,expected)])
tx(TX[3],1,6,1,83,[(10,185,83)])
assert u.mem_read(0x1000fbfc,4)==b'ABCD' and u.mem_read(0x1000fc40,4)==b'EFGH'
print('11 TX calls OK including six profile IDs and unrecognized ID')
