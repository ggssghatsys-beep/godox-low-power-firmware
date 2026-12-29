"""Reference iT32 ROM and isolated R preset view using each firmware's real LVGL renderer."""
from pathlib import Path
from struct import pack
import os, subprocess, tempfile
from PIL import Image
from importlib.util import spec_from_file_location,module_from_spec
import ui.replay as rp
from .fonts import FACES,face
HERE=Path(__file__).resolve().parent
ORIGINAL=Path('upstream/iT32/iT32_V1.18.bin')
R_BIN=Path('engineering/link.bin')
R_MAP=rp.fn,rp.ram
def compile_test():
    spec=spec_from_file_location('link_elf',Path('upstream/iT32/source/link/build_zoom_step.py'))
    mod=module_from_spec(spec);spec.loader.exec_module(mod)
    mod.PATCH_RANGES=[('.text',0x08100000,0x08110000)]
    zig=Path(os.getenv('IT32_ZIG','../TEMP/ip-audit-20261206/tools/ziglang/zig.exe')).resolve()
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        wd=Path(name)
        (wd/'test.ld').write_text('SECTIONS { .text 0x08100000 : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) } }')
        (wd/'mock.c').write_text("""
extern void pre3_draw(void *ctx);
void event(unsigned *e){if((e[2]&127)==22)pre3_draw((void*)e[4]);}
void modal_refresh(void){}
void modal_close(void){}
static volatile unsigned *const test=(volatile unsigned *)0x2002f000;
unsigned preset_fields(unsigned s){return test[s];}
int preset_apply(unsigned s){return !test[s];}
int preset_save(unsigned s,unsigned m){test[s]=m;return 0;}
int preset_delete(unsigned s){test[s]=0;return 0;}
int preset_clear(void){return 0;}
""")
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-Wl,-e,pre3_open','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,--no-gc-sections','-Wl,-T,test.ld',HERE/'page.c',HERE/'pre3_fonts.S','mock.c','-o','test.elf'],cwd=wd,check=True)
        payloads,syms=mod.read_elf(wd/'test.elf')
        blob=payloads[0x08100000]
        print('bytes including test stub',len(blob))
        for name,addr in FACES.items():
            data,reloc=face(ORIGINAL.read_bytes(),addr)
            data=bytearray(data)
            new=syms['pre3_'+name]
            for off,num in reloc.items():
                data[off:off+4]=pack('<I',num if off<8 else new+num)
            assert blob[new-0x08100000:new-0x08100000+len(data)]==data
        return blob,syms

CASES=[('empty',0,0,0,0),('saved',0,7,0,7),('done',0,3,1,2),('error',0,0,2,4),
       ('save',1,0,0,0),('overwrite',2,7,0,5),('delete',3,7,0,6),('clear',4,7,0,1),('scroll',0,0,52,3)]
def render(ref):
    rp.fn,rp.ram=((lambda x:x),)*2 if ref else R_MAP
    b=rp.Board(ORIGINAL if ref else R_BIN)
    b.u.mem_write(0x40020810,pack('<I',0x5000))
    b.u.mem_write(0x40020010,pack('<I',0x200))
    b.scene(0);b.scene(1)
    if ref:
        state,slot=0x1000fa78,0x1000fdc0
        b.call(0x8090000)
        assert b.read(state,4)
    else:
        blob,syms=compile_test()
        b.u.mem_write(0x08100000,blob)
        state=slot=0x1000fb20
        parent=b.call(0x08042fbe,0)
        hook=rp.STOP-0x100
        # Thumb bridge supplies three stack arguments for the native tile.
        from firmware_work import ASM
        code=bytes(ASM.asm("push {r4,lr}; sub sp,#16; movw r4,#320; str r4,[sp]; movs r4,#172; str r4,[sp,#4]; movs r4,#1; str r4,[sp,#8]; bl 0x80570b0; add sp,#16; pop {r4,pc}",hook)[0])
        b.u.mem_write(hook,code)
        obj=b.call(hook,parent,0,0,0,raw=True)
        assert b.call(0x804b6f0,obj,syms['event']|1,0,0)
        b.call(0x0804c0be,obj,0x414)
        b.call(syms['pre3_open'],raw=True)
    frames={}
    for name,dialog,fields,result,num in CASES:
        b.u.mem_write(state+10,bytes([dialog,3,fields,0,0,result]))
        b.u.mem_write(slot,bytes([num]))
        dp=b.call(0x08042f54)
        b.call(0x0804e398,b.read(dp+16,4))
        timer=b.read(dp+4,4)
        b.call(b.read(timer+8,4)&~1,timer,raw=True)
        frames[name]=bytes(b.frame)
        if name in ('empty','save'):
            Image.frombytes('RGB',(320,172),frames[name],'raw','BGR;16').save(HERE/(('ref-' if ref else 'R-')+name+'.png'))
    if not ref:
        def invoke(k,*args):return b.call(syms['pre3_'+k],*args,raw=True)
        def tap(x,y):invoke('touch',x,y,1);invoke('touch',x,y,0)
        invoke('open')
        invoke('encoder',4,0)
        assert b.read(slot)==7
        invoke('encoder',1,0)
        assert b.read(slot)==0
        invoke('touch',86,145,1);invoke('touch',86,60,1);invoke('touch',86,60,0)
        assert b.read(slot)==2
        tap(308,93);tap(250,80);tap(246,130)
        assert b.read(state+12)==7 and b.read(state+15)==1
        tap(308,93);tap(250,80);tap(246,130)
        assert b.read(state+10)==2
        tap(30,120)
        invoke('touch',240,130,1);invoke('touch',240,100,1)
        assert invoke('bookmark')==1
        invoke('open');assert b.read(slot)==2
        tap(290,13);assert invoke('bookmark')==0 and not b.read(state+1)
        print('PASS cyclic wheel, drag snap, save, overwrite, cancel, bookmark and back')
    return frames
if __name__=='__main__':
    ref=render(True);r=render(False)
    for name in ref:
        print(name,'different pixels',sum(ref[name][i:i+2]!=r[name][i:i+2] for i in range(0,len(r[name]),2)))
    assert ref==r
