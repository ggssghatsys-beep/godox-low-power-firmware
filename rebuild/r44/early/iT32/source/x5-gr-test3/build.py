from elftool import branch,contents
from pathlib import Path
import os,subprocess,hashlib,json
B=0x800c000
raw=Path('base.bin').read_bytes()
assert __debug__ and hashlib.sha256(raw).hexdigest()=='9af10d91485edeb848d4ed5d282afddc0fc42f366e5b10985b91bc6a6dbbc0bf'
d=bytearray(raw)
slots={0x808d850:0x808db00,0x8093dd0:0x8094000,0x8092840:0x8092a00,0x8090ed4:0x8091000}
zig=os.getenv('IT32_ZIG','../ip-audit-20261206/tools/ziglang/zig.exe')
Path('app.ld').write_text("""SECTIONS {
 .wake 0x0808d850 : { *(.text*) *(.rodata*) }
 .extra 0x08090ed4 : { *(.extra) }
 .drag 0x08092840 : { *(.drag) }
 .tx 0x08093dd0 : { *(.tx) }
 /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) }
}
original = 0x0809f9db;
finish = 0x0809f8fb;
restore = 0x080a434d;
bounds = 0x080a5a4d;
index_of = 0x08017491;
tint = 0x080aafa5;
dirty = 0x0802a1d5;
busy = 0x0808e675;
send_slot = 0x0808d327;
""")
subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4+no_movt','-g','-Oz','-nostdlib','-ffreestanding','-fno-builtin','-fno-stack-protector','-Wl,--no-gc-sections','-Wl,-e,receive','-Wl,-T,app.ld','display.S','refresh.c','-o','app.elf'],check=True)
chunks,syms=contents(Path('app.elf'))
for start,code in chunks.items():
 end=slots[start];print(hex(start),len(code),'of',end-start)
 assert start+len(code)<=end and raw[start-B:end-B]==bytes([255])*(end-start)
 assert not any(start<=int.from_bytes(raw[i:i+4],'little')<end for i in range(0,0xa0000,2))
 d[start-B:start-B+len(code)]=code
for at,name,old in [(0x80932c0,'init',0x808b0c8),(0x802690a,'receive',0x8096918),(0x8034a10,'poll',0x80533e0),
 (0x802619e,'layout','51480078'),(0x803018a,'number','90480078'),(0x80594f2,'slider','7b48dbf818500078'),
 (0x809f9d6,'dispatch','01284046'),(0x80a5da8,'release','f1f73dfb'),(0x80a5de2,'ext_release','00229847')]:
 link=name in ('poll','release','ext_release')
 check=bytes.fromhex(old) if isinstance(old,str) else branch(at,old,link)
 assert d[at-B:at-B+len(check)]==check,(name,d[at-B:at-B+len(check)].hex())
 d[at-B:at-B+4]=branch(at,syms[name],link)
 if name=='slider':d[at-B+4:at-B+6]=bytes.fromhex('00bf')
assert d[0xa0000:]==raw[0xa0000:] and len(d)==len(raw)
d[0xe1000:0xe1010]=hashlib.md5(d[:0xe1000]).digest()
Path('iT32_V1.18.bin').write_bytes(d)
Path('symbols.json').write_text(json.dumps(syms,indent=2))
print(hashlib.sha256(d).hexdigest())
