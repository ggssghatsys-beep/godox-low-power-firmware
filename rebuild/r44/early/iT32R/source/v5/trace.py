from v3 import replay as rp
from v3 import check as base
from pathlib import Path
from struct import unpack_from
import sys
def panel(b):

 obj=b.get(0x20001854+0xd4,4)
 grid=b.read(obj+4,4) if obj else 0
 def y(o):return unpack_from('<h',b.u.mem_read(o+22,2))[0] if o else -999
 return y(grid),y(obj)-y(grid),b.get(0x20000db4)
def boot(ver,scene=1):
 rp.OUT=Path('engineering/v5')/ver
 rp.new=Path('engineering')/ver/'iT32R_V1.02.bin'
 b=rp.LCD(ver=='ref')
 if scene==1:b.init()
 else:b.scene(scene);b.touch(0,0,2)
 if ver!='ref':base.flash(b)
 return b
def drag(b):
 for y in (3,10,18,32,55,80,112,150,155,155):
    b.touch(150,y,1)
    b.call(0x8034a08,0)
    assert panel(b)[1]==10
    print('pull',y,panel(b))
    if y in [55,150]:b.capture('Hold'+str(y))
 b.touch(150,155,2)
 print('up',panel(b))
 b.settle(4);print('end',panel(b));b.capture('End')
if __name__=='__main__':
 for ver in sys.argv[1:]:drag(boot(ver))
