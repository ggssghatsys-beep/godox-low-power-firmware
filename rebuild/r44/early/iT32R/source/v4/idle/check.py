"""From it32r-port: python -B v4/idle/check.py [integrated.bin symbols.json]."""
from pathlib import Path
import json,os,sys,subprocess,struct
from unicorn import *
from unicorn.arm_const import *
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'upstream/iT32/source/link')]
from v4.idle.hooks import install
from integrate import BASE,RImage,b
import build_zoom_step as z
def build():
    if len(sys.argv)>1:
        return Path(sys.argv[1]).read_bytes(),json.loads(Path(sys.argv[2]).read_text())
    zig=os.environ.get('IT32_ZIG',str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe'))
    subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-nostdlib','-Wl,--no-gc-sections','-Wl,-e,select_idle','-Wl,-T,check.ld','idle.c','idle.S','-o','check.elf'],cwd=D,check=True)
    z.PATCH_RANGES=[('.text',0x80f0000,0x8100000)]
    blobs,syms=z.read_elf(D/'check.elf')
    image=RImage(b)
    image.data=bytearray((ROOT/'engineering/v3/iT32R_V1.02.bin').read_bytes())
    install(image,syms)
    print('test overlay',len(blobs[0x80f0000]))
    return bytes(image.data).ljust(0x80f0000-BASE,b"\xff")+blobs[0x80f0000],syms
rom,s=build()
integrated=len(sys.argv)>1
assert rom[0x49d08:0x49d0c]==bytes.fromhex('20780007')
TASK=0x2000009c
RCC=0x40023830
NVIC=0xe000e100
TIM4=0x40000800
EXTI=0x40013c00
SPI=0x40003800
ROLE=0x20000828
END=0x8110000
def board():
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    for a,n in [(0x8000000,0x120000),(0x20000000,0x20000),(0x10000000,0x10000),(0x40000000,0x30000),(0xe000e000,0x2000)]:
        u.mem_map(a,n)
    u.mem_write(BASE,rom)
    u.reg_write(UC_ARM_REG_R4,TASK)
    u.reg_write(UC_ARM_REG_SP,0x2001fbc0)
    u.reg_write(UC_ARM_REG_LR,END|1)
    return u
def put(u,addr,v,n=1):u.mem_write(addr,v.to_bytes(n,'little'))
def fn(u,name):
    u.emu_start(s[name]|1,END,count=45)
    assert u.reg_read(UC_ARM_REG_PC)==END
    return u.reg_read(UC_ARM_REG_R0)
u=board()
for pin,flags,want in [(0,0,1),(1,8,1),(1,0,0)]:
    put(u,0x40021c10,pin);put(u,0x200000a1,flags)
    assert fn(u,'idle_usb')==want
for role,mode,opt,want in [(0,1,1,1),(0,1,2,1),(0,0,2,0),(0,1,0,0),(3,1,1,0),(4,1,1,0)]:
    put(u,ROLE,role);put(u,0x20000afb,mode);put(u,0x20000b85,opt)
    assert fn(u,'idle_optical')==want
print('USB and optical policy OK')
def dispatch(role,expected,attached=0,ready=0,brand=2,override=None):
    u=board()
    for a,v in [(RCC,7),(RCC+16,0x4004),(RCC+20,0x4000),(RCC+32,0x8007),(RCC+48,0x4004),(RCC+52,0x4000),
                (TIM4,0x81),(TIM4+44,1000),(TIM4+12,1),(NVIC,0x40800000),(NVIC+4,0x110),
                (0x40013810,2),(0x40013814,0x1020),(EXTI,0xa100),(EXTI+8,0x2000),(EXTI+12,0xa100),
                (0x40020410,0x8000),(0x40020810,0x2000),(SPI,0x8343),(SPI+4,64),(SPI+8,2)]:
        put(u,a,v,4)
    for a,v in [(ROLE,role),(0x20000a23,attached),(0x20000a24,attached*3),(0x200000bc,brand),
                (0x200009f6,brand),(0x20000b46,ready),(0x20000afb,1),(0x200000a4,4),(0x200000d2,4)]:
        put(u,a,v)
    if override:put(u,*override)
    events=[]
    visits={}
    def code(cpu,pc,n,_):
        op=bytes(cpu.mem_read(pc,2))
        if pc in [0x8055cd4,0x8055d10]:
            events.append('fast' if pc==0x8055cd4 else 'maintenance')
            cpu.emu_stop();return
        if op in [b'\x30\xbf',b'\x20\xbf']:
            events.append('wfi' if op[0]==48 else 'wfe')
            assert cpu.reg_read(UC_ARM_REG_PRIMASK)==int(op[0]==48)
            put(cpu,TASK,9)
            cpu.reg_write(UC_ARM_REG_PC,(pc+2)|1);return
        if op==b'\x20\x78' and not events:
            visits[pc]=visits.get(pc,0)+1
            if visits[pc]==2:
                events.append('poll' if pc==s['mounted_poll'] else 'busy')
                put(cpu,TASK,9)
    u.hook_add(UC_HOOK_CODE,code)
    u.emu_start(0x8055ccd,END,count=460)
    assert events==expected,(role,attached,override,events,expected,hex(u.reg_read(UC_ARM_REG_PC)))
    assert u.reg_read(UC_ARM_REG_PRIMASK)==0 and u.reg_read(UC_ARM_REG_R4)==TASK
    assert u.reg_read(UC_ARM_REG_SP)==0x2001fbc0
if integrated:
    # Keep the second pass small. Across standalone + final: 20 dispatch cases.
    dispatch(3,['wfi','fast'])
    dispatch(4,['wfi','fast'])
    dispatch(0,['busy','fast'],override=(0x20000b85,1))
    dispatch(0,['poll','fast'],1,1)
    dispatch(0,['wfe','fast'],1,0,2)
    print('5 integrated dispatcher paths OK')
else:
    for role in (0,3,4):dispatch(role,['wfi','fast'])
    dispatch(3,['maintenance'],override=(TASK,8))
    dispatch(3,['busy','fast'],override=(TIM4+44,0,2))
    dispatch(0,['busy','fast'],override=(0x20001574,1))
    dispatch(0,['busy','fast'],override=(0x20000b85,2))
    dispatch(4,['busy','fast'],override=(0x20000b9e,1))
    dispatch(0,['busy','fast'],override=(0x1000f90a,1))
    dispatch(0,['poll','fast'],1,1)
    for brand in (2,3):dispatch(0,['wfe','fast'],1,0,brand)
    dispatch(0,['busy','fast'],1,0,1)
    dispatch(0,['busy','fast'],1,1,override=(0x20000a05,1))
    dispatch(0,['busy','fast'],1,1,override=(0x40020810,0,4))
    print('15 bounded dispatcher paths OK')
for role,opt,listen,sr,expected in [(3,0,0,0,END),(3,1,0,0,0x801bd86),(3,0,1,0,0x801bd86),(3,0,0,1,0x801bc5a),(0,0,0,2,0x801bc66)]:
    u=board()
    put(u,ROLE,role);put(u,0x20000b85,opt);put(u,0x20000b9e,listen)
    put(u,0x20005000,0x40001000,4);put(u,0x4000100c,1);put(u,0x40001010,sr)
    u.reg_write(UC_ARM_REG_R0,0x20005000)
    u.emu_start(0x802fcb3,expected,count=60)
    assert u.reg_read(UC_ARM_REG_PC)==expected,hex(u.reg_read(UC_ARM_REG_PC))
    assert u.reg_read(UC_ARM_REG_SP)==0x2001fbc0-(16 if expected in (0x801bd86,0x801bc66) else 0)
print('TIM6 idle, optical and HAL continuations OK')
