from ui.replay import *
from PIL import Image
def capture(b,name):
 dp=b.call(0x08042f54)
 scr=b.read(dp+0x10,4)
 b.call(0x0804e398,scr)
 timer=b.read(dp+4,4)
 b.call(b.read(timer+8,4)&~1,timer,raw=True)
 img=Image.frombytes('RGB',(320,172),bytes(b.frame),'raw','BGR;16')
 folder=Path('ui')/('mount'+str(b.mount)) if b.mount!=2 else Path('ui')
 if '--v2' in sys.argv:folder=Path('engineering/v2/legacy')
 folder.mkdir(exist_ok=True)
 img.save(folder/(name+'.png'))
 b.heap(name)
 print('page',b.read(0x1000fda3),'drawer',b.get(0x20000db4),'offset',b.read(0x1000fdb7))
 b.stage=name
 return bytes(b.frame)
def exercise(b):
 b.scene(0);b.scene(1)
 rows=b.check_rows(True)

 timer=b.read(b.read(b.get(0x2000104c,4),4)+20,4)
 def touch(x,y,state):
    b.u.mem_write(ram(0x20001338),pack('<HHB',x,y,state))
    b.call(0x08053410,20)
    b.call(0x08049588,timer)
 def drag(x,y,X,Y):
    for n in range(8):touch(x+(X-x)*n//7,y+(Y-y)*n//7,1)
    touch(X,Y,2)
    b.settle(6)
 def tap(x,y):
    touch(x,y,1);touch(x,y,2);b.settle(4)
 def close_drawer():
    # The first upward swipe scrolls the native card list. Swipe again
    # from its lower edge once the last row is visible.
    for _ in range(3):
        if not b.get(0x20000db4):break
        drag(160,168,160,12)
    assert b.get(0x20000db4)==0
 touch(0,0,2)
 capture(b,'Gr')
 b.poll(-1)
 capture(b,'Group9')
 b.poll(1);b.poll(1)
 assert b.call(0x0804854c,b.group)==rows[1]
 drag(316,70,40,70)
 capture(b,'Zoom')
 assert b.read(0x1000fda3)==1
 drag(85,156,220,156)
 capture(b,'ZoomSet')
 drag(4,70,300,70)
 capture(b,'back')
 assert b.read(0x1000fda3)==0
 drag(150,3,150,155)
 capture(b,'Drawer')
 print('drawer pointers',hex(b.read(0x20000c88,4)),hex(b.read(0x1000ff88,4)))
 assert b.get(0x20000db4)==1
 tap(230,38)
 capture(b,'Link')
 assert b.read(0x1000fda3)==3
 tap(80,22);tap(110,150)
 capture(b,'Tune')
 tap(230,54);tap(235,145)
 adjust=capture(b,'Adjust')
 assert b.read(0x1000fdb7)==172
 drag(145,140,145,66)
 capture(b,'Return')
 drag(150,3,150,161)
 resume=capture(b,'Resume')
 assert resume==adjust and b.read(0x1000fdb7)==172
 drag(145,140,145,66)
 b.scene(0)
 capture(b,'Local')
 drag(150,3,150,155)
 capture(b,'LocalDrawer')
 tap(230,38)
 capture(b,'Step')
 assert b.read(0x1000fda3)==2
 for y,val in [(25,70),(61,80),(108,90),(149,100)]:
    tap(95,y)
    assert b.read(0x1000fda2)==val
 for y,val in [(137,1),(60,0)]:
    tap(210,y)
    assert b.read(0x20000115)==val
 tap(280,15)
 assert b.read(0x1000fda3)==0
 close_drawer()
 b.scene(2)
 capture(b,'RX')
 drag(150,3,150,155)
 capture(b,'RXDrawer')
 tap(230,38)
 capture(b,'RXStep')
 assert b.read(0x1000fda3)==2
 tap(280,15)
 close_drawer()
 tap(32,48)
 capture(b,'RXGroups')
 tap(296,112)
 capture(b,'RX9')
 assert b.read(0x2000082a)==9
 b.summary()
if __name__=='__main__':
 exercise(Board(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2].isnumeric() else 2))
