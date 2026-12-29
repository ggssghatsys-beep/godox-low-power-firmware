"""Run on a standalone build or an integrated image supplied as argv[1]."""
from manual_r import *
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
from unicorn.arm_const import *
import zipfile
stock=(ROOT/'stock/iT32R_V1.02.bin').read_bytes()
standalone=build(stock)
if sys.argv[1:]==['--combined']:
    sys.path.insert(0,str(ROOT))
    import receiver
    from hss import hss_r
    integrated=RImage(stock)
    install(integrated)
    receiver.install(integrated)
    hss_r.install(integrated)
    integrated.change(0xe1000,md5(integrated.data[:0xe1000]).digest(),'G3 MD5')
    rom=bytes(integrated.data)
else:
    rom=Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else bytes(standalone.data)
group=struct.unpack_from('<I',rom,0x882c)[0]
assert group in (0x20000b07,0x1000ff20)
assert rom[0xa0000:0xe1000]==stock[0xa0000:0xe1000]
assert len(rom)==len(stock) and rom[0xe1010:]==stock[0xe1010:]
assert md5(rom[:0xe1000]).digest()==rom[0xe1000:0xe1010]
assert rom[0x5664a:0x56b30]==stock[0x5664a:0x56b30]
if len(sys.argv)==1:
    assert rom[0xa0000:0xe1000]==stock[0xa0000:0xe1000]
    assert rom[:0x260]==stock[:0x260]
archive=ROOT.parent/'godox-firmware/Godox_iT32_V1.18.zip'
if archive.exists():
    with zipfile.ZipFile(archive) as f:
        old=f.read('Godox_iT32_V1.18/iT32_V1.18.bin')
    assert sha256(old).hexdigest()=='34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'
    assert stock[TABLE:TABLE+324]==old[0x568c0:0x56a04]
    print('R vs iT32 packed differences',sum(x!=y for x,y in zip(struct.unpack_from('<81H',stock,0x56922),struct.unpack_from('<81H',old,0x56b98))))
def cpu(data):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.mem_map(BASE,0x100000)
    u.mem_write(BASE,data)
    for base in [0x20000000,0x10000000]:u.mem_map(base,0x20000)
    u.reg_write(UC_ARM_REG_SP,0x2001f000)
    return u
m=cpu(rom)
orig=cpu(stock)
def run(u,start,end):
    u.emu_start((BASE+start)|1,BASE+end,count=256)
    assert u.reg_read(UC_ARM_REG_PC)==BASE+end,(hex(start),hex(u.reg_read(UC_ARM_REG_PC)))
def step(u,value,direction,interval):
    for reg,val in [(UC_ARM_REG_R0,direction),(UC_ARM_REG_R1,value),(UC_ARM_REG_R2,interval),(UC_ARM_REG_R3,0x20000942),(UC_ARM_REG_LR,BASE+0x20001)]:
        u.reg_write(reg,val)
    run(u,0x224e4,0x20000)
    assert u.reg_read(UC_ARM_REG_R2)==interval and u.reg_read(UC_ARM_REG_R3)==0x20000942
    return u.reg_read(UC_ARM_REG_R0)
grid=[67,70,73,77,80,83,87,90,93,97,100]
for v in [*range(101),255]:
    for d in (0,1):
        for s in (1,3,10):
            got=step(m,v,d,s)
            if v==255: assert got==(255 if d else 100)
            elif v<70:
                ref=step(orig,v,d,s)
                assert got==ref or (ref==70 and got==v+s and s==10),(v,d,s,got,ref)
            else:
                ref=min(v+s,100) if d else v-s
                if s==3:ref=next((x for x in grid if x>v),100) if d else max(x for x in grid if x<v)
                assert got==ref,(v,d,s,got,ref)
