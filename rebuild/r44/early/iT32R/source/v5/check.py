"""Small two-CPU offline replay. No radio or photometry."""
from v5.trace import boot,drag
from v5.meter import *
from v3 import replay as rp
from PIL import Image,ImageChops
import json
D=Path('engineering/v5')
S=json.loads((D/'symbols.json').read_text())
def compare(a,b):
 a,b=[Image.open(p).convert('RGB') for p in [a,b]]
 diff=ImageChops.difference(a,b)
 return diff.getbbox()
def gestures():
 b=boot('ref');drag(b)
 b=boot('v5');drag(b)
 for name in ['Hold55','Hold150','End']:
    diff=compare(D/'ref/reference'/(name+'.png'),b.dir/(name+'.png'))
    print('drawer',name,diff)
    if name=='End':assert not diff
    else:assert not diff or diff[2]<=155
 b.tap(70,120);b.capture('Preset')
 assert b.read(0x1000fcda)==5
 for x,y,end,dy in [(34,63,102,12),(39,90,67,1)]:
    b=boot('v5')
    b.touch(x,y,1)
    if x==34:b.touch(56,66,1)
    b.touch(end,y+dy,1);b.touch(end,y+dy,2);b.settle(2)
    assert b.read(0x1000fcda)==4
    b.capture('Select'+str(x))
    b.drag(309,83,214,84)
    assert b.read(0x1000fcda)==0
 b=boot('v5')
 b.drag(30,114,34,42)
 assert b.read(0x1000fcda)==0
 b.drag(305,102,142,100)
 assert b.read(0x1000fda3)==1
 print('PASS quick selection and return, vertical rejection and right-edge zoom')
def master():
 # The LCD fixture normally stubs the entire A9 function. Keep its real
 # implementation here and replace only byte-level device calls.
 orig=rp.rp.Uc.hook_add
 def hook(cpu,*args,**kw):
    if kw.get('begin')==0x8030b40:return 0
    return orig(cpu,*args,**kw)
 rp.rp.Uc.hook_add=hook
 try:b=boot('v5');u=b.u
 finally:rp.rp.Uc.hook_add=orig
 for i in range(5):
    b.set(0x20000afa+i,0);b.set(0x20000b26+i,0);w(u,0x1000ffc0+i*6,0)
 b.set(0x20000af9,0);b.scene(1);b.touch(0,0,2)
 w(u,0x1000fc00,2)
 frames=[]
 def stub(cpu,pc,*_):
    if pc==0x803e468:frames.append(cpu.reg_read(R)&255)
    cpu.reg_write(PC,cpu.reg_read(LR))
 for a in [0x803e468,0x80224e0,0x803e4ec,0x803d926,0x8036be0,0x80224bc]:
    u.hook_add(UC_HOOK_CODE,stub,begin=a,end=a)
 u.ctl_remove_cache(0x08000000,0x08120000)
 def service(dt):
    b.call(0x8053410,dt)
    b.call(S['fec_service'],raw=True)
 def swipe(x,step,ct,name):
    for j in range(ct):b.touch(x+step*j,136,1)
    b.capture(name+'Down')
    b.touch(x+step*(ct-1),136,2)
    b.settle(2);b.capture(name)
    def orange(s):return Image.open(b.dir/(s+'.png')).convert('RGB').tobytes().count(bytes([255,157,8]))
    print('Gr',name,r(u,0x20000b29),orange(name+'Down'),orange(name))
    assert orange(name)>30 and orange(name+'Down')==orange(name)
 service(20)
 swipe(118,15,7,'Fast')
 assert r(u,0x20000b29)==238
 assert r(u,0x20000b28)==0
 w(u,0x200000a5,128);service(30);service(30);assert not frames
 w(u,0x200000a5,0);service(10);service(10)
 def collect():
    data=bytes(frames);frames.clear()
    print('wire',data.hex())
    assert len(data)%7==0
    return [data[i+1:i+5] for i in range(0,len(data),7)]
 packet=collect()
 assert packet==[bytes.fromhex('a90ab100'),bytes.fromhex('a90ae6b2')]
 service(70);service(10);assert collect()==packet
 service(100);assert not frames
 swipe(206,-6,7,'Slow')
 raw=r(u,0x20000b29)
 assert 238<raw<250,raw
 service(1);service(30);service(8)
 other=collect();assert other[0]==packet[0] and other[1][-1]==160+(18-(raw-256))//2
 w(u,0x20000829,7);service(100);assert not frames
 w(u,0x1000fc00,0);w(u,0x20000b29,0);service(1);service(35)
 assert collect()==packet[:1]
 w(u,0x20000afd,1);service(90);assert not frames
 w(u,0x20000b28,8);service(30);service(75);assert not frames
 print('PASS sender, TTL-only, CH reset, local exclusion, no extension in Godox mode')
 return packet,other
def receiver(packet,other):
 rp.old=D/'companion/iT32_V1.18.bin'
 rp.OUT=D/'client'
 b=rp.LCD(True);u=b.u
 b.scene(0)
 for a,v in [(0x20000af9,0),(0x20000828,4),(0x20000b2c,8),(0x2000082a,10),(0x20000843,1),(0x1000fa4c,1),(0x200000a4,4),(0x20000b87,2),(0x1000ff48,117)]:
    w(u,a,v)
 b.scene(2);b.capture('Before')
 q=[]
 def stub(cpu,pc,*_):
    if pc==0x803e3f8:cpu.reg_write(R,q.pop(0))
    cpu.reg_write(PC,cpu.reg_read(LR))
 for a in [0x803e508,0x803e484,0x803e3f8,0x8018824,0x8036c28,0x803e3c4,0x8018874,0x802a1d4,0x803d982]:
    u.hook_add(UC_HOOK_CODE,stub,begin=a,end=a)
 u.ctl_remove_cache(0x08000000,0x08120000)
 def feed(pkt):
    q[:]=pkt
    run(u,0x8022e94)
    assert not q
 def render(title):
    b.settle(2);b.capture(title)
    assert r(u,0x20000b2c)==8
    print(title,'mode/local/display/meter',r(u,0x20000af9)&3,r(u,0x20000b2c),r(u,0x1000fa29),r(u,0x1000ff48))
 feed(bytes.fromhex('a90be6b2'));render('OtherGroup')
 assert not r(u,0x1000fa28)
 w(u,0x20000af9,1);w(u,0x1000ff20,50)
 for pkt in packet:feed(pkt)
 render('Match')
 assert r(u,0x1000fa28)==1 and r(u,0x1000fa29)==238 and not r(u,0x20000af9)&3
 assert r(u,0x1000ff48)==117 and r(u,0x20000b87)==2
 for pkt in other:feed(pkt)
 render('SlowMatch')
 assert r(u,0x1000fa29)==(18-2*(other[-1][-1]-160))%256
 w(u,0x20000829,21);render('Restored');assert not r(u,0x1000fa28)
 w(u,0x1000fa4c,0)
 for pkt in packet:feed(pkt)
 b.settle(2);assert not r(u,0x1000fa28)
 print('PASS RX real A9 dispatch, mode repair, local FEC and meter unchanged, Auto only')
if __name__=='__main__':
 import sys
 if 'ui' in sys.argv:gestures()
 else:receiver(*master())
