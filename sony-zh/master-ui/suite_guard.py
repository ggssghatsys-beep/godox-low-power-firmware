"""Fail closed before loading any simulator or running assertion-based checks."""
import contextlib
from pathlib import Path
import sys

if not __debug__ or sys.flags.optimize:
    raise SystemExit('Firmware tests require assertions. Remove -O, -OO and PYTHONOPTIMIZE.')

# Full-suite minima synced to Phase 6E regression logs (21 suites, 659 checks).
MIN_PASS = {
    'testit': 12, 'testv': 10, 'test_v100_selection': 125, 'test_v100_zoom': 30,
    'testrx': 20, 'test_pulse': 2, 'test_multi': 10, 'test_link': 2,
    'test_ttl10': 46, 'test_step': 16, 'test_drawer': 24, 'test_frames': 5,
    'test_v100_scroll': 10, 'test_v100_layers': 20, 'test_v100_ltdc': 35,
    'test_continuation': 9, 'test_local_focus': 16, 'test_gestures': 68,
    'test_phase4a': 52, 'test_full_matrix': 134, 'test_phase6c': 13, 'test_power_slide': 30, 'test_sony_mi_clamp': 3,
}


def minimum(name, args):
    if args and name == 'test_full_matrix':
        return sum({'0': 25, '1': 24}.get(m, 17) for m in args)
    if args and name == 'test_phase4a':
        return sum({'0': 9, '1': 8}.get(m, 7) for m in args)
    if args and (name.startswith('test_v100_') or name in ('testrx', 'testv')):
        return MIN_PASS[name] // 5 * len(args)
    return MIN_PASS[name]


class PassCounter:
    def __init__(self, stream):
        self.stream = stream
        self.partial = ''
        self.count = 0

    def write(self, text):
        *lines, self.partial = (self.partial + text).split('\n')
        self.count += sum(line.startswith('PASS ') for line in lines)
        return self.stream.write(text)

    def flush(self):
        self.stream.flush()


def run_suite(filename, main):
    name = Path(filename).stem
    needed = minimum(name, sys.argv[1:])
    with contextlib.redirect_stdout(PassCounter(sys.stdout)) as log:
        main()
    if log.count < needed:
        raise SystemExit(f'{name} produced {log.count} PASS lines, expected at least {needed}')
