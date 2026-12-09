"""Run with test 4's V100/source on PYTHONPATH and its emulator dependencies."""
from argparse import ArgumentParser
from pathlib import Path

from build_test5 import build
from verify_v100f_playback import Flash, HOLD_MS, pause, set_clock


def verify(old, new):
    assert new == build(old)
    for gate, power, expected in ((0, 90, 90), (1, 90, 80), (1, 100, 100)):
        lamp = Flash(old, power)
        assert lamp.d1()[14] == power
        assert lamp.b0(80, gate=gate) == (expected, expected)
        assert lamp.d1()[14] == expected

    for power in range(81, 101):
        for gate in (0, 1):
            lamp = Flash(new, power)
            timing = lamp.timing()
            for marker in ('none', 'B7', 'control loss'):
                if marker == 'B7':
                    pause(lamp)
                elif marker == 'control loss':
                    lamp.b0(80, valid=False, gate=gate)
                for elapsed, incoming in ((0, 80), (1, 0), (40, 90), (HOLD_MS, 80), (60000, 80)):
                    set_clock(lamp, elapsed)
                    assert lamp.b0(incoming, gate=gate) == (power, power), (power, gate, marker, elapsed)
                    assert lamp.timing() == timing
                    assert lamp.d1()[14] == power

    for power in (0, 70, 79, 80, 101, 255):
        for incoming in (0, 80, 90, 100):
            assert Flash(new, power).b0(incoming) == Flash(old, power).b0(incoming)
    for settings in ({'mode': 0}, {'mode': 2}, {'flags': 5}, {'flags': 9}, {'valid': False}):
        assert Flash(new, 90).b0(80, **settings) == Flash(old, 90).b0(80, **settings)

    lamp = Flash(new, 90)
    for local_power in (87, 83, 80):
        assert lamp.local(brighter=True, step=3) == local_power
    assert lamp.b0(70) == (70, 70)
    print('PASS test 4 three-way reproduction, test 5 low-power isolation, timing, D1, mode and local exit checks')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('test4', type=Path)
    parser.add_argument('test5', type=Path)
    args = parser.parse_args()
    verify(args.test4.read_bytes(), args.test5.read_bytes())
