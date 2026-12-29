"""Build the R group edition from the iT32 source-verified stable modules."""
from stable import donor
from integrate import *
import receiver
from hss import hss_r
from power import manual_r
REGIONS=((0x90574,0x92740),(0x92780,0x92808),(0x931e0,0x949a8),(0x95df4,0x9638c))
def selected(i):return any(lo<=i<hi for lo,hi in REGIONS)
def native(i):
 if 0x64b94<=i<0x751e0:return i-928
 return loc(i)
def make(ring=False,link=False):
 img=RImage(b);install(img)
 assert img.free<=0x90574
 img.free=0x949a8
 receiver.install(img)
 src=donor()
 assert src.free==0x9638c,hex(src.free)
 f=bytes(src.data)
 areas=list(REGIONS)
 if ring:
  from ring import ringbase
  f=ringbase()
  areas.append((0x9638c,0x96ae0))
 def use(i):return any(lo<=i<hi for lo,hi in areas)
 assert img.free<0x95df4
 def write(j,r,s):
  if img.data[j:j+len(r)]!=r:img.change(j,r,s)
 for lo,hi in areas:
  assert b[lo:hi]==bytes([255])*(hi-lo)
  write(lo,f[lo:hi],'Stable assembly and font assets')
 for i,w in RAM(f,0x90574,areas[-1][1]):
  if use(i) and w<0x20002000:
   write(i,struct.pack('<I',ram(w)),'Rebind R data')
 for i,w in ptrs(f,0x90574,areas[-1][1]):
  if not use(i) or w>=BASE+0x90274 or i in (0x90fa0,0x93d30,0x969b4):continue
  t=native(w-BASE)
  if w-BASE>=0x56000:assert word(b,t)==BASE+native(word(a,w-BASE)-BASE) if BASE<word(a,w-BASE)<BASE+0xa0000 else True
  write(i,struct.pack('<I',BASE+t),'R resource or callback')
 for i,w,q in branches(f,0x90574,areas[-1][1]):
  if not use(i):continue
  if w>=0x90274:
   assert use(w),(hex(i),hex(w));continue
  j=native(w)
  assert w==0x2f67e or a[w:w+4]==b[j:j+4] or (w<0x54600 and u[w//2:w//2+2]==v[j//2:j//2+2]),(hex(i),hex(w),hex(j))
  write(i,wide(i,j,q),'R routine or continuation')
 for i,w in RAM(a,0,0x54500):
  if w==0x20001451:
   j=native(i);assert word(b,j)==0x20001495 and word(f,i)==0x1000ffc0
   write(j,f[i:i+4],'Move sender records out of hotshoe buffer')
 for i,w,q in branches(f,0,0x54000):
  if not use(w) or a[i:i+4]==f[i:i+4]:continue
  j=native(i)
  assert i==0x2f67a or b[j:j+4]==img.data[j:j+4] and u[i//2:i//2+2]==v[j//2:j//2+2],hex(i)
  before=next(cs.disasm(a[i:i+4],BASE+i))
  if before.mnemonic in ('bl','b.w'):
   old=int(before.op_str[1:],16)-BASE
   target=next(cs.disasm(b[j:j+4],BASE+j))
   assert target.mnemonic==before.mnemonic and target.op_str==f'#{BASE+native(old):#x}',(hex(i),hex(old),hex(native(old)),target.op_str)
  label=next((rec[3] for rec in reversed(src.changes) if int(rec[0],16)==i),'Ring / X3Pro')
  write(j,wide(j,w,q),label)
 for i in [0x916da,0x91ae8]:
  assert f[i:i+2]==bytes.fromhex('816f')
  write(i,bytes.fromhex('416f'),'R active screen +0x74 at 0x20000be0')
 for i in [0x18564,0x19692]:
  j=native(i);assert a[i:i+4]==b[j:j+4]
  write(j,f[i:i+4],'Gr snap delay')
 write(0x3f2ee,f[0x3f366:0x3f36a],'Reserve the preset cache')
 if ring:
  write(0x96750,bytes.fromhex('d149'),'R wheel fallback loads r1')
  assert word(img.data,0x96a98)==word(b,0x2f75c)
 if link:
  from link_r import install_link
  install_link(img,f)
 assert hss_r.install(img)==(0x1000fd30 if link else 0x1000fdb8)
 if link:
  from options_r import install_options
  from link_r import relocate
  install_options(img,relocate)
  from credit_r import install_credit
  install_credit(img,f)
  from camera_r import install as install_camera
  install_camera(img,relocate)
 assert img.free<0x95df4
 assert img.data[0xa0000:]==b[0xa0000:]
 assert img.data[0x8f994:0x8fee4]==b[0x8f994:0x8fee4]
 assert img.data[:0x2c0]==b[:0x2c0]
 img.change(0xe1000,hashlib.md5(img.data[:0xe1000]).digest(),'G3 MD5')
 return img
if __name__=='__main__':
 im=make()
 (OUT/'groups.raw').write_bytes(im.data[:0xa0000])
 print(hex(im.free),len(im.changes),hashlib.sha256(im.data).hexdigest())
