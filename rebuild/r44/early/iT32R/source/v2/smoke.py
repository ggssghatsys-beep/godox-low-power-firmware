"""Short native LVGL and persistence checks on the combined image."""
from ui.replay import *
from PIL import Image
import json
out=Path('engineering/v2')
rom=out/'iT32R_V1.02.bin'
syms=json.loads((out/'symbols.json').read_text())
P=0x1000fc90
page=P+74
def run():
 b=Board(rom,2)
 writes=[]
 def flash(cpu,pc,*args):
    if pc==BASE+0xdd04:
        a,ptr,v=[cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        assert a==2 and 0x800b000<=ptr<0x800b5e0 and b.read(ptr,4)==0xffffffff
        cpu.mem_write(ptr,pack('<I',v));writes.append(ptr)
    cpu.reg_write(UC_ARM_REG_R0,0)
    cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
 for at in (0xdd04,0xddc8,0xdcf0):b.u.hook_add(UC_HOOK_CODE,flash,begin=BASE+at,end=BASE+at)
 b.u.ctl_remove_cache(0x08000000,0x08120000)
 def capture(name):
    dp=b.call(0x08042f54)
    b.call(0x0804e398,b.read(dp+16,4))
    timer=b.read(dp+4,4)
    b.call(b.read(timer+8,4)&~1,timer,raw=True)
    Image.frombytes('RGB',(320,172),bytes(b.frame),'raw','BGR;16').save(out/(name+'.png'))
    print(name,'radio',b.read(0x20000828),'base page',b.read(0x1000fda3),'modal',b.read(page),'mask',hex(b.read(P+4,4)),'writes',len(writes))
    b.heap(name)
 b.scene(0);b.scene(1)
 b.set(0x20000828,3)
 b.u.mem_write(0x20000afc,b'\x01'*5)
 b.u.mem_write(0x1000ffa0,bytes([1,70])*12)
 timer=b.read(b.read(b.get(0x2000104c,4),4)+20,4)
 def touch(x,y,st):
    b.u.mem_write(ram(0x20001338),pack('<HHB',x,y,st))
    b.call(0x08053410,20)
    b.call(0x08049588,timer)
 def drag(x,y,X,Y):
    for i in range(6):touch(x+(X-x)*i//5,y+(Y-y)*i//5,1)
    touch(X,Y,2);b.settle(6)
 def tap(x,y):
    touch(x,y,1);touch(x,y,2);b.settle(3)
 touch(0,0,2)
 drag(150,3,150,155)
 capture('Drawer')
 def pos(ptr):
    a=b.read(ptr,4)
    if a:print(hex(ptr),hex(a),unpack_from('<hhhh',b.u.mem_read(a+20,8)))
 pos(0x2000196c);pos(0x1000ff88)
 drag(65,145,65,60);capture('Scroll');pos(0x2000196c);pos(0x1000ff88)
 tap(70,35)
 capture('Lamps')
 assert b.read(page)==2
 tap(76,20)
 assert b.read(P+4,4)&2
 touch(128,20,1);b.call(0x08053410,530);touch(128,20,1)
 assert b.read(page+5)
 touch(128,20,2)
 assert not b.read(page+5) and b.read(P+4,4)&2
 tap(130,20);tap(154,150);capture('LampsSelected');tap(75,150)
 drag(109,16,69,16)
 capture('Levels')
 assert b.read(P+53)==60
 tap(77,148);capture('Levels2')
 tap(230,151);tap(230,151)
 assert b.read(page)==0
 drag(70,155,70,14)
 capture('Drawer2');pos(0x1000ff88)
 a=b.read(0x1000ff88,4)
 y=unpack_from('<hhhh',b.u.mem_read(a+20,8))[1]
 if y>143:
    drag(70,155,70,14)
    y=unpack_from('<hhhh',b.u.mem_read(a+20,8))[1]
 tap(160,y+82)
 capture('SaveEntry')
 assert b.read(page)==5
 tap(265,150)
 assert b.read(page)==0
 tap(232,y+18)
 capture('Step')
 assert b.read(0x1000fda3)==2
 tap(197,12);capture('TTL')
 assert b.read(page)==1
 tap(230,104);capture('DirectEV')
 assert b.call(syms['ttl_get'],raw=True)==3
 count=len(writes)
 tap(230,104)
 assert len(writes)==count
 tap(160,153);tap(255,61);capture('Preset')
 assert b.read(P+76)==7
 tap(48,62);tap(161,62)
 assert b.read(P+76)==4
 tap(240,107);capture('Saved')
 record=bytes(b.u.mem_read(0x1000fde0,40))
 print('lamp only record',record.hex())
 assert record[36]==4 and record[33]&6==6 and record[39]==165
 b.u.mem_write(P+4,bytes(4))
 b.u.mem_write(0x1000ff21,b'\x36')
 tap(68,106)
 assert b.read(P+4,4)&6==6 and b.read(0x1000ff21)==54
 sector=bytes(b.u.mem_read(0x08008000,0x4000))
 b.summary()
 b=Board(rom,2,sector)
 b.scene(0)
 assert b.read(P+51)==165
 assert b.call(syms['ttl_get'],raw=True)==3 and b.read(P+76)==4 and b.read(P+20)==60
 assert bytes(b.u.mem_read(0x1000fde0,40))==record
 print('PASS fresh Board settings reload, preset flags, isolated apply, no redundant TTL writes')
 b.summary()
if __name__=='__main__':run()
