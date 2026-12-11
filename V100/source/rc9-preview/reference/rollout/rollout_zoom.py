"""Link a native-list Zoom witness into the Main Gr/TTL mount witnesses."""

import argparse
import json
import os
from pathlib import Path
from runpy import run_path
import struct
import subprocess
import sys
import tempfile

from assemble import BASE, HERE, PORT, TOOLS, assign, audit_fonts, audit_images
from rollout_gr import FONT_TOOL, GR_LIST, OUT as GR_WITNESSES, build as build_gr
from rollout_ttl import MOUNTS, input_name, sha, unique

OUT = HERE / 'rollout/zoom-gr-ttl'
SITES = {
    'C': (0x200005e4, 0x20000a28, 0x807f57d, 0x200017a4, 0x20000518, 0x8064ae8, 0x80613e8, 0x806e9ac),
    'S': (0x200005e8, 0x20000a2c, 0x807f4f9, 0x200017a8, 0x2000051a, 0x8064a64, 0x8061364, 0x806e928),
    'F': (0x20000598, 0x200009dc, 0x807f569, 0x20001758, 0x200004ca, 0x8064ad4, 0x80613d4, 0x806e998),
    'O': (0x200005e4, 0x20000a28, 0x807e825, 0x200017a4, 0x20000514, 0x8063d90, 0x8060690, 0x806dc54),
}
PADDING = {
    'C': [(0x7cec4, 0x7cff0), (0x7d2a4, 0x7d3f0), (0xb4b7c, 0xb4c00), (0xb4fa0, 0xb5000), (0xb7f04, 0xb8000)],
    'S': [(0x7ce40, 0x7cf6c), (0xb4af8, 0xb4c00), (0xb4fa4, 0xb5000), (0xb7f58, 0xb8000)],
    'F': [(0x7ceb0, 0x7cfdc), (0xb4b68, 0xb4c00), (0xb4fa4, 0xb5000),
          (0x766c4, 0x766f8), (0x7ca94, 0x7cac8)],
    'O': [(0x7c16c, 0x7c298), (0xb3e20, 0xb4c00), (0xb4fa4, 0xb5000), (0xb7f0c, 0xb8000)],
}
LEGACY_ZOOM = {
    'C': (0x7b054, 0x7b3d0, 0x773f4, 0x774c4, 0x77f7c),
    'S': (0x7afd0, 0x7b34c, 0x77370, 0x77440, 0x77f04),
    'F': (0x7b040, 0x7b3bc, 0x773e0, 0x774b0, 0x77f74),
    'O': (0x7a2fc, 0x7a678, 0x7669c, 0x7676c, 0x77224),
}
ASSEMBLY = {'zoom_change', 'zoom_stop', 'zoom_paint', 'reading', 'zoom_fill', 'zoom_glyphs',
            'zoom_touch', 'zoom_encoder', 'zoom_press'}
EVENT_BODY = bytes.fromhex('002804bf0120704710b588b00c4c00900190')
INVALIDATE_BODY = bytes.fromhex('b4f814c0e38a228b618baceb000c')


