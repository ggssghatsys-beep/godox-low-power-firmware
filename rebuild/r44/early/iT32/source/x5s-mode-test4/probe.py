import lcd,sys
from lcd import *
lcd.old=sys.argv[1] if len(sys.argv)>1 else 'base.bin'
def start(mode=0):
 b=LCD(True,3)
 for a,v in [(0x200000bd,0),(0x200009f6,3),(0x20000af9,mode),(0x20000b0d,1),(0x20000b44,1),(0x20000b3c,1),(0x200000c8,0),(0x1000ff20,60)]:
  b.set(a,v)
 b.scene(0);b.touch(0,0,2)
 return b
def tap2(b,x=160,y=65):
 for n in range(2):
  for st in [1,2]:
   b.touch(x,y,st);print(st,'phase',b.read(0x1000fa59),'mode',b.read(0x20000af9),'af4',b.read(0x20000af4))
  b.call(0x8053410,65)
def b0(b,mode,flags=16):
 packet=bytearray(24)
 packet[0]=flags;packet[1]=mode;packet[2]=1;packet[6:9]=bytes([1,64,1])
 for i in range(4):packet[13+2*i:15+2*i]=bytes([mode,60])
 b.u.mem_write(0x20001469,bytes(packet))
 b.set(0x20000a0a,1)
 b.call(0x801cd24)
 print('B0',mode,'local',b.get(0x20000af9),'power',b.get(0x1000ff20),'af4',b.get(0x20000af4))
if __name__=='__main__':
 b=start();b.capture('start')
 b.u.hook_add(UC_HOOK_MEM_WRITE,lambda u,k,a,n,v,d:print('mode write',hex(u.reg_read(UC_ARM_REG_PC)),v),begin=0x20000af9,end=0x20000af9)
 tap2(b);b.settle(2);b.capture('after')
 b.set(0x20000af9,1);b0(b,0);tap2(b)
