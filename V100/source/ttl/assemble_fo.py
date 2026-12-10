"""Assemble F/O machine code and compare all five edit regions to the release manifest."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import shlex
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from local_ttl import BASE, PINS, filename, pinned

HERE = Path(__file__).resolve().parent
STATE = 0x1000fe88
PAYLOAD = 0xb4c00
MODELS = {
    'F': SimpleNamespace(sync=0x20000512, header=0x40, zero=(11,2), send=0xced8,
                         delay=0x1d094, sites=(0x117aa,0x119d4)),
    'O': SimpleNamespace(sync=0x2000055c, header=0x50, zero=(10,9), send=0xc434,
                         delay=0x1c56c, sites=(0x10c56,0x10e8e)),
}
# B6 original sync fork / continuation, its literal, original TX start,
# first shared literal, original sync literal. All are file offsets.
LAYOUT = {'F': (0x11850, 0x118a2, 0x11ad0, 0xb4ce6, 0xb4d64, 0xb4d70),
          'O': (0x10d18, 0x10d66, 0x10f88, 0xb4cfc, 0xb4d78, 0xb4d88)}


def branch(site,target,link):
    delta=target-site-4
    assert not delta%2 and -0x1000000<=delta<0x1000000
    sign=(delta>>24)&1
    j1=1^sign^(delta>>23&1)
    j2=1^sign^(delta>>22&1)
    return struct.pack('<HH',0xf000|sign<<10|(delta>>12&1023), (0xd000 if link else 0x9000)|j1<<13|j2<<11|(delta>>1&2047))

def sections(elf):
    start, = struct.unpack_from('<I', elf, 32)
    stride, count, names = struct.unpack_from('<HHH', elf, 46)
    headers = [struct.unpack_from('<10I', elf, start+i*stride) for i in range(count)]
    strings = headers[names][4]
    result = {}
    for name, kind, flags, va, at, size, *_ in headers:
        if flags & 2 and size:
            section = elf[strings+name:].split(b'\0', 1)[0].decode()
            assert kind == 1 and section in ('.shoe', '.tx', '.gap')
            result[section] = (va-BASE, elf[at:at+size])
    return result


def payload(m, parent, linker):
    s = MODELS[m]
    shoe, resume, shoe_literal, tx, state, sync = LAYOUT[m]
    gap = sync+4  # only obsolete TX SEND/DELAY constants and reserved TTL tail
    delta = lambda pc, addr: addr - ((pc+4) & ~3)
    for slot, val in [(shoe_literal, s.sync), (state, STATE), (sync, s.sync)]:
        assert struct.unpack_from('<I', parent, slot)[0] == val, (m, hex(slot))
    defines = dict(HEADER=s.header, ZERO=s.zero[0], HSS_ZERO=s.zero[1],
                   SHOE_SYNC_DELTA=delta(shoe+0x38, shoe_literal),
                   STATE_DELTA=delta(tx+16, state), SYNC_DELTA=delta(tx+28, sync))
    if m == 'F':
        defines['FUJI'] = 1
    symbols = dict(send=s.send, delay=s.delay, modes=PAYLOAD+12)
    layout = ''.join(f'{name} = {BASE+off+1};\n' for name, off in symbols.items())
    layout += 'SECTIONS {\n' + ''.join(f'.{k} {BASE+v} : SUBALIGN(2) {{ *(.{k}) }}\n'
                                      for k, v in [('shoe', shoe), ('tx', tx), ('gap', gap)]) + '}\n'
    with TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t/'link.ld').write_text(layout)
        subprocess.run(['clang', '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', '-c', HERE/'tx.S',
                        '-o', 'tx.o', *[f'-D{k}={v}' for k, v in defines.items()]], cwd=t, check=True)
        subprocess.run([*linker, '--fatal-warnings', '-T', 'link.ld',
                        '-e', 'shoe', 'tx.o', '-o', 'tx.elf'], cwd=t, check=True)
        parts = sections((t/'tx.elf').read_bytes())
    edits = []
    for name, off, end in [('.shoe', shoe, resume), ('.tx', tx, state), ('.gap', gap, 0xb4da0)]:
        actual, code = parts[name]
        assert actual == off and off+len(code) <= end
        if name == '.shoe':
            code += b'\x00\xbf'*((end-off-len(code))//2)
            assert off+len(code) == resume
        edits.append((off, parent[off:off+len(code)], code))
    for site, entry in zip(s.sites, (tx+4, tx+8)):
        edits.append((site, branch(site, PAYLOAD+8, True), branch(site, entry, True)))
    return sorted(edits)



if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-dir', required=True, type=Path, help='previous release images')
    p.add_argument('--linker', default='ld.lld', help='ld.lld or e.g. "zig ld.lld"')
    args = p.parse_args()
    if not __debug__: p.error('Assertions required')
    manifest = json.loads((HERE/'release.json').read_text())
    for mount in MODELS:
        data = pinned(args.input_dir / filename(mount), PINS[mount])
        rows = [dict(offset=hex(off), before=before.hex(), after=after.hex())
                for off, before, after in payload(mount, data, shlex.split(args.linker))]
        assert rows == manifest[mount]['tx_edits'], mount
        print(mount, 'assembled TX matches release records')
