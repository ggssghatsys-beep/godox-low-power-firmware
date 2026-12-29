"""Read the scene's native RGB565 pixels and measure the rendered labels."""
import argparse
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "space50-impl"))
from resources import App
from test_integration import Machine, CTX, AREA, CLIP, DRIVER
sys.path.insert(0, str(HERE.parent / "model-light-fw"))
from simulate import Rig as Sender
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_R0

WIDTH, HEIGHT = 320, 172
FB = 0x21000000

def symbols(elf):
    raw = elf.read_bytes()
    table, = struct.unpack_from("<I", raw, 32)
    stride, count = struct.unpack_from("<HH", raw, 46)
    sections = [struct.unpack_from("<10I", raw, table+i*stride) for i in range(count)]
    result = {}
    for sec in sections:
        if sec[1] != 2:
            continue
        names = sections[sec[6]][4]
        for at in range(sec[4], sec[4]+sec[5], sec[9]):
            n, v = struct.unpack_from("<II", raw, at)
            key = raw[names+n:raw.index(0, names+n)].decode()
            result[key] = v
    return result

def png(path, raw):
    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload +
                struct.pack(">I", zlib.crc32(kind + payload)))
    rows = bytearray()
    for y in range(HEIGHT):
        rows.append(0)
        for (px,) in struct.iter_unpack("<H", raw[y*WIDTH*2:(y+1)*WIDTH*2]):
            rows.extend(((px>>11)*255//31, ((px>>5)&63)*255//63, (px&31)*255//31))
    path.write_bytes(bytes.fromhex("89504e470d0a1a0a") +
                     chunk(b"IHDR", struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))

def run(firmware, elf, outdir):
    fn = symbols(elf)
    app = App(firmware)
    machine = Machine(app)
    # TLSF and the display are already initialized by Machine. Recreate only
    # the UTF-8 dispatch table from the reset handler's initialized-data record.
    machine.u.mem_map(0x22000000, 0x2000)
    machine.call(0x0800c1c4,0x0809be60,0x22000000,0x11a8)
    machine.write(0x20001164, machine.read(0x22001164,32))
    # LVGL on the device gains its scan buffer from the display driver. Give
    # this larger off-screen test surface a separate emulated memory region.
    machine.u.mem_map(FB, 0x20000)
    machine.put(CTX, FB, AREA, CLIP)
    machine.call(0x08042d94,DRIVER)  # firmware's lv_disp_drv_init, including native antialias settings
    machine.write(DRIVER, struct.pack("<hh", WIDTH, HEIGHT))
    machine.rect(AREA, 0, 0, WIDTH-1, HEIGHT-1)
    machine.write(0x200000c9, b"\x01")  # fixture has the local M slot
    machine.write(0x20000afa, bytes([1,1,1,1,3]))  # enable M/A/B/C
    for group in range(12):
        machine.write(0x1000ffa0+2*group, bytes([1 if group in (0,3,8,11) else 3]))
    machine.write(0x20000ae9, b"\x04")
    sender=Sender(firmware.parent)
    sender.put(0x1000ffa0+2*11,1) # a numeric group in the second column on page two
    sender.tap(80,22)
    sender.tap(180,22)
    sender.tap(198,150)
    for group, target in ((1,37), (2,62), (3,80), (5,55), (8,100)):
        col,row=divmod(group,5)
        x=160*col+25+((target-10)*91+89)//90
        sender.tap(x,46+28*row)
        assert sender.call('strength',1<<group)==target
    sender.tap(239,16)
    for group,target in ((13,64),(16,100)):
        col,row=divmod(group-10,5)
        sender.tap(160*col+25+((target-10)*91+89)//90,46+28*row)
        assert sender.call('strength',1<<group)==target
    sender.tap(20,15)
    sender.tap(132,149)
    sender.drain(20)
    sender.tap(40,150)  # flash-time Inter stays enabled
    machine.write(0x20000af1,sender.read(0x20000af1,1))
    machine.write(0x1000fc90, sender.read(0x1000fc90,128))

    def capture(filename):
        machine.write(0x1000fc90, sender.read(0x1000fc90,128))
        machine.write(FB, bytes(WIDTH*HEIGHT*2))
        for y in range(0, HEIGHT, 16):
            machine.rect(CLIP, 0, y, WIDTH-1, min(y+15, HEIGHT-1))
            machine.call(fn["draw_model"], CTX)
        raw = machine.read(FB, WIDTH*HEIGHT*2)
        assert len(set(struct.iter_unpack("<H",raw))) >= 4
        png(outdir / filename, raw)
        return raw

    home = capture("快捷页.png")
    # Middle of each solid white dot, and glyph colors in the cell interior.
    def pix(x,y):
        return struct.unpack_from("<H",home,(y*WIDTH+x)*2)[0]
    for idx,color in ((1,0xfd20),(2,0xffff),(3,0xfd20),(4,0x8410)):
        x = 2 + 52*idx
        assert (pix(x+43,10)==0xffff)==(idx!=4), (idx,hex(pix(x+43,10)))
        assert any(pix(xx,yy)==color for yy in range(16,38) for xx in range(x+6,x+43))
    def ink(frame,box,optical=False):
        x1,y1,x2,y2=box
        cutoff=8
        if optical:
            peak=max(struct.unpack_from("<H",frame,2*(y*WIDTH+x))[0]>>11
                     for y in range(y1,y2+1) for x in range(x1,x2+1))
            cutoff=3+round((peak-3)/4)  # 25% of actual contrast above the RGB565 tile
        pts=[(x,y) for y in range(y1,y2+1) for x in range(x1,x2+1)
             if struct.unpack_from("<H",frame,2*(y*WIDTH+x))[0]>>11 >= cutoff]
        assert pts,box
        xs,ys=zip(*pts)
        return min(xs),min(ys),max(xs),max(ys)

    def footer_text(frame):
        return [ink(frame,(l,136,r,165)) for l,r in ((6,83),(94,171),(182,259))]

    for id,x,width in ((18,2,86),(19,90,86),(20,178,86),(21,266,52)):
        for y in (132,169):
            for xx in (x,x+width-1):
                assert sender.call("key_at",xx,y)==id
            assert sender.call("key_at",x+width,y)==255
        assert pix(x,150)!=0 and pix(x+width-1,150)!=0
        assert pix(x-1,150)==pix(x+width,150)==0
    print("Footer button pixels and hit areas match: 86, 86, 86, 52 wide; all 38 high.")

    footer=footer_text(home)
    print("RGB565 footer ink boxes [闪灭, 同步, 亮度]:",footer)
    assert max(b[1] for b in footer)-min(b[1] for b in footer)<=1,footer
    assert max(b[3] for b in footer)-min(b[3] for b in footer)<=1,footer
    for (l,t,r,b),center2 in zip(footer,(89,265,441)):
        assert abs(l+r-center2)<=2 and 16<=b-t+1<=19,(l,t,r,b)

    # Compare against the resident LINK painter. Only LVGL's initial event
    # dispatch and default display lookup are replaced by the test fixture.
    from test_integration import DISPLAY
    def ret(value):
        def f(u,pc,n,data):
            u.reg_write(UC_ARM_REG_R0,value)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        return f
    handlers=[machine.u.hook_add(UC_HOOK_CODE,ret(v),begin=a,end=a)
              for a,v in ((0x080478e0,1),(0x08042f54,DISPLAY))]
    layer=0x20002c00
    machine.put(DISPLAY+32,layer)
    machine.write(0x20000be3,b"\x01")
    machine.write(0x1000fda3,b"\x03")
    machine.write(FB,bytes(WIDTH*HEIGHT*2))
    for y in range(0,130,16):
        machine.rect(CLIP,0,y,319,min(y+15,129))
        machine.call(0x080a4538,layer,25,CTX)
    donor=machine.read(FB,WIDTH*HEIGHT*2)
    for h in handlers: machine.u.hook_del(h)
    machine.write(0x1000fda3,b"\x00")
    machine.write(0x20000be3,b"\x0b")
    grid=[]
    for i in range(18):
        x,y=2+52*(i%6),4+42*(i//6)
        roi=(x+4,y+10,x+46,y+34)
        l,t,r,b=ink(home,roi)
        assert abs(l+r-(2*x+49))<=2,(i,l,r)
        if i<17:
            dl,dt,dr,db=ink(donor,roi)
            assert (dt,db)==(t,b),(i,(dt,db),(t,b))
        grid.append((t-y,b-y))
    assert max(t for t,b in grid)-min(t for t,b in grid)<=1,grid
    assert max(b for t,b in grid)-min(b for t,b in grid)<=1,grid
    assert len(set(grid))==1,grid
    print("M–9 vs live LINK rows and ALL, first/last ink row:", sorted(set(grid)))

    lang=0x2000152c+machine.read(0x200000d8,1)[0]
    machine.write(lang,b"\x01")
    en=footer_text(capture("快捷页-英文.png"))
    for (l,t,r,b),(left,right) in zip(en,((2,87),(90,175),(178,263))):
        assert l>left+2 and r<right-2 and 135<t<b<165,(l,t,r,b)
    print("English footer ink boxes [Inter, Sync, Level]:",en)
    machine.write(lang,b"\x00")

    sender.tap(198,150)
    levels=capture("亮度页.png")
    assert struct.unpack_from("<4H",levels,2*(15*WIDTH+158))[0:4] in (
        (0x18c3,0,0,0xffff),(0x18c3,0,0,0x18c3))
    # At 100%, keep a visible gap between the last lit thumb and the text.
    l,t,r,b=ink(levels,(279,118,319,141))
    _,_,thumb_right,_=ink(levels,(266,122,278,137))
    assert l-thumb_right-1>=2 and r<317 and (t,b)==(124,135),(thumb_right,l,t,r,b)
    sender.tap(239,16)
    levels2=capture("亮度页2.png")
    for frame,count,with_values in ((levels,10,{0,1,2,3,5,8}),(levels2,7,{3,6})):
        for i in range(count):
            x,y=160*(i//5),32+28*(i%5)
            left,t,right,b=ink(frame,(x+3,y+4,x+21,y+23),True)
            assert abs(left+right-2*(x+12))<=1,(i,left,right,x+12)
            assert (t-y,b-y)==(8,19),(i,t-y,b-y)
            _,nt,nr,nb=ink(frame,(x+119,y+4,x+158,y+23),True)
            assert (nt-y,nb-y)==((8,19) if i in with_values else (14,14)),(i,nt-y,nb-y)
            assert nr==x+155,(i,nr-x)
            rail=[pos for pos in range(20,119)
                  if struct.unpack_from("<H",frame,2*((y+13)*WIDTH+x+pos))[0]!=0x18c3]
            assert rail==list(range(25,117)),(i,rail)
    print("17 groups across both screens. Ink centered on x=12/172 within half a pixel; vertically centered in each 28px row.")
    print("Five row pairs on M–2 share text top/bottom and track centers at y=45,73,101,129,157.")
    sender.tap(239,16)
    sender.touch(45,100,1)
    sender.touch(78,100,1)
    held=capture("B组拖动中.png")
    yellow=struct.pack("<H",0xfd20)
    for x1,x2 in ((4,21),(120,155)):
        assert any(held[2*(y*WIDTH+x):2*(y*WIDTH+x)+2]==yellow
                   for y in range(91,111) for x in range(x1,x2+1))
    print("Native 320×172 capture: B white before the drag, B and 62% yellow with the finger held.")

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware",type=Path)
    parser.add_argument("elf",type=Path)
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    args.directory.mkdir(exist_ok=True,parents=True)
    run(args.firmware,args.elf,args.directory)
