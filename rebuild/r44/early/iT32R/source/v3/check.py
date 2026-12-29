"""Matched LCD captures of the published iT32 and rebuilt iT32R images."""
from v3.replay import *
from PIL import ImageChops
from struct import unpack_from
import gc
def flash(b):
 writes=[]
 def simulate(cpu,pc,*args):
    if pc==BASE+0xdd04:
        a,ptr,v=[cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        assert a==2 and 0x800b000<=ptr<0x800b5e0 and b.read(ptr,4)==0xffffffff
        cpu.mem_write(ptr,pack('<I',v));writes.append(ptr)
    cpu.reg_write(UC_ARM_REG_R0,0)
    cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
 for at in (0xdd04,0xddc8,0xdcf0):b.u.hook_add(UC_HOOK_CODE,simulate,begin=BASE+at,end=BASE+at)
 b.u.ctl_remove_cache(0x08000000,0x08120000)
 return writes
def nav(ref):
 b=LCD(ref)
 b.init();b.capture('Gr');b.drawer();b.capture('Drawer')
 b.tap(70,120);b.capture('Preset')
 b.tap(217,88);b.capture('Save')
 b.tap(253,78);b.capture('Fields')
 b.tap(54,132);b.drag(87,130,87,66);b.capture('Scroll')
 b.poll(-1);b.capture('Wheel')
 b.drag(238,153,238,53);b.capture('SwipeOut')
 b.drawer();b.capture('Reopen')
 b.tap(290,14);b.capture('Back')
 if not ref:
    assert b.read(0x1000fcda)==0
    writes=flash(b)
    b.tap(65,120)
    assert b.read(0x1000fcda)==5
    b.tap(217,88);b.tap(253,78);b.tap(233,135);b.capture('Saved')
    assert b.read(0x1000fde0+36)==7 and b.read(0x1000fde0+37)==0x39
    assert len(writes)==25
    b.tap(230,88);b.tap(220,136);b.capture('Overwrite');b.tap(52,136)
    b.tap(220,115);b.capture('Delete');b.tap(52,136)
    b.tap(220,148);b.capture('Clear');b.tap(52,136)
    b.tap(290,14)
    return bytes(b.u.mem_read(0x8008000,0x4000))
def protocol(ref,sector=None):
 b=LCD(ref,1,sector)
 b.scene(0);b.touch(0,0,2);b.capture('LocalHome');b.drawer();b.capture('LocalDrawer')
 b.call(0x804f844,b.get(0x20000c88,4),230,0);b.settle(2);b.capture('LocalBottom')
 b.call(0x804f844,b.get(0x20000c88,4),0,0);b.settle(2)
 b.tap(70,40);b.settle(6);b.capture('Menu')
 a=b.read(0x1000fa40 if ref else 0x1000fae0,4)
 assert a
 x,y,_,_=unpack_from('<hhhh',b.u.mem_read(a+20,8))
 b.call(0x804f808,b.get(0x20000cd4,4),x-128,0);b.settle(6);b.capture('Card')
 x,y,_,_=unpack_from('<hhhh',b.u.mem_read(a+20,8))
 b.tap(x+30,y+30);b.capture('TTL')
 if not ref:
    writes=flash(b)
    b.tap(225,138);b.capture('DirectEV')
    b.tap(225,138);assert len(writes)==12
    b.tap(21,13);assert b.read(0x1000fcda)==0
    return bytes(b.u.mem_read(0x8008000,0x4000))
def reload(sector):
 b=LCD(False,2,sector)
 b.init()
 syms=json.loads((OUT/'symbols.json').read_text())
 def call(name,*args):return b.call(syms[name],*args,raw=True)
 assert call('ttl_get')==3 and call('preset_fields',0)==7
 b.u.mem_write(0x20000afc,b'\x01'*5)
 b.u.mem_write(0x1000ffa0,bytes([1,70])*12)
 b.drawer();b.tap(67,38);b.capture('Lamp')
 assert b.read(0x1000fcda)==2
 b.tap(77,25);b.tap(172,151)
 b.u.mem_write(0x20001100,pack('<I',300));b.poll(0);b.capture('Brightness')
 b.drag(39,72,78,72)
 b.capture('LevelValue')
 pct=call('lamps_pct',1)
 assert 10<pct<=100,pct
 b.tap(45,15);flash(b);b.tap(293,149)
 assert not call('preset_save',1,4)
 b.u.mem_write(0x1000ff21,b'\x39')
 call('lamps_change',1,12)
 call('lamps_toggle',1)
 assert not call('preset_apply',1)
 assert call('lamps_pct',1)==pct and call('lamps_mask')&2 and b.read(0x1000ff21)==57
 print('PASS cold boot P1/TTL, P2 lamp-only restore',pct)
def compare():
 for name in 'Gr Drawer Preset Save Fields Scroll Wheel SwipeOut Reopen Back LocalHome LocalDrawer LocalBottom Menu Card TTL'.split():
    a,b=[Image.open(OUT/f/(name+'.png')).convert('RGB')for f in ('reference','R')]
    d=ImageChops.difference(a,b)
    print('RGB diff',name,d.getbbox(),sum(any(p) for p in d.get_flattened_data()))
if __name__=='__main__':
 nav(True);gc.collect()
 sector=nav(False);gc.collect()
 protocol(True);gc.collect()
 sector=protocol(False,sector);gc.collect()
 compare()
 reload(sector)
