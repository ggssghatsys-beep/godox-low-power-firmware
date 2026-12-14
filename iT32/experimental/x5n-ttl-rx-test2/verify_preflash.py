from unicorn import *
from unicorn.arm_const import *
from pathlib import Path
from build_preflash import build as first
from build_rx import build as second
def build(raw):return second(first(raw))
import sys,itertools,hashlib
raw=Path(sys.argv[1]).read_bytes()
new=build(raw)
assert new==Path('iT32_V1.18.bin').read_bytes()
assert new[0xa0000:0xe1000]==raw[0xa0000:0xe1000] and new[0xe1010:]==raw[0xe1010:]
assert hashlib.md5(new[:0xe1000]).digest()==new[0xe1000:0xe1010]
def run(image,role,page,mask,mode,clock,width,ready):
 u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
 for a,n in [(0x8000000,0x100000),(0x10000000,65536),(0x20000000,0x30000),(0x40020000,4096),(0xe000e000,4096)]:u.mem_map(a,n)
 u.mem_write(0x800c000,image)
 def put(a,v,n=1):u.mem_write(a,v.to_bytes(n,'little'))
 for a,v in [(0xbc,2),(0xbb,clock),(0x828,role),(0x829,7),(0x82b,9),(0xc9,1),(0xbe3,1),(0xb44,ready),(0xb4a,0x55),(0xafa,mode),(0xb03,1)]:put(0x20000000+a,v)
 put(0x1000fda3,page)
 for i in range(1,5):put(0x20000afa+i,1)
 for i in range(5,17):put(0x1000ff96+i*2,1)
 put(0x1000fd14,(~(mask>>1))&65535,2)
 put(0x1000fd10,mask,4)
 for i,v in [(6,1),(10,1),(11,7),(12,9),(13,1)]:put(0x1000fd10+i,v)
 u.reg_write(UC_ARM_REG_SP,0x2001f000)
 u.reg_write(UC_ARM_REG_LR,0x8008001)
 u.reg_write(UC_ARM_REG_R0,width)
 writes=[]
 def watch(u,k,a,n,v,d):
  if a>=0x40000000:writes.append((a,v))
 u.hook_add(UC_HOOK_MEM_WRITE,watch,begin=0x40000000,end=0xefffffff)
 u.hook_add(UC_HOOK_MEM_READ,lambda *_:put(0xe000e010,0x10005,4),begin=0xe000e010,end=0xe000e010)
 u.hook_add(UC_HOOK_MEM_INVALID,lambda u,k,a,*_:print(hex(u.reg_read(UC_ARM_REG_PC)),hex(a),args))
 if role==3 and page==4:
  u.reg_write(UC_ARM_REG_R0,1)
  u.reg_write(UC_ARM_REG_R1,0)
  u.emu_start(0x80a2f27,0x8008000,timeout=200000)
  assert u.reg_read(UC_ARM_REG_R0)==int(bool(mask&1) and mode<2)
  u.reg_write(UC_ARM_REG_LR,0x8008001)
  u.reg_write(UC_ARM_REG_R0,width)
 u.emu_start(0x80123fd,0x8008000,timeout=200000)
 assert u.reg_read(UC_ARM_REG_PC)==0x8008000 and u.reg_read(UC_ARM_REG_SP)==0x2001f000 and not u.reg_read(UC_ARM_REG_PRIMASK)
 return writes,u.mem_read(0x20000000,4096),u.mem_read(0x1000fd00,256)
count=0
for args in itertools.product([(3,4,2),(3,4,3),(3,4,0),(3,4,1),(3,0,2),(0,4,2),(0,0,0),(3,4,0x10000)],(0,1,2),(0,1),(8,9,24),(0,1)):
 (role,page,mask),mode,clk,w,ready=args
 a,b=[run(im,role,page,mask,mode,clk,w,ready) for im in (raw,new)]
 mute=role==3 and page==4 and (not mask&1 or mode==2)
 assert a[1:]==b[1:]
 assert [v for addr,v in a[0] if addr==0x40020018]==([1,65536] if ready else [])
 assert [(addr,0 if mute and addr==0x40020018 and v==1 else v) for addr,v in a[0]]==b[0],(args,a[0],b[0])
 count+=1
print('PASS',count,'A/B pairs, Nikon preflash entry 0x080123fc, both clocks, width boundaries, role/page/M selection, modes, ready and not ready.')
print('PASS PA0 set suppressed only when excluded or OFF in active selection. Other peripheral writes and monitored RAM match. SysTick COUNTFLAG modeled.')
print('PASS X5 and trailer preserved, MD5 and rebuild match. RF, camera negotiation, real light and exposure not measured.')


