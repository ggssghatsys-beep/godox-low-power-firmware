"""Short standalone TTL overlay replay. Run from it32r-port with -B."""
from pathlib import Path
import os,sys,subprocess,tempfile,struct,hashlib
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from ui.replay import Board, BASE

def build():
    zig=Path(os.getenv('IT32_ZIG',str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe')))
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'widget.ld').write_text('''SECTIONS {
 .page 0x08101000 : { *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.ARM.exidx* .ARM.extab*) }
}''')
        (folder/'adapter.c').write_text('''typedef unsigned char U;
#define S ((volatile U *)0x20030000)
unsigned ttl_get(void){return S[0];}
int pref_ttl(unsigned x){S[2]++;if(S[3])return 0;S[0]=x;return 1;}
void modal_refresh(void){}
void modal_close(void){S[1]++;}
extern void ttl3_draw(void *);
void adapter(U *e){if((e[8]&127)==22)ttl3_draw(*(void **)(e+16));}
''')
        subprocess.run([str(zig),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
                        '-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector',
                        '-nostdlib','-Wall','-Wextra','-Werror','-Wl,--no-gc-sections',
                        '-Wl,-e,ttl3_draw','-Wl,-T,widget.ld',HERE/'page.c',HERE/'font.S','adapter.c','-o','widget.elf'],
                       cwd=folder,check=True)
        data=(folder/'widget.elf').read_bytes()
    offset,=struct.unpack_from('<I',data,32)
    step,n,idx=struct.unpack_from('<HHH',data,46)
    sections=[struct.unpack_from('<10I',data,offset+i*step) for i in range(n)]
    def read(s):return data[s[4]:s[4]+s[5]]
    def name(strings,i):return strings[i:strings.index(b'\0',i)].decode()
    names=read(sections[idx])
    tables={name(names,s[0]):s for s in sections}
    tab=tables['.symtab']
    strings=read(sections[tab[6]])
    symbols={}
    for i in range(tab[4],tab[4]+tab[5],tab[9]):
        key,value,_,flags=struct.unpack_from('<IIIB',data,i)
        if key:symbols[name(strings,key)]=value&~1
    return read(tables['.page']),symbols

def main():
    payload,syms=build()
    print('overlay with adapter:',len(payload))
    orig=(ROOT/'upstream/iT32/iT32_V1.18.bin').read_bytes()
    assert hashlib.sha256(orig).hexdigest()=='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
    assert orig[0x8ab84:0x8ab8f]=='Godox协议'.encode() and orig[0x8abe3:0x8abe9]==b'Godox\0'
    assert struct.unpack_from('<I',orig,0x8ac40)[0]==0x0806ac48
    at=syms['ttl3_font']-0x08101000
    face=payload[at:at+1008]
    for offset in range(0,1008,4):
        if offset not in [0,4,16,20,28,32,36,60]:
            assert orig[0x8ac2c+offset:0x8ac30+offset]==face[offset:offset+4],offset
    b=Board(ROOT/'engineering/v2/iT32R_V1.02.bin')
    b.u.mem_write(0x08101000,payload)
    b.u.mem_write(0x20030000,b'\x01')
    def call(name,*args):return b.call(syms['ttl3_'+name],*args,raw=True)
    dp=b.call(0x08042f54)
    top=b.read(dp+32,4)
    assert top and b.call(0x0804b6f0,top,syms['adapter']|1,22,0)
    diffs=[]
    for en,lang in enumerate(('zh','en')):
        b.u.mem_write(0x20001570+b.read(0x200000d8),bytes([en]))
        call('open')
        b.call(0x0804e398,b.read(dp+16,4))
        timer=b.read(dp+4,4)
        b.call(b.read(timer+8,4)&~1,timer,raw=True)
        ref=Image.open(ROOT/('upstream/iT32/source/ttl-godox/evidence/protocol-'+lang+'.png')).convert('RGB')
        frame=Image.frombytes('RGB',(320,172),bytes(b.frame),'raw','BGR;16')
        frame.save(HERE/('ttl3-'+lang+'.png'))
        assert frame.size==ref.size==(320,172)
        a,bits=frame.tobytes(),ref.tobytes()
        diff=sum(a[i:i+3]!=bits[i:i+3] for i in range(0,len(a),3))
        print(lang,'mismatched RGB pixels',diff,'flushes',b.flushed)
        diffs.append(diff)
    for addr in [0x20000b88,0x20000b72,0x20000ab9,0x2000009d]:b.u.mem_write(addr,b'\0')
    def tap(x,y):
        call('touch',x,y,1)
        call('touch',x,y,0)
    tap(180,120)
    assert b.read(0x20030000)==3
    tap(180,120)
    assert b.read(0x20030002)==1
    call('touch',20,70,1)
    call('touch',33,70,0)
    assert b.read(0x20030000)==3
    tap(20,70)
    assert b.read(0x20030000)==2
    call('encoder',-1,0)
    call('encoder',0,1)
    call('encoder',0,0)
    assert b.read(0x20030001)==1
    call('open')
    b.u.mem_write(0x20030003,b'\1')
    tap(120,140)
    assert b.read(0x1000fb07)==1 and b.read(0x20030000)==2
    tap(10,10)
    assert b.read(0x20030001)==2
    print('interaction OK')
    assert not any(diffs)

if __name__=='__main__':main()
