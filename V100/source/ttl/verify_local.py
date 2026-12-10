"""Verify V100 local TTL arithmetic on final BINs. Emits one JSON record per mount."""
import argparse
import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

from unicorn import UcError
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP,
                               UC_ARM_REG_LR, UC_ARM_REG_PC)


BASE = 0x08008000
VERSIONS = dict(C='1.11', F='1.03', N='1.05', O='1.04', S='1.06')
# At d03dd6c the first check in verify_unicorn is section A for every V100.
source = Path(__file__).resolve().parent / 'upstream/speedlite_cm4_native_ttl.py'
if sha256(source.read_bytes()).hexdigest() != '34c4c4bc5b72fee03d7fbd369eb44776732933e4b64947d5c9be7c778ac0d196':
    raise ValueError('upstream source hash mismatch')
sys.path.insert(0, str(source.parent))
import speedlite_cm4_native_ttl as up


class LocalCheck(Exception):
    """First upstream check is the complete local suite for this mount."""


def local_vectors(m, image):
    def check(ok, description):
        if not ok:
            raise ValueError(description)
        raise LocalCheck(description)

    try:
        up.verify_unicorn('v100' + m.lower(), image, BASE, check)
    except LocalCheck as result:
        return str(result)
    raise AssertionError('upstream local suite did not run')


def helper_boundaries(m, image):
    """Exercise real trampoline, resume and LR at clamp boundaries and signed extrema."""
    if m not in ('C', 'N'):
        return 0
    uc = up._uc_map_cm4(image, BASE)
    sentinel = 0x08ff0100

    def execute(start, end, raw, fec, dst, src, expected):
        uc.reg_write(dst, raw)
        uc.reg_write(src, fec & 255)
        uc.reg_write(UC_ARM_REG_SP, 0x2001e000)
        uc.reg_write(UC_ARM_REG_LR, sentinel | 1)
        uc.emu_start(start | 1, end, count=100)
        for label, reg, want in [('PC', UC_ARM_REG_PC, end), ('SP', UC_ARM_REG_SP, 0x2001e000),
                                 ('LR', UC_ARM_REG_LR, sentinel | 1), ('result', dst, expected)]:
            got = uc.reg_read(reg)
            if got != want:
                raise ValueError(f'{m} entry={start:#x} raw={raw} fec={fec}: {label}={got:#x}, expected {want:#x}')

    count = 0
    if m == 'C':
        for off, width, dst, src in [(0x1185e, 6, UC_ARM_REG_R2, UC_ARM_REG_R0),
                                     (0x1016, 4, UC_ARM_REG_R0, UC_ARM_REG_R1),
                                     (0x11be, 4, UC_ARM_REG_R0, UC_ARM_REG_R1)]:
            for raw in (0, 1, 127, 128, 254, 255):
                for fec in (-128, -127, -1, 0, 1, 126, 127):
                    execute(BASE + off, BASE + off + width, raw, fec, dst, src, min(255, max(0, raw - fec)))
                    count += 1
    if m == 'N':
        for off in (0x790, 0x7e8):
            for iso in (0, 0x5f, 0x60, 0x61, 0x6c, 255):
                for raw in (0, 127, 255):
                    for cam, group in ((-128, 127), (0, 0), (127, -128), (127, 127), (-128, -128)):
                        uc.mem_write(0x2000052b, bytes([iso]))
                        uc.mem_write(0x2000052f, bytes([cam & 255]))
                        total = raw + 2 * (30 - cam + 18 - group + 96 - iso)
                        expected = min(255, max(0, total-200)) if off == 0x790 else min(383, max(192, total-56)) & 255
                        execute(BASE + off, sentinel, raw, group, UC_ARM_REG_R0, UC_ARM_REG_R1, expected)
                        count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--bin', type=Path, help='one final BIN, with --mount')
    inputs.add_argument('--input-dir', '--directory', type=Path, help='directory of five standard BIN names')
    parser.add_argument('--mount', choices=VERSIONS, type=str.upper)
    args = parser.parse_args()
    if bool(args.bin) != bool(args.mount):
        parser.error('use --mount with --bin only')
    files = ([(args.mount, args.bin)] if args.bin else
             [(m, args.input_dir / f'V100{m}_V{v}.bin') for m, v in VERSIONS.items()])
    failed = False
    for mount, path in files:
        record = dict(mount=mount, file=str(path))
        try:
            image = path.read_bytes()
            record['sha256'] = sha256(image).hexdigest()
            record['local_vectors'] = local_vectors(mount, image)
            record['helper_boundary_cases'] = helper_boundaries(mount, image)
            record['status'] = 'PASS'
        except (OSError, ValueError, UcError, IndexError, struct.error, AssertionError) as exc:
            record.update(status='FAIL', error=str(exc))
            failed = True
        print(json.dumps(record, ensure_ascii=False), flush=True)
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
