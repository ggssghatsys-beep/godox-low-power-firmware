"""Place whole relocatable input sections, maintaining bounded executable spans."""
from pathlib import Path
from struct import unpack_from,pack,pack_into
from hashlib import sha256
B=0x0800c000
def caption(root,out):
 o=(root/'upstream/iT32/iT32_V1.18.bin').read_bytes()
 assert sha256(o).hexdigest()=='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
 d=bytearray(o[0x8b020:0x8b25c])
 assert d[:8]==bytes.fromhex('957a040899790408')
 lines=['.syntax unified','.section .rodata.presetcard,"a"','.balign 4','.global r3_preset_font','r3_preset_font:','.word 0x08047a1d,0x08047921']
 for i in range(8,len(d),4):
    w=unpack_from('<I',d,i)[0]
    lines.append('.word '+('r3_preset_font+'+str(w-0x08097020) if 0x08097020<=w<0x0809725c else hex(w)))
 raw=(root/'stock/iT32_V1.18.bin').read_bytes()
 assert unpack_from('<IIHHhh',raw,0x784e0+16*7)==(5429,800,40,45,5,-4)
 lines.extend(['.section .rodata.roleicon,"a"',".balign 4",".global r3_role_font","r3_role_font:",
    ".word 0x08047a1d,0x08047921",".short 49,6",".word 0,icondata,0x080842b0,0",
    "icondata: .word iconbits,icondesc,iconmap,0",".short 0,0x801",".word 0",
    "iconmap: .word 0xe6aa",".short 1,1",".word 0,0",".short 0",".byte 2,0",
    "icondesc: .space 16",".word 0,800",".short 40,45,5,-4","iconbits:",
    ".byte "+",".join(str(v)for v in raw[0x76715:0x76715+900])])
 (out/'card.S').write_text('\n'.join(lines)+'\n')
def parts(file):
 d=file.read_bytes()
 step,n,idx=unpack_from('<HHH',d,46)
 rows=[unpack_from('<10I',d,unpack_from('<I',d,32)[0]+step*i) for i in range(n)]
 names=d[rows[idx][4]:]
 for r in rows:
    name=names[r[0]:].split(b'\0')[0].decode()
    if r[5] and r[2]&2 and not name.startswith(('.ARM.exidx','.ARM.extab')):
        assert not r[2]&1 and r[1]==1,(name,r)
        yield name,r[5],max(1,r[8])
def layout(out,objs,bounds,syms):
 slots=[*bounds,*[(B+l,B+h) for l,h in [(0x8fee4,0x90000),(0x92808,0x928c4),(0x928c4,0x92d00),(0x92e9c,0x931e0),(0x93868,0x93bdc),(0x93be4,0x93ca4),(0x93ca8,0x9405c),(0x94060,0x945d4),(0x9597c,0x95df4),(0x96b00,0x9eb00)]]]
 data={}
 for obj in objs:
    for name,size,align in parts(out/obj):
        key=obj+'('+name+')'
        assert key not in data,key
        data[key]=(size,align)
 rem=[h-l for l,h in slots]
 print('total',sum(x[0] for x in data.values()),'capacity',sum(rem))
 sections=[[] for _ in rem]
 for key,(size,align) in sorted(data.items(),key=lambda r:-r[1][0]):
    valid=[]
    for i,(l,h) in enumerate(slots):
        used=size+(-(h-rem[i]))%align
        if used<=rem[i]:valid.append((rem[i]-used,i))
    assert valid,(key,size,rem)
    free,i=min(valid)
    rem[i]=free
    sections[i].append(key)
 ld=(out/'it32_zoom_step.ld').read_text().split('SECTIONS')[0]
 ld+=''.join(f'{k} = {syms[k]|1:#x};\n' for k in ['ttl_get','ttl_set'])
 ld+='SECTIONS {\n'
 ranges=[]
 for i,((l,h),entries) in enumerate(zip(slots,sections)):
    if not entries:continue
    n='.r'+str(i)
    ranges.append((n,l,h))
    ld+=f'{n} {l:#x} : {{\n'+'\n'.join(entries)+'\n}\n'
 ld+='/DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) }\n}\n'
 (out/'test3.ld').write_text(ld)
 return ranges
