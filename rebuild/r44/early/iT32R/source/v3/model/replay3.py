"""Compare actual RGB565 LVGL framebuffers at matched lamp state.
Run python -B v3/model/replay3.py [--integrated] from it32r-port.
The default builds an isolated C overlay, using stub.c only for external APIs.
The integrated option uses the firmware and symbol file under engineering/v3.
"""
from pathlib import Path
import json
import sys
from struct import pack, unpack_from
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import ui.replay as rp
from unicorn import *
from unicorn.arm_const import *
ORIG=rp.fn,rp.ram
INTEGRATED='--integrated' in sys.argv
BIN='engineering/v3/iT32R_V1.02.bin' if INTEGRATED else 'engineering/link.bin'
def setup(donor):
 rp.fn,rp.ram=(lambda x:x,lambda x:x) if donor else ORIG
 path='upstream/iT32/iT32_V1.18.bin' if donor else BIN
 b=rp.Board(path)
 u=b.u
 ctx,area,pixels=0x20020a00,0x200209f0,0x20040000
 u.mem_map(pixels,0x20000)
 display=0x20021000
 u.mem_write(display,pack("<I",display+256))
 def current(u,*_):
  u.reg_write(UC_ARM_REG_R0,display)
  u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 u.mem_write(display+256,pack("<hh",320,172))
 getter=rp.fn(0x8033584)
 u.hook_add(UC_HOOK_CODE,current,begin=getter,end=getter)
 b.call(0x8045c1c,0,ctx)
 u.mem_write(area,pack('<4h',0,0,319,171))
 u.mem_write(ctx,pack('<III',pixels,area,area))
 b.set(0x200000c9,1)
 b.set(0x20000ae8,1)
 b.set(0x20000ae9,5)
 b.set(0x20000af1,1)
 b.set(0x200000d8,0)
 b.set(0x2000152c,0)
 u.mem_write(rp.ram(0x20000afa),bytes([1,0,1,2,1]))
 u.mem_write(0x1000ffa0,bytes([1,70,2,70,1,70])*4)
 if donor:
  u.mem_write(0x1000fcb8,bytes([1,2,1,2])*4)
  u.mem_write(0x1000fcc8,bytes([10,24,0,100,50,55,68,0])*2)
 else:
  b.set(0x20000be3,1)
  b.set(0x20000828,3)
 return b,ctx,pixels

