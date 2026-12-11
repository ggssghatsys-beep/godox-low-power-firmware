"""Build the Nikon RC9 overlay from the pinned integrated RC7 ROM."""

from hashlib import sha256
from pathlib import Path
import json
import os
import re
from runpy import run_path
import struct
import subprocess
import sys
import tempfile

from ttl_labels import patch_labels

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PORT = HERE.parents[1]
NAME = 'V100N_V1.05.bin'
PARENT = HERE.parent / 'rc7/integration-n/candidate' / NAME
OUT = HERE / 'integration-n/candidate'
PIN = 'be8d9152cb9627330c34b007e1861be7d9d107a3359774b26a72bcb2c7d64c37'
TOOLS = PORT.parents[1] / '2026-12-08/gen/work/toolchain'

BASE = 0x08008000
HOOKS = {
    'gr_edge': (0x767c0, 4), 'gr_direction': (0x767c8, 2), 'guard_direction': (0xb4fe8, 2),
    'link_edge': (0xb492c, 6), 'link_direction': (0xb4932, 2), 'link_button': (0x75a22, 4),
    'picker_direction': (0x7c4b8, 2), 'lamp_direction': (0x79e1a, 4),
    'picker_edge': (0x7c46c, 6), 'lamp_edge': (0x79e14, 6),
    'lamp_card': (0x79bde, 24), 'lamp_initial': (0x79c28, 4),
    'lamp_sensitivity': (0x79d8e, 2), 'lamp_back': (0x79e48, 2),
    'lamp_peak_hook': (0x79cd4, 6), 'lamp_distance': (0x79fd2, 4),
    'lamp_ratio': (0x79fda, 4), 'step_hook': (0x95f16, 14),
    'step_swipe_body': (0x75bd0, 54), 'zoom_dispatch_hook': (0x2d718, 4),
    'zoom_entry': (0x7aa3c, 4), 'caption_static': (0x7693e, 4),
    'caption_init': (0x43dde, 4),
    'preset_positive': (0x76804, 2), 'preset_action': (0x767cc, 4),
    'preset_hook': (0x770ca, 4), 'legacy_link_only': (0x7ab78, 2),
    'key_hook': (0x9d64, 4), 'picker_back': (0x7d89a, 4),
    'picker_park': (0x997f0, 4), 'lamp_park': (0x7cc72, 4),
    'restore_kind': (0x76a00, 20), 'restore_hook': (0x76ae4, 4),
    'drawer_ready': (0x14274, 10), 'gr_owner': (0x76a40, 26),
    'gr_capture': (0x769be, 4),
    'gr_bar_hook': (0x1e426, 4), 'cf5_run': (0x7bc9e, 4),
    'stop_release_body': (0x771c0, 36),
}
CALLS = {
    'child': 0x32c54, 'group': 0x2e348, 'focused': 0x2e360,
    'editing': 0x2e508, 'focus': 0x2e240, 'tile_caption': 0x768ec, 'static_text': 0x30d4a,
    'invalidate': 0x343f0, 'eligible_gr': 0x774d4, 'set_zoom': 0xb4da0,
    'get_zoom': 0xb4da4, 'original_event': 0x961fe, 'link_drawer': 0xb44f6,
    'lamp_motion': 0x79d3a, 'step_parent': 0x95f24, 'step_stay': 0x95ef6,
    'step_return': 0x95f2a, 'preset_close': 0x77444, 'preset_park': 0x770ce,
    '__aeabi_memclr4': 0x316b4,
    'navigate': 0x14294, 'key_continue': 0x9d68, 'key_done': 0x9dc0,
    'picker_back_continue': 0x7d89e, 'restore_continue': 0x76ae8,
    'gesture_state': 0x7744c, 'step_state': 0x76fc8,
    'lamp_pane': 0x7c8e8, 'lamp_leave': 0x7cc4a, 'send_event': 0x2d718,
    'gr_slide': 0x767c4, 'gr_preset': 0x76802, 'gr_pass': 0x76734,
    'link_slide': 0xb4932, 'link_pass': 0xb443c,
    'picker_slide': 0x7c472, 'picker_pass': 0x7c484,
    'lamp_slide': 0x79e1a, 'lamp_pass': 0x79e30,
    'gr_bar_style': 0x340f4, 'lamp_card_done': 0x79c0a, 'cf5_pixels': 0x7bca8,
}
CF5_START, CF5_OLD_END = 0x7b390, 0x7bc70
CF5_BANK = (0x7b9d0, CF5_OLD_END)
BANKS = [(0x7a604, 0x7a752), (0x7a770, 0x7a820), (0x7a8c8, 0x7aa3c), (0xb4a00, 0xb4b70),
         (0xb4b80, 0xb4c00), (0x51c50, 0x51c90),
         (0x76968, 0x769bc), (0xb4d80, 0xb4da0),
         (0x7abc0, 0x7abfa), (0x7ac00, 0x7aca8), (0x7acc4, 0x7ad4c),
         (0x77480, 0x774a0), (0x771d8, 0x771e4), (0x7aa40, 0x7ab48),
         (0x75bfc, 0x75c04), (0xb4c18, 0xb4c26), (0x961e0, 0x961f0),
         (0x769c2, 0x769ee), (0x79bf6, 0x79c0a), CF5_BANK]

