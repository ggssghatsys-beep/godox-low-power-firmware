"""Build the guarded foreground sleep candidate on the pinned performance image."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / 'it32-performance'))
import build_perf as perf

PARENT = perf.IMAGE
IMAGE = HERE / 'candidate' / PARENT.name
PIN = 'b72f78b7ed6441486b3202fb4c1141e16cba399531db930211b8c0974bfe192e'
START = 0x08093994
FINAL = 0x0808d6a8
HOOKS = (
    (0x0808d1b0, '032836d1', 'check_role'),
    (0x0808d1f4, '0168c268', 'check_timer'),
    (0x0808d202, '10f0804f', 'final_check'),
)


def candidate():
    parent = PARENT.read_bytes()
    if len(parent) != perf.SIZE or sha256(parent).hexdigest() != PIN:
        raise ValueError('Unexpected input firmware')
    with TemporaryDirectory(prefix='it32-idle-') as directory:
        elf = Path(directory) / 'idle.elf'
        run([perf.thumb.ZIG, 'cc', '-target', 'thumb-freestanding-eabi',
             '-mcpu=cortex_m4', '-ffreestanding', '-nostdlib', '-Wl,--no-gc-sections',
             '-Wl,-e,check_role', f'-Wl,-T,{HERE / "idle.ld"}', HERE / 'idle.S',
             '-o', elf], check=True)
        sections, symbols = perf.pkg.contents(elf)
    if set(sections) != {START, FINAL}:
        raise ValueError('Unexpected overlay placement')
    edits = [(address, b'\xff' * len(payload), payload) for address, payload in sections.items()]
    for pc, expected, target in HOOKS:
        edits.append((pc, bytes.fromhex(expected), perf.thumb.branch(pc, symbols[target])))
    image = bytearray(parent)
    perf.pkg.apply(image, edits)
    perf.pkg.seal(image, parent)
    return bytes(image), sections


def main():
    if not __debug__:
        raise SystemExit('Build with assertions enabled')
    image, sections = candidate()
    IMAGE.parent.mkdir(exist_ok=True)
    digest = sha256(image).hexdigest()
    with TemporaryDirectory(dir=IMAGE.parent) as directory:
        package = Path(directory) / IMAGE.name
        sums = package.with_name('SHA256SUMS.txt')
        package.write_bytes(image)
        sums.write_text(f'{digest}  {IMAGE.name}\n')
        package.replace(IMAGE)
        sums.replace(IMAGE.with_name(sums.name))
    print(f'{sum(map(len, sections.values()))} overlay bytes, {digest}  {IMAGE.name}')


if __name__ == '__main__':
    main()
