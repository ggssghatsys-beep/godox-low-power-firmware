from link import *
from collections import Counter
from build_rx import PIN
assert hashlib.md5(im[:0xe1000]).digest()==im[0xe1000:0xe1010]
old=hashlib.sha256(im).hexdigest()==PIN
def shoot(frames,h,rx=1,extra=False,skip=0):
 reset(rx)
 for packet in frames:
  if packet[2]==skip:continue
  assert feed(packet)==0
  if extra and packet[2]==0xb4 and packet[3]==1:feed(bytes.fromhex('a90ab404'))
 tag=state()
 assert tag[2]==(30 if extra else 12)
 rem=feed(bytes.fromhex('d5190000'),stop=0x312c4 if h else 0x314d8)
 v=get(0x20000b74 if h else 0x20000b5c,2)
 assert v==(get(0x40000c34,4) if h else get(0xe000e014,4)//168)
 return tag,rem,v,get(0x20000b88)
print('SHA256',hashlib.sha256(im).hexdigest())
for h in (0,1):
 for extra in [False,True]:
  counts=Counter()
  for val in range(256):
   stock=send(0,h,val)
   precise=send(1,h,val)
   assert stock==[p for p in precise if p[2] not in (0xe0,0xe5)]
   a=shoot(stock,h,extra=extra)
   b=shoot(precise,h,extra=extra)
   assert a==shoot(precise,h,0,extra)
   if not old:assert a==b,(h,extra,val,a,b)
   counts[(b[2]>a[2])-(b[2]<a[2])]+=1
   if val==32:print('HSS',h,'extra preflash',extra,'example stock/precise',a,b)
  print('counts -1 shorter, 0 same, +1 longer:',counts)
if old:sys.exit(0)
# Sweep every legal final X5 B9 code independently of the meter fixture.
for h in [0,1]:
 for v in range(64*h,256):
  b9=(v+h*128)%256
  frm=send(1,h,32)
  packets.clear()
  run(n,0x928c if h else 0x9288,1,0xb9,b9)
  frm=frm[:4]+list(packets)+frm[-1:]
  a=shoot(frm,h,0)
  assert a==shoot(frm,h)==shoot(frm,h,skip=0xe0)==shoot(frm,h,skip=0xe5),(v,h)
  w=shoot(frm,h,skip=0xb9)
  assert w[0][0]==2 and abs(((w[0][1]+128*h)%256)-v)<=1,(v,w)
print('PASS 448 final inputs, missing header/E5 return to B9; E5-only inversion within one unit of normalized B9')
for h in (0,1):
 seq=send(1,h,32)
 reset(1)
 for p in seq[:-2]:feed(p)
 a=state()
 feed(bytes([169,11,229,221]))
 assert a==state()
 feed(bytes([169,10,229,190]))
 assert a==state()
 feed(seq[-2]);assert a==state()
 reset(1)
 for p in seq:
  if p[2] in (0xb3,0xe0,0xb9,0xe5):feed(p)
 assert state()[0]==0 and state()[4]==0
print('PASS wrong group, inconsistent, duplicate and missing initial C0 energy-only check')
r.mem_write(0x801c1ec,b'\x70\x47')
reset(1)
for i in range(8):
 put(r,0x20000b44,1);put(r,0x20000b94,0)
 for p in send(i%2,0,32):
  if i and p[2]==0xc0:continue
  feed(p)
 assert state()[:3]==(2,120,12)
 feed(bytes.fromhex('d5190000'))
 assert state()[0]==2 and state()[4]==0 and get(0x20000b5c,2)==125
print('PASS eight ordinary triggers alternating stock/direct without repeated C0, Nikon preflash and main')
for brand,head in [(1,16),(3,32),(4,80),(5,64),(7,96)]:
 reset(1)
 for a,k,v in [(80,192,brand),(80,224,head),(10,185,120),(10,229,153)]:pkt(a,k,v)
 assert state()[0:2]==(1,153)
 pkt(80,192,brand)
 assert state()[0]==brand
print('PASS 5 non-Nikon receiver identities, direct and restore')

