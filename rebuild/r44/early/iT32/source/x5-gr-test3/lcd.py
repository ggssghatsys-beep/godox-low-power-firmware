"""Native iT32R Gr screen replay. Run python -B ui/replay.py engineering/groups.raw."""
from pathlib import Path
from hashlib import sha256
from struct import unpack_from,pack
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
BASE=0x0800c000
loc=ram=lambda x:x
from unicorn import *
from unicorn.arm_const import *
STOP=0x0811f000
def fn(addr):return BASE+loc(addr-BASE)
class Board:
 def __init__(self,path,mount=2,sector=None):
    rom=Path(path).read_bytes()
    print(path,sha256(rom).hexdigest(),'mount',mount)
    self.u=u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    for addr,size in ((0x08000000,0x120000),(0x20000000,0x40000),(0x10000000,0x10000),(0x40000000,0x40000)):
        u.mem_map(addr,size)
    u.mem_write(BASE,rom)
    if sector is not None:assert len(sector)==0x4000
    u.mem_write(0x08008000,sector if sector is not None else b'\xff'*0x4000)
    u.mem_write(0x40020810,pack('<I',0x4000))
    self.mount=mount
    self.minfree=65536
    self.minlargest=65536
    self.samples=0
    self.stage='initialization'
    self.tightest=''
    self.frame=bytearray(320*172*2)
    self.flushed=0
    def peripheral(cpu,addr,*_):
        if addr==fn(0x08036c88):
            rect=cpu.reg_read(UC_ARM_REG_R1)
            pixels=cpu.reg_read(UC_ARM_REG_R2)
            x,y,X,Y=unpack_from('<hhhh',cpu.mem_read(rect,8))
            assert 0<=x<=X<320 and 0<=y<=Y<172,(x,y,X,Y)
            width=X-x+1
            for row in range(y,Y+1):
                at=(row*320+x)*2
                self.frame[at:at+width*2]=cpu.mem_read(pixels+(row-y)*width*2,width*2)
            self.flushed+=1
            cpu.reg_write(UC_ARM_REG_PC,fn(0x08042f48)|1)
        elif addr==fn(0x0803b7cc):
            raise AssertionError('firmware assert '+hex(cpu.reg_read(UC_ARM_REG_LR)))
        else:
            cpu.reg_write(UC_ARM_REG_R0,0)
            cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    for old in (0x08036c28,0x08036c88,0x0803b7cc):
        u.hook_add(UC_HOOK_CODE,peripheral,begin=fn(old),end=fn(old))
    def invalid(cpu,access,address,size,value,_):
        print('invalid',access,hex(address),size,hex(value))
        return False
    u.hook_add(UC_HOOK_MEM_INVALID,invalid)
    # TLSF free and realloc entry points. Allocation alone cannot lower
    # utilization. Sampling before frees also sees old+new temporary buffers.
    def probe(cpu,addr,*_):
        self.sample()
    if '--peak' in sys.argv:
        for addr in (0x0805365a,0x0805373c):
            u.hook_add(UC_HOOK_CODE,probe,begin=addr,end=addr)
    u.reg_write(UC_ARM_REG_SP,0x2001fbc0)
    u.emu_start(0x0800c191,0x0800c262,count=4_000_000)
    assert u.reg_read(UC_ARM_REG_PC)==0x0800c262
    for addr in (0x08049cd8,0x08050320,0x08050374):self.call(addr)
    self.group=self.get(0x20001058,4)
    self.encoder=self.get(0x20001050,4)
    assert self.group and self.read(self.encoder+0x54,4)==self.group
    self.set(0x200000bc,mount)
    self.call(0x080557bc)
    for addr,v in ((0x200000c9,int(mount!=1)),(0x200000cf,3),(0x200000bd,3),
                   (0x20000be5,1),(0x20000828,0),(0x20000af9,1),(0x20000be3,255)):
        self.set(addr,v)
    u.mem_write(ram(0x2000160c),pack('<I',0x20028000))
    self.heap('init')
 def read(self,addr,n=1):return int.from_bytes(self.u.mem_read(addr,n),'little')
 def get(self,addr,n=1):return self.read(ram(addr),n)
 def set(self,addr,v):self.u.mem_write(ram(addr),bytes([v]))
 def sample(self):
    area=memoryview(self.u.mem_read(0x10000000,65536)).cast('I')
    ptr=0x538
    free=[]
    while ptr<65536:
        val=area[ptr//4+1]
        size=val&~3
        if not size:break
        if val&1:free.append(size)
        ptr+=size+4
    if ptr<=0x538 or ptr>0xfffc:raise ValueError(hex(ptr))
    self.samples+=1
    if sum(free)<self.minfree:
        self.minfree=sum(free)
        self.tightest=self.stage
    self.minlargest=min(self.minlargest,max(free,default=0))
    return free,ptr
 def heap(self,label):
    free,ptr=self.sample()
    print(label,'scene',self.get(0x20000be3),'busy',self.get(0x20000bde),'free',sum(free),'largest',max(free,default=0),'end',hex(ptr),'flush',self.flushed)
 def call(self,addr,*args,raw=False):
    u=self.u
    addr=addr if raw else fn(addr)
    u.reg_write(UC_ARM_REG_SP,0x2001fbc0)
    u.reg_write(UC_ARM_REG_LR,STOP|1)
    for i,v in enumerate(args):u.reg_write(UC_ARM_REG_R0+i,v)
    try:
        u.emu_start(addr|1,STOP,count=30_000_000)
        assert u.reg_read(UC_ARM_REG_PC)==STOP
    except Exception:
        print('call',hex(addr),'pc/lr/sp',*[hex(u.reg_read(x)) for x in (UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_SP)])
        print('regs',*[hex(u.reg_read(UC_ARM_REG_R0+i)) for i in range(13)])
        self.heap('failure')
        raise
    return u.reg_read(UC_ARM_REG_R0)
 def settle(self,n=10):
    for _ in range(n):
        self.call(0x08053410,100)
        self.call(0x08034a08,0)
        self.call(0x0805348c)
 def scene(self,role):
    self.stage='transition to '+str(role)
    self.call(0x0802d59c,role,1)
    self.settle(12)
    self.heap('scene '+str(role))
    assert self.get(0x20000be3)==role and self.get(0x20000bde)==0
 def rows(self):
    root=self.get(0x200019e8,4)
    print('root',hex(root))
    return [self.call(0x0804cbc0,root,i) for i in range(self.call(0x0804cbe6,root))]
 def poll(self,delta):
    timer=self.read(self.read(self.encoder,4)+20,4)
    self.u.mem_write(0x20000094,pack('<i',delta))
    self.call(0x08053410,140)
    self.call(0x08049588,timer)
    self.settle(2)
 def check_rows(self,ring=False):
    rows=self.rows()
    assert len(set(rows))==len(rows)==(16 if self.mount==1 else 17)
    print('rows',len(rows))
    self.stage='encoder'
    if ring:
        self.call(0x0803e128)
        for delta,target in ((0,0),(-1,-1),(-1,-2),(1,-1),(1,0)):
            self.poll(delta)
            assert self.call(0x0804854c,self.group)==rows[target],(delta,target)
        print('encoder wrap PASS')
    return rows
 def summary(self):
    print('heap samples',self.samples,'minimum free',self.minfree,'minimum largest',self.minlargest,'lowest free at',self.tightest)

from PIL import Image
old="iT32_V1.18.bin"
OUT=Path("lcd")
class LCD(Board):
 def __init__(self,ref=False,mount=2,sector=None):
    self.ref=ref
    assert ref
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
    self.u.mem_write(ram(0x20001338),pack('<HHB',x,y,state))
    self.call(0x08053410,20);self.call(0x08049588,self.timer)
 def tap(self,x,y):
    self.touch(x,y,1);self.touch(x,y,2);self.settle(4)
 def drag(self,x,y,X,Y):
    for i in range(7):self.touch(x+(X-x)*i//6,y+(Y-y)*i//6,1)
    self.touch(X,Y,2);self.settle(6)