def link(mount, base, gr_manifest):
    sys.path[:0] = [str(TOOLS), str(PORT / 'groups/ui')]
    from build_ui import elf

    gr, touch, paint, tile, head, digits, unit, signs = SITES[mount]
    entry = unique(base, EVENT_BODY)
    invalidate = unique(base, INVALIDATE_BODY) - 12
    assert base[invalidate:invalidate+8] == bytes.fromhex('2de9f04182b00446')
    native = json.loads((PORT / 'groups/ui/candidate/manifest.json').read_text())[mount]['primitives']
    gr_drawer_hook = unique(base, bytes.fromhex('1cb90621052000f04eff0020b872'))+6
    drawer_ref = (0xb75d8 if mount == 'C' else 0xb761c) + 0x67a
    assert base[drawer_ref+1] & 0xf8 == 0x48
    drawer_slot, = struct.unpack_from('<I', base, ((drawer_ref+4)&~3) + base[drawer_ref]*4)
    assert 0x20000000 <= drawer_slot < 0x20010000
    key_hook = unique(base, bytes.fromhex('15d01a4a1078052817d0')) + 2
    assert base[key_hook-56:key_hook-46] == bytes.fromhex('10b5254c20780b281abf')
    assert base[key_hook+92:key_hook+94] == bytes.fromhex('10bd')
    assert native['ui_busy'] == gr+2
    defs = dict(gr_list=GR_LIST[mount], gr_root=gr+0x68, gr_paint=paint, scene=gr+7, touch=touch,
                role=native['role'], busy=gr+2, drawer=drawer_slot, drawer_root=gr+0x64,
                zoom_tile=tile, zoom_head=head, zoom_rows=16+(mount != 'C'),
                zoom_digits=digits, zoom_unit=unit, zoom_signs=signs, zoom_auto=MOUNTS[mount][3], zoom_local_table=1)
    if mount == 'C':
        defs['zoom_no_head'] = 1
    bank, bank_end = gr_manifest['cf5_bank']
    last = next(hi for lo, hi in gr_manifest['changed_ranges'] if lo == bank)
    old_open, retired, refresh, legacy_edge, choose = LEGACY_ZOOM[mount]
    assert base[old_open:old_open+8] == bytes.fromhex('2de9f04f85b08b46')
    assert base[retired:retired+8] == bytes.fromhex('2de9fe4f05460068')
    assert base[refresh:refresh+8] == bytes.fromhex('2de9f84fdff8c4b0')
    assert base[legacy_edge:legacy_edge+8] == bytes.fromhex('b0b504462a480078')
    assert base[choose:choose+8] == bytes.fromhex('10b581b122eae272')
    retired_slots = [(retired, retired+640), (refresh, refresh+208), (legacy_edge+4, legacy_edge+184), (choose, choose+44)]
    slots = [((last+3)&~3, bank_end), *PADDING[mount], *retired_slots]
    for lo, hi in slots:
        assert base[lo:hi] == b'\xff' * (hi-lo) or bank <= lo < hi <= bank_end or (lo, hi) in retired_slots
        assert all(hi <= a or b <= lo for a, b in gr_manifest['changed_ranges'])

    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        work = Path(tmp)
        env = dict(os.environ, TMPDIR=tmp, ZIG_GLOBAL_CACHE_DIR=tmp, ZIG_LOCAL_CACHE_DIR=tmp)
        objs = ('routes.S.o', 'rollout_zoom.S.o', 'rollout_zoom.c.o')
        blocks = []
        for obj in objs:
            cc_flags = ['clang', '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', '-Oz',
                        '-ffreestanding', '-fno-builtin', '-fomit-frame-pointer', '-ffunction-sections', '-fdata-sections',
                        '-Wall', '-Werror', *(f'-DRC9_{k.upper()}={v:#x}' for k, v in defs.items())]
            subprocess.run([*cc_flags, '-c', HERE / obj[:-2], '-o', obj], cwd=work, env=env, check=True)
            sections, _ = elf((work / obj).read_bytes())
            for name, (header, data) in sections.items():
                if header[2] & 2 and data and name.startswith('.text.') and (obj != objs[0] or name[6:] in ASSEMBLY):
                    blocks.append((len(data), max(2, header[8]), name, obj))
        layout = assign(sorted(blocks, reverse=True), slots)
        symbols = {name: native[name] for name in ('child', 'group', 'focused', 'focus', 'editing')}
        symbols.update(invalidate=BASE+invalidate+1, set_zoom=BASE+0xb4da1, get_zoom=BASE+0xb4da5,
                       original_event_body=BASE+entry+9, open_page_body=BASE+old_open+5,
                       menu_key_continue=BASE+key_hook+5, menu_key_done=BASE+key_hook+93, navigate=native['navigate'])
        stores = [('dispatch', entry, entry+4, '*(.rc9.zoom_dispatch_hook)'),
                  ('open_page_hook', old_open, old_open+4, '*(.rollout.open_page_hook)'),
                  ('menu_key_hook', key_hook, key_hook+4, '*(.rollout.menu_key_hook)'),
                  ('gr_drawer_hook', gr_drawer_hook, gr_drawer_hook+4, '*(.rollout.gr_drawer_hook)')]
        stores += [(f'zoom{idx}', lo, hi, ' '.join(part))
                   for idx, ((lo, hi), part) in enumerate(zip(slots, layout)) if part]
        script = [f'{name} = {addr:#x};' for name, addr in symbols.items()]
        script += ['SECTIONS {'] + [f'.{name} {BASE+lo:#x} : {{ {contents} }}'
                                    for name, lo, hi, contents in sorted(stores, key=lambda unit: unit[1])]
        script += ['/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }']
        (work / 'zoom.ld').write_text('\n'.join(script))
        subprocess.run([TOOLS / 'ziglang/zig', 'ld.lld', '-T', 'zoom.ld', '-e', 'zoom_dispatch', *objs,
                        '-o', 'zoom.elf'], cwd=work, env=env, check=True)
        linked, syms = elf((work / 'zoom.elf').read_bytes())
    patches = []
    for name, lo, hi, _ in stores:
        header, data = linked['.' + name]
        assert header[3] == BASE+lo and lo+len(data) <= hi
        patches.append((lo, data))
    patches.append((legacy_edge, bytes.fromhex('7047')))
    return patches, syms, key_hook-56


