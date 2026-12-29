"""Short integrated LCD and recovery test. Use simulated flash and SPI, no hardware."""
from v3 import replay as rp
from v3 import check as base
from pathlib import Path
import json,gc
from PIL import Image,ImageChops
from struct import pack
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC,UC_ARM_REG_LR
rp.OUT=base.OUT=Path('engineering/v4')
rp.new=rp.OUT/'iT32R_V1.02.bin'
S=json.loads((rp.OUT/'symbols.json').read_text())
def check():
 b=rp.LCD();b.init()
 b.u.mem_write(0x40021c10,pack('<I',1))
 b.capture('Gr');writes=base.flash(b)
 b.drag(2,70,280,70);b.capture('Quick')
 assert b.read(0x1000fcda)==4 and len(writes)==13
 b.tap(76,20);b.capture('QuickA')
 assert b.read(0x1000f980,4)==2
 b.tap(27,22);b.capture('QuickMA')
 assert b.read(0x1000f980,4)==3
 for title,file in [('Quick','ref0'),('QuickA','state0'),('QuickMA','state1')]:
    a=Image.open('v4/select/'+file+'.png').convert('RGB')
    z=Image.open(b.dir/(title+'.png')).convert('RGB')
    d=ImageChops.difference(a,z);print('quick diff',title,d.getbbox())
    assert not d.getbbox() or (d.getbbox()[0]>=306 and d.getbbox()[3]<=13)
 sector=bytes(b.u.mem_read(0x8008000,0x4000))
 b.tap(285,113);assert b.read(0x1000fcda)==0
 b.call(S['fourth_service'],raw=True)
 assert len(writes)==25 and not b.call(S['qs_session'],raw=True)
 b.drawer();b.capture('Drawer');b.tap(70,120);b.capture('Preset');b.tap(217,88);b.capture('Save')
 for title in ['Gr','Drawer','Preset','Save']:
    a=Image.open('engineering/v3/reference/'+title+'.png').convert('RGB')
    z=Image.open(b.dir/(title+'.png')).convert('RGB')
    assert not ImageChops.difference(a,z).getbbox(),title
 print('PASS left-edge right swipe, mask, close, journal and four V1.18 reference frames')
 del b;gc.collect()
 c=rp.LCD(False,2,sector);c.init()
 c.u.mem_write(0x20000829,b'\x1f')
 c.call(S['fourth_service'],raw=True);assert not c.call(S['qs_session'],raw=True)
 c.u.mem_write(0x20000829,bytes([c.read(0x1000fc90+12+25)]))
 c.u.mem_write(0x200000a5,b'\x80')
 c.call(S['fourth_service'],raw=True)
 assert c.call(S['qs_session'],raw=True)==1 and c.read(0x1000f980+11)==1
 print('PASS cold reload of pending group restoration, matching wireless identity only')
if __name__=='__main__':
 check()
