from compare import *
from rapidfuzz.distance import Levenshtein
BASE=0x800c000
def word(x,i):return struct.unpack_from('<I',x,i)[0]
def tokens(x):
 t=list(struct.unpack_from('<%dH'%(0x54600//2),x))
 i=0
 while i<len(t)-1:
  p,q=t[i:i+2]
  if not i%2 and (0x800<=q<=0x80a or 0x2000<=q<=0x2001 or q==0x1000):
   t[i:i+2]=[65536+q//16,0x10001+q//16];i+=2;continue
  if p&0xf800==0xf000 and q&0x8000 and (p&0x3ff in [0,1,2,3] or p&0x3ff>0x3a0 or p<0xf080):
   t[i:i+2]=[70000,70001+(q&0xd000)];i+=2;continue
  if p&0xf800==0x4800:t[i]=p&0xff00
  if p==0xf8df:t[i+1]=q&0xf000;i+=1
  i+=1
 return t
u,v=tokens(a),tokens(b)
def generate():
 m={}
 for tag,i,k,j,l in Levenshtein.opcodes(u,v):
  if tag in ('equal','replace'):
   for w in range(i,k):m[w*2]=(j+w-i)*2
 return m
if __name__=='__main__':
 import json
 m=generate()
 Path('align.json').write_text(json.dumps(m))
 print(len(u),len(m),sum(u[i//2]==v[j//2] for i,j in m.items()))