def build(mount, parent, nikon):
    gr, manifest = build_gr(mount, parent, nikon)
    diff, symbols, menu_key = link(mount, gr, manifest)
    result = bytearray(gr)
    for at, payload in diff:
        end = at + len(payload)
        assert 0x100 <= at < end <= 0xb8000
        result[at:end] = payload
        manifest['changed_ranges'].append((at, end))
    result = bytes(result)
    used = sorted((at, at+len(data)) for at, data in diff[4:-1])
    fonts = run_path(str(FONT_TOOL))
    callbacks = struct.unpack_from('<II', parent, MOUNTS[mount][3] - BASE)
    fonts['inventory'].__globals__['CALLBACKS'] = fonts['CALLBACKS'] = callbacks
    assert audit_fonts(gr, fonts, used) == manifest['font_faces_audited']
    assert sorted(audit_images(gr, used, cf5_packed=True, mount=mount)) == manifest['image_descriptors']
    assert audit_fonts(result, fonts, used) == manifest['font_faces_audited']
    assert sorted(audit_images(result, used, cf5_packed=True, mount=mount)) == manifest['image_descriptors']
    lo, hi = manifest['icon_range']
    assert result[lo:hi] == parent[lo:hi]
    manifest.update(feature='Native-list Zoom, Gr and TTL witness, NOT full RC9', sha256=sha(result),
                    zoom_symbols={key: val for key, val in symbols.items() if key.startswith('zoom_')},
                    menu_key=menu_key, changed_ranges=sorted(manifest['changed_ranges']))
    return result, manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('live_v100', type=Path)
    parser.add_argument('--mounts', nargs='+', choices=MOUNTS, default=tuple(MOUNTS))
    args = parser.parse_args()
    nikon = (HERE / 'integration-n/candidate/V100N_V1.05.bin').read_bytes()
    GR_WITNESSES.mkdir(parents=True, exist_ok=True)
    for mount in args.mounts:
        path = OUT / mount
        path.mkdir(parents=True, exist_ok=True)
        name = input_name(mount)
        firmware, manifest = build(mount, (args.live_v100 / name).read_bytes(), nikon)
        (path / (name + '.zoom-gr-ttl-only')).write_bytes(firmware)
        (path / 'build.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(mount, manifest['sha256'], flush=True)
