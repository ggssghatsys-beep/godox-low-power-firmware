from v3.replay import LCD
from v3.chord.check import GPIO, SCAN, OVERLAY, LOCK, pack
b=LCD()
b.u.mem_write(GPIO,pack('<I',0x6002))
b.init();b.drawer();b.tap(82,121)
def frame(name):
 dp=b.call(0x08042f54)
 b.call(0x0804e398,b.read(dp+16,4))
 timer=b.read(dp+4,4)
 b.call(b.read(timer+8,4)&~1,timer,raw=True)
 print(name,b.read(LOCK),hex(b.read(OVERLAY,4)),b.read(0x1000fb21),b.read(0x1000fb2a),b.read(0x1000fb20))
 return bytes(b.frame)
def chord():
 timer=b.read(b.read(b.encoder,4)+20,4)
 for gpio in [0x2000]*4+[0x2002,0x6002]:
  b.u.mem_write(GPIO,pack('<I',gpio));b.call(SCAN,raw=True)
  b.call(0x08053410,20);b.call(0x08049588,timer)
 b.settle(2)
assert b.read(0x1000fb21)==1, 'preset is not active'
initial=frame('open')
chord();locked=frame('lock')
assert b.read(LOCK)==1 and b.read(OVERLAY,4)
b.tap(240,77)
frame('tap while locked')
assert b.read(0x1000fb2a)==0
chord();unlocked=frame('unlock')
print('lock changed',initial!=locked,'unlock restored',unlocked==initial)
assert b.read(LOCK)==0 and not b.read(OVERLAY,4)
assert b.read(0x1000fb21)==1 and initial==unlocked
assert initial!=locked,'lock overlay below page'
