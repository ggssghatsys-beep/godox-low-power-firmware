from sim import *
for a in (0x3e508,0x3e484,0x3e3f8,0x18824):r.mem_write(0x8000000+a,b'\x70\x47')
n.mem_write(0x80078ec,b'\x70\x47')
q=[]
def readbyte(u,*args):u.reg_write(UC_ARM_REG_R0,q.pop(0))
r.hook_add(UC_HOOK_CODE,readbyte,begin=0x803e3f8,end=0x803e3f8)
def feed(data,stop=0x1000):
 q[:]=data
 run(r,0x22e94,stop=stop)
 return len(q)
def send(tx,h,v=32):
 put(n,0x20000575,0xa5 if tx else 255)
 for a,b in [(0x163,1),(0x14a,0),(0x16b,v),(0x1bd,1),(0x136,0),(0x15c,0),(0x172,0)]:put(n,0x20000000+a,b)
 packets.clear()
 run(n,0x66ac);run(n,0x6548,1,0)
 run(n,0x6648 if h else 0x655c)
 return list(packets)
def reset(rx):
 setup(1)
 put(r,0x1000fa4c,rx)
 put(r,0x20000b94,0)
 put(r,0x20000b87,0)
 put(r,0x20000b44,1)
def state():return tuple(get(a) for a in (0x20000b87,0x1000ff48,0x20000b94,0x20000b35,0x1000fa51,0x20000841))
if __name__=='__main__':
 for h in [0,1]:
  for tx in (0,1):
   reset(1)
   for a in send(tx,h):
    feed(a)
    print(a.hex(),state())
   print('trigger',feed(bytes.fromhex('d5190000'),stop=0x312c4 if h else 0x314d8),get(0x20000b74 if h else 0x20000b5c,2))
