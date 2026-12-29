from lcd import *
import json
S=json.loads(Path('symbols.json').read_text())
def boot():
 b=LCD(True);u=b.u
 frames=[]
 def stub(cpu,pc,*_):
    if pc==0x803e484:frames.append(cpu.reg_read(UC_ARM_REG_R0)&255)
    cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
 for a in [0x803e484,0x8022454,0x803e508,0x803d982,0x8036c28,0x8022430]:
    u.hook_add(UC_HOOK_CODE,stub,begin=a,end=a)
 u.ctl_remove_cache(0x08000000,0x08120000)
 b.init()
 b.set(0x1000fa56,1)
 b.call(S['service'])
 frames.clear()
 return b,frames
def swipe(b,name,x,step,y=136):
 for j in range(7):b.touch(x+step*j,y,1)
 b.capture(name+'Down')
 b.touch(x+step*6,y,2)
 b.settle(2);b.capture(name)
 print('raw',b.read(0x20000b27),'M',b.read(0x1000ff21),'queue',b.u.mem_read(0x1000fa04,32).hex())
if __name__=='__main__':
 b,frames=boot()
 print('map',b.u.mem_read(0x200000de,19).hex())
 swipe(b,'Fast',118,15)
 b.settle(4); print('wire',bytes(frames).hex());frames.clear()
 swipe(b,'Slow',206,-6)
 b.settle(4); print('wire',bytes(frames).hex())
