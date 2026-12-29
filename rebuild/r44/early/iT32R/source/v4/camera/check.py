"""Short Test3 overlay replay. No files written to the firmware output tree."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import sys,os,subprocess,importlib.util
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB,UC_MODE_MCLASS,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0 as R0, UC_ARM_REG_LR as LR, UC_ARM_REG_PC as PC, UC_ARM_REG_SP as SP
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from power.manual_r import RImage
from v4.camera.hooks import ROOT,BASE,install,TABLE,OLD_HOOKS

HERE=Path(__file__).resolve().parent
if not __debug__:raise ValueError('assertions required')
rom=(ROOT/'engineering/v3/iT32R_V1.02.bin').read_bytes()
img=RImage((ROOT/'stock/iT32R_V1.02.bin').read_bytes())
img.data[:]=rom
if '--integrated' in sys.argv:
    import json
    img.data[:]=(ROOT/'engineering/v4/iT32R_V1.02.bin').read_bytes()
    syms=json.loads((ROOT/'engineering/v4/symbols.json').read_text())
    print('V4',sha256(img.data).hexdigest())
else:
    spec=importlib.util.spec_from_file_location('upstream',ROOT/'upstream/iT32/source/halfshutter-wake/build.py')
    helper=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        elf=tmp/'overlay.elf'
        ld=tmp/'overlay.ld'
        ld.write_text('SECTIONS { .wake 0x080aaa08 : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab*) } }')
        zig=os.environ.get('IT32_ZIG',str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe'))
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g',
                        '-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,--no-gc-sections',
                        '-Wl,-e,camera4_note',f'-Wl,-T,{ld}',HERE/'camera4.c',HERE/'camera4.S','-o',elf],
                       cwd=tmp,check=True)
        sections,syms=helper.contents(elf)
        img.free=0x9ea08
        img.reserve(sections[BASE+img.free],'isolated test placement')
        assert img.free<=0x9eb00
        install(img,syms)
        print('Test3',sha256(rom).hexdigest(),'code',img.free-0x9ea08)
    allowed=set(range(0x9ea08,img.free))|set(range(0x13dbe,0x13dc2))
    for i in (TABLE,TABLE+202):allowed.update(range(i,i+20))
    assert all(i in allowed for i,(x,y) in enumerate(zip(rom,img.data)) if x!=y)

def cpu(source):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    for base,size in ((BASE,0x100000),(0x10000000,0x10000),(0x20000000,0x20000)):u.mem_map(base,size)
    u.mem_write(BASE,bytes(source))
    return u

def run(u,start,end=0x50000,args=None):
    u.reg_write(SP,0x2001fbc0)
    u.reg_write(LR,(BASE+end)|1)
    for k,v in (args or {}).items():u.reg_write(R0+k,v)
    u.emu_start((BASE+start)|1,BASE+end,count=4000)
    assert u.reg_read(PC)==BASE+end and u.reg_read(SP)==0x2001fbc0,hex(u.reg_read(PC))

def put(u,a,v):u.mem_write(a,bytes([v]))
def get(u,a):return u.mem_read(a,1)[0]
P=0x1000ff20
MODE=0x20000afb
ROLE=0x20000828
HIST=0x1000fd28

def nikon(raw,role=0,manual=1,refresh=True):
    u=cpu(raw)
    for a,v in [(0x200000bc,2),(0x200000bd,role),(ROLE,role),(MODE,16|manual),
                (MODE+1,manual),(P,100),(P+1,90),(0x200009ec+30,1),(0x200014ad+7,64),
                (0x200014ad+1,17),(0x200000c9,1),(0x20000b32,1)]:
        put(u,a,v)
    pcs=[]
    def hook(u,pc,*_):pcs.append(pc-BASE)
    for pc in [0x110e0,0x11374,0x13cc4,0x13dbe,*OLD_HOOKS]:
        u.hook_add(UC_HOOK_CODE,hook,begin=BASE+pc,end=BASE+pc)
    run(u,0x10cc8 if refresh else 0x13cc4)
    assert 0x13dbe in pcs and (not refresh or 0x11374 in pcs)
    assert not set(OLD_HOOKS).intersection(pcs)
    assert get(u,MODE)&16
    print('Nikon',role,manual,refresh,list(u.mem_read(P,2)))
    return get(u,P)

assert nikon(rom)==40
assert nikon(img.data)==100
assert nikon(img.data,3)==100
assert nikon(img.data,0,0)==40
assert nikon(img.data,0,1,False)==40
u=cpu(img.data)
for role in (3,3,0):
    put(u,ROLE,role)
    run(u,syms['camera4_note']-BASE)
    assert get(u,HIST+5)==role
    if role==0:assert u.mem_read(HIST,5)==b'\xff'*5
    put(u,HIST+1,90)
for start,end,slot,reg in [(0x11014,0x11018,1,1),(0x1107a,0x1107e,0,0),(0x10ef4,0x10efa,1,0),
                            (0x10f3e,0x10f44,1,0),(0x10f84,0x10f90,1,0)]:
    put(u,HIST+5,255)
    put(u,ROLE,3 if slot else 0)
    put(u,MODE,1);put(u,MODE+1+slot,1);put(u,P+slot,100);put(u,0x200000c9,slot)
    for code,expected in [(90,100),(80,80)]:
        put(u,0x2000150e,code)
        run(u,start,end,{0:code,1:code if reg else slot,2:slot if reg else 0x200000c9,3:0x20001500,4:1,12:MODE+1})
        assert u.reg_read(R0+reg)==expected
        assert get(u,HIST+slot)==code
print('Five existing camera power writers and B0 provenance checks OK')
