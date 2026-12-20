from pathlib import Path
import struct,re,os,subprocess,tempfile
from elf import branch,contents
from packfont import optimal
B=0x800c000; H=Path(__file__).resolve().parent
# R Test8 firmware-specific equivalents of the Test7 LVGL calls, fields, fonts and TX calls.
RMAP={0x8042f54:0x8042edc,0x804b618:0x804b5a0,0x804359c:0x8043524,0x8043b64:0x8043aec,0x804e398:0x804e320,0x804cbc0:0x804cb48,0x8047a95:0x8047a1d,0x8061ff6:0x8061d8a,0x806ffd0:0x806fd58,0x80651ac:0x8064f34,0x80679f0:0x8067778,0x806ac48:0x806a9d0,0x8078024:0x8077c84,0x80747a8:0x8074408,0x8078da4:0x8078a04,0x8087910:0x8087584,0x8022dbc:0x8022e80,0x8036c28:0x8036be0,0x20000db4:0x20000db0,0x20000be3:0x20000be7,0x20000bde:0x20000be2,0x20000bdd:0x20000be1,0x2000152c:0x20001570}
for a in [0x20000af9,0x20000b86,0x20000b70,0x20000ab7,0x20000b3b,0x20000b3c,0x20000ae0,0x20000ae2]:RMAP[a]=a+2

def decode(v):
 out=bytearray();i=0
 while v[i]:
  k=v[i];i+=1
  if k<128:out.extend(v[i:i+k]);i+=k
  else:
   for _ in range(k-125):out.append(out[-v[i]])
   i+=1
 assert i+1==len(v);return bytes(out)
def spaces(d,r,patch):
 ranges=[]
 for font,n in ([(0x807c834,12),(0x807e928,17),(0x8078a04,8),(0x80782dc,10),(0x808fc10,13),(0x80a10f0,11),(0x80ab060,8),(0x806afb4,17),(0x8084868,2),(0x8087310,2),(0x8087584,2),(0x8074cc8,16),(0x807ecb4,3),(0x807ee60,3),(0x8080e24,5),(0x806fd58,126),(0x8074408,97),(0x806a9d0,104),(0x8067778,102),(0x8088c58,22),(0x8064f34,100),(0x809cfa8,12)] if r else [(0x807cbd4,12),(0x806b22c,17),(0x8070604,12),(0x8070b78,16),(0x807f054,3),(0x807f200,3),(0x80811c4,5),(0x8084bf4,2),(0x808769c,2),(0x8087910,2),(0x808cc18,7),(0x809f078,2),(0x8078024,76),(0x809cfa8,12),(0x80a0f08,8)]):
  word=lambda a:struct.unpack_from('<I',d,a-B)[0]
  desc=word(font+16);p,g=word(desc),word(desc+4);assert d.count(struct.pack('<I',p))==1+(font==0x8078024) and word(font+4)==0x8047999-0x78*r
  indices=bytearray(d[g-B:g-B+n*16]);data=bytearray();end=0;offsetMap={}
  for j in range(n):
   off,_,w,h=struct.unpack_from('<IIHH',indices,j*16);size=(w*h+1)//2;assert end==off and size<=640
   end+=size
   if size:
    offsetMap[off]=(len(data),w,h);raw=d[p-B+off:p-B+end];encoded=optimal(raw) if size<=480 else b'\0'+raw
    assert (decode(encoded) if encoded[0] else encoded[1:])==raw
    if size>480:assert font in (0x807c834,0x807e928,0x807cbd4)
    struct.pack_into('<I',indices,16*j,len(data));data.extend(encoded)
  assert 0<=g-p-end<=3
  if font==0x8078024:
   assert word(0x809eee4)==p and word(0x809ef00)==0x8047999
   for j in range(1,11):
    a=0x809ee0c+16*j;idx,w,h=offsetMap[word(a)];assert word(a+8)==w+65536*h
    patch(a,struct.pack('<I',idx),'receiver digit index')
   patch(0x809ef00,struct.pack('<I',0x8086a85),'receiver glyph callback')
  patch(g,indices,'glyph indices');patch(p,data,'lossless per-glyph compression');ranges.append(((p+len(data)+3)&~3,g,font))
 return ranges

