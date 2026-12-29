"""python -B -m v4.select.check [--integrated]. Simulated SPI, no RF hardware."""
from pathlib import Path
import json,os,subprocess,sys,tempfile
from struct import pack
from power.manual_r import BASE,RImage
from .hooks import install
from unicorn import *
from unicorn.arm_const import UC_ARM_REG_R0 as R, UC_ARM_REG_PC as PC,UC_ARM_REG_LR as LR,UC_ARM_REG_SP as SP

D=Path(__file__).resolve().parent
def firmware():
    integrated='--integrated' in sys.argv
    base=Path('engineering/v4' if integrated else 'engineering/v3')
    s=json.loads((base/'symbols.json').read_text())
    raw=(base/'iT32R_V1.02.bin').read_bytes()
    if integrated:return raw,s
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('elf',Path('upstream/iT32/source/link/build_zoom_step.py'))
    mod=module_from_spec(spec);spec.loader.exec_module(mod)
    mod.PATCH_RANGES=[('.text',0x08100000,0x08102000)]
    zig=Path(os.getenv('IT32_ZIG','../TEMP/ip-audit-20261206/tools/ziglang/zig.exe')).resolve()
    with tempfile.TemporaryDirectory(dir=D) as name:
        wd=Path(name)
        (wd/'test.ld').write_text('lamps_live = '+hex(s['lamps_live']|1)+'; SECTIONS { .text 0x08100000 : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) } }')
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-g','-Oz','-Wl,-e,qs_enter','-ffreestanding','-nostdlib','-Wl,--no-gc-sections','-Wl,-T,test.ld',D/'select.S',D/'select.c','-o','test.elf'],cwd=wd,check=True)
        payloads,symbols=mod.read_elf(wd/'test.elf')
    img=RImage(raw);install(img,symbols)
    code=payloads[0x08100000]
    print('selector bytes',len(code))
    return bytes(img.data).ljust(0x8100000-BASE,b'\0')+code,s|symbols

