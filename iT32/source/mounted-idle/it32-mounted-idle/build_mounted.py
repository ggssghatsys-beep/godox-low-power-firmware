"""Build the iT32 master and attached-X5 update from the pinned shallow-idle image."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / 'it32-shallow-idle'))
import build_idle as previous

perf = previous.perf
PARENT = previous.IMAGE
IMAGE = HERE / 'candidate' / PARENT.name
PIN = '69df9e6e13b921dd381689a05bbcde4714c685b5bcfa21cf2d106be20c45c29e'
DISPATCH_HOOK = 0x08055d7e
SECTIONS = {DISPATCH_HOOK, 0x0808d78c, 0x0808f55c, 0x08093c2c}
HOOKS = (
    (0x0808d21e, 'c8f78ebd', 'resume_dispatch'),
    (0x0802fd42, 'ebf7b6bf', 'tim6_tail'),
    (0x08093994, '0346032b', 'mounted_route'),
    (0x0808d6a8, '10f0804f', 'mounted_final'),
)


def candidate():
    parent = PARENT.read_bytes()
    if sha256(parent).hexdigest() != PIN:
        raise ValueError('Unexpected input firmware')
    with TemporaryDirectory(prefix='it32-mounted-') as folder:
        elf = Path(folder) / 'idle.elf'
        run([perf.thumb.ZIG, 'cc', '-target', 'thumb-freestanding-eabi', '-mcpu=cortex_m4',
             '-ffreestanding', '-nostdlib', '-Wl,--no-gc-sections', '-Wl,-e,master_enter',
             f'-Wl,-T,{HERE / "idle.ld"}', HERE / 'master.S', HERE / 'sender.S',
             HERE / 'mounted.S', '-o', elf], check=True)
        sections, symbols = perf.pkg.contents(elf)
    if set(sections) != SECTIONS:
        raise ValueError('Unexpected overlay layout')
    edits = [(addr, bytes.fromhex('77f11582') if addr == DISPATCH_HOOK else b'\xff' * len(code), code)
             for addr, code in sections.items()]
    for addr, expected, name in HOOKS:
        edits.append((addr, bytes.fromhex(expected), perf.thumb.branch(addr, symbols[name])))
    image = bytearray(parent)
    perf.pkg.apply(image, edits)
    perf.pkg.seal(image, parent)
    return bytes(image), sections


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Build with assertions enabled')
    image, sections = candidate()
    digest = sha256(image).hexdigest()
    IMAGE.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=IMAGE.parent) as folder:
        binary = Path(folder) / IMAGE.name
        sums = binary.with_name('SHA256SUMS.txt')
        binary.write_bytes(image)
        sums.write_text(f'{digest}  {IMAGE.name}\n')
        binary.replace(IMAGE)
        sums.replace(IMAGE.with_name(sums.name))
    print(digest, IMAGE.name)
