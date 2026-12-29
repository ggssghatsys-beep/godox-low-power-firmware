"""R MENU+SET lock replay. No test image is persisted."""
from pathlib import Path
import json, os, subprocess, sys, tempfile
from struct import pack
from ui.replay import Board, BASE
from power.manual_r import RImage
from .hooks import install

HERE=Path(__file__).resolve().parent
SCAN=0x0801e124
GPIO=0x40020810
LOCK,CFG,OVERLAY=0x20000b88,0x20001582,0x20000c84
BUFFER=0x2002d000
def isolated():
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('elf',Path('upstream/iT32/source/link/build_zoom_step.py'))
    mod=module_from_spec(spec);spec.loader.exec_module(mod)
    mod.PATCH_RANGES=[('.text',0x08100000,0x08101000)]
    zig=Path(os.getenv('IT32_ZIG','../TEMP/ip-audit-20261206/tools/ziglang/zig.exe')).resolve()
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        wd=Path(name)
        (wd/'test.ld').write_text('SECTIONS { .text 0x08100000 : { *(.text*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) } }')
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-g','-Wl,-e,chord_sample','-ffreestanding','-nostdlib','-Wl,--no-gc-sections','-Wl,-T,test.ld',HERE/'chord.S','-o','test.elf'],cwd=wd,check=True)
        payloads,symbols=mod.read_elf(wd/'test.elf')
        img=RImage(Path('engineering/link.bin').read_bytes())
        install(img,symbols)
        img.change(0x3f2ee,img.assemble(0x3f2ee,'movw r1,#0xfa00'),'Test heap')
        p=wd/'test.raw'
        p.write_bytes(img.data)
        b=Board(p)
        print('chord bytes',len(payloads[0x08100000]))
        b.u.mem_write(0x08100000,payloads[0x08100000])
        return b,symbols['chord_read']

def drive(b,reader):
    def key(mask):
        pins=0x6002 ^ (0x2000 if mask&1 else 0) ^ (0x4000 if mask&2 else 0) ^ (2 if mask&4 else 0)
        b.u.mem_write(GPIO,pack('<I',pins))
    def read():
        b.u.mem_write(BUFFER+12,b'\x01\x00\x01')
        used=b.call(reader,0,BUFFER,raw=True)
        if used:assert b.read(BUFFER+12,3)==0 and b.read(0x20000094,4)==0
        return used
    def sample(mask):
        key(mask)
        b.call(SCAN,raw=True)
        return read()
    key(0)
    b.scene(0);b.scene(1)
    for mask in (0,2,4,1):
        key(mask)
        assert read()==0
    key(6)
    assert read()==1 and not b.read(LOCK)
    for expected,release in ((1,2),(0,4)):
        for i in range(6):
            assert sample(6)==1
            assert b.read(LOCK)==(expected if i>=3 else 1-expected)
        assert sample(release)==1 and sample(0)==0
        b.settle(2)
        assert b.read(LOCK)==b.read(CFG)==expected
        obj=b.read(OVERLAY,4)
        assert bool(obj)==bool(expected)
        if obj:assert b.call(0x804e4b4,obj)
        print('lock',expected,'overlay',hex(obj))
    assert sample(6)==1 and sample(0)==0 and not b.read(LOCK)
    b.set(0x2000009d,b.get(0x2000009d)|16)
    for mask in (6,6,6,6,0):sample(mask)
    assert not b.read(LOCK) and b.read(0x2000009d)&32
    print('PASS passthrough, early encoder read, hold, staggered release, lock/unlock and dark wake flag')
if __name__=='__main__':
    if len(sys.argv)==1:drive(*isolated())
    else:
        p=Path(sys.argv[1])
        syms=json.loads(p.with_name('symbols.json').read_text())
        drive(Board(p),syms['chord_read']&~1)
