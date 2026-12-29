"""Build TTL RX/TX for iT32R. The caller owns the CCM limit and the final seal."""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory
import os
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=0x0800c000
TX=(0x1d2ac,0x1d3ba,0x1d5d6,0x1dbd6)
RX=0x1a90e
BINDINGS=dict(send_prop=0x08022e80,delay_us=0x08036be0,
              resume_rx=0x08026912,end_rx=0x08026f08)


def compile_code(address):
    zig=Path(os.getenv('IT32_ZIG',str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe')))
    with TemporaryDirectory() as tmp:
        ld=Path(tmp)/'ttl.ld'
        ld.write_text('SECTIONS { .ttl '+hex(address)+' : { *(.text*) *(.rodata*) } '
                      '/DISCARD/ : { *(.ARM.exidx* .ARM.extab*) } }\n'+
                      ''.join(f'{k} = {v|1:#x};\n' for k,v in BINDINGS.items()))
        elf=Path(tmp)/'ttl.elf'
        subprocess.run([str(zig),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
                        '-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector',
                        '-nostdlib','-Wall','-Wextra','-Werror','-Wl,--no-gc-sections',
                        '-Wl,-e,rx',f'-Wl,-T,{ld}',HERE/'rx.S',HERE/'ttl.c','-o',elf],
                       cwd=tmp,check=True)
        data=elf.read_bytes()
    offset,=unpack_from('<I',data,32)
    step,n,idx=unpack_from('<HHH',data,46)
    sections=[unpack_from('<10I',data,offset+i*step) for i in range(n)]
    def read(s):return data[s[4]:s[4]+s[5]]
    def name(strings,i):return strings[i:strings.index(b'\0',i)].decode()
    names=read(sections[idx])
    tables={name(names,s[0]):s for s in sections}
    assert [s for s in sections if s[2]&2 and s[5]]==[tables['.ttl']]
    assert tables['.ttl'][3]==address
    tab=tables['.symtab']
    strings=read(sections[tab[6]])
    symbols={}
    for i in range(tab[4],tab[4]+tab[5],tab[9]):
        key,value,_,flags=unpack_from('<IIIB',data,i)
        if key and flags&15==2:
            symbols[name(strings,key)]=value&~1
    return read(tables['.ttl']),symbols


def install(img):
    from build_ring import branch
    if not __debug__ or img.base != BASE or sha256(img.original).hexdigest()!='42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13':
        raise ValueError('R V1.02 required with assertions')
    assert 0x8fee4<=img.free<0xa0000 and not img.free%4
    for i in TX:
        assert img.data[i:i+4]==branch(BASE+i,BINDINGS['send_prop'],True)
    assert img.data[RX:RX+4]==bytes.fromhex('a1f1b000')
    for at,value in [(0x1af4c,0x1000ff48),(0x1af50,0x20000b3d),
                     (0x1af64,0x20000b89),(0x1acfc,0x20000828)]:
        assert unpack_from('<I',img.data,at)[0]==value
    blob,syms=compile_code(BASE+img.free)
    for key in ('rx','tx','ttl_get','ttl_set'):
        assert BASE+img.free<=syms[key]<BASE+img.free+len(blob)
    assert len(blob)<=3000 and img.free+len(blob)<=0xa0000
    img.reserve(blob,'iT32R TTL duplex protocol')
    for at in (*TX,RX):
        target=syms['rx' if at==RX else 'tx']
        img.change(at,branch(BASE+at,target,at!=RX),'R TTL protocol dispatch')
        assert int(img.instruction(at).op_str[1:],16)==target
    return syms
