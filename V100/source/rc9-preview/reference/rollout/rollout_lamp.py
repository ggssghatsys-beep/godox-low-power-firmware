"""Relink the RC9 modeling-light views over the four live Quick overlays."""

import argparse
from itertools import combinations
import json
import os
from pathlib import Path
from runpy import run_path
import struct
import subprocess
import sys
import tempfile

from assemble import BASE, HERE, PORT, TOOLS, assign, audit_fonts, audit_images
from rollout_gr import FONT_TOOL
from rollout_ttl import MOUNTS, input_name, sha, unique
from rollout_zoom import LEGACY_ZOOM, OUT as ZOOM_OUT, PADDING, SITES

OUT = HERE / 'rollout/lamp-zoom-gr-ttl'
QUICK_OVERRIDE = dict(C=0x7a90c, S=0x7a898, F=0x7a908, O=0x79bc4)
SOURCES = PORT / 'ui/rc7/lamp-n'


def change(body, old, new):
    assert body.count(old) == 1, old
    return body.replace(old, new)


def lamp_source():
    body = (SOURCES / 'lamp.c').read_text()
    for literal, replacement in {
        '0x08044cc0': 'lamp_off_text', '0x080790d4': 'BACK_FONT',
        '0x0807c860': 'FACE', '0x08049050': 'BACK_TEXT', '0x0801bedd': 'sync_text',
    }.items():
        assert literal in body
        body = body.replace(literal, replacement)
    body = '#define lamp_off_text "Master off"\n#define sync_text "Sync"\n' + body
    body = body.replace('(const char *)lamp_off_text', 'lamp_off_text').replace('(const char *)sync_text', 'sync_text')
    body = change(body, 'if(!p->view) return;\n    unsigned col=x>=236?x-236:x;\n    unsigned n=y-72;\n'
                  '    if (col-31<138 && n<295) p->rail=n%59<31;\n    if(i>=17) return;',
                  'if(!p->view || i>=17 || (unsigned)x<32 || (unsigned)x>=456) return;\n'
                  '    p->rail=1;')
    body = change(body, 'if(col-18<204 && state(g)>0) p->initial=level(g);', 'p->initial=level(g);')
    body = change(body, 'int x=*(int16_t *)(d+8), y=*(int16_t *)(d+10);\n    p->start_x=x;p->start_y=y;',
                  'int x=*(int16_t *)(d+8);\n    p->start_x=x;p->start_y=*(int16_t *)(d+10);')
    body = change(body, 'if(p->axis!=1 || n<64 || n<2*p->max_y) return;\n    if(dx<0)',
                  'if(p->axis!=1 || n<64 || n<2*p->max_y) return;\n'
                  '    unsigned x=p->start_x;\n'
                  '    if(dx>0 ? x>=32 : (x<456 || x>=480)) return;\n    if(dx>0)')
    body = change(body, 'else if(dx>=112 && dx>=4*p->max_y', 'else if(n>=112 && n>=4*p->max_y')
    body = change(body, 'if(peak-dx>12) p->peak_x=512;\n            else if(dx>peak) p->peak_x=dx;',
                  'if(peak!=512) {\n'
                  '                if(peak+dx>12) p->peak_x=512;\n'
                  '                else if(-dx>peak) p->peak_x=-dx;\n'
                  '            }')
    body = change(body, '(p->axis==2 || p->rail)', 'p->rail')
    body = change(body, '(p->axis==2?-dy:dx)/16', '(p->axis==2?-dy:dx)/10')
    body = change(body, 'pane(p,p->view-1);else leave(p,d,0)', 'pane(p,0);else leave(p,d,0)')
    body += '''
typedef struct { Listener callback; Obj data; uint8_t filter; } Hook;
int rollout_lamp_back(void) {
    if (BYTE(MAIN_UI+7)!=5) return 0;
    Obj root=WORD(MAIN_UI+0x64);
    Obj panel=root ? child(root,-1) : 0;
    Obj spec=panel ? WORD(panel+8) : 0;
    Hook *hook=spec ? (Hook *)WORD(spec+12) : 0;
    if (!hook || hook->callback!=cleanup || hook->filter!=33) return 0;
    Page *p=(Page *)hook->data;
    if (p->panel!=panel) return 0;
    if (p->view) pane(p,0);
    else leave(p,ENCODER,0);
    return 1;
}
'''
    return body


def load_manifest(path):
    return json.loads(path.read_text())


def spare_palette(mount, stock, base):
    # This CF5 decoder reads RGB565+A entries using the stored pixel indices.
    # The zero-filled suffix after the highest index is available to the linker.
    profile = load_manifest(PORT / 'space/resource-banks.json')[mount]
    picture = profile['resources'][-1]
    offset = picture['offset']
    end = offset + 256 * 3
    stop = end + picture['width'] * picture['height']
    indices = base[end:stop]
    colors = max(indices) + 1
    assert colors == picture['colors'] and indices == stock[end:stop]
    start = (offset + colors * 3 + 3) & ~3
    assert stock[start:end] == base[start:end] == bytes(end - start)
    return start, end


