from mapping import *
from capstone import *
cs=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
def branches(x,start,end):
 for i in range(start,end,2):
  t=word(x,i)
  if t&0x8000f800!=0x8000f000: continue
  c=next(cs.disasm(x[i:i+4],BASE+i,1),None)
  if c and c.mnemonic.startswith('b') and c.op_str.startswith('#0x8'):
   w=int(c.op_str[1:],16)-BASE
   if 0<w<0xa0000:yield i,w,c.mnemonic
