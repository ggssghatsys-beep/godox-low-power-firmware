import ui.replay as rp
from ui.replay import *
from PIL import Image
import json
OUT=Path('engineering/v3')
old='upstream/iT32/iT32_V1.18.bin'
new=OUT/'iT32R_V1.02.bin'
nativefn,nativeram=rp.fn,rp.ram
class LCD(Board):
 def __init__(self,ref=False,mount=2,sector=None):
    self.ref=ref
    rp.fn,rp.ram=((lambda x:x),)*2 if ref else (nativefn,nativeram)
    super().__init__(old if ref else new,mount,sector)
    self.u.mem_write(0x40020810,pack('<I',0x7002))
    self.u.mem_write(0x40020010,pack('<I',0x200))
    self.dir=OUT/('reference' if ref else 'R')
    self.dir.mkdir(parents=True,exist_ok=True)
    for i in range(13):self.set(0x200000d0+i,i)
    self.set(0x2000152c+self.get(0x200000d8),0)
    self.set(0x20000a23,1)
    self.timer=self.read(self.read(self.get(0x2000104c,4),4)+20,4)
 def init(self):
    self.scene(0);self.scene(1)
    self.set(0x20000828,3)
    self.touch(0,0,2)
 def capture(self,name):
    dp=self.call(0x08042f54)
    self.call(0x0804e398,self.read(dp+16,4))
    timer=self.read(dp+4,4)
    self.call(self.read(timer+8,4)&~1,timer,raw=True)
    Image.frombytes('RGB',(320,172),bytes(self.frame),'raw','BGR;16').save(self.dir/(name+'.png'))
    print(name,'role',self.get(0x20000be3),'drawer',self.get(0x20000db4),'page',self.read(0x1000fda3),'mode',self.read(0x1000fcda) if not self.ref else '-')
 def touch(self,x,y,state):
    self.u.mem_write(rp.ram(0x20001338),pack('<HHB',x,y,state))
    self.call(0x08053410,20);self.call(0x08049588,self.timer)
 def tap(self,x,y):
    self.touch(x,y,1);self.touch(x,y,2);self.settle(4)
 def drag(self,x,y,X,Y):
    for i in range(7):self.touch(x+(X-x)*i//6,y+(Y-y)*i//6,1)
    self.touch(X,Y,2);self.settle(6)
 def dump(self):
    root=self.get(0x20000c8c,4)
    print('root',hex(root))
    for i in range(0x14,0x114,0x20):
        obj=self.get(0x20001854+i,4)
        if obj:print(hex(i),hex(obj),unpack_from('<hhhh',self.u.mem_read(obj+20,8)))
 def drawer(self):
    self.drag(150,3,150,155)
 def bottom(self):
    self.drag(65,150,65,10);self.drag(65,152,65,14)
if __name__=='__main__':
 b=LCD('ref' in sys.argv)
 b.init();b.capture('Gr');b.drawer();b.capture('Drawer');b.dump()
 b.bottom();b.capture('Bottom');b.dump()
