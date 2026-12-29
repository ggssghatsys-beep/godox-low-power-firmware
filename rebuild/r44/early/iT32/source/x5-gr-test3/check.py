from send import *
from rx import receiver
def checkcolor(name):
 def orange(s):return Image.open('lcd/reference/'+s+'.png').convert('RGB').tobytes().count(bytes([255,157,8]))
 a,c=orange(name+'Down'),orange(name)
 assert a==c and a>30,(name,a,c)
 print('Orange pixels',name,a,c)
b,frames=boot()
def cycle(dt):
 b.call(0x8053410,dt);b.call(S['service'])
def collect():
 wire=bytes(frames);frames.clear()
 assert len(wire)%7==0
 print('wire',wire.hex())
 return [wire[i+1:i+5] for i in range(0,len(wire),7)]
def move(name,x,dx,end):
 swipe(b,name,x,dx)
 checkcolor(name);b.settle(3)
 pairs=collect()
 assert b.read(0x20000b26)==0 and b.read(0x20000b27)==end
 assert pairs==[bytes.fromhex('a90ab100'),bytes([169,10,230,160+(18-(end-256))//2])]*2
 return pairs[:2]
fast=move('Fast',118,15,238)
slow=move('Slow',206,-6,242)
b.set(0x1000fa56,0);b.set(0x20000b27,0);cycle(1)
b.set(0x200000a5,128);cycle(35);assert not frames
b.set(0x200000a5,0);cycle(6);assert collect()==fast[:1]
b.set(0x20000829,6);cycle(85);assert not frames
b.set(0x20000b26,4);cycle(1);cycle(50);assert not frames
print('PASS Gr adjustment, Godox B1 only, busy guard, channel change and local exclusion')
receiver(fast,slow)
exec(Path('manual.py').read_text())
checkcolor('Manual')
assert b.read(0x1000fda3)==4
print('PASS left-edge select and manual hold')
