from v3.replay import *
def check(mode):
 b=LCD(False)
 def track(cpu,pc,*_):
    r=[cpu.reg_read(UC_ARM_REG_R0+i) for i in range(3)]
    if r[2]==0x20000: print('bar',*[hex(i)for i in r[:2]],hex(cpu.reg_read(UC_ARM_REG_LR)))
 b.u.hook_add(UC_HOOK_CODE,track,begin=0x0804fd50,end=0x0804fd50)
 b.u.ctl_remove_cache(0x08000000,0x08120000)
 for scene,rf,y in [(0,0,105),(1,3,136),(2,4,136)]:
    b.set(0x20000828,rf)
    b.set(0x20000af9,mode)
    b.set(0x20000115,0)
    b.set(0x2000010b,0)
    b.u.mem_write(0x1000ff20,bytes([50])*17)
    b.u.mem_write(0x1000ffa0,bytes([1,50])*12)
    for i in range(5):
        b.set(0x20000afa+i,mode)
        b.set(0x20000b26+i,0)
        b.u.mem_write(0x1000ffc0+i*6,bytes([mode]))
    b.scene(scene);b.touch(0,0,2)
    name=('M' if mode else 'TTL')+['Local','Gr','RX'][scene]
    b.capture(name+'Start')
    print('drag',name)
    for i in range(7):b.touch(195-i*10 if mode else 118+i*15,y,1)
    b.capture(name+'Drag')
    print('release')
    b.touch(135 if mode else 208,y,2);b.settle(5)
    b.capture(name+'End')
    if mode or scene!=2:
        def oranges(suffix):
            img=Image.open(b.dir/(name+suffix+'.png'))
            return img.tobytes().count(bytes([255,157,8]))
        held=oranges('Drag');released=oranges('End')
        print(name,'orange held/after release',held,released)
        assert held>50 and held==released
    if not mode and scene==1:assert b.read(0x20000b29)==248
    print('values',list(b.u.mem_read(0x20000b28,5)),list(b.u.mem_read(0x1000ff20,5)))
if __name__=='__main__':
 for mode in [0,1]:check(mode)
