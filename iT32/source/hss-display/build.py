"""Build the HSS display overlay against the pinned quick-select release."""
from pathlib import Path
from hashlib import sha256, md5
import argparse
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PIN = '5e8375c1b21aaff5c90f3f5d877a84ef0ad8bbfd780e8881b65bd53cc5433cce'
START = 0x0800c000
POCKET = 0x080abe90
SITES = {
    0x080298ea: ('80481a21', 'bl hss_report'),
    0x080548f6: ('99f80e10', 'bl check_sync'),
    0x08054b30: ('98f80e00', 'bl displayed_sync'),
    0x0805988a: ('012805d0', 'b.w layout_sync'),
}

def build(base, output, zig):
    raw = base.read_bytes()
    assert sha256(raw).hexdigest() == PIN
    image = bytearray(raw)
    sections = []
    asm = (HERE / 'sync.S').read_text()
    for address, (_, source) in SITES.items():
        name = f'.p{address:x}'
        asm += f'\n.section {name},"ax",%progbits\n{source}\n'
        sections.append(f'{name} {address:#x} : {{ *({name}) }}')
    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        (wd/'hooks.S').write_text(asm)
        (wd/'code.ld').write_text('SECTIONS {\n'+'\n'.join(sections)+f'\n.text {POCKET:#x} : {{ *(.text*) }}\n}}\n'+
            'layout_manual = 0x0805989b; layout_other = 0x0805988f; layout_visible = 0x080598c7; layout_ttl_visible = 0x08059a0d;\n')
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-nostdlib','-Wl,-T,code.ld','-Wl,-e,check_sync','hooks.S','-o','code'],cwd=wd,check=True)
        elf = (wd/'code').read_bytes()
    table, = struct.unpack_from('<I',elf,32)
    stride, count = struct.unpack_from('<HH',elf,46)
    seen = set()
    for i in range(count):
        _, kind, flags, address, pos, size, *_ = struct.unpack_from('<10I',elf,table+i*stride)
        if not flags & 2 or not size: continue
        assert kind==1 and not flags & 1 and address not in seen
        seen.add(address)
        if address == POCKET:
            assert address + size <= 0x080ac000
            expected = b'\xff'*size
        else:
            expected = bytes.fromhex(SITES[address][0])
        off = address - START
        assert size == len(expected) and raw[off:off+size] == expected, (hex(address),size,len(expected))
        image[off:off+size] = elf[pos:pos+size]
    assert seen == set(SITES) | {POCKET} and image[0xa0000:] == raw[0xa0000:]
    image[0xe1000:0xe1010] = md5(image[:0xe1000]).digest()
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(image)
    digest = sha256(image).hexdigest()
    output.with_name("SHA256SUMS.txt").write_text(f"{digest}  {output.name}\n")
    print(digest, output)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path, help='iT32 BIN from tag it32-v1.18-quick-select')
    parser.add_argument('output', type=Path)
    parser.add_argument('--zig', default='zig', help='Zig executable name or absolute path')
    args = parser.parse_args()
    build(args.base, args.output, args.zig)