def run():
    raw,s=firmware()
    u=Uc(UC_ARCH_ARM,UC_MODE_MCLASS|UC_MODE_THUMB)
    for a,n in [(BASE,0x100000),(0x10000000,0x10000),(0x20000000,0x20000),(0x40000000,0x30000)]:
        u.mem_map(a,n)
    u.mem_write(BASE,raw)
    wire=[];track=[]
    def hook(u,a,n,k):
        if a==0x803e468:wire.append(u.reg_read(R)&255)
        elif a in trackable:
            track.append(a);u.emu_stop();return
        u.reg_write(PC,u.reg_read(LR))
    trackable=[0x0800ed10,0x0801081c,0x08013d7c,0x80180c8,0x8018124]
    for a in [0x803e468,0x80224e0,0x803e4ec,0x803d926,0x8036be0,0x80224bc]+trackable:
        u.hook_add(UC_HOOK_CODE,hook,begin=a,end=a)
    def call(name,*args,ret=0x0805d000):
        addr=s['qs_'+name] if isinstance(name,str) else name
        wire.clear();track.clear()
        for i,v in enumerate(args):u.reg_write(R+i,v)
        u.reg_write(SP,0x2001f800);u.reg_write(LR,ret|1)
        try:u.emu_start(addr|1,ret,count=50000)
        except Exception:print(name,wire,hex(u.reg_read(PC)));raise
        assert track or u.reg_read(PC)==ret,(name,wire,hex(u.reg_read(PC)))
        return u.reg_read(R)
    def set8(a,v):u.mem_write(a,bytes([v]))
    for a,v in [(0x200000bc,2),(0x200000c9,1),(0x20000828,3),(0x20000be7,1),(0x20000afb,1),
                (0x1000ff84,165),(0x1000fcda,4),(0x1000ff21,80),(0x1000ffb7,70)]:
        set8(a,v)
    u.mem_write(0x20000afc,bytes([1,1,2,2,2]))
    u.mem_write(0x1000ffa0,bytes([2,70])*11+bytes([1,70]))
    def outputs(local,remote):
        for at in [0x7abc,0x7bc0,0x7ce6,0x7acc,0x7bce,0x7cf4,0xc0c4]:
            call(BASE+at)
            assert track==[([0x8018124,0x80180c8] if at==0xc0c4 else [0x8013d7c,0x800ed10 if at in (0x7abc,0x7bc0,0x7ce6) else 0x801081c])[local]],(hex(at),track)
        for cmd,lr in [(9,0x8030394),(0x19,0x800f7fe)]:
            call(0x80231bc,cmd,ret=lr)
            assert (bytes([213,cmd]) in bytes(wire))==bool(remote),(wire,remote)
    def tick(incr=5):
        t=int.from_bytes(u.mem_read(0x20001100,4),'little')
        u.mem_write(0x20001100,pack('<I',t+incr))
        call('service')
        return bytes(wire)
    def burst(i,p):
        for cmd,arg in [(177,1),(188,p)]*2:
            out=tick()
            assert out==bytes([127,169,(i+10)&15,cmd,arg,53,59]),(out,u.mem_read(0x1000f980,20).hex())
        assert not tick()
    def physical(local,remote):
        set8(0x200000a4,4);set8(0x20000b46,1)
        call(0x8030360)
        assert track==[0x80180c8 if local else 0x8018124],(track,wire)
        assert (bytes([213,9]) in bytes(wire))==bool(remote),wire
        return bytes(wire)
    outputs(1,1)
    assert call('enter')==1
    call('mask',2)
    assert call('busy')
    outputs(0,0)
    burst(15,255)
    assert not call('busy')
    outputs(0,1)
    frame=physical(0,1)
    assert b'\xa9\x09\xbc\x46' not in frame
    call(0x8022ec0,0,177,0)
    assert wire[1:5]==[169,9,177,1],wire
    call(0x8022e80,0,188,70)
    assert wire[1:5]==[169,9,188,255],wire
    call(0x8022e80,80,177,1)
    assert not wire
    for cmd in [0,7,0x19]:
        call(0x80231bc,cmd)
        assert (bytes([213,cmd]) in bytes(wire))==(cmd!=0x19)
    call('mask',0)
    burst(0,255)
    outputs(0,0)
    set8(0x1000fcda,0)
    call(BASE+0x7abc)
    assert track==[0x800ed10]
    set8(0x1000fcda,4)
    call('mask',1)
    outputs(1,0)
    physical(1,0)
    call('mask',1|65536)
    burst(15,70)
    outputs(1,1)
    call('leave')
    set8(0x20000829,1)
    assert not tick()
    set8(0x20000829,0)
    set8(0x200000a5,128)
    assert not tick()
    set8(0x200000a5,0)
    burst(0,80)
    assert not call('busy')
    outputs(1,1)
    for a,v in [(0x200000c9,0),(0x20000be7,2),(0x20000afb,2)]:
        set8(a,v);assert not call('enter');set8(a,1)
    set8(0x20000afd,0)
    assert call('enter')
    call('mask',65536)
    burst(0,255)
    call('leave')
    for n in range(4):
        data=tick()
        if not n%2: assert data[1:5]==bytes([169,10,177,0]),data
    tick()
    assert not call('busy')
    print('PASS six shutter sites, TEST, D5 09/19, groups A/9, empty mask, CH/busy deferral and exit')
    if '--integrated' in sys.argv:
        set8(0x200000a5,128)
        assert call(s['preset_clear']) and not wire
        set8(0x200000a5,0)
        def interrupt(u,pc,n,k):
            if u.reg_read(R+3)==9 and u.reg_read(R+1)==188:
                u.reg_write(R,0);u.reg_write(PC,u.reg_read(LR))
        h=u.hook_add(UC_HOOK_CODE,interrupt,begin=s['qs_send'],end=s['qs_send'])
        assert call(s['preset_clear'])==1,wire
        assert u.mem_read(0x20000afd,1)==b'\x02' and u.mem_read(0x1000ffb6,1)==b'\x01',wire
        u.hook_del(h)
        assert call(s['preset_clear'])==0
        assert wire==[127,169,9,177,1,53,59,127,169,9,188,255,53,59],wire
        assert u.mem_read(0x1000ffb6,2)==bytes([2,70])
        print('PASS Clear: busy, A complete, group 9 interrupted after B1, retry only group 9')
if __name__=='__main__':run()