D=Path(__file__).resolve().parent
sys.path.insert(0,'upstream/iT32/source/link')
import build_zoom_step as z
from PIL import Image
import os,subprocess
def build():
 zig=os.environ.get('IT32_ZIG',str(D.parents[2]/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe'))
 subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,--no-gc-sections','-Wl,-e,lamp3_draw','-Wl,-T,check.ld','lamp3.c','stub.c','-o','lamp.elf'],cwd=D,check=True)
 z.PATCH_RANGES=[('.text',0x80f0000,0x8100000)]
 d,s=z.read_elf(D/'lamp.elf')
 print('bytes',len(d[0x80f0000]))
 return d[0x80f0000],s
def compare():
 if INTEGRATED:s=json.loads(Path('engineering/v3/symbols.json').read_text())
 else:data,s=build()
 old,c,p=setup(True)
 live=old.call(0x808b058,raw=True)
 new,c,p=setup(False)
 pct=bytes([60]+[10,24,0,100,50,55,68,0]*2)
 if INTEGRATED:
  new.u.mem_write(0x1000fc94,pack('<I',0x15555))
  new.u.mem_write(0x1000fcc4,pct)
  assert new.call(s['lamps_live'],raw=True)==live
  assert new.call(s['lamps_mask'],raw=True)==0x15555
 else:
  new.u.mem_write(0x80f0000,data)
  new.u.mem_write(0x20023800,pack('<II',live,0x15555)+pct)
 total=0
 for name,page,half,focus,eng in [('home',0,0,0,0),('level',1,0,22,0),('more',1,1,22,0),('english',0,0,0,1)]:
  old.u.mem_write(0x1000fce8,bytes([1,page,half,focus]))
  new.u.mem_write(0x1000fb88,bytes([page,half,focus]))
  old.u.mem_write(0x2000152c,bytes([eng]))
  new.u.mem_write(0x20001570,bytes([eng]))
  total+=frames(name,old,new,s,c,p)
 assert "lamp3_tick" in s,"Stale integrated build: rebuild the R image before testing fades"
 total+=inputs(old,new,s,c,p)
 assert total==0

def frames(name,old,new,s,c,p):
  old.call(0x808c038,c,raw=True)
  new.call(s['lamp3_draw'],c,raw=True)
  a,b=[bytes(dev.u.mem_read(p,320*172*2)) for dev in (old,new)]
  for blob,suffix in [(a,'donor'),(b,'integrated' if INTEGRATED else 'R')]:
   Image.frombytes('RGB',(320,172),blob,'raw','BGR;16').save(D/(name+'-'+suffix+'.png'))
  diff=[(i%320,i//320) for i,(x,y) in enumerate(zip(memoryview(a).cast('H'),memoryview(b).cast('H'))) if x!=y]
  count=len(diff)
  print(name,len(diff),[(min(q),max(q)) for q in zip(*diff)],diff[:3])
  return count

def inputs(a,b,s,c,p):
 # Drive the real release touch handler on one board and the R adapter
 # on the other. In integrated mode the real R actions are linked.
 def r(name,*args):
    return b.call(s['lamp3_'+name],*args,raw=True)
 def touch(x,y,down):
    a.u.mem_write(0x20028000,pack('<hh10xB',x,y,down))
    a.call(0x808bb44,0x20028000,raw=True)
    r('touch',x,y,down)
    assert a.u.mem_read(0x1000fce9,3)==b.u.mem_read(0x1000fb88,3)
 def tap(x,y):
    touch(x,y,1);touch(x,y,0)
 def shot(name):
    a.u.mem_write(0x1000fcff,bytes(1))
    return frames(name,a,b,s,c,p)
 def dial(step):
    a.call(0x808be1e,step,raw=True)
    r('encoder',step,0)
    assert a.read(0x1000fceb)==b.read(0x1000fb8a)
 def press():
    a.call(0x808b9b8,a.read(0x1000fceb),raw=True)
    r('encoder',0,1);r('encoder',0,0)
 a.u.mem_write(0x1000fce8,bytes([1])+bytes(23))
 a.u.mem_write(0x40020810,pack('<I',0x5000))
 r('open')
 tap(205,150)
 diffs=0
 for n in [0,30,60,90]:
    a.u.mem_write(0x20001104,pack('<I',n))
    b.u.mem_write(0x20001100,pack('<I',n))
    a.call(0x808c004,n,raw=True)
    r('tick')
    if n<90:diffs+=frames('fade'+str(n),a,b,s,c,p)
 touch(50,100,1)
 touch(60,100,1)
 diffs+=shot('held')
 touch(60,100,0)
 assert a.read(0x1000fcc9)==b.read(0x1000fcc6 if INTEGRATED else 0x2002380a)==42
 dial(1);press();dial(-4)
 diffs+=shot('edit')
 press()
 assert a.read(0x1000fccb)==b.read(0x1000fcc8 if INTEGRATED else 0x2002380c)==96
 touch(3,120,1);touch(50,120,1);touch(50,120,0)
 assert b.read(0x1000fb89)==1
 tap(40,10)
 assert b.read(0x1000fb88)==0
 r('touch',125,18,1)
 b.u.mem_write(0x20001100,pack('<I',591))
 r('touch',125,18,1)
 assert (b.call(s["lamps_mask"],raw=True)==4 if INTEGRATED else b.read(0x20023824)==2)
 r('touch',125,18,0)
 assert (b.call(s["lamps_mask"],raw=True)==0x15555 if INTEGRATED else b.read(0x20023824)==255)
 print('Native touch, encoder, page, commit and solo callbacks OK')
 return diffs
if __name__=='__main__':compare()
