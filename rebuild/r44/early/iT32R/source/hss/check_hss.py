"""Run with python -B it32r-port/hss/check_hss.py."""
import itertools
import sys
from pathlib import Path
from struct import unpack_from
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS
from unicorn.arm_const import (UC_ARM_REG_R0 as R0, UC_ARM_REG_R1 as R1,
    UC_ARM_REG_R2 as R2, UC_ARM_REG_LR as LR, UC_ARM_REG_R8 as R8, UC_ARM_REG_R9 as R9, UC_ARM_REG_SP as SP, UC_ARM_REG_PC as PC)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from power import manual_r
from hss import hss_r
from receiver import install as rx

BASE = manual_r.BASE
stock = (ROOT/"stock/iT32R_V1.02.bin").read_bytes()


def test(layers):
    img = manual_r.RImage(stock)
    for layer in layers:
        layer(img)
    before, start = bytes(img.data), img.free
    state = hss_r.install(img)
    assert state == (0x1000ff18 if rx in layers else 0x1000fff8)
    allowed = set(range(start, img.free))
    for at in [*hss_r.SITES, hss_r.HEAP]:
        allowed.update(range(at, at+4))
    assert len(img.data) == len(before)
    assert all(i in allowed for i,(x,y) in enumerate(zip(before,img.data)) if x != y)
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for addr, n in [(BASE,0x100000),(0x10000000,0x10000),(0x20000000,0x20000)]:
        u.mem_map(addr,n)
    u.mem_write(BASE, bytes(img.data))
    u.reg_write(SP,0x2001fbc0)
    u.reg_write(R8,0x20000be7)
    u.reg_write(R9,0x20002000)

    def run(at,end):
        u.emu_start((BASE+at)|1, BASE+end, count=400)
        assert u.reg_read(PC) == BASE+end, (hex(at),hex(u.reg_read(PC)),hex(end))
        assert u.reg_read(SP) == 0x2001fbc0

    def write(addr,v):
        u.mem_write(addr,bytes([v]))

    def read(addr):
        return u.mem_read(addr,1)[0]

    write(0x2000200e,2)
    write(0x20000be7+14,2)
    run(0x1d8a2,0x1d8a8)
    assert read(state+1)==1 and read(0x20000b4c)==26
    # 384 status combinations, including report invalidation and native labels.
    n = 0
    for attached,alt,mode,muted,active,report,fresh,last in itertools.product(
            (0,1),(0,1),(0,1,2),(0,1),(0,1),(0,26),(0,1),(0,1)):
        for addr,val in [(0x20000a23,attached),(0x2000083e,alt),(0x20000afb,mode),
                        (0x20000b58,muted),(0x2000010b,active),(0x20000b4c,report),
                        (state+1,fresh),(state,last)]:
            write(addr,val)
        expected = int(attached and not alt and mode<=1 and not muted and
                       (active or (report==26 and fresh)))
        run(0x4887e,0x48882)
        assert read(state) == expected and read(state+1) == fresh*attached
        assert u.reg_read(R1) == (255 if last != expected else 2)
        run(0x4887e,0x48882)
        assert u.reg_read(R1) == 2
        run(0x48ab8,0x48abc)
        assert u.reg_read(R0) == (1 if expected else 2)
        assert read(0x2000010b)==active and read(0x20000b4c)==report
        n += 1
    for shown,role,mode in itertools.product((0,1),(0,1,2,3,4),(0,1,2)):
        write(state,shown)
        write(0x20000be7,role)
        u.reg_write(R0,mode)
        u.reg_write(R1,0x12345678)
        target = (0x4d990,0x4d84a,0x4d812) if shown and role==1 else (0x4d812,0x4d81e,0x4d812)
        run(0x4d80e,target[mode])
        assert u.reg_read(R0)==mode and u.reg_read(R1)==0x12345678
    # Execute the actual R local slider limit selector, not a synthetic table.
    table = unpack_from("<I", img.data, 0x19b0c)[0]
    assert table == (0x1000ff20 if rx in layers else 0x20000b07)
    for active in (0,1):
        limit = 40 if active else (100 if manual_r.install in layers else 70)
        write(0x200000bc,0)
        write(0x2000010b,active)
        for code in [0,10,20,30,39,40,255]:
            write(table,code)
            u.reg_write(R1,0)
            run(0x1985c,0x19936 if active else 0x198a6)
            assert read(table)==(limit if code==255 else code)
            assert u.reg_read(R1 if active else R2)==limit-read(table)
    # Run the whole R local power-bank validator with no role transition.
    # Mode bit 4 selects the native HSS branch independently of the UI flag.
    write(0x2000083e,0)
    write(0x20000828,0)
    write(0x200000bd,0)
    write(0x200000bc,0)
    for mode in [1,17]:
        write(0x20000afb,mode)
        limit = 40 if mode==17 else (100 if manual_r.install in layers else 70)
        for power in [*range(101),255]:
            write(table,power)
            u.reg_write(LR,(BASE+0x50000)|1)
            run(0x13cc4,0x50000)
            assert read(table)==(255 if power==255 else min(limit,power))
    print([fn.__module__ for fn in layers],hex(state),img.free-start,n,"status, 30 layout, 14 slider, 204 validation checks OK")


if __name__ == '__main__':
    for layers in [(), (manual_r.install,), (manual_r.install,rx)]:
        test(layers)