def extend(d,r,patch,dictionary,original,extra):
 ranges=spaces(d,r,patch)+extra
 with tempfile.TemporaryDirectory() as td:
  t=Path(td);dictionary(t)
  # The native-OFF parent predates the master UI helpers. Headers from 282500a.
  for file in ('native.h','live.c','edit.h','wheel_layout.h','wheel.h','digits.h','rslots.h'):
   root=H/'legacy' if file in ('native.h','edit.h') else H
   txt=(root/file).read_text()
   if r:txt=txt.replace('!PTR(0x1000fa78)','!MEM8(0x1000fcda)')
   if r:txt=re.sub(r'0x[0-9a-fA-F]+',lambda m:hex(RMAP.get(int(m[0],16),int(m[0],16))),txt)
   (t/file).write_text(txt)
  cc=[os.environ.get('IT32_ZIG','zig'),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-fno-unwind-tables','-ffunction-sections','-fdata-sections',f'-DIS_R={r}']
  def run(*args):subprocess.run(cc+list(args),cwd=t,check=True)
  objects=[]
  for name in ['live.c',H/'ui.c']+([H/'glyphR.c',H/'radioR.S'] if r else []):
   obj=Path(name).stem+'.o';run('-I.','-c',name,'-o',obj);objects.append(obj)
  def link(layout):
   (t/'live.ld').write_text(f'original = {original+1};\n'+'lv_tick_get = %s;\nSECTIONS {\n'%hex(0x8053385 if r else 0x80533fd)+layout+'\n/DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.note*) } }')
   run('-Wl,--no-gc-sections','-Wl,-e,liveTouch','-Wl,-T,live.ld',*objects,'-o','live.elf')
  def sections(f):
   x=(t/f).read_bytes();off=struct.unpack_from('<I',x,32)[0];sz,n,j=struct.unpack_from('<HHH',x,46);tabs=[struct.unpack_from('<10I',x,off+sz*i) for i in range(n)];a=tabs[j][4]
   for k in tabs:
    if k[2]&2 and k[5]:yield x[a+k[0]:x.index(0,a+k[0])].decode(),k[5]
  keys=sorted(set(k for f in objects for k,n in sections(f) if k.startswith(('.text','.rodata'))))
  link(''.join(f'.link{i} : {{ *({k}) }}\n'for i,k in enumerate(keys)))
  parts=sorted([(n,keys[int(k[5:])]) for k,n in sections('live.elf')],reverse=True);print('live',sum(n for n,k in parts),sum(h-a for a,h,_ in ranges),parts[:5])
  alloc={a:[] for a,h,_ in ranges}
  for n,k in parts:
   fits=[(h-a-sum((v+3)&~3 for v,x in alloc[a]),a) for a,h,_ in ranges]
   assert max(fits)[0]>=n,(n,k,sum(a[0] for a in fits),sorted(fits)[-5:]);a=min((left,a) for left,a in fits if left>=n)[1];alloc[a].append((n,k))
  link(''.join(f'.link{a} {a:#x} : {{ '+''.join('*(%s) '%k for n,k in alloc[a])+'}\n' for a in sorted(alloc) if alloc[a]))
  chunks,syms=contents(t/'live.elf')
  for a,h,font in ranges:
   if alloc[a]:
    blob=chunks.pop(a);assert a+len(blob)<=h;patch(a,blob,'live group controls')
   if not font:continue
   callback=syms['large_glyph'] if font in (0x807c834,0x807e928,0x807cbd4) else syms.get('glyph_read',0x8086a84)
   aliases={0x806b22c:0x80a0748,0x806afb4:0x80a0748,0x8078a04:0x809cfc4,0x80782dc:0x80a110c}
   for face in [font]+([aliases[font]] if font in aliases else []):
    assert d[face+16-B:face+20-B]==d[font+16-B:font+20-B]
    patch(face+4,struct.pack('<I',callback|1),'glyph callback',struct.pack('<I',0x8047999-0x78*r))
  assert not chunks
  def hook(a,name,orig,bl=True):
   old=branch(a,orig,bl) if isinstance(orig,int) else bytes.fromhex(orig)
   patch(a,branch(a,syms[name],bl),name,old)
  if r:
   from elf import short_branch
   for pc,dest,pre in [(0x809ac58,0x809acce,'39d1'),(0x80a8c2c,0x80a8c32,'01d1')]:patch(pc,short_branch(pc,dest),'allow Multi preset',bytes.fromhex(pre))
   hook(0x809acac,'maskR','f17270bd',False);hook(0x809ab76,'toggleR','01fa00f0');hook(0x80a8eb2,'fieldsR','90f82410')
   hook(0x809acfa,'saveR',0x80a7ef8);hook(0x809ac80,'applyR',0x80a9372)
   hook(0x802535e,'baseRows',0x809d684);hook(0x809daf4,'extraRows',0x809dbc6);hook(0x8025450,'hideRows',0x804b71a);hook(0x80253f0,'showRows',0x8097b80)
   hook(0x804faf4,'drawerR',0x80a25d0,False)
   hook(0x804b2f4,'start_edit',0x80a8140);hook(0x804e914,'liveDraw',0x8097d14);hook(0x8058b0a,'liveDraw',0x8097d14);hook(0x80979c0,'liveTouch',0x808abd8);hook(0x803b628,'liveEncoder',0x809f868,False)
   hook(0x80272bc,'syncR','28780024',False);hook(0x8027606,'periodicR','98f80000',False);hook(0x80275e6,'rearmR',0x80a7790)
   for a in (0x80a77d8,0x80a77e6):hook(a,'multi_restore',0x809bee4)
  else:
   hook(0x804b36c,'start_edit',0x806f6c4)
   hook(0x80868a4,'dialSingle',0x806f514)
   hook(0x804e98c,'liveDraw',0x8064820);hook(0x8058b86,'liveDraw',0x8064820);hook(0x80ab10c,'liveTouch',0x806ef3e);hook(0x803b670,'liveEncoder',0x8086820,False)
  return syms
