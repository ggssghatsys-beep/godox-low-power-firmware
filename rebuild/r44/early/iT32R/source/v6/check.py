from v3 import replay as rp
from v5.meter import run,w,r
from pathlib import Path
from hashlib import sha256,md5
rp.OUT=Path('engineering/v6')
def setup(v):
 rp.new=Path('engineering')/v/'iT32R_V1.02.bin'
 b=rp.LCD(False,3);b.scene(0);b.touch(0,0,2)
 u=b.u
 for a,n in [(0x200000bd,0),(0x20000a23,1),(0x200009f6,3),(0x200014b4,64),(0x200014ae,0)]:w(u,a,n)
 return b
def press(b):
 w(b.u,0x20000a0a,1);run(b.u,0x801ccc8)
 return b.read(0x20000afb)&3
def tap(b,x,y):
 b.touch(x,y,1);b.touch(x,y,2)
b=setup('v5')
assert b.read(0x20000afb)&3==1 and press(b)==0
print('Test5 Sony M -> TTL reproduced')
b=setup('v6/X5')
u=b.u
tap(b,150,65);assert r(u,0x20000afb)&3==1
tap(b,150,65);assert r(u,0x20000afb)&3==0
b.capture('SonyTTL')
tap(b,17,11);tap(b,17,11);assert r(u,0x20000afb)&3==1
w(u,0x1000ff20,60)
for sync in [0,16,0]:
 w(u,0x200014ae,sync)
 assert press(b)==1
 assert r(u,0x20000afb)&16==sync
 assert r(u,0x1000ff20)==60
 print('Sony half press mode M, sync',sync,'power',r(u,0x1000ff20))
b.capture('SonyM')
tap(b,150,65);tap(b,150,65)
assert press(b)==0
w(u,0x20000afb,1);w(u,0x20000828,3);w(u,0x20000be7,1)
assert press(b)==0
print('PASS center and top, TTL return and unchanged Gr path')
for version in ['v6','v6/X5']:
 d=(Path('engineering')/version/'iT32R_V1.02.bin').read_bytes()
 assert md5(d[:0xe1000]).digest()==d[0xe1000:0xe1010]
 assert d[0xa0000:0xe1000]==(Path('engineering')/version.replace('v6','v5')/'iT32R_V1.02.bin').read_bytes()[0xa0000:0xe1000]
 print(version,sha256(d).hexdigest())
