"""Rebuild the iT32 performance candidate from the released charge/standby BIN."""
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PARENT = ROOT / 'it32-charge-standby/candidate/iT32_V1.18.bin'
PIN = '981d85a4af39dcb90b91acc4e663b84720a33191a8d8cb0e6c691d4b49286cbe'
IMAGE = HERE / 'candidate' / PARENT.name
BASE, APP, SEAL, SIZE = 0x0800c000, 0xa0000, 0xe1000, 0xe1028
FONT, FONT_SIZE = 0x0808fe24, 394
TICK, TICK_END = 0x08093536, 0x0809356e
# These standalone functions have no external entries in their bodies.
# Leave a branch at their public addresses as well as linking known callers directly.
RETIRED = ((0x08090ece, 0x08090f50, 'menu_refresh'),
           (0x080938aa, 0x080938b8, 'charge_tick'),
           (0x08093904, 0x08093922, 'foreground_off'))

def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

pkg = load('perf_package', ROOT.parent / 'preset-page/layers/it32-preset-page/build.py')
thumb = load('perf_thumb', ROOT.parent / 'halfshutter-wake/build.py')

def compile_sections():
    with TemporaryDirectory(prefix='it32-perf-') as directory:
        elf = Path(directory) / 'perf.elf'
        run([thumb.ZIG, 'cc', '-target', 'thumb-freestanding-eabi', '-mcpu=cortex_m4',
             '-Oz', '-g', '-ffreestanding', '-fomit-frame-pointer', '-nostdlib',
             '-Wall', '-Wextra', '-Werror', '-Wl,--no-gc-sections', '-Wl,-e,menu_refresh',
             f'-Wl,-T,{HERE / "paths.ld"}', HERE / 'paths.S', HERE / 'ui.c', '-o', elf], check=True)
        return pkg.contents(elf)

def candidate():
    source = PARENT.read_bytes()
    if len(source) != SIZE or sha256(source).hexdigest() != PIN or md5(source[:SEAL]).digest() != source[SEAL:SEAL+16]:
        raise ValueError('Unexpected parent package')
    # The drawer source moved the sole font pointer to 0x08097020. Verify the
    # old object extent and reject any remaining external absolute reference.
    start = FONT - BASE
    if sha256(source[start:start+FONT_SIZE]).hexdigest() != '42c6080a1a0fb398fc48da7077a56d45a241edbf9cf27eadbc2c8e477992ed19':
        raise ValueError('Retired font layout changed')
    if unpack_from('<I', source, 0x0808fdf0-BASE)[0] != 0x08097020:
        raise ValueError('The current drawer font is not installed')
    for off in range(APP-3):
        if not start <= off < start+FONT_SIZE and FONT <= unpack_from('<I', source, off)[0] < FONT+FONT_SIZE:
            raise ValueError(f'Live pointer to retired font at {BASE+off:#x}')
    sections, symbols = compile_sections()
    if set(sections) != {FONT, TICK+2}:
        raise ValueError('Unexpected loadable sections')
    edits = []
    def reclaim(addr, end, contents):
        if len(contents) > end-addr:
            raise ValueError(f'Section overflow at {addr:#x}')
        edits.append((addr, contents.ljust(end-addr, b'\xff')))
    reclaim(FONT, FONT+FONT_SIZE, sections[FONT])
    reclaim(TICK, TICK_END, thumb.NOP + sections[TICK+2])
    for addr, end, name in RETIRED:
        reclaim(addr, end, thumb.branch(addr, symbols[name]))
    for addr, prev, dest, link in (
        (0x0808dc78, 0x0804ab8c, symbols['update_caption'], True),
        (0x0808dd60, 0x0805745c, symbols['static_caption'], True),
        (0x0808fd18, 0x0804ab8c, 0x0804ac72, True),
        (0x080a089a, 0x0805745c, symbols['static_caption'], True),
        (0x080a0926, 0x0804ab8c, 0x0804ac72, True),
        (0x080a08ca, 0x08090ece, symbols['menu_refresh'], True),
        (0x08095420, TICK, TICK+2, True),
        (0x08035acc, 0x080938aa, symbols['charge_tick'], True),
        (0x0802f220, 0x08093904, symbols['foreground_off'], False),
    ):
        if source[addr-BASE:addr-BASE+4] != thumb.branch(addr, prev, link):
            raise ValueError(f'Unexpected hook at {addr:#x}')
        edits.append((addr, thumb.branch(addr, dest, link)))
    image = bytearray(source)
    last = 0
    for address, data in sorted(edits):
        off = address-BASE
        if not last <= off < off+len(data) <= APP:
            raise ValueError(f'Overlapping or out-of-range edit at {address:#x}')
        image[off:off+len(data)] = data
        last = off+len(data)
    image[SEAL:SEAL+16] = md5(image[:SEAL]).digest()
    return bytes(image), sections

def main():
    image, sections = candidate()
    digest = sha256(image).hexdigest()
    IMAGE.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=IMAGE.parent) as tmp:
        dest = Path(tmp) / IMAGE.name
        sums = dest.with_name('SHA256SUMS.txt')
        dest.write_bytes(image)
        sums.write_text(f'{digest}  {IMAGE.name}\n')
        dest.replace(IMAGE)
        sums.replace(IMAGE.with_name(sums.name))
    for addr, data in sections.items():
        print(f'{addr:#010x}  {len(data)} bytes')
    print(f'{digest}  {IMAGE.name}')

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    main()
