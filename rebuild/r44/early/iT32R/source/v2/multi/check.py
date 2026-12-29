"""Development replay. No BIN is emitted. Unified image may be passed in argv[1]."""
from pathlib import Path
import sys,subprocess,tempfile,os
from ui.replay import Board,BASE
from power.manual_r import RImage
from .hooks import install
from PIL import Image
from struct import pack
HERE=Path(__file__).resolve().parent
def compile_test():
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('read_link',Path('upstream/iT32/source/link/build_zoom_step.py'))
    mod=module_from_spec(spec);spec.loader.exec_module(mod)
    mod.PATCH_RANGES=[('.text',0x08100000,0x08110000)]
    zig=Path(os.getenv('IT32_ZIG','../TEMP/ip-audit-20261206/tools/ziglang/zig.exe')).resolve()
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        wd=Path(name)
        (wd/'test.ld').write_text('ENTRY(multi_install) SECTIONS { .text 0x08100000 : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) } }')
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-Wl,-e,multi_install','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,--no-gc-sections','-Wl,-T,test.ld',HERE/'multi.c',HERE/'multi_hooks.S','-o','multi.elf'],cwd=wd,check=True)
        payloads,syms=mod.read_elf(wd/'multi.elf')
        print('test text + rodata',len(payloads[0x08100000]))
        orig=Path('engineering/link.bin').read_bytes()
        img=RImage(orig)
        img.change(0x3f2ee,img.assemble(0x3f2ee,'movw r1,#0xfc00'),'Match Test2 CCM')
        install(img,syms)
        return bytes(img.data).ljust(0x08100000-BASE,b'\xff')+payloads[0x08100000]

def setup(rom,mount=2):
    if isinstance(rom,bytes):
        with tempfile.TemporaryDirectory(dir=HERE) as name:
            p=Path(name)/'nonflashable.raw';p.write_bytes(rom);b=Board(p,mount)
    else:b=Board(rom,mount)
    b.scene(0)
    if mount==1:b.set(0x200000cf,4)
    b.set(0x20000af9,2)
    b.scene(1)
    return b

def capture(b,name):
    dp=b.call(0x8042f54)
    b.call(0x804e398,b.read(dp+16,4))
    timer=b.read(dp+4,4)
    b.call(b.read(timer+8,4)&~1,timer,raw=True)
    Image.frombytes('RGB',(320,172),bytes(b.frame),'raw','BGR;16').save(HERE/(name+'.png'))
    print(name,'RF mode/layout/count',b.read(0x20000828),b.read(0x20000afb),b.read(0x200000cf),'mask',b.read(0x200009fa),'extension',b.read(0x1000fc60,2),'popup',hex(b.read(0x20001bb4,4)))

def tap(b,x,y):
    timer=b.read(b.read(b.get(0x2000104c,4),4)+20,4)
    for state in (1,2):
        b.u.mem_write(0x2000137c,pack('<HHB',x,y,state))
        b.call(0x08053410,20)
        b.call(0x08049588,timer)
    b.settle(4)

def exercise(rom,mount):
    from unicorn import UC_HOOK_MEM_WRITE
    b=setup(rom,mount)
    frames=[]
    def packet(cpu,access,addr,size,value,_):
        # The Board replaces only the physical radio sender. The R routine
        # writes the fourth byte after the header, wire address and key.
        if addr==0x20000866:frames.append(tuple(cpu.mem_read(addr-3,3))+(value,))
    b.u.hook_add(UC_HOOK_MEM_WRITE,packet,begin=0x20000866,end=0x20000866)
    b.u.ctl_remove_cache(0x08000000,0x08120000)
    def send(sync=False):
        frames.clear()
        b.call(0x802721c if sync else 0x80273bc,raw=True)
        return list(frames)
    def select(i):
        tap(b,25+(i%6)*52,22+(i//6)*43)
    def check_all(result,level):
        bd=[(g,v) for h,g,k,v in result if (h,k)==(0xa9,0xbd)]
        assert len(bd)==16 and dict(bd)=={i:(level if i in (10,13,9) else 255) for i in range(16)},bd
        assert (169,80,177,2) in result
        assert (169,80,190,7) in result and (169,80,191,8) in result,result
    assert b.read(0x20000afb)&3==2
    label='Canon' if mount==1 else 'N'
    capture(b,label+'Multi')
    tap(b,25,75)
    popup=b.read(0x20001bb4,4)
    assert popup and b.call(0x0804854c,b.group)==popup
    capture(b,label+'Grid')
    b.poll(-1);b.poll(-1)
    assert b.read(popup+16)==16
    for pin in (0,0x4000):
        b.u.mem_write(0x40020810,pack('<I',pin))
        b.poll(0)
    assert b.read(0x1000fc60,2)==4096
    select(1);select(4)
    capture(b,label+'Selected')
    tap(b,156,150)
    assert b.read(0x20001bb4,4)==0
    capture(b,label+'Closed')
    b.u.mem_write(0x20000ae2,b'\x07')
    b.u.mem_write(0x20000ae4,b'\x08')
    level=b.read(0x1000ff34)
    check_all(send(True),level)
    check_all(send(),level)
    assert not send()
    b.u.mem_write(0x1000ff34,b'\x46')
    packet_list=send()
    assert sorted((g,v) for h,g,k,v in packet_list if k==189)==[(9,70),(10,70),(13,70)],packet_list
    # Only the selected extra receives a new OFF for this change.
    tap(b,25,75);select(16);tap(b,156,150)
    assert [p for p in send() if p[2]==189]==[(169,9,189,255)]
    # Gr transition should use stored modes without writing them back.
    b.u.mem_write(0x1000ffa0,b'\x01\x32')
    gr=bytes(b.u.mem_read(0x1000ffa0,24))
    b.set(0x20000af9,1)
    before=send(sync=mount==1)
    assert (169,14,188,50) in before and (169,9,188,255) in before,before
    assert not [p for p in send() if p[1] in (14,15,*range(10)) and p[2] in (177,188,189)]
    assert b.u.mem_read(0x1000ffa0,24)==gr
    print('PASS',label,'native Multi grid, wheel/SET, touch, shared RF parameters, delta/off and Gr restoration')
    b.summary()
if __name__=='__main__':
    rom=sys.argv[1] if len(sys.argv)>1 else compile_test()
    for mount in (2,1):exercise(rom,mount)
