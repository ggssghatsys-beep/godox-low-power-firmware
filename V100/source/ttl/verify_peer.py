"""Replay group A wireless TTL in both directions against the pinned iT32 V1.18."""
import argparse
from hashlib import sha256
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_ARM_REG_PC, UC_ARM_REG_LR
from verify_wire import MODELS, Radio, STOP

PEER_HASHES = {'5e8375c1b21aaff5c90f3f5d877a84ef0ad8bbfd780e8881b65bd53cc5433cce',
               '7bd2c7701641bbb476f81fefca4ecd91a86c9acf7c91870160d08225a25904e1'}


class IT32:
    def __init__(self, image):
        self.u = u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for addr, size in ((0x08000000, 0x110000), (0x10000000, 0x10000),
                           (0x20000000, 0x30000), (0x40000000, 0x30000)):
            u.mem_map(addr, size)
        u.mem_write(0x0800c000, image)
        u.reg_write(UC_ARM_REG_SP, 0x2001fb80)
        self.fifo = []
        self.spi = bytearray()
        def hardware(uc, pc, length, context):
            if pc == 0x0803e3f8:
                uc.reg_write(UC_ARM_REG_R0, self.fifo.pop(0))
            elif pc == 0x0803e484:
                self.spi.append(uc.reg_read(UC_ARM_REG_R0) & 255)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        for pc in (0x0803e3f8, 0x0803e484, 0x0803e508, 0x08036c28, 0x0803d982, 0x0802a1d4):
            u.hook_add(UC_HOOK_CODE, hardware, begin=pc, end=pc)

    def call(self, pc, value=0):
        self.u.reg_write(UC_ARM_REG_LR, STOP | 1)
        self.u.reg_write(UC_ARM_REG_R0, value)
        self.u.emu_start(pc | 1, STOP, count=1000000)
        assert self.u.reg_read(UC_ARM_REG_PC) == STOP, hex(pc)

    def put(self, addr, value):
        self.u.mem_write(addr, bytes([value]))

    def byte(self, addr):
        return self.u.mem_read(addr, 1)[0]

    def send(self, mount, hss):
        idx = int(mount != 1)
        for addr, value in ((0x200009f6,mount), (0x200000bc,mount), (0x200000c9,idx),
                            (0x20000828,3), (0x200000cf,1), (0x200000c8,idx),
                            (0x20000b26+idx,0), (0x1000fa56,1), (0x40003808,2),
                            (0x1000ffc0+6*idx+3,128)):
            self.put(addr, value)
        self.u.mem_write(0x20001638, (0x40003800).to_bytes(4, 'little'))
        payload = [0xb6, hss, 0, 152, 152, 152, 152, 0]
        for byte in (*payload, (1+sum(payload)) & 255):
            self.call(0x080289b8, byte)
        data = bytes(self.spi)
        return [tuple(data[i+2:i+5]) for i in range(len(data)-6)
                if data[i:i+2]==b'\x7f\xa9' and data[i+5:i+7]==b'\x35\x3b']

    def setup_rx(self):
        for addr, value in ((0x20000828,4), (0x200000a4,4), (0x2000082a,10),
                            (0x20000b3b,2), (0x1000fa4c,1), (0x20000b87,3)):
            self.put(addr, value)

    def deliver(self, frame):
        self.fifo.extend((0xa9, *frame))
        self.call(0x08022e94)
        if self.fifo:
            assert len(self.fifo) == 4
            self.call(0x08022e94)
        assert not self.fifo


def check(receiver, stream, energy, brand):
    expected, = [v for g,k,v in stream if (g,k)==(10,0xe5)]
    original_brand = next(v for g,k,v in stream if (g,k)==(80,0xc0))
    for frame in stream:
        receiver.deliver(frame)
    assert (receiver.byte(energy), receiver.byte(brand)) == (expected, 1)
    receiver.deliver((10,0xb9,0x73))
    assert (receiver.byte(energy), receiver.byte(brand)) == (0x73, original_brand)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('images', type=Path)
    parser.add_argument('it32', type=Path)
    args = parser.parse_args()
    if not __debug__: parser.error('Assertions required')
    other = args.it32.read_bytes()
    assert sha256(other).hexdigest() in PEER_HASHES
    # Same input, different native hotshoe conversion on Sony HSS.
    golden = {'C': [(152,152), (152,152)], 'F': [(191,191), (190,190)],
              'N': [(233,233), (232,232)], 'O': [(192,192), (185,185)],
              'S': [(228,228), (220,203)]}
    for mount in MODELS:
        file, = args.images.glob('V100'+mount+'_V*.bin')
        image = file.read_bytes()
        for hss in (0,1):
            sender = Radio(mount, image, 3)
            it32 = IT32(other)
            it32.setup_rx()
            outbound = check(it32, sender.send(hss), 0x1000ff4a, 0x20000b87)
            receiver = Radio(mount, image, 1)
            energy = receiver.setup_rx(10)
            inbound = check(receiver, IT32(other).send(receiver.mount,hss), energy, receiver.brand)
            assert (outbound,inbound) == golden[mount][hss], (mount,hss,outbound,inbound)
        print('PASS', file.name, sha256(image).hexdigest(), 'group A, normal/HSS, both directions')

if __name__ == '__main__': main()
