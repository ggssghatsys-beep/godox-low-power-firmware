#!/usr/bin/env python3
"""Build the five select-light experimental images over the frozen ordinary RC1."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = ROOT / 'integration/ordinary-rc1'
sys.path.insert(0, str(HERE.parent / 'ui'))
from build_ui import BASE, DIS, WORK, branch, elf

PINS = {
    'C': 'ef249f69d21df72989f92392a49d45cd4df8f0b5dcde6671e57567e307467ab6',
    'F': 'd7f8e64595c78e6bac8914ec0d37f0755dade1e2abf6e9375ce6898c71cfec03',
    'N': '425c27160dd006c2c4b3e68cca4db4bb33a83e8db0a2c73c3a7eb13fd6604525',
    'O': '1ff98ae8af8a838776f94f469cada52ce27d8e215e9bb2693092d659bb5722ce',
    'S': '333915f0e28ecc023a1fbdd0366fcd7c58ef18f62c0590ea285a7f46a5d45d1b',
}
SOURCES = ('shim.c', 'page.c', 'select_font.S', 'backend.c')
FLAGS = ('-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', '-mthumb', '-Oz',
         '-ffreestanding', '-fno-builtin', '-fno-unwind-tables', '-ffunction-sections',
         '-fdata-sections', '-Wall', '-Werror')


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(path):
    return json.loads((ROOT / path).read_text())


def prepare(m, image):
    defs = dict(record('groups/ui/candidate/manifest.json')[m]['primitives'])
    defs['drawer_ui'] = defs['ui_busy'] - 2
    for name, addr in zip(('font_get_dsc', 'font_get_bmp'),
                          struct.unpack_from('<II', image, defs['font'] - BASE)):
        require(BASE < addr < BASE + len(image) and addr & 1, (m, name, addr))
        defs[name] = addr
    step = record(f'link/step/candidate/{m}.json')['edits']
    for edit in step:
        require(image.startswith(bytes.fromhex(edit['after']), int(edit['offset'], 0)),
                (m, edit['name'], 'Step preimage'))
    payload, = [e for e in step if e['name'] == 'step_payload']
    start = int(payload['offset'], 0)
    site = start + 2
    call, = DIS.disasm(image[site:site+4], BASE + site)
    require(image[start:site] == b'\x08\xb5' and call.mnemonic == 'bl', (m, 'Step call'))
    callee = int(call.op_str[1:], 0)
    require(BASE + site + 4 <= callee < BASE + start + len(payload['after'])//2, (m, 'Step target'))
    defs['install_step'] = callee | 1
    # Only suffix space in decoded UI resources, beyond the RC1 component edits.
    claims = record('space/reservations.json')['reservations'][m]
    extra = record('space/extra-banks.json')[m]
    gr_end = next(c['end'] for c in claims if c['owner'] == 'gr-oem-entry')
    spans = [(gr_end, extra['groups_ui_start'])]
    spans += [(c['start'], c['end']) for c in claims
              if c['owner'] in ('groups-ui', 'integration-native-page')]
    edits = record('integration/ordinary-rc1/manifest.json')[m]['edits']
    regions = []
    for lo, hi in sorted(spans):
        end = max([lo] + [e['end'] for e in edits if e['component'] not in ('pictures', 'pictures-rle')
                          and e['start'] < hi and lo < e['end']])
        lo = (end + 3) & ~3
        if hi > lo:
            require(image[lo:hi] == b'\xff'*(hi-lo), (m, hex(lo), 'occupied UI resource tail'))
            regions.append((lo, hi))
    return defs, site, regions


def link(m, tmp, defs, regions, clang, zig):
    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=tmp, env=dict(os.environ, TMPDIR=str(tmp),
                       ZIG_LOCAL_CACHE_DIR=str(tmp), ZIG_GLOBAL_CACHE_DIR=str(tmp)))

    blocks = []
    objects = []
    for src in SOURCES:
        obj = src + '.o'
        objects.append(obj)
        run(clang, *FLAGS, '-DSELECT_LIGHT_MOUNT=' + str(ord(m)), '-c', HERE/src, '-o', obj)
        for name, (h, _) in elf((tmp/obj).read_bytes())[0].items():
            if not h[2] & 2 or not h[5] or name.startswith('.ARM.exidx'):
                continue
            require(not h[2] & 1 and h[1] == 1, (src, name, 'unexpected mutable or special section'))
            blocks.append((h[5], max(1, h[8]), obj, name))
    # Largest first, smallest fitting span first. Respect alignment at the VMA.
    ends = [lo for lo, _ in regions]
    placement = [[] for _ in regions]
    for length, align, obj, name in sorted(blocks, reverse=True):
        fits = []
        for i, (_, hi) in enumerate(regions):
            end = ((ends[i] + align-1) & -align) + length
            if end <= hi:
                fits.append((hi-end, i, end))
        require(fits, (m, name, length, 'remaining', [hi-e for (_, hi), e in zip(regions, ends)]))
        _, i, ends[i] = min(fits)
        placement[i].append(f'{obj}({name})')
    lines = [f'{k} = 0x{v:x};' for k, v in defs.items()] + ['SECTIONS {']
    for i, items in enumerate(placement):
        if items:
            lines.append(f'.p{i} 0x{BASE + regions[i][0]:x} : {{ ' + ' '.join(items) + ' }')
    lines += ['/DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }']
    (tmp/'image.ld').write_text('\n'.join(lines))
    run(zig, 'ld.lld', '-T', 'image.ld', '-e', 'install_select_light', *objects, '-o', 'image.elf')
    sections, syms = elf((tmp/'image.elf').read_bytes())
    parts = []
    for name, (h, data) in sections.items():
        if h[2] & 2 and h[5]:
            require(name.startswith('.p') and name[2:].isdigit(), (m, name, 'orphan'))
            lo, hi = regions[int(name[2:])]
            require(h[3] == BASE + lo and len(data) <= hi-lo, (m, name, 'overflow'))
            parts.append((name, lo, data))
    return parts, syms


def build(m, tmp, clang, zig):
    source, = PARENT.glob(f'V100{m}_*.bin')
    image = source.read_bytes()
    require(sha(image) == PINS[m], (m, 'wrong RC1'))
    defs, site, regions = prepare(m, image)
    parts, syms = link(m, tmp, defs, regions, clang, zig)
    parts.append(('step_install_call', site, branch(site, (syms['install_select_light'] & ~1) - BASE, True)))
    out = bytearray(image)
    edits = []
    last = 0
    for name, at, data in sorted(parts, key=lambda p:p[1]):
        require(last <= at and at+len(data) <= len(image), (m, name, 'edit bounds'))
        last = at+len(data)
        edits.append(dict(name=name, offset=hex(at), end_exclusive=hex(last),
                          before=image[at:last].hex(), after=data.hex()))
        out[at:last] = data
    names = ('install_select_light', 'select_light_open', 'select_light_available', 'select_light_caption',
             'select_light_enter', 'select_light_exit', 'select_light_ready', 'select_font',
             'font', 'font_get_dsc', 'font_get_bmp', 'install_step')
    return out, dict(file=source.name, base_sha256=PINS[m], sha256=sha(out), edits=edits,
                     entries={k:syms[k] for k in names}, regions=regions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE/'candidate')
    args = parser.parse_args()
    out = args.out.resolve()
    require(HERE in out.parents, 'choose a separate output directory under select-light')
    out.mkdir(parents=True, exist_ok=True)
    require(not any(p.is_symlink() for p in out.iterdir()), 'unexpected symlink in output')
    clang = os.environ.get('V100_CLANG', 'clang')
    zig = os.environ.get('V100_ZIG', WORK/'toolchain/ziglang/zig')
    records = {}
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        tmp = Path(name)
        for m in PINS:
            work = tmp/m
            work.mkdir()
            data, rec = build(m, work, clang, zig)
            (tmp/rec['file']).write_bytes(data)
            records[m] = rec
            print(m, rec['sha256'], flush=True)
        (tmp/'manifest.json').write_text(json.dumps(records, indent=2)+'\n')
        (tmp/'SHA256SUMS.txt').write_text(''.join(f"{v['sha256']}  {v['file']}\n" for v in records.values()))
        for file in tmp.iterdir():
            if file.is_file():
                file.replace(out/file.name)


if __name__ == '__main__':
    main()
