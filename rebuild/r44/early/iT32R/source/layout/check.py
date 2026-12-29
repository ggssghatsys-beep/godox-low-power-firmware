"""Read stock images only. Output is confined to this script's directory."""
import csv
import hashlib
import pathlib
import struct
import zipfile
import collections
import sys

out = pathlib.Path(__file__).resolve().parent
root = out.parents[1]
a = (out.parent/'stock/iT32_V1.18.bin').read_bytes()
b = (out.parent/'stock/iT32R_V1.02.bin').read_bytes()
def check(ok, detail):
    if not ok:
        raise ValueError(detail)

def envelope(v, stock):
    check(len(v)==len(stock), "file size")
    check(v[:0x2c0]==stock[:0x2c0], "startup")
    check(v[0xa0000:0xe1000]==stock[0xa0000:0xe1000], "accessories")
    check(v[0xe1000:0xe1010]==hashlib.md5(v[:0xe1000]).digest(), "MD5")
    check(v[0xe1010:]==stock[0xe1010:], "metadata")

for v, digest, tab, free in (
    (a, "34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2", 0x8fd20,0x90274),
    (b, "42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13", 0x8f994,0x8fee4)):
    check(hashlib.sha256(v).hexdigest()==digest, "stock SHA-256")
    envelope(v,v)
    check(len(v[:0xa0000].rstrip(b'\xff'))==free,"FF boundary")
    print(v[0xe1010:-10],len(v),hex(free),hex(0xa0000-free))
    for start, count in [(0,2),(0x2b0,4),(tab,4),(tab+16,4),(tab+32,4)]:
        print(hex(start), *map(hex,struct.unpack_from(f'<{count}I',v,start)))
    print("identity",hex(v.index(b'Model: iT32')))
check(a[0xa0000:0xe1000]==b[0xa0000:0xe1000],"accessory difference")
print("accessory SHA-256",hashlib.sha256(b[0xa0000:0xe1000]).hexdigest())
check(b.count(a[0x3f366:0x3f376])==1,"heap pattern")
print("heap pattern",hex(b.index(a[0x3f366:0x3f376])))
if len(sys.argv)>1:
    candidate=pathlib.Path(sys.argv[1]).read_bytes()
    envelope(candidate,b)
    check(candidate[0x8f994:0x8fee4]==b[0x8f994:0x8fee4],"initialization")
    print("candidate container OK")

# Heuristic matching only. The scan does not establish instruction boundaries.
def xrefs(v):
 d={}
 for off in range(0x260,0x54000,2):
  ins=struct.unpack_from('<H',v,off)[0]
  if ins>>11==9: dest=(off+4&~3)+(ins%256)*4; end=off+2
  elif ins==0xf8df:dest=(off+4&~3)+(struct.unpack_from('<H',v,off+2)[0]&4095);end=off+4
  else:continue
  val=struct.unpack_from('<I',v,dest)[0]
  if 0x20000000<=val<0x20020000:
   key=v[off-6:off]+v[off+1:off+2]+(bytes([v[off+3]>>4]) if ins==0xf8df else b'')+v[end:end+8]
   d.setdefault(key,[]).append((off,dest,val))
 return d
x,y=xrefs(a),xrefs(b)
hits=collections.defaultdict(list)
for k in sorted(x.keys()&y.keys()):
 if len(x[k])==len(y[k])==1:
  first,second=x[k][0],y[k][0]
  if abs(first[0]-second[0])<0x400:hits[first[2],second[2]].append((first[0],second[0]))
with (out/'ram.csv').open('w',encoding='ascii',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['old','r','delta_bytes','matches','ldr_file_offsets_old_to_r'])
    for (p,q),pairs in sorted(hits.items()):
        writer.writerow([hex(p),hex(q),q-p,len(pairs),' '.join(f'{i:#x}>{j:#x}' for i,j in sorted(pairs))])
print(len(hits),"pairs",len(set(p for p,q in hits)),"distinct old values")


for old in (0x6cda4,0x6e6e8,0x6fee4):
    matches = [q for q in range(old-0x600,old,4)
               if b[q+8:q+16] == a[old+8:old+16]]
    check(matches == [old-0x3a0],"font descriptor")
    new = matches[0]
    print("font",hex(old),hex(new),*[hex(u) for u in struct.unpack_from("<5I",b,new)])
for data in (a,b):
    print("SET hint",data.find(b'Please press and hold the'))
    for addr in (0x2000098c,0x40021c10,0x2001fff0):
        print(hex(addr),*[hex(i) for i in range(0,0x55000,4)
                          if struct.unpack_from('<I',data,i)[0] == addr])