ICON_BITMAP = (0x69ca4, 0x6cbc9)


def verify_binary(image):
    parent = PARENT.read_bytes()
    manifest = json.loads((OUT / 'manifest.json').read_text())
    assert sha256(parent).hexdigest() == PIN and len(image) == len(parent) == 0xf8000
    assert image[:0x100] == parent[:0x100] and image[0xb8000:] == parent[0xb8000:]
    lo, hi = ICON_BITMAP
    assert image[lo:hi] == parent[lo:hi]
    walls = [(int(item['start'], 16), int(item['end'], 16)) for item in manifest['writes']]
    assert all(first[1] <= second[0] for first, second in zip(walls, walls[1:]))
    differences = [index for index, (before, after) in enumerate(zip(parent, image)) if before != after]
    assert len(differences) == manifest['changed_bytes']
    assert all(any(start <= index < end for start, end in walls) for index in differences)
    assert sha256(image).hexdigest() == manifest['sha256'] == (OUT / 'SHA256SUMS.txt').read_text().split()[0]
    return manifest['sha256']


def audit_fonts(image, fonts, used):
    faces = 0
    for match in re.finditer(re.escape(struct.pack('<II', *fonts['CALLBACKS'])), image):
        face = BASE + match.start()
        _, records, occupied = fonts['inventory'](image, face)
        occupied += [(slot, slot + 8) for slot, _, _ in records.values()]
        occupied += [(lo, hi) for _, lo, hi in records.values() if lo < hi]
        for start, end in used:
            assert not any(lo < end and start < hi for lo, hi in occupied), (hex(face), hex(start))
        faces += 1
    return faces


def cf5_raw(stream, packed):
    pixels = bytearray()
    pos = 0
    while pos < len(stream):
        count = stream[pos]
        pos += 1
        if packed:
            mode, count = count >> 6, count & 63
            color = (b'\0\0\0' if mode == 0 else
                     b'\xff\xff' + stream[pos:pos+1] if mode == 1 else
                     stream[pos:pos+2] + b'\xff' if mode == 2 else stream[pos:pos+3])
            pos += mode
        else:
            color = stream[pos:pos+3]
            pos += 3
        assert count and len(color) == 3
        pixels += color * count
    assert pos == len(stream) and len(pixels) == 27 * 118 * 3
    return bytes(pixels)


def pack_cf5(image, start=CF5_START, old_end=CF5_OLD_END):
    source = image[start:old_end]
    encoded = bytearray()
    for index in range(0, len(source), 4):
        count, color = source[index], source[index+1:index+4]
        assert 0 < count < 64
        if color == b'\0\0\0':
            encoded.append(count)
        elif color[:2] == b'\xff\xff':
            encoded.extend((count | 64, color[2]))
        elif color[2] == 255:
            encoded.extend((count | 128, *color[:2]))
        else:
            encoded.extend((count | 192, *color))
    assert len(encoded) == CF5_BANK[0] - CF5_START
    assert cf5_raw(encoded, True) == cf5_raw(source, False)
    return encoded


