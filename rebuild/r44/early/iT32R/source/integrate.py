"""Pinned iT32-to-R code, RAM and resource map. All offsets are file relative."""
from scan import *
from power.manual_r import RImage,install,assemble,BASE
from build_ring import branch
import csv
from pathlib import Path
OUT=Path('engineering')
OUT.mkdir(exist_ok=True)
if not __debug__:raise ValueError('Use Python with assertions enabled')
assert hashlib.sha256(a).hexdigest()=='34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'
assert a[0xa0000:0xe1000]==b[0xa0000:0xe1000]
ram_map={int(row['old'],16):int(row['r'],16) for row in csv.DictReader(open('layout/ram.csv',encoding='utf-8-sig'))}
def ram(w):
 if w in ram_map:return ram_map[w]
 x=w-0x20000000
 if 0xa90<=x<0xbbc:return w+2
 if 0xbbc<=x<0xbfc:return w+4
 if 0xbfc<=x<0xc10:return w+2
 if 0xd74<=x<0x11a8 or 0x1720<=x<0x17f8:return w-4
 if 0x11a8<=x<0x2000:return w+68
 return w
def loc(i):
 if i>=0x90274:return i
 if i>=0x751e0:return i-908
 if i>=0x64b94:return i-928
 if i>=0x56e00:return i-632
 if i>=0x56300:return i-630
 if i>=0x54c00:return i-620
 if i>=0x54600:raise ValueError(hex(i))
 return m[i&~1]+(i&1)
def wide(at,t,mn):
 if mn in ('bl','b.w'):bb=branch(at,t,mn=='bl')
 else:
  cond=['eq','ne','hs','lo','mi','pl','vs','vc','hi','ls','ge','lt','gt','le'].index(mn[1:3])
  disp=t-at-4
  assert -0x100000<=disp<0x100000
  bb=struct.pack('<HH',0xf000|((disp>>10)&0x400)|(cond<<6)|((disp>>12)&63),0x8000|((disp>>5)&0x2000)|((disp>>8)&0x800)|((disp>>1)&0x7ff))
 c=next(cs.disasm(bb,BASE+at))
 assert c.mnemonic==mn and int(c.op_str[1:],16)==BASE+t,(hex(at),mn,hex(t),c)
 return bb
