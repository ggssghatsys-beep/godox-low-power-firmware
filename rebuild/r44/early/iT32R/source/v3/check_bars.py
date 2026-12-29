"""Compare a single pass through native iT32 and iT32R LVGL input handlers.
Run from it32r-port with python -B v3/check_bars.py [--v2]."""
from pathlib import Path
import gc
import sys
from PIL import Image, ImageChops
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v3.replay as rp

if '--v2' in sys.argv or not Path(rp.new).exists():
    rp.new=Path('engineering/v2/iT32R_V1.02.bin')
print('R input',rp.new)
POWER=0x1000ff20
EXT=0x1000ffa0
ZOOM=0x1000fd80


def run(ref):
    b=rp.LCD(ref)
    result={}
    def snap(name):
        b.capture('Bars'+name)
    def values():
        return (bytes(b.u.mem_read(POWER,17))+
                bytes(b.u.mem_read(EXT,24))[1::2]+bytes(b.u.mem_read(ZOOM,16)))
    def drag(name,y,src=135,dst=204):
        before=values()
        snap(name+'Start')
        for i in range(7):
            b.touch(src+(dst-src)*i//6,y,1)
        snap(name+'Down')
        b.touch(dst,y,2)
        b.settle(5)
        snap(name+'End')
        after=values()
        diff=[(i,x,z) for i,(x,z) in enumerate(zip(before,after)) if x!=z]
        print('delta',name,diff,'slots',b.get(0x20000b17),b.get(0x20000b18),
              'mode',b.get(0x20000af9),'managed',hex(b.read(ZOOM+32,2)))
        result[name]=diff
    def prepare(role):
        b.set(0x20000828,role)
        b.set(0x20000af9,1)
        b.set(0x20000115,0)
        b.set(0x2000010b,0)
        b.u.mem_write(POWER,bytes([50 if role==3 else 0])*17)
        b.u.mem_write(EXT,bytes([1,50])*12)
        for i in range(5):
            b.set(0x20000afa+i,1)
            b.u.mem_write(0x1000ffc0+i*6,b'\x01')
    prepare(0)
    b.scene(0)
    b.touch(0,0,2)
    drag('Local',105,195,126)
    prepare(3)
    b.scene(1)
    b.touch(0,0,2)
    rows=b.rows()
    print('rows',len(rows))
    drag('A',136,195,126)
    b.drag(316,70,40,70)
    assert b.read(ZOOM+35)==1
    drag('Zoom',136,110,221)
    b.drag(4,70,300,70)
    assert b.read(ZOOM+35)==0
    b.call(0x080486f4,b.group,0)
    b.call(0x0804842c,rows[-1])
    b.settle(5)
    target=rp.unpack_from('<4h',b.u.mem_read(rows[-1]+20,8))
    print('Last row',target)
    drag('Extra',(target[1]+target[3])//2)
    prepare(4)
    b.scene(2)
    b.touch(0,0,2)
    drag('RX',136,195,126)
    return result


if __name__=='__main__':
    left=run(True)
    gc.collect()
    right=run(False)
    for name in left:
        print(name,'reference',left[name],'R',right[name])
        for suffix in ('Start','Down','End'):
            a,b=(Image.open(rp.OUT/dir_name/('Bars'+name+suffix+'.png')).convert('RGB')
                 for dir_name in ('reference','R'))
            d=ImageChops.difference(a,b)
            rgb=d.tobytes()
            print(suffix,d.getbbox(),sum(rgb[i:i+3]!=bytes(3) for i in range(0,len(rgb),3)))
    expected={'Local':[(0,0,45)],'A':[(1,0,45)],'Zoom':[(29,0,8)],
              'Extra':[(28,50,5)],'RX':[(1,0,45)]}
    assert left==right==expected,(left,right)
