"""Build the charge and optical standby fix from the pinned V1.18 release."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from os import environ
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
FIXTURE_ROOT = Path(environ.get('IT32_FIXTURE_ROOT', HERE.parents[2])).resolve()
PARENT = FIXTURE_ROOT / 'it32-standby-fix/candidate/iT32_V1.18.bin'
PARENT_SHA = 'a7566637dd955df54f02f0587d1a8a9fa66fdf24a0e6b583f06b6ddcfe0ddad6'
IMAGE = HERE / 'candidate' / PARENT.name
CAVE, LIMIT = 0x08093880, 0x08093c00

spec = spec_from_file_location('halfshutter_build', HERE.parent / 'halfshutter-wake/build.py')
previous = module_from_spec(spec)
spec.loader.exec_module(previous)
BASE, APP_SIZE, SEAL, SIZE = previous.BASE, previous.APP_SIZE, previous.SEAL, previous.SIZE

HOOKS = (
    (0x0802ee46, '012818bfbde8f09f', 'guard_stop', False),
    (0x0802f220, '66f06ab9', 'guard_foreground_off', False),
    (0x08035acc, '5af038f8', 'charge_activity', True),
    (0x0809374c, 'fff78cff', 'charge_stop_wake', True),
    (0x08095a0a, 'fff784bd', 'guard_rtc_off', False),
)


def compile_overlay():
    with TemporaryDirectory(prefix='it32-charge-') as directory:
        elf = Path(directory) / 'charge.elf'
        run([previous.ZIG, 'cc', '-target', 'thumb-freestanding-eabi', '-mcpu=cortex_m4',
             '-nostdlib', '-Wl,--no-gc-sections', '-Wl,-e,guard_stop',
             f'-Wl,-T,{HERE / "overlay.ld"}', HERE / 'overlay.S', '-o', elf], check=True)
        payloads, symbols = previous.contents(elf)
    if list(payloads) != [CAVE] or CAVE + len(payloads[CAVE]) > LIMIT:
        raise ValueError('Overlay exceeded the free area')
    return payloads[CAVE], symbols


def overlay(parent, code, symbols):
    if len(parent) != SIZE or sha256(parent).hexdigest() != PARENT_SHA:
        raise ValueError('Unexpected release image')
    if md5(parent[:SEAL]).digest() != parent[SEAL:SEAL + 16]:
        raise ValueError('Invalid release seal')
    if parent[CAVE - BASE:LIMIT - BASE] != b'\xff' * (LIMIT - CAVE):
        raise ValueError('Overlay area is occupied')
    image = bytearray(parent)
    for pc, encoded, name, link in HOOKS:
        offset = pc - BASE
        before = bytes.fromhex(encoded)
        if not 0 <= offset <= APP_SIZE - len(before) or parent[offset:offset + len(before)] != before:
            raise ValueError(f'Unexpected instructions at {pc:#010x}')
        redirect = previous.branch(pc, symbols[name], link)
        padding = previous.NOP * ((len(before) - len(redirect)) // 2)
        image[offset:offset + len(before)] = redirect + padding
    image[CAVE - BASE:CAVE - BASE + len(code)] = code
    image[SEAL:SEAL + 16] = md5(image[:SEAL]).digest()
    return bytes(image)


def build(parent, output):
    code, symbols = compile_overlay()
    image = overlay(parent.read_bytes(), code, symbols)
    digest = sha256(image).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.sealed-', dir=output.parent) as directory:
        staged = Path(directory) / output.name
        manifest = staged.with_name('SHA256SUMS.txt')
        staged.write_bytes(image)
        manifest.write_text(f'{digest}  {output.name}\n')
        staged.replace(output)
        manifest.replace(output.with_name(manifest.name))
    print(f'Overlay {CAVE:#010x}–{CAVE + len(code):#010x}')
    print(f'SHA-256 {digest}  {output.name}')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=IMAGE)
    args = parser.parse_args()
    build(args.base, args.output)
