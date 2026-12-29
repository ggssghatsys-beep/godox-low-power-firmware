"""Build a sealed iT32 V1.18 image directly from the pinned Godox package."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PARENT = ROOT / 'ttl-godox/candidate/iT32_V1.18.bin'
IMAGE = HERE / 'candidate' / PARENT.name
PARENT_SHA256 = '2a5ee92ca47cf0057ef7a0ceaddb0321e39e89e2a1c4853b229caa2615a58824'
CAVE_START, CAVE_LIMIT = 0x0809368c, 0x08093c00


def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


previous = load('halfshutter_build', ROOT / 'halfshutter-wake/build.py')
BASE, APP_SIZE, SEAL, SIZE = previous.BASE, previous.APP_SIZE, previous.SEAL, previous.SIZE


def compile_overlay():
    with TemporaryDirectory(prefix='it32-standby-') as directory:
        elf = Path(directory) / 'standby.elf'
        run([previous.ZIG, 'cc', '-target', 'thumb-freestanding-eabi', '-mcpu=cortex_m4',
             '-nostdlib', '-Wl,--no-gc-sections', '-Wl,-e,init_probe',
             f'-Wl,-T,{HERE / "overlay.ld"}', HERE / 'overlay.S', '-o', elf], check=True)
        payloads, symbols = previous.contents(elf)
    if list(payloads) != [CAVE_START] or CAVE_START + len(payloads[CAVE_START]) > CAVE_LIMIT:
        raise ValueError('Overlay exceeded the verified cave')
    return payloads[CAVE_START], symbols


def patch_list(code, symbols):
    redirects = (
        (0x08016898, '22480470', 'finish_shoe_irq', False),
        (0x080168b8, '20f0b6f9', 'pc13_debounce', True),
        (0x080932b6, '00f06ff8', 'init_probe', True),
        (0x08018054, 'fbf7c2fc', 'shoe_brand_fire', True),
        (0x080180d2, '00f08ff8', 'shoe_single_fire', True),
        (0x0801819e, '00f029f8', 'shoe_single_fire', True),
        (0x080934ac, '0180c160', 'clear_probe_on_accept', False),
        (0x08095450, '99f7cabc', 'clear_probe_on_local_reset', False),
        (0x08093682, '9bf7b1fb', 'clear_probe_on_local_reset', True),
        (0x0802ee50, '4af6aa27', 'stop_entry', True),
        (0x0802eeb6, '2af0e9ff', 'enable_rtc', True),
        (0x0802ef3e, 'ebf7bbfa', 'stop_wait', True),
        (0x0802f0c4, 'ebf722ff', 'restore_rtc', True),
        (0x08095d06, 'c4f76bb8', 'rearm_rtc', False),
        (0x08095d18, 'fdf7a6fc', 'stop_decision', False),
        (0x080954e6, '00f05bf9', 'probe_role_zero', True),
        (0x0809570c, '9f42d9d3', 'probe_role_three', False),
        (0x0809356a, '02f04bb8', 'tick_probe', False),
        (0x08093522, '00208871', 'idle_b0', False),
        (0x080187fc, '40f04000', 'ready_green', False),
    )
    patches = [(pc, bytes.fromhex(before), previous.branch(pc, symbols[name] if isinstance(name, str) else name, link))
               for pc, before, name, link in redirects]
    patches.extend((
        (0x080932be, bytes.fromhex('0839'), bytes.fromhex('0c39')),
        (0x08095dca, bytes.fromhex('fdf77bba'), bytes.fromhex('10bd00bf')),
        (CAVE_START, b'\xff' * len(code), code),
    ))
    return sorted(patches)


def overlay(parent, code, symbols):
    if len(parent) != SIZE or sha256(parent).hexdigest() != PARENT_SHA256:
        raise ValueError('Base image does not match the pinned TTL Godox package')
    if md5(parent[:SEAL]).digest() != parent[SEAL:SEAL + 16]:
        raise ValueError('Base MD5 seal is invalid')
    start, limit = CAVE_START - BASE, CAVE_LIMIT - BASE
    if parent[start:limit] != b'\xff' * (limit - start):
        raise ValueError('Base cave is not entirely erased')
    image = bytearray(parent)
    last = 0
    for address, before, after in patch_list(code, symbols):
        offset = address - BASE
        end = offset + len(before)
        if (len(before) != len(after) or not last <= offset < end <= APP_SIZE
                or parent[offset:end] != before):
            raise ValueError(f'Patch preimage, width or bounds mismatch at {address:#010x}')
        image[offset:end] = after
        last = end
    assert image[APP_SIZE:] == parent[APP_SIZE:]
    image[SEAL:SEAL + 16] = md5(image[:SEAL]).digest()
    return bytes(image)


def build(base=PARENT, output=IMAGE):
    code, symbols = compile_overlay()
    image = overlay(base.read_bytes(), code, symbols)
    digest = sha256(image).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.sealed-', dir=output.parent) as directory:
        staged = Path(directory) / output.name
        manifest = staged.with_name('SHA256SUMS.txt')
        staged.write_bytes(image)
        manifest.write_text(f'{digest}  {output.name}\n')
        staged.replace(output)
        manifest.replace(output.with_name(manifest.name))
    for address, before, after in patch_list(code, symbols):
        if address != CAVE_START:
            print(f'{address:#010x} {before.hex()} -> {after.hex()}')
    print(f'Cave [{CAVE_START:#010x}, {CAVE_START + len(code):#010x})')
    print(f'MD5 {image[SEAL:SEAL + 16].hex()}')
    print(f'SHA-256 {digest}  {output.name}')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=PARENT, help='input firmware image')
    parser.add_argument('--output', type=Path, default=IMAGE, help='output firmware image')
    args = parser.parse_args()
    build(args.base, args.output)
