"""Rebase both original iT32 author labels and the one-shot LVGL timer."""
from groups import *
def install_credit(img,f):
 start,end=0x949a8,0x95df4
 shift=0x9eb00-start
 assert img.data[start+shift:end+shift]==b'\xff'*(end-start)
 data=bytearray(f[start:end])
 for i,w in ptrs(f,start,end):
  x=w-BASE
  if i in (0x94f00,0x95c64):continue # LVGL packed font attributes
  assert start<=x<end or x in (0x3ba95,0x3b999)
  struct.pack_into('<I',data,i-start,w+shift if x>=start else BASE+native(x))
 for i,w in RAM(f,0x95c88,end):
  struct.pack_into('<I',data,i-start,ram(w))
 for i,w,q in branches(f,0x95c88,end):
  j=native(w)
  assert a[w:w+4]==b[j:j+4] or u[w//2:w//2+2]==v[j//2:j//2+2]
  data[i-start:i-start+4]=wide(i+shift,j,q)
 img.change(start+shift,data,'Rebase the original iT32 credit with its fonts')
 for i,w in [(0x216f2,0x95c88),(0x4b56c,0x95c88),(0x4b57c,0x95cf8)]:
  j=native(i)
  assert img.instruction(j).op_str==f'#{BASE+native(0x4df6c if w==0x95cf8 else 0x4f6f4):#x}'
  img.change(j,wide(j,w+shift,'bl'),'Credit after native R constructor')
