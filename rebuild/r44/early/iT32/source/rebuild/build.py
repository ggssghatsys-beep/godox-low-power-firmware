"""从校验过的上一版本重建版本组件。无需目标 BIN 或历史差分。"""
from hashlib import md5,sha256
from pathlib import Path
import argparse,runpy
if __package__:
    from . import components as c,fonts
else:
    import components as c,fonts

# build_stable、X3Pro 同步版、75ceac8、6124f1a、2d43a1f 和 986298c。
PINS={
    'manual':('f9e9f04920107abead20fd343dc4502dc7e9e9dfc2538352d1917029c4eff5c6','522b8860173d9a3e95e60f51e58c9a8d926ab5866d04b34ac3713dbcc2bcfa75'),
    'duplex':('5224dc87280c61d3552e1e2ce20cbc498bfaea83e9aaf84a3208d46da1aa2185','456f575da4cce237d9fcc31ff252b1f55c1ab1673a050c1ae4b1391f512737f5'),
    'role':('7bd2c7701641bbb476f81fefca4ecd91a86c9acf7c91870160d08225a25904e1','fe35016c8113d16d22de3031a6425e59f43092820e5c9f66aad41a3ef0583be0')
}
# 封装和地址沿用 preset-page/layers/it32-preset-page/build.py 与 halfshutter-wake/audit.py。
BASE,END,SEAL=0x800c000,0xa0000,0xe1000
UNITS=('nikon','fuji','om','canon3','sony','leica','canon6')

def main_segments(stage):
    yield from c.assemble(stage).items()
    if stage=='duplex':
        storage,syms=c.store()
        yield from storage.items()
        for parts,_ in (c.protocol(syms),c.power(),c.wake()):
            yield from parts.items()
        yield from fonts.fonts()
    if stage=='role':
        # 缩小图标字库，复用其原有空间。字码表的两个对齐字节保持父版值。
        small=fonts.face(fonts.PAGE,icons=True)
        gap=28+24+20+3*2
        yield fonts.PAGE,small[:gap]
        yield fonts.PAGE+gap+2,small[gap+2:]
        cursor=fonts.PAGE+len(small)
        block=[*c.home()[0].items(),*c.menu()[0].items()]
        # 中间的刷新入口由 role.S 负责，保留该入口，清空其余已释放的字形。
        for addr,code in sorted(block):
            if addr<cursor:raise ValueError('菜单与字库重叠')
            yield cursor,b'\xff'*(addr-cursor)
            yield addr,code
            cursor=addr+len(code)
        for lo,hi in ((cursor,0x8091320),(0x8091338,fonts.LIMIT)):
            yield lo,b'\xff'*(hi-lo)

def transform(stage,src):
    initial,final=PINS[stage]
    if sha256(src).hexdigest()!=initial:raise ValueError(stage+' 输入不符')
    image=bytearray(src)
    used=bytearray(SEAL)
    def put(at,data,start,limit):
        stop=at+len(data)
        if not start<=at<stop<=limit or any(used[at:stop]):
            raise ValueError(f'{stage} 超界或重叠 {at:#x}..{stop:#x}')
        used[at:stop]=b'\1'*len(data)
        image[at:stop]=data
    for addr,data in main_segments(stage):
        put(addr-BASE,data,0,END)
    if stage=='role':
        cfg=runpy.run_path(str(c.S/'halfshutter-wake/audit.py'))
        slots=cfg['SLOTS']
        if slots[0]!=END or len(slots)!=len(UNITS)+1:raise ValueError('底座布局不符')
        for unit,start,stop in zip(UNITS,slots,slots[1:]):
            for pc,data in c.assemble('role_'+unit,'cortex-m0').items():
                put(start+pc-cfg['X5_BASE'],data,start,stop)
    image[SEAL:SEAL+16]=md5(image[:SEAL]).digest()
    digest=sha256(image).hexdigest()
    if digest!=final:raise ValueError(f'{stage} 发行校验不符 {digest}')
    print(stage,digest,flush=True)
    return bytes(image)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=PINS)
    parser.add_argument('src',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    result=transform(args.stage,args.src.read_bytes())
    with args.out.open('xb') as f:f.write(result)
