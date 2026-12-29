"""Execute OEM Thumb. Run from the workspace with PYTHONPATH=work/toolchain and python3 -B."""
from pathlib import Path
import sys
from hashlib import sha256
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R4
work = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(work / 'model-light-rf'))
from probe import IMAGES, Rig, REGS, UC_ARM_REG_PC

IMAGES.update(
    stock=('multi-iteration/stock.bin', 0x0800c000, '34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'),
    r2=('dec-ui/r2/iT32_V1.18.bin', 0x0800c000, 'caa293f1f6d3d5d31ec0b2c558219a9dc89a0bb158533873834d50a66ca2936e'),
    ad=('model-light-integration/AD200ProII_V1.05.bin', 0x0800c000, '30783860ede87b4bd30678cf820a8f2f6e0d8bc505344d42de1d3561c69f400b'))

def run(kind):
    r = Rig(kind)
    u = r.u
    u.mem_map(0x40000000, 0x30000)
    spi = []
    r.stub(0x0803e484, lambda: spi.append(u.reg_read(REGS[0]) & 255))
    for addr in [0x0803e508, 0x08036c28]:
        r.stub(addr, lambda: None)
    def frames():
        assert len(spi) % 7 == 0
        result = []
        for i in range(0, len(spi), 7):
            assert spi[i] == 0x7f and spi[i+5:i+7] == [0x35,0x3b], spi
            result.append(bytes(spi[i+1:i+5]))
        spi.clear()
        return result

    # Execute native popup object comparison and update, skipping LVGL event decoding and refresh.
    r.put(0x200000c9, 1)
    r.put(0x200000cf, 3)
    r.put(0x20000828, 3)
    r.put(0x20000af9, 2)
    r.put(0x20000be3, 1)
    power = int.from_bytes(u.mem_read(0x080273c4,4),'little')
    r.put(power, 40)
    r.put(0x20000ae0, 7)
    r.put(0x20000ae2, 12)
    def toggle(i):
        widget = 0x20010000 + 4*i
        u.mem_write(0x200019e8 + 0x18c + 4*i,widget.to_bytes(4,'little'))
        u.reg_write(UC_ARM_REG_R4,widget)
        u.emu_start(0x0802eb3d,0x0802eb9e,count=48)
        assert u.reg_read(UC_ARM_REG_PC) == 0x0802eb9e
    for i in range(4):
        toggle(i)
        assert r.byte(0x200009fa) == (1 << (i+1))-1
    toggle(2)
    assert r.byte(0x200009fa) == 11 and list(u.mem_read(0x20000b3c,4)) == [1,1,0,1]
    native = [bytes.fromhex(f) for f in ('a950b102','a90abd28','a90bbdff','a90cbd28','a950be07','a950bf0c','a950b300')]
    for label in ('M+A+C','A+C','A+C with high mask bits'):
        if label == 'A+C':
            toggle(0)
        elif label.endswith('bits'):
            r.put(0x200009fa, 0xfa)
        r.call(0x08027230)
        seen = frames()
        assert seen == native, seen
        print(kind,label,'mask=%02x' % r.byte(0x200009fa),*[f.hex() for f in seen])
    # Deliberately pass synthetic slot arguments to the unmodified packer, never index a native group array with them.
    for mount in [0,1]:
        r.put(0x200000c9, mount)
        for group in range(16):
            for value in (40,255):
                r.call(0x08022dbc,(group-10+mount)&255,0xbd,value)
                assert frames() == [bytes((0xa9,group,0xbd,value))]
    print(kind,'D E F 0 9 representative BD frame pairs',*[bytes((0xa9,g,0xbd,v)).hex() for g in (13,14,15,0,9) for v in (40,255)],'16 addresses x 2 mounts x 2 values passed')
    r.put(0x200000a5,0x80)
    r.call(0x08022dbc,4,0xbd,40)
    assert frames()==[]
    # Independent receiver instance, native A9 address/command dispatch.
    rx=Rig(kind)
    rxpower=int.from_bytes(rx.u.mem_read(0x08026f54,4),'little')
    for g in range(16):
        rx.put(0x2000082a,g)
        rx.call(0x080268fc,0x50,0xb1,2)
        assert rx.byte(0x20000af9)&3==2
        for cmd,val,address in [(0xbd,40,rxpower),(0xbd,255,rxpower),(0xbe,7,0x20000ae0),(0xbf,12,0x20000ae2)]:
            rx.put(address,3)
            rx.call(0x080268fc,(g+1)%16,cmd,val)
            assert rx.byte(address)==3
            rx.call(0x080268fc,g,cmd,val)
            assert rx.byte(address)==val
    print(kind,'iT32 RX local Multi mode, power/FF, count and rate: all 16 matching/mismatching group addresses passed')
if __name__ == '__main__':
    for kind in ('stock','r2'):
        run(kind)

def x3():
    r=Rig('x')
    r.put(0x200018b0,3)
    # Enter Multi with D/E selected and the unused F-position bit deliberately set.
    r.u.mem_write(0x20001108,bytes((0xb8,7,40,12)))
    r.call(0x0802cb80)
    size=4*r.byte(0x20001d07)
    block=bytes(r.u.mem_read(0x20001aac,size))
    frames=[block[i:i+4] for i in range(0,size,4)]
    one=[bytes.fromhex(f) for f in ('a950b102','a950bf0c','a950be07','a90abdff','a90bbdff','a90cbdff','a90dbd28','a90ebd28')]
    assert frames==one*2,frames
    print('X3Pro-S factory queue mask B8, 2 identical cycles:',*[f.hex() for f in one])

def ad200():
    r=Rig('ad')
    for g in range(16):
        r.put(0x20000018,g)
        r.call(0x08017994,0x50,0xb1,2)
        assert r.byte(0x20000004)&3==2
        for cmd,val,address in [(0xbd,40,0x20000011),(0xbd,255,0x20000011),(0xbe,7,0x20000006),(0xbf,12,0x20000007)]:
            r.put(address,3)
            r.call(0x08017994,(g+1)%16,cmd,val)
            assert r.byte(address)==3
            r.call(0x08017994,g,cmd,val)
            assert r.byte(address)==val
    print('AD200ProII V1.05 receiver dispatcher: B1 Multi, BD power/FF, BE, BF accepted for all 16 configured wire groups, neighboring group ignored')
if __name__ == '__main__':
    x3()
    ad200()
