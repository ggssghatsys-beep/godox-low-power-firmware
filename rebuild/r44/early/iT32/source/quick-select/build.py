"""Build the quick-select overlay against the pinned menu-step release."""
from pathlib import Path
from hashlib import sha256, md5
import argparse
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PIN = '83dea529ce246bf2131b61546b30948febf0a1ccbbe8b980d50f504ec89ff642'
START = 0x0800c000
POCKET = 0x080abe14
SITES = {
    0x08013b54: ('fbf7e2f8', 'bl ttl'), 0x08013c58: ('fbf760f8', 'bl ttl'),
    0x08013d7e: ('faf7cdff', 'bl ttl'), 0x08013b64: ('fcf790fe', 'bl manual'),
    0x08013c66: ('fcf70ffe', 'bl manual'), 0x08013d8c: ('fcf77cfd', 'bl manual'),
    0x080ab43c: ('f3f7b6fa', 'bl remote'),
    # Latched release consumes the press. Without a hold sample let the
    # ordinary click handler run, including at the sampling boundary.
    0x0808f870: ('8008', '.hword 0xe008'),
    # First explicit preview of an unknown target turns it ON, then OFF on
    # release. Neighbouring groups are muted only if we know they were ON.
    0x0808f86a: ('79b9', '.hword 0xe00f'),
    0x0808f8c0: ('2146002f18bf79193846097818bf0120081ab0fa80f1', '''cbz r7,1f
 ldrb r1,[r7,r5]
 cmp r1,#2
 ite lo
 movlo r1,#32
 movhs r1,#0
 b 2f
1: ldrb r0,[r4]
 clz r1,r0
 nop
2:''')}

def build(base, output, zig):
    raw = base.read_bytes()
    assert sha256(raw).hexdigest() == PIN
    image = bytearray(raw)
    sections = []
    asm = (HERE / 'focus.S').read_text()
    for address, (_, source) in SITES.items():
        name = f'.p{address:x}'
        asm += f'\n.section {name},"ax",%progbits\n{source}\n'
        sections.append(f'{name} {address:#x} : {{ *({name}) }}')
    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        (wd/'hooks.S').write_text(asm)
        (wd/'code.ld').write_text('SECTIONS {\n'+'\n'.join(sections)+f'\n.text {POCKET:#x} : {{ *(.text*) }}\n}}\n'+
            'output_gate = 0x080a2f27; head_off = 0x08013e15; old_trigger_gate = 0x0809e9ad;\n')
        subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-nostdlib','-Wl,-T,code.ld','-Wl,-e,ttl','hooks.S','-o','code'],cwd=wd,check=True)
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
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(image)
    print(sha256(image).hexdigest(),output)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path, help='BIN from tag it32-v1.18-step-menu')
    parser.add_argument('output', type=Path)
    parser.add_argument('--zig', default='zig', help='Zig executable name or absolute path')
    args = parser.parse_args()
    build(args.base, args.output, args.zig)
