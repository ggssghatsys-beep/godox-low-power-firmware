"""Replay V100 hotshoe TX and native RF FIFO RX on the five release binaries.

Usage: python verify_wire.py path/to/V100 --vectors vectors.json
Dependency: unicorn 2.x. Mode flags are set in RAM. The release integration
suite also exercises the menu, default flags and their flash-backed setter.
"""
import argparse
from pathlib import Path
from hashlib import sha256
import json
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

BASE = 0x08008000
STATE = 0x1000fe88
STOP = 0x08001000
# Hotshoe parser, OEM property sender, role, slot, parser state, first group,
# brand, numeric mount, OEM delay, RF select/write/read and three I/O helpers.
MODELS = {
    'C': (0x10fdc,0xc0f4,0x2000038c,0x20000553,0x20000420,0x2000126b,0x2000059a,1,0x1cf3c,0x24f18,0x24e90,0x24e1c,0x23fe6,0x15ef8,0x11bc4),
    'F': (0x11270,0xced8,0x2000033c,0x20000503,0x200003cc,0x20001225,0x2000054c,5,0x1d094,0x2507c,0x24ff4,0x24f80,0x2414a,0x15fbc,0x11d5c),
    'N': (0x10660,0xc330,0x2000034c,0x20000513,0x200003dc,0x20001235,0x2000055a,2,0x1c760,0x24748,0x246c0,0x2464c,0x23816,0x15608,0x11068),
    'O': (0x10758,0xc434,0x2000038c,0x2000054d,0x2000041c,0x20001271,0x20000597,4,0x1c56c,0x24580,0x244f8,0x24484,0x2364e,0x15530,0x11208),
    'S': (0x11314,0xcc50,0x2000038c,0x20000555,0x2000041c,0x20001275,0x2000059c,3,0x1d114,0x250e4,0x2505c,0x24fe8,0x241b2,0x1614c,0x11e68),
}

class Radio:
    def __init__(self, m, image, mode):
        self.model = m
        (self.shoe, send,self.role,self.slot,self.parser,self.first,self.brand,
         self.mount,delay,select,write,read,*io) = MODELS[m]
        self.radio = send + 0x88
        self.spi = bytearray()
        self.fifo = []
        self.u = u = Uc(UC_ARCH_ARM,UC_MODE_THUMB | UC_MODE_MCLASS)
        for address, size in ((0x08000000,0x110000),(0x10000000,0x10000),(0x20000000,0x40000),
                              (0x40000000,0x30000),(0xe000e000,0x2000)):
            u.mem_map(address,size)
        u.mem_write(BASE,image)
        u.reg_write(UC_ARM_REG_SP,0x2003f000)
        def hardware(uc,pc,length,data):
            if pc == BASE + read:
                uc.reg_write(UC_ARM_REG_R0,self.fifo.pop(0))
            elif pc == BASE + write:
                self.spi.append(uc.reg_read(UC_ARM_REG_R0) & 255)
            uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        for off in (select,write,read,delay,*io):
            u.hook_add(UC_HOOK_CODE,hardware,begin=BASE+off,end=BASE+off)
        self.put(STATE,mode)
        self.put(0x40003c08,2)

    def put(self, address, value):
        self.u.mem_write(address,bytes([value]))

    def byte(self, address):
        return self.u.mem_read(address,1)[0]

    def call(self, offset, arg=0):
        self.u.reg_write(UC_ARM_REG_R0,arg)
        self.u.reg_write(UC_ARM_REG_LR,STOP | 1)
        self.u.emu_start((BASE+offset) | 1, STOP, count=1000000)
        assert self.u.reg_read(UC_ARM_REG_PC) == STOP

    def send(self,hss):
        self.put(self.role,3)
        self.put(self.parser+(9 if self.model=='C' else 10),self.mount)
        self.put(self.first+3,128)
        raw = [0xb6,hss,0,152,152,152,152,0]
        for byte in (*raw,(sum(raw)+1)&255):
            self.call(self.shoe,byte)
        data = bytes(self.spi)
        return [tuple(data[i+2:i+5]) for i in range(len(data)-6)
                if data[i:i+2]==b'\x7f\xa9' and data[i+5:i+7]==b'\x35\x3b']

    def setup_rx(self,group):
        slot = group - 10 + int(self.model != 'C')
        self.put(self.role,4)
        self.put(self.role+2,group)
        self.put(self.slot,slot)
        self.put(self.brand,3)
        return self.slot+0x10+slot

    def deliver(self, frame):
        self.fifo.extend((0xa9,*frame))
        self.call(self.radio)
        if self.fifo:
            # Some HSS cycles service the fire latch before reading another word.
            assert len(self.fifo) == 4
            self.call(self.radio)
        assert not self.fifo


def verify(images,vectors):
    pairs = 0
    for tx,img in images.items():
        for hss in (0,1):
            legacy = Radio(tx,img,1).send(hss)
            direct = Radio(tx,img,3).send(hss)
            assert [p for p in direct if not 0xe0 <= p[1] <= 0xe5] == legacy
            assert any(k==0xe0 for _,k,_ in direct)
            emitted = {g:v for g,k,v in direct if k==0xe5}
            assert 10 in emitted
            for rx,other in images.items():
                for group,expected in emitted.items():
                    for mode in (0,1):
                        b = Radio(rx,other,mode); energy = b.setup_rx(group)
                        for frame in direct: b.deliver(frame)
                        b9 = next(v for g,k,v in legacy if g==group and k==0xb9)
                        assert b.byte(energy)==(expected if mode else b9)
                        b.deliver((group,0xb9,0x51))
                        assert b.byte(energy)==0x51 and b.byte(b.brand)==MODELS[tx][7]
                pairs += 1
    count = 0
    for model, runs in vectors['captures'].items():
        for name, run in runs.items():
            props = [tuple(bytes.fromhex(t)) for t in run['properties']]
            for group, key, ev in props:
                if key != 0xe5 or group==80: continue
                for rx,img in images.items():
                    b=Radio(rx,img,1); energy=b.setup_rx(group)
                    for p in props: b.deliver(p)
                    assert b.byte(energy)==ev,(model,name,rx,group)
                    assert b.byte(STATE+3)==next(v for g,k,v in props if g==80 and k==0xe0)
                    assert b.byte(STATE+4)==next(v for g,k,v in props if g==80 and k==0xe1)
                    count += 1
    print(f'PASS {pairs} ordered V100 mount/sync combinations, {count} X3/X3 Pro addressed RX energy checks')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('images',type=Path); p.add_argument('--vectors',type=Path,required=True)
    args=p.parse_args()
    if not __debug__: p.error('Assertions required')
    images={}
    for mount in MODELS:
        image, = args.images.glob('V100'+mount+'_V*.bin'); images[mount]=image.read_bytes()
        print(sha256(images[mount]).hexdigest(),image.name)
    verify(images,json.loads(args.vectors.read_text()))
