from v5.meter import *
def shoot(path,m=2,b9=120,e5=153,auto=True,h=0,extra=False,local=0,flag=1):
 u=board(path)
 for a in (0x36be0,0x3e3b0,0x187c4,0x18814,0x2a180,0x3d926,0x3e4ec,0x3e468,0x3e3e4):u.mem_write(0x8000000+a,b'\x70\x47')
 u.hook_add(UC_HOOK_MEM_READ,lambda *_:w(u,0xe000e010,0x10005,4),begin=0xe000e010,end=0xe000e010)
 q=[]

 u.hook_add(UC_HOOK_CODE,lambda u,*_:u.reg_write(R,q.pop(0)),begin=0x803e3e4,end=0x803e3e4)
 for a,v in [(0x828,4),(0x82a,10),(0xb3d,0),(0xbc,m),(0xa23,1),(0x843,flag),(0xb46,1),(0xb89,m),(0xa4,4),(0xb2e,local%256)]:w(u,0x20000000+a,v)
 w(u,0x20000b44,495,2);w(u,0x1000fc00,int(not auto))
 def feed(*p,end=0x8001000):
    q[:]=p;run(u,0x8022f58,end=end)
 for g,k,v in [(80,192,m),(10,177,0),(10,180,None)]+([(10,180,4)] if extra else [])+[(80,179,h),(80,224,{1:16,2:48,3:33,4:80,5:64,7:96}[m]+h),(10,185,b9),(10,229,e5),(80,180,2)]:
    if v!=None:feed(169,g,k,v)
 state=tuple(r(u,a)for a in (0x20000b89,0x1000ff48,0x20000b96,0x20000b37))
 feed(213,25,0,0,end=0x80312b4 if h else 0x80314ce)
 return state,r(u,0x20000b76 if h else 0x20000b5e,2),len(q)
base='engineering/v6/X5/iT32R_V1.02.bin'
if __name__=='__main__':
 for ver in [base,'engineering/v7/X5/iT32R_V1.02.bin']:
    for f in [1,0]:
        print(ver,f,[shoot(ver,3,48,137,local=n,flag=f)[1] for n in (8,0,-8)])
