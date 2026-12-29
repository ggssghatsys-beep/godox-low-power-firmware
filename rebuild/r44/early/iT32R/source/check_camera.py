"""R V1.02 B0 acceptance checks at the actual seven patch entries."""
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS
from unicorn.arm_const import *
import sys,hashlib
rom=Path(sys.argv[1] if len(sys.argv)>1 else 'engineering/link.bin').read_bytes()
B=0x800c000
u=Uc(UC_ARCH_ARM,UC_MODE_MCLASS|UC_MODE_THUMB)
for start,size in [(B,0x100000),(0x10000000,0x10000),(0x20000000,0x20000)]:u.mem_map(start,size)
u.mem_write(B,rom)
def put(a,v):u.mem_write(a,bytes([v]))
def run(a,e,args):
 u.reg_write(UC_ARM_REG_SP,0x2001fbc0)
 u.reg_write(UC_ARM_REG_LR,0x8051001)
 for i,v in args.items():u.reg_write(UC_ARM_REG_R0+i,v)
 u.emu_start((B+a)|1,B+e,count=300)
 assert u.reg_read(UC_ARM_REG_PC)==B+e and u.reg_read(UC_ARM_REG_SP)==0x2001fbc0
for start,end,slot,reg in [(0x11014,0x11018,1,1),(0x1107a,0x1107e,0,0),(0x10ef4,0x10efa,1,0),(0x10f3e,0x10f44,1,0),(0x10f84,0x10f90,1,0)]:
 put(0x1000fd2d,255)
 put(0x20000828,3 if slot else 0)
 put(0x20000afb,1);put(0x20000afc+slot,1);put(0x1000ff20+slot,100);put(0x200000c9,slot)
 for n,expected in [(90,100),(80,80)]:
  put(0x2000150e,n)
  args={0:n,1:n if reg else slot,2:slot if reg else 0x200000c9,3:0x20001500,4:1,12:0x20000afc}
  run(start,end,args)
  assert u.reg_read(UC_ARM_REG_R0+reg)==expected,(hex(start),n)
  assert u.mem_read(0x1000fd28+slot,1)[0]==n
for mode in [0,1]:
 put(0x200014bc,mode);put(0x1000ff21,100)
 run(0x11362,0x11366,{0:1,2:60,11:0x1000ff20})
 assert u.mem_read(0x1000ff21,1)[0]==(60 if mode else 100)
print('B0: 5 paths x 2 successive codes + 2 Canon commit cases OK',hashlib.sha256(rom).hexdigest())
