from unicorn import *
from unicorn.arm_const import *
import sys,hashlib,math,csv,struct
from pathlib import Path
im=Path(sys.argv[1] if len(sys.argv)>1 else 'iT32_V1.18.bin').read_bytes()
assert hashlib.sha256(im).hexdigest() in ['9af10d91485edeb848d4ed5d282afddc0fc42f366e5b10985b91bc6a6dbbc0bf','97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb','09cb7487d25f4d5f73cd3a72d78a2cac4f5ecd340586437c3a0d3c7ad52277b2']
def board(data,offset):
 u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
 for a,s in [(0x8000000,0x100000),(0x20000000,0x30000),(0x10000000,0x10000),(0x40000000,0x30000),(0xe000e000,4096)]:u.mem_map(a,s)
 u.mem_write(0x8000000+offset,data)
 return u
def run(u,addr,*args,stop=0x1000):
 u.reg_write(UC_ARM_REG_SP,0x2001f000)
 u.reg_write(UC_ARM_REG_LR,0x8001001)
 for r,v in enumerate(args):u.reg_write(UC_ARM_REG_R0+r,v)
 u.emu_start(0x8000001+addr,0x8000000+stop,count=50000)
 assert u.reg_read(UC_ARM_REG_PC)==0x8000000+stop,hex(u.reg_read(UC_ARM_REG_PC))
def put(u,a,v,k=1):u.mem_write(a,v.to_bytes(k,'little'))
def get(a,k=1):return int.from_bytes(r.mem_read(a,k),'little')
n=board(im[0xa0000:0xa8000],0x2000)
r=board(im,0xc000)
for a in (0x7880,0x8758):n.mem_write(0x8000000+a,b'\x70\x47')
for a in (0x36c28,0x3e3c4,0x18874,0x2a1d4,0x3d982):r.mem_write(0x8000000+a,b'\x70\x47')
r.hook_add(UC_HOOK_MEM_READ,lambda *_:put(r,0xe000e010,0x10005,4),begin=0xe000e010,end=0xe000e010)
packets=[]
n.hook_add(UC_HOOK_CODE,lambda u,*_:packets.append(bytes(u.mem_read(0x20000189,4))),begin=0x8007880,end=0x8007880)
def pkt(a,k,v):run(r,0x268fc,a,k,v)
def setup(pre):
 r.mem_write(0x20000000,bytes(0x2000));r.mem_write(0x1000fa00,bytes(0x600))
 for a,v in [(0x828,4),(0x82a,10),(0xb3b,0),(0xbc,2),(0xb44,1),(0xb87,2),(0xa4,4),(0xb2c,0)]:put(r,0x20000000+a,v)
 put(r,0x20000b42,495,2);put(r,0x1000fa4c,1)
 pkt(80,0xc0,2)
 pkt(10,0xb1,0)
 pkt(10,0xb4,1)
 if pre==4:pkt(10,0xb4,4)
 assert get(0x20000b94)=={1:12,4:30}[pre]
 return r.mem_read(0x20000000,0x2000),r.mem_read(0x1000fa00,0x600)

