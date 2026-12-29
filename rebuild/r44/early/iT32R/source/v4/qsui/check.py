"""Short standalone selector overlay replay. Run from it32r-port with -B."""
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
unsigned qs_enter(void){return !S[1];}
unsigned lamps_live(void){return S[0];}
unsigned qs_busy(void){return 1;}
void qs_mask(unsigned bits){*(volatile unsigned*)(S+4)=bits;}
void modal_refresh(void){}
void modal_close(void){S[2]++;}
extern void qsui_draw(void *);
void adapter(U *e){if((e[8]&127)==22)qsui_draw(*(void **)(e+16));}
''')
        subprocess.run([str(zig),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
                        '-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector',
                        '-nostdlib','-Wall','-Wextra','-Werror','-Wl,--no-gc-sections',
                        '-Wl,-e,qsui_draw','-Wl,-T,widget.ld',HERE/'qsui.c','adapter.c','-o','widget.elf'],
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
    print('size with adapter',len(payload))
    b=Board(ROOT/'engineering/v3/iT32R_V1.02.bin')
    b.u.mem_write(0x08101000,payload)
    b.u.mem_write(0x20030000,b'\x0f')
    def call(name,*args):return b.call(syms['qsui_'+name],*args,raw=True)
    dp=b.call(0x08042f54)
    top=b.read(dp+32,4)
    assert top and b.call(0x0804b6f0,top,syms['adapter']|1,22,0)
    def tap(x,y):
        call('touch',x,y,1)
        call('touch',x,y,0)
    call('open')
    diffs=[]
    for name,mask,focus in [('ref0',0,0),('state0',2,1),('state1',3,0)]:
        if mask:tap(77 if mask==2 else 27,22)
        assert b.read(0x20030004,4)==mask and b.read(0x1000f945)==focus
        b.call(0x0804e398,b.read(dp+16,4))
        timer=b.read(dp+4,4)
        b.call(b.read(timer+8,4)&~1,timer,raw=True)
        ref=Image.open(ROOT/('v4/select/'+name+'.png')).convert('RGB')
        frame=Image.frombytes('RGB',(320,172),bytes(b.frame),'raw','BGR;16')
        frame.save(HERE/(name+'.png'))
        a,bits=frame.tobytes(),ref.tobytes()
        diff=sum(a[i:i+3]!=bits[i:i+3] for i in range(0,len(a),3))
        from PIL import ImageChops
        print(name,'mismatched RGB pixels',diff,ImageChops.difference(frame,ref).getbbox())
        diffs.append(diff)
    tap(236,22)
    assert b.read(0x20030004,4)==3
    call('encoder',-1,0)
    assert b.read(0x1000f945)==3
    call('encoder',0,1)
    assert b.read(0x20030004,4)==11
    call('encoder',0,0)
    assert b.read(0x20030004,4)==11
    call('encoder',3,0)
    assert b.read(0x1000f945)==2
    tap(285,115)
    assert b.read(0x20030002)==1
    call('open')
    call('touch',300,70,1);call('touch',175,70,1);call('touch',175,70,0)
    assert b.read(0x20030002)==2
    b.u.mem_write(0x20030001,b'\1')
    call('open')
    assert b.read(0x20030002)==3
    assert not any(diffs)

if __name__=='__main__':main()