def audit_images(image, used, cf5_packed=False, mount='N'):
    maps = PORT / 'space'
    profile = json.loads((maps / 'resource-banks.json').read_text())[mount]['resources']
    extra = json.loads((maps / 'extra-banks.json').read_text())[mount]
    cf5_start, cf5_end = extra['offset'], extra['stub']
    cf5_bank = (cf5_start + CF5_BANK[0] - CF5_START, cf5_end)
    compressed = {entry['descriptor']: entry for entry in profile}
    images = set()
    for desc in range(0, len(image)-11, 4):
        header, size, pointer = struct.unpack_from('<III', image, desc)
        width, height = (header >> 10) & 2047, header >> 21
        offset = pointer - BASE
        if not (0 < (header & 1023) <= 20 and 0 < width <= 480 and 0 < height <= 360
                and 0 < size <= 3*width*height+1024 and 0 <= offset <= len(image)-size):
            continue
        spans = [(desc, desc+12)]
        if desc in compressed:
            assert offset == compressed[desc]['offset'] and size == 3*width*height
            indices = image[offset+768:offset+768+width*height]
            spans += [(offset+768, offset+768+len(indices))]
            spans += [(offset+3*index, offset+3*index+3) for index in set(indices)]
        elif desc == extra['descriptor']:
            assert offset == cf5_start and size == 3*width*height
            end = cf5_bank[0] if cf5_packed else cf5_end
            assert sha256(cf5_raw(image[offset:end], cf5_packed)).hexdigest() == extra['raw_sha256']
            spans.append((offset, end))
        else:
            spans.append((offset, offset+size))
        for start, end in used:
            if cf5_bank[0] <= start < end <= cf5_end and desc == extra['descriptor'] and not cf5_packed:
                continue
            assert not any(lo < end and start < hi for lo, hi in spans), (hex(desc), hex(start))
        images.add(desc)
    assert set(compressed) | {extra['descriptor']} <= images
    return images


def assign(blocks, banks):
    parts = [[] for _ in banks]
    assert sum(size for size, *_ in blocks) <= sum(end-start for start, end in banks), blocks
    failed = set()

    def place(index, used):
        if index == len(blocks):
            return True
        state = (index, tuple(sorted((end-start-taken, (start+taken) % 4)
                                    for (start, end), taken in zip(banks, used))))
        if state in failed:
            return False
        size, align, name, obj = blocks[index]
        candidates = []
        for slot, (start, limit) in enumerate(banks):
            end = ((start + used[slot] + align - 1) & -align) + size - start
            if start + end <= limit:
                candidates.append((limit - start - end, slot, end))
        for _, slot, end in sorted(candidates):
            parts[slot].append(f'{obj}({name})')
            if place(index + 1, used[:slot] + [end] + used[slot + 1:]):
                return True
            parts[slot].pop()
        failed.add(state)
        return False

    if not place(0, [0] * len(banks)):
        raise ValueError(f'Overlay does not fit retired banks: {blocks}')
    return parts


