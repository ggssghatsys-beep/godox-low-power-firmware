"""Replay A9 property frames through the iT32 RF FIFO and inspect native energy bytes."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
fixture = HERE.parents[1] / '2026-12-08/gen/work/model-light-rf/probe.py'
sys.path.insert(0, str(fixture.parents[1] / 'toolchain'))
spec = spec_from_file_location('radio_bench', fixture)
radio = module_from_spec(spec)
spec.loader.exec_module(radio)
from unicorn.arm_const import UC_ARM_REG_R0

IMAGE = HERE / 'candidate/iT32_V1.18.bin'
radio.IMAGES['direct'] = (IMAGE, 0x0800c000, sha256(IMAGE.read_bytes()).hexdigest())
b = radio.Rig('direct')
fifo = []
b.stub(0x0803e3f8, lambda: b.u.reg_write(UC_ARM_REG_R0, fifo.pop(0)))
for peripheral in (0x0803e508, 0x0803e484, 0x0803d982, 0x08036c28, 0x0802a1d4):
    b.stub(peripheral, lambda: None)


def byte(addr):
    return b.u.mem_read(addr, 1)[0]


def packet(group, key, value, reset=False):
    fifo.extend((0xa9, group, key, value))
    idle = 0x1000fa6c
    b.u.mem_write(idle, (89999).to_bytes(4, 'little'))
    b.call(0x08022e94)
    assert not fifo and int.from_bytes(b.u.mem_read(idle, 4), 'little') == (0 if reset else 89999), (group, key)


b.put(0x20000828, 4)
b.put(0x200000a4, 4)
b.put(0x2000082a, 10)
b.put(0x20000b3b, 2)
energy = 0x1000ff48 + 2
brand = 0x20000b87
mode = 0x1000fa4c
b.put(energy, 0x73)
b.put(brand, 3)
packet(10, 0xe5, 0xbb)
assert byte(brand) == 3 and byte(energy) == 0x73
b.put(mode, 1)
for hdr in range(0x10, 0x61, 0x10):
    for hss in (0, 1):
        before = byte(energy)
        packet(80, 0xe0, hdr | hss)
        packet(80, 0xe1, 0x25 if hss else 0x3d)
        packet(80, 0xe5, 0x21)
        for key in range(0xe2, 0xe5):
            packet(10, key, 0x7b)
        packet(11, 0xe5, 0x59)
        assert byte(energy) == before and byte(brand) == 3
        assert byte(0x1000fa53) == hdr | hss and byte(0x1000fa55) == 0x21
        for value in (0, 0x58, 0x70, 0x98, 0xc0, 0xff):
            packet(10, 0xe5, value, True)
            assert byte(energy) == value and byte(brand) == 1, (value, byte(energy), byte(brand))
        packet(10, 0xb9, 0x83, True)
        assert byte(brand) == 3 and byte(energy) == 0x83
print('PASS 6 headers x both HSS-bit values, broadcast preflash mask, telemetry, wrong group, 8-bit energy, legacy B9 restore and timeout boundaries')