m.mem_write(0x20000afb,b'\x10')
assert step(m,100,0,1)==40
m.mem_write(0x20000afb,b'\x00')
print('step and restricted cap OK')
for v in range(101):
    for start,end,off in [(0x14094,0x14150,0x16),(0x152d2,0x1536a,0x18)]:
        m.mem_write(0x20000e24,b'\xff'*32)
        m.reg_write(UC_ARM_REG_R0,v)
        m.reg_write(UC_ARM_REG_R1,0x20000e24)
        run(m,start,end)
        n=int.from_bytes(m.mem_read(0x20000e24+off,2),'little')
        assert n==1<<((v+9)//10),(v,hex(start),n)
        if off==0x16:assert m.mem_read(0x20000e28,1)[0]==(-v)%10
print('display OK')
reg=lambda name:globals()['UC_ARM_REG_'+name.upper()]
ptr=lambda x:struct.unpack_from('<I',rom,x)[0]
table=ptr(REFS[0])-BASE
for row in range(2):
    new=struct.unpack_from('<101H',rom,table+224*row)
    assert new[20:]==struct.unpack_from('<81H',stock,TABLE+162*row)
    assert min(new)>0 and sorted(new)==list(new)
    print('R row',row,new[0:21],len(set(new[:21])))
    for (i,j,r,t),at in zip(STRIDES,REFS):
        assert ptr(at)==BASE+table
        m.reg_write(reg(r),row)
        run(m,i,i+4)
        run(m,j,j+4)
        assert m.reg_read(reg(r))==row*112
for at in NORMAL:
    dest,source,_=standalone.instruction(at).op_str.split(', ')
    for v in range(101):
        m.reg_write(reg(source),v)
        run(m,at,at+4)
        assert m.reg_read(reg(dest))==100-v
for at,ref in zip(PACKED,[0x2060,0xb9ec,0xcd48,0x12de0,0x15868,0x16274,0x1bd3c]):
    assert ptr(ref)==BASE+0x56922
    for v in range(256):
        m.reg_write(UC_ARM_REG_R0,v)
        run(m,at,at+4)
        assert m.reg_read(UC_ARM_REG_R0)==max(0,80-v)
print('timing and packed bounds OK',sha256(rom).hexdigest())


for v in range(256):
    m.mem_write(0x20000af8,bytes([v]))
    for start,end,r,mask in [(0xaef8,0xaf0c,UC_ARM_REG_R1,255),(0x30440,0x30450,UC_ARM_REG_R0,65535)]:
        m.reg_write(UC_ARM_REG_SP,0x2001f000)
        run(m,start,end)
        assert m.reg_read(r)==(struct.unpack_from('<H',stock,0x56a8e+2*max(80-v,0))[0]&mask)
print('auxiliary lookup OK')
for v in grid[1:]:
    for start,end,d in [(0x11958,0x1196e,0),(0x1198a,0x119a0,0),(0x8a02,0x8e30,1)]:
        m.mem_write(0x20000af8,bytes([v]))
        run(m,start,end)
        assert m.mem_read(0x20000af8,1)[0]==grid[min(grid.index(v)+2*d-1,10)]
    for start in (0x899a,0x89b8,0x8aa8,0x8ac0,0x11902,0x11920,0x11b0a,0x11b2a):
        for d in (0,1):
            for i,val in enumerate([d,v,3,group,0x20007000]):m.reg_write(reg('r'+str(i)),val)
            m.mem_write(0x20007000,b'\x02')
            m.mem_write(group,b'\xff'*6)
            run(m,start,start+8)
            assert m.mem_read(group,6)==bytes([255,255,grid[min(grid.index(v)+2*d-1,10)],255,255,255])
print('local and group writes OK')
for start,end,prev in [(0x1a4ea,0x1a820,0x17),(0x1eb7e,0x1eeb4,0x15)]:
    for third in (0,1):
        limit=30 if third else 100
        for initial in (100,255):
          for pos in range(limit+1):
            for i,val in enumerate([0x20007000,1,pos,group,3,0x20007100,7,70,0xcccccccd]):m.reg_write(reg('r'+str(i)),val)
            m.reg_write(UC_ARM_REG_R12,0xaaaaaaab)
            m.mem_write(0x20007000,bytes([third]))
            m.mem_write(0x20007100+prev,b'\0')
            m.mem_write(group+1,bytes([initial]))
            run(m,start,end)
            expected=round(100-100*pos/limit)
            got=m.mem_read(group+1,1)[0]
            assert got==expected and m.reg_read(UC_ARM_REG_R4)==101-got,(hex(start),third,pos,expected,got,m.reg_read(UC_ARM_REG_R4))
print('two slider handlers OK')
for v in range(256):
    m.reg_write(UC_ARM_REG_R4,0x20007000)
    m.mem_write(0x20007010,bytes([v])*9)
    m.mem_write(0x2000703f,bytes([v]))
    run(m,0x347e8,0x34810)
    run(m,0x3491c,0x34924)
    assert m.mem_read(group,6)==bytes([v])*6 and m.mem_read(0x20000af8,1)[0]==v
    run(m,0x17f12,0x17f1e)
    for n in range(6):
        m.reg_write(UC_ARM_REG_R4,n)
        run(m,0x17b5a,0x17b6c)
    assert m.mem_read(group,6)==bytes([min(100,v)])*6 and m.mem_read(0x20000af8,1)[0]==min(100,v)
print('settings decode and validation OK')

for v in range(101):
    values=bytes((v+i*11)%101 for i in range(6))
    m.mem_write(group,values)
    m.mem_write(0x20000af8,bytes([v]))
    m.reg_write(UC_ARM_REG_R0,0x20007000)
    run(m,0x85d0,0x87ea)
    m.mem_write(group,b'\xff'*6)
    m.mem_write(0x20000af8,b'\xff')
    m.reg_write(UC_ARM_REG_R4,0x20007000)
    run(m,0x34788,0x349a6)
    run(m,0x17f12,0x17f1e)
    for n in range(6):
        m.reg_write(UC_ARM_REG_R4,n)
        run(m,0x17b5a,0x17b6c)
    assert m.mem_read(group,6)==values and m.mem_read(0x20000af8,1)[0]==v
print('settings round trip OK')

for v in range(101):
    for start,end,r in [(0x14156,0x14188,UC_ARM_REG_R8),(0x15370,0x153a0,UC_ARM_REG_R7)]:
        m.mem_write(0x20007000,bytes([v]))
        m.reg_write(r,0x20007000)
        run(m,start,end)
        assert m.reg_read(UC_ARM_REG_R2)==(100-v)//10
        assert m.reg_read(UC_ARM_REG_R3)==(100-v)%10
for at in [0x1a7d2,0x1ee66,0x1adda,0x1ade6,0x1aebe]:
    assert rom[at:at+4]==stock[at:at+4]
print('decimal display and strobe exclusions OK')