def place_lamp(blocks, slots):
    size = sum(size for size, *_ in blocks)
    capacity = [end - start for start, end in slots]
    # Prefer fewer banks, then leave the largest total capacity unallocated.
    for count in range(1, len(slots) + 1):
        for indices in sorted(combinations(range(len(slots)), count),
                              key=lambda choice: sum(capacity[i] for i in choice)):
            if sum(capacity[i] for i in indices) < size:
                continue
            banks = [slots[i] for i in indices]
            try:
                layout = assign(blocks, banks)
            except ValueError:
                continue
            return [(bank, sections) for bank, sections in zip(banks, layout) if sections]
    raise ValueError(f'Cannot place {size} bytes of lamp payload in {capacity}')


def elf(data):
    start, = struct.unpack_from('<I', data, 32)
    stride, count, strings = struct.unpack_from('<3H', data, 46)
    headers = [struct.unpack_from('<10I', data, start+stride*index) for index in range(count)]

    def contents(header):
        return data[header[4]:header[4]+header[5]]

    def text(table, index):
        return table[index:table.index(0,index)].decode()

    names = contents(headers[strings])
    sections, symbols = {}, {}
    for header in headers:
        contents_bytes = contents(header)
        sections[text(names, header[0])] = header, contents_bytes
        if header[1] == 2:
            table = contents(headers[header[6]])
            for index, addr, _, _, _, section in struct.iter_unpack('<3IBBH', contents_bytes):
                if index and section:
                    symbols[text(table, index)] = addr
    return sections, symbols


