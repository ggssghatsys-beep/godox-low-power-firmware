"""Optional display-only iT32 (non-R) companion, for mounted-idle V1.18."""
from pathlib import Path
from hashlib import md5,sha256
import os,subprocess,importlib.util,json
spec=importlib.util.spec_from_file_location('shoe',Path('upstream/iT32/source/halfshutter-wake/build.py'))
shoe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(shoe)
B=0x800c000
def build():
 raw=Path('upstream/iT32/iT32_V1.18.bin').read_bytes()
 assert __debug__ and sha256(raw).hexdigest()=='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
 d=bytearray(raw)
 out=Path('engineering/v5/companion');out.mkdir(parents=True,exist_ok=True)
 start,end=0x808d850,0x808db00
 assert raw[start-B:end-B]==bytes([255])*(end-start)
 assert not any(start<=int.from_bytes(raw[i:i+4],'little')<end for i in range(0,0xa0000,2))
 ld=out/'display.ld'
 ld.write_text('SECTIONS { .wake 0x0808d850 : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) } }')
 zig=os.getenv('IT32_ZIG','../TEMP/ip-audit-20261206/tools/ziglang/zig.exe')
 elf=out/'display.elf'
 subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-g','-Oz','-nostdlib','-ffreestanding','-Wl,--no-gc-sections','-Wl,-e,receive','-Wl,-T,'+str(ld),'v5/display.S','-o',str(elf)],check=True)
 payload,syms=shoe.contents(elf)
 code=payload[start];assert start+len(code)<=end
 d[start-B:start-B+len(code)]=code
 print('Companion bytes',len(code))
 for at,name,old in [(0x80932c0,'init',0x808b0c8),(0x802690a,'receive',0x8096918),(0x8034a10,'poll',0x80533e0),
                     (0x802619e,'layout','51480078'),(0x803018a,'number','90480078'),(0x80594f2,'slider','7b48dbf818500078')]:
    link=name=='poll'
    check=bytes.fromhex(old) if isinstance(old,str) else shoe.branch(at,old,link)
    assert d[at-B:at-B+len(check)]==check,(name,d[at-B:at-B+len(check)].hex())
    d[at-B:at-B+4]=shoe.branch(at,syms[name],link)
    if name=='slider':d[at-B+4:at-B+6]=bytes.fromhex('00bf')
 assert d[0xa0000:]==raw[0xa0000:] and len(d)==len(raw)
 d[0xe1000:0xe1010]=md5(d[:0xe1000]).digest()
 (out/'iT32_V1.18.bin').write_bytes(d)
 (out/'symbols.json').write_text(json.dumps(syms,indent=2))
 print('iT32 companion',len(d),sha256(d).hexdigest())
if __name__=='__main__':build()
