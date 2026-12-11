"""Build an integration witness for the RC9 Main Gr rail and shared image bank."""

import argparse
import json
import os
from pathlib import Path
from runpy import run_path
import struct
import subprocess
import sys
import tempfile

from assemble import BASE, HERE, ICON_BITMAP, PORT, TOOLS, audit_fonts, audit_images, pack_cf5
from rollout_ttl import MOUNTS, NIKON, SONY_CAP, apply as apply_ttl, input_name, sha, unique

OUT = HERE / 'rollout/gr-ttl'
GR_LIST = {'C': 0x20001600, 'S': 0x20001604, 'F': 0x200015b4, 'O': 0x20001600}
STYLE_ANCHOR = bytes.fromhex('4ff400301f907e48')
STYLE_CONTEXT = bytes.fromhex('04aa4ff400312046')
RLE_LOOP = bytes.fromhex('02cecfb2090a0a0a130a00f8011b00f8012b00f8013b013ff7d1a842f0d3')
FONT_TOOL = HERE.parent / 'rc7/preset-font-n/overlay.py'


def link(mount, parent, cf5):
    sys.path[:0] = [str(TOOLS), str(PORT / 'groups/ui')]
    from build_ui import DIS, elf

    start, stub = cf5['offset'], cf5['stub']
    bank = start + 1600
    tile = unique(parent, STYLE_ANCHOR)
    bar_hook = tile - 12
    assert parent[bar_hook-8:bar_hook] == STYLE_CONTEXT
    style, = DIS.disasm(parent[bar_hook:bar_hook+4], BASE + bar_hook)
    assert style.mnemonic == 'bl'
    run_hook = unique(parent, RLE_LOOP)
    assert run_hook == stub + 46
    records = json.loads((PORT / 'groups/ui/candidate/manifest.json').read_text())
    native = records[mount]['primitives']
    symbols = dict(gr_bar_style=int(style.op_str[1:], 0) | 1, group=native['group'],
                   focused=native['focused'], cf5_pixels=(BASE + run_hook + 10) | 1)
    sections = [('rc9.gr_bar_hook', bar_hook, 4, '*(.rc9.gr_bar_hook)'),
                ('rc9.cf5_run', run_hook, 4, '*(.rc9.cf5_run)'),
                ('overlay', bank, stub-bank, '*(.text.gr_bar_highlight .text.cf5_decode_run)')]
    script = [f'{sym} = {addr:#x};' for sym, addr in symbols.items()]
    script += ['SECTIONS {'] + [f'.{name} {BASE+offset:#x} : {{ {recipe} }}'
                               for name, offset, _, recipe in sorted(sections, key=lambda section: section[1])]
    script += ['/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }']
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work = Path(tmp)
        env = dict(os.environ, TMPDIR=tmp, ZIG_GLOBAL_CACHE_DIR=tmp, ZIG_LOCAL_CACHE_DIR=tmp)
        (work / 'gr.ld').write_text('\n'.join(script))
        subprocess.run(['clang', '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4',
                        f'-DRC9_GR_LIST={GR_LIST[mount]:#x}', f'-DRC9_CF5_DATA={BASE+start:#x}',
                        '-c', HERE / 'routes.S', '-o', 'routes.o'], cwd=work, env=env, check=True)
        subprocess.run([TOOLS / 'ziglang/zig', 'ld.lld', '-T', 'gr.ld', '-e', '0', 'routes.o',
                        '-o', 'gr.elf'], cwd=work, env=env, check=True)
        linked, _ = elf((work / 'gr.elf').read_bytes())
    writes = []
    for name, offset, limit, _ in sections:
        header, payload = linked['.' + name]
        assert header[3] == BASE + offset and 0 < len(payload) <= limit
        writes.append((offset, payload))
    return bank, writes


def build(mount, parent, nikon):
    assert sha(nikon) == NIKON
    patched_ttl, ranges = apply_ttl(mount, parent, nikon)
    extra = json.loads((PORT / 'space/extra-banks.json').read_text())[mount]
    start, end = extra['offset'], extra['stub']
    bank, writes = link(mount, parent, extra)
    packed = pack_cf5(parent, start, end)
    assert start + len(packed) == bank
    result = bytearray(patched_ttl)
    for offset, payload in [(start, packed), *writes]:
        limit = offset + len(payload)
        assert 0x100 <= offset < limit <= 0xb8000
        assert not any(offset < hi and lo < limit for lo, hi in ranges)
        result[offset:limit] = payload
        ranges.append((offset, limit))
    result = bytes(result)

    icon_start, icon_end = ICON_BITMAP
    icon = nikon[icon_start:icon_end]
    icon_start = unique(parent, icon)
    assert result[icon_start:icon_start+len(icon)] == icon
    assert result[:0x100] == parent[:0x100] and result[0xb8000:] == parent[0xb8000:]
    if mount == 'S':
        assert all(result[addr:addr+2] == opcode for addr, opcode in SONY_CAP.items())

    used = [(bank, end)]
    fonts = run_path(str(FONT_TOOL))
    callbacks = struct.unpack_from('<II', parent, MOUNTS[mount][3] - BASE)
    fonts['inventory'].__globals__['CALLBACKS'] = callbacks
    fonts['CALLBACKS'] = callbacks
    faces = audit_fonts(parent, fonts, used)
    assert faces and audit_fonts(result, fonts, used) == faces
    images = audit_images(parent, used, mount=mount)
    assert audit_images(result, used, cf5_packed=True, mount=mount) == images
    return result, dict(mount=mount, feature='Main Gr highlight and TTL only, NOT RC9', base_sha256=sha(parent),
                        sha256=sha(result), changed_ranges=sorted(ranges), font_faces_audited=faces,
                        image_descriptors=sorted(images), icon_range=[icon_start, icon_start+len(icon)],
                        cf5_bank=used[0], cf5_descriptor=extra['descriptor'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('live_v100', type=Path)
    parser.add_argument('--mounts', nargs='+', choices=MOUNTS, default=tuple(MOUNTS))
    options = parser.parse_args()
    nikon = (HERE / 'integration-n/candidate/V100N_V1.05.bin').read_bytes()
    for mount in options.mounts:
        name = input_name(mount)
        destination = OUT / mount
        destination.mkdir(parents=True, exist_ok=True)
        result, manifest = build(mount, (options.live_v100 / name).read_bytes(), nikon)
        (destination / (name + '.gr-ttl-only')).write_bytes(result)
        (destination / 'build.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(mount, manifest['sha256'], flush=True)