def build():
    sys.path[:0] = [str(TOOLS), str(PORT / 'groups/ui')]
    from build_ui import elf

    parent = PARENT.read_bytes()
    if len(parent) != 0xf8000 or sha256(parent).hexdigest() != PIN:
        raise ValueError('Nikon RC7 base digest or size mismatch')
    result = bytearray(parent)
    writes = []

    def put(name, start, data, limit):
        end = start + len(data)
        if not 0x100 <= start < end <= limit <= 0xb8000:
            raise ValueError((name, hex(start), hex(end), hex(limit)))
        if any(start < hi and lo < end for lo, hi, _ in writes):
            raise ValueError(f'Overlapping writes at {start:#x}')
        result[start:end] = data
        writes.append((start, end, name))

    fonts = run_path(str(HERE.parent / 'rc7/preset-font-n/overlay.py'))
    patch_labels(parent, put, fonts)
    put('cf5-lossless-stream', CF5_START, pack_cf5(parent), CF5_BANK[0])
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        work = Path(tmp)
        env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=tmp, TMPDIR=tmp)

        def run(*args):
            subprocess.run(args, cwd=work, env=env, check=True)

        objs = ['routes.S.o', 'zoom.c.o', 'back.c.o']
        blocks = []
        for obj in objs:
            run('clang', '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', '-Oz',
                '-mllvm', '-enable-machine-outliner=always',
                '-ffreestanding', '-fno-builtin', '-fomit-frame-pointer', '-ffunction-sections', '-fdata-sections',
                '-Wall', '-Werror', '-c', HERE / obj[:-2], '-o', obj)
            for name, (header, data) in elf((work / obj).read_bytes())[0].items():
                if header[2] & 2 and header[5] and name.startswith(('.text', '.rodata')):
                    blocks.append((len(data), header[8], name, obj))
        parts = assign(sorted(((size, max(2, align) if obj.endswith('.S.o') else align, name, obj)
                               for size, align, name, obj in blocks), reverse=True), BANKS)
        fixed = {'rc9.' + key: (start, start + size) for key, (start, size) in HOOKS.items()}
        units = [(key, start, end, f'*(.{key})') for key, (start, end) in fixed.items()]
        units += [(f'bank{idx}', start, end, ' '.join(parts[idx]))
                  for idx, (start, end) in enumerate(BANKS) if parts[idx]]
        script = [f'{name} = {BASE + offset + 1:#x};' for name, offset in CALLS.items()]
        script += ['SECTIONS {'] + [f'.{name} {BASE+start:#x} : {{ {contents} }}'
                                     for name, start, _, contents in sorted(units, key=lambda unit: unit[1])]
        script += ['/DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }']
        (work / 'rc9.ld').write_text('\n'.join(script))
        run(TOOLS / 'ziglang/zig', 'ld.lld', '-T', 'rc9.ld', '-e', 'zoom_dispatch', *objs, '-o', 'rc9.elf')
        sections, symbols = elf((work / 'rc9.elf').read_bytes())
        for name, start, end, _ in units:
            header, data = sections['.' + name]
            assert header[3] == BASE + start
            put(name, start, data, end)

    put('retire-remote-popup', 0x154c2, bytes.fromhex('1c4d1c48'), 0x154c6)
    put('retire-zoom-keep-open', 0x15512, bytes.fromhex('28681ef0faff'), 0x15518)
    put('retire-remote-popup-focus', 0x155a4, bytes.fromhex('0ef0a2be'), 0x155a8)
    put('retire-zoom-wrap-mode', 0x7bcea, bytes.fromhex('1a7812f0'), 0x7bcee)
    put('retire-zoom-wrap-target', 0x7bd1c, bytes.fromhex('3046c5f1'), 0x7bd20)
    assert result[:0x100] == parent[:0x100] and result[0xb8000:] == parent[0xb8000:]
    icon_start, icon_end = ICON_BITMAP
    assert result[icon_start:icon_end] == parent[icon_start:icon_end]
    used = [span for span, contents in zip(BANKS, parts) if contents]
    font_faces = audit_fonts(parent, fonts, used)
    assert audit_fonts(result, fonts, used) == font_faces
    images = audit_images(parent, used)
    assert audit_images(result, used, cf5_packed=True) == images
    changed = []
    for offset, (before, after) in enumerate(zip(parent, result)):
        if before != after:
            if changed and offset == changed[-1][1]:
                changed[-1][1] = offset + 1
            else:
                changed.append([offset, offset + 1])
    digest = sha256(result).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / NAME).write_bytes(result)
    (OUT / 'SHA256SUMS.txt').write_text(f'{digest}  {NAME}\n')
    (OUT / 'changed-spans.txt').write_text(''.join(f'[{lo:#08x}, {hi:#08x})\n' for lo, hi in changed))
    (OUT / 'manifest.json').write_text(json.dumps(dict(
        parent_sha256=PIN, sha256=digest, size=len(result),
        protected=[[0, 0x100], [0xb8000, len(result)]],
        icon_bytes_preserved=list(ICON_BITMAP), font_faces_audited=font_faces,
        image_descriptors_audited=len(images), cf5_stream_bytes=[CF5_OLD_END-CF5_START, CF5_BANK[0]-CF5_START],
        changed_bytes=sum(hi - lo for lo, hi in changed), changed_spans=len(changed),
        writes=[dict(owner=name, start=hex(lo), end=hex(hi)) for lo, hi, name in sorted(writes)],
        symbols={name: hex(value) for name, value in sorted(symbols.items()) if not name.startswith('$')},
    ), indent=2) + '\n')
    print(digest)


if __name__ == '__main__':
    build()
