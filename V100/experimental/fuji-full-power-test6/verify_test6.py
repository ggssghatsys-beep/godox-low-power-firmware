"""Exercise the B0 parser, D1 and firing timer on Fuji test 5 and test 6."""
from argparse import ArgumentParser
from pathlib import Path

from build_test6 import BASE, HOOKS, PATCH_END, STUB_OFFSET, build
from verify_v100f_hotshoe import ROLE, verify_scratch_registers
from verify_v100f_playback import (
    BOOT, PHASE, ROLE_RESET, Flash, pause, set_clock,
)


def verify(old, new):
    assert new == build(old)
    restored = bytearray(new)
    for addr, _, _ in HOOKS:
        restored[addr-BASE:addr-BASE+4] = old[addr-BASE:addr-BASE+4]
    restored[STUB_OFFSET:PATCH_END] = old[STUB_OFFSET:PATCH_END]
    assert restored == old

    for image in (old, new):
        lamp = Flash(image, 0)
        for turn in range(1, 5):
            value = lamp.local(brighter=False, step=3)
            assert lamp.d1()[14] == value
            ticks = lamp.timing()
            expected = 0 if image is old else value
            assert lamp.b0(0) == (expected, expected)
            assert lamp.d1()[14] == expected
            if image is new:
                assert value == (3, 7, 10, 13)[turn-1]
                assert lamp.timing() == ticks

    for gate in (0, 1):
        for power in range(101):
            lamp = Flash(new, power)
            ticks = lamp.timing()
            for _ in range(2):
                assert lamp.b0(0, gate=gate) == (power, power), (gate, power)
                status = lamp.d1()
                assert status[14] == power
                assert status[23] == (0xd1 + sum(status[:23])) & 0xff
                assert lamp.timing() == ticks

    # Nonzero commands retain test 5 semantics, including after both pause markers.
    for power in (0, 50, 80, 83, 87, 90, 93, 100, 101, 255):
        for marker in ('none', 'B7', 'control loss'):
            a, b = Flash(old, power), Flash(new, power)
            for lamp in (a, b):
                if marker == 'B7':
                    pause(lamp)
                elif marker == 'control loss':
                    lamp.b0(power, gate=0)
                    lamp.b0(80, valid=False)
            for t, incoming in ((0, 80), (1199, 80), (1200, 80), (2000, 50), (2050, 90)):
                for lamp in (a, b):
                    set_clock(lamp, t)
                assert a.b0(incoming) == b.b0(incoming)
                assert a.byte(PHASE) == b.byte(PHASE)

    for settings in ({'mode': 0}, {'mode': 2}, {'flags': 5}, {'flags': 9}, {'valid': False}):
        assert Flash(old, 50).b0(0, **settings) == Flash(new, 50).b0(0, **settings)
    for role in (0, 1, 2, 4):
        a, b = Flash(old, 50), Flash(new, 50)
        for lamp in (a, b):
            lamp.byte(ROLE, role)
        assert a.b0(0) == b.b0(0)
    for entry, end in ((BOOT, BOOT+4), (ROLE_RESET-4, ROLE_RESET+4)):
        lamp = Flash(new, 50)
        lamp.byte(PHASE, 2)
        lamp.run(entry, end)
        assert lamp.byte(PHASE) == 0
    lamp = Flash(new, 0)
    assert lamp.local(False, step=3) == 3
    assert lamp.local(True, step=3) == 0
    assert lamp.d1()[14] == 0
    assert lamp.b0(50) == (50, 50)
    verify_scratch_registers(old, new)
    print('PASS repeated dial/reset, 101 powers × two step modes, local full power, playback, nonzero edits, TTL/group/role/reset and image bounds')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('test5', type=Path)
    parser.add_argument('test6', type=Path)
    args = parser.parse_args()
    verify(args.test5.read_bytes(), args.test6.read_bytes())
