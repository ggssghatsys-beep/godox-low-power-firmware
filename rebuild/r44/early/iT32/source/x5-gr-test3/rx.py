from lcd import *
R=UC_ARM_REG_R0
PC=UC_ARM_REG_PC
LR=UC_ARM_REG_LR
def r(u,p):return u.mem_read(p,1)[0]
def w(u,p,v):u.mem_write(p,bytes([v]))
def receiver(packet,other):
 b=LCD(True);u=b.u
 b.scene(0)
 for a,v in [(0x20000af9,0),(0x20000828,4),(0x20000b2c,8),(0x2000082a,10),(0x20000843,1),(0x1000fa4c,1),(0x200000a4,4),(0x20000b87,2),(0x1000ff48,117)]:
    w(u,a,v)
 b.scene(2);b.capture('Before')
 q=[]
 def stub(cpu,pc,*_):
    if pc==0x803e3f8:cpu.reg_write(R,q.pop(0))
    cpu.reg_write(PC,cpu.reg_read(LR))
 for a in [0x803e508,0x803e484,0x803e3f8,0x8018824,0x8036c28,0x803e3c4,0x8018874,0x802a1d4,0x803d982]:
    u.hook_add(UC_HOOK_CODE,stub,begin=a,end=a)
 u.ctl_remove_cache(0x08000000,0x08120000)
 def feed(pkt):
    q[:]=pkt
    b.call(0x8022e94)
    assert not q
 def render(title):
    b.settle(2);b.capture(title)
    assert r(u,0x20000b2c)==8
    print(title,'mode/local/display/meter',r(u,0x20000af9)&3,r(u,0x20000b2c),r(u,0x1000fa29),r(u,0x1000ff48))
 feed(bytes.fromhex('a90be6b2'));render('OtherGroup')
 assert not r(u,0x1000fa28)
 w(u,0x20000af9,1);w(u,0x1000ff20,50)
 for pkt in packet:feed(pkt)
 render('Match')
 assert r(u,0x1000fa28)==1 and r(u,0x1000fa29)==238 and not r(u,0x20000af9)&3
 assert r(u,0x1000ff48)==117 and r(u,0x20000b87)==2
 for pkt in other:feed(pkt)
 render('SlowMatch')
 assert r(u,0x1000fa29)==(18-2*(other[-1][-1]-160))%256
 w(u,0x20000829,21);render('Restored');assert not r(u,0x1000fa28)
 w(u,0x20000af9,0)
 for pkt in packet:feed(pkt)
 b.settle(2);assert r(u,0x1000fa28)
 w(u,0x20000b2c,6);b.settle(2);assert not r(u,0x1000fa28)
 w(u,0x20000b2c,8)
 for pkt in packet:feed(pkt)
 b.settle(2);assert r(u,0x1000fa28)
 feed(bytes.fromhex('a90ab101'));b.settle(2);assert not r(u,0x1000fa28)
 w(u,0x1000fa4c,0)
 for pkt in packet:feed(pkt)
 b.settle(2);assert not r(u,0x1000fa28)
 print('PASS RX real A9 dispatch, mode repair, local FEC and meter unchanged, Auto only')

if __name__=='__main__':
 receiver([bytes.fromhex(x) for x in ['a90ab100','a90ae6b2']],[bytes.fromhex(x) for x in ['a90ab100','a90ae6b0']])