def build(mount, stock, base, manifest):
    sys.path[:0] = [str(TOOLS), str(PORT / 'radio')]
    from quick_build import describe, profile
    from overlay import target

    assert sha(stock) == manifest['base_sha256'] and sha(base) == manifest['sha256']
    old = load_manifest(PORT / f'radio/quick-drawer/{mount}.json')
    drawer, quick, gestures = old['edits']
    for edit in old['edits']:
        after = bytearray.fromhex(edit['after'])
        lo, hi = edit['start'], edit['end']
        if edit is quick:
            offset = QUICK_OVERRIDE[mount] - lo
            assert after[offset:offset+2] == bytes.fromhex('00f0')
            after[offset:offset+4] = bytes.fromhex('012000bf')
        assert base[lo:hi] == bytes(after), (mount, edit['name'])
    settings, fn, ram = describe(mount)
    assert target(base, settings) == fn['listen']
    assert target(base, drawer['start']) == quick['start'] + 4
    native = load_manifest(PORT / f'ui/rc2/drawer/candidate/{mount}.json')['symbols']
    fn.update({name: native[name] - BASE - 1 for name in ('set_font', 'add_state', 'clear_state', 'editing', 'navigate')})
    nikon, profile_bytes = profile('N'), profile(mount)
    fn.update(zero=unique(profile_bytes, nikon[0x316b4:0x316c4]),
              remove_style=unique(profile_bytes, nikon[0x353b0:0x353c0]))
    ram.update(FACE=SITES[mount][6], BACK_FONT=native['back_font'], BACK_TEXT=native['back_symbol'])
    key = manifest['menu_key'] + 56
    fn.update(key_fallback=target(base, key), key_done=key+92)
    _, retired, refresh, edge, choose = LEGACY_ZOOM[mount]
    candidates = [manifest['cf5_bank'], *PADDING[mount], (retired, retired+640), (refresh, refresh+208),
                  (edge+4, edge+184), (choose, choose+44)]
    if mount in ('S', 'F'):
        candidates.append(spare_palette(mount, stock, base))
    slots = [(quick['start']+36, quick['end']), (gestures['start'], gestures['end'])]
    for lo, hi in candidates:
        high = max([lo, *(end for start, end in manifest['changed_ranges'] if start < hi and lo < end)])
        start = (high+3)&~3
        if hi-start >= 8:
            slots.append((start, hi))
    icon_start, icon_end = manifest['icon_range']
    for lo, hi in slots:
        assert hi <= icon_start or icon_end <= lo
        assert all(hi <= start or end <= lo for start, end in manifest['changed_ranges'])
    entry = quick['start']
    stores = [('entry', entry, entry+36, '*(.entry)'), ('key', key, key+4, '*(.lamp.key_hook)')]

    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work = Path(tmp)
        env = dict(os.environ, TMPDIR=tmp, ZIG_GLOBAL_CACHE_DIR=tmp, ZIG_LOCAL_CACHE_DIR=tmp)
        (work / 'model.h').write_text(''.join(f'#define {name} {value:#x}\n' for name, value in ram.items()))
        (work / 'lamp.c').write_text(lamp_source())
        pane = (SOURCES / 'pane.S').read_text().replace('0x0807c860', 'FACE').replace('0x08084db0', 'FACE')
        (work / 'pane.S').write_text('#include "model.h"\n' + pane)
        source = (PORT / 'ui/rc4/lamp-n/entry.S', SOURCES / 'tracks.S', work / 'pane.S', work / 'lamp.c', HERE / 'rollout_lamp.S')
        objs = [path.name + '.o' for path in source]
        blocks = []
        for path, obj in zip(source, objs):
            flags = ['clang', '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', '-Oz',
                     '-mllvm', '-enable-machine-outliner=always', '-ffreestanding', '-fomit-frame-pointer', '-fno-inline-functions',
                     '-ffunction-sections', '-fdata-sections', '-I', tmp, '-I', PORT / 'radio', '-Wall', '-Werror']
            subprocess.run([*flags, '-c', path, '-o', obj], cwd=work, env=env, check=True)
            sections, _ = elf((work / obj).read_bytes())
            for name, (header, payload) in sections.items():
                if header[2] & 2 and payload and name.startswith(('.text.', '.rodata.')):
                    blocks.append((len(payload), max(2, header[8]), name, obj))
        assert sum(size for size, *_ in blocks) <= sum(hi-lo for lo, hi in slots), (
            mount, sum(size for size, *_ in blocks), sum(hi-lo for lo, hi in slots))
        parts = place_lamp(sorted(blocks, reverse=True), slots)
        stores += [(f'bank{index}', lo, hi, ' '.join(contents))
                   for index, ((lo, hi), contents) in enumerate(parts)]
        script = [f'{name} = {BASE+offset+1:#x};' for name, offset in fn.items()]
        script += ['SECTIONS {'] + [f'.{name} {BASE+lo:#x} : {{ {contents} }}'
                                    for name, lo, _, contents in sorted(stores, key=lambda field: field[1])]
        script += ['/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }']
        (work / 'lamp.ld').write_text('\n'.join(script))
        subprocess.run([TOOLS / 'ziglang/zig', 'ld.lld', '-T', 'lamp.ld', '-e', 'quick_table', *objs,
                        '-o', 'lamp.elf'], cwd=work, env=env, check=True)
        sections, symbols = elf((work / 'lamp.elf').read_bytes())

    result = bytearray(base)
    used = []
    for name, lo, hi, _ in stores:
        header, payload = sections['.' + name]
        end = lo+len(payload)
        assert header[3] == BASE+lo and 0x100 <= lo < end <= hi <= 0xb8000
        result[lo:end] = payload
        if name != 'key':
            used.append((lo, end))
    result = bytes(result)
    assert symbols['quick_table'] == BASE+entry+1
    assert result[:0x100] == stock[:0x100] and result[0xb8000:] == stock[0xb8000:]
    assert result[icon_start:icon_end] == stock[icon_start:icon_end]
    fonts = run_path(str(FONT_TOOL))
    callbacks = (int.from_bytes(stock[MOUNTS[mount][3]-BASE+offset:MOUNTS[mount][3]-BASE+offset+4], 'little')
                 for offset in (0, 4))
    fonts['inventory'].__globals__['CALLBACKS'] = fonts['CALLBACKS'] = tuple(callbacks)
    for image in (base, result):
        assert audit_fonts(image, fonts, used) == manifest['font_faces_audited']
        assert sorted(audit_images(image, used, cf5_packed=True, mount=mount)) == manifest['image_descriptors']
    manifest.update(feature='Lamp / Zoom / Main Gr / TTL integration witness, NOT full RC9',
                    predecessor_sha256=sha(base), sha256=sha(result), lamp=ram,
                    lamp_banks=used[1:],
                    lamp_symbols={name: symbols[name] for name in ('pane', 'radio_open_tile', 'rollout_lamp_back')},
                    changed_ranges=sorted([*map(tuple, manifest['changed_ranges']), *used]))
    return result, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('live_v100', type=Path)
    parser.add_argument('--mounts', nargs='+', choices=MOUNTS, default=tuple(MOUNTS))
    args = parser.parse_args()
    for mount in args.mounts:
        name = input_name(mount)
        source = ZOOM_OUT / mount
        dest = OUT / mount
        dest.mkdir(parents=True, exist_ok=True)
        result, manifest = build(mount, (args.live_v100 / name).read_bytes(),
                                 (source / (name + '.zoom-gr-ttl-only')).read_bytes(),
                                 load_manifest(source / 'build.json'))
        (dest / (name + '.lamp-zoom-gr-ttl-only')).write_bytes(result)
        (dest / 'build.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(mount, manifest['sha256'], flush=True)
