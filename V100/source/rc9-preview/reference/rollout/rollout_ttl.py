"""Port the RC9 TTL face to a pinned non-Nikon mount, without any UI hooks."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from assemble import BASE, HERE

LIVE_COMMIT = '128ba97'
NIKON = '5e19857376dc5841950015199fe3f1fa18ee1161777dff5d319c4f9db75ea8a3'
MOUNTS = {
    'C': ('1.11', '25a317ee0fda505ad6da12c9caf8014d1f4e62da2341b0ec5939a3cda9c042a0', 0x4404c, 0x0805ad94, 0x7cbe8),
    'S': ('1.06', '3c8abaa839739da410f03d8a3c6df6752c67aef9bd27aacda0a7ab4f9a832e8b', 0x4421c, 0x0805ad10, 0x7cb64),
    'F': ('1.03', '3af292ebb2b22bd85e4ec304f457a9dce7bb45a05bec62808040376b5c6dfc43', 0x44278, 0x0805ad80, 0x7cbd4),
    'O': ('1.04', 'e603ba3af67c45783afc6a8baeceea96409b9bca15602dcf04326135f1ee2b69', 0x435ac, 0x0805a03c, 0x7be90),
}
SONY_CAP = {0xb7f1c: b'\x50\x28', 0xb7f20: b'\x50\x20', 0xb7f32: b'\x50\x28', 0xb7f3e: b'\x50\x29'}
FIVE_GLYPHS = '精准性协议'
WORK = HERE / 'rollout' / 'ttl-only'


def sha(data):
    return sha256(data).hexdigest()


def unpack_face(image, start, text):
    desc, fallback = struct.unpack_from('<II', image, start + 16)
    bitmap, metrics, mapping, kern, scale, flags, cache = struct.unpack_from('<IIIIHHI', image, desc - BASE)
    assert (desc - BASE, kern, scale, flags, cache) == (start + 28, 0, 0, 0x401, 0)
    first, length, glyph, codes, offsets, count, kind = struct.unpack_from('<IHHIIHB', image, mapping - BASE)
    assert (glyph, offsets, count, kind) == (1, 0, len(text), 3)
    letters = sorted(map(ord, text))
    assert first == letters[0] and length == letters[-1] - first + 1
    assert struct.unpack_from(f'<{count}H', image, codes - BASE) == tuple(code - first for code in letters)
    assert (mapping, codes, metrics, bitmap) == (desc + 24, desc + 44, (codes + 2 * count + 3) & ~3,
                                                 metrics + (count + 1) * 8)
    assert image[start:start+16] == image[fallback-BASE:fallback-BASE+16]
    assert struct.unpack_from('<h', image, start + 8)[0] == 26
    pixels = bitmap - BASE
    masks = {}
    for idx, code in enumerate(letters, 1):
        value, width, height, left, bottom = struct.unpack_from('<IBBbb', image, metrics - BASE + 8 * idx)
        cursor = bitmap - BASE + (value & 0xfffff)
        size = (width * height + 3) // 4
        ink = image[cursor:cursor + size]
        assert cursor == pixels and size and len(ink) == size and any(ink)
        pixels += size
        masks[chr(code)] = width, height, left, bottom, value >> 20, ink
    return fallback, masks, pixels


def encode_face(image, start, native, masks):
    start_addr = BASE + start
    codes = sorted(map(ord, masks))
    desc = start_addr + 28
    mapping = desc + 24
    unicode_list = mapping + 20
    metrics = (unicode_list + 2 * len(codes) + 3) & ~3
    bitmap = metrics + 8 * (1 + len(codes))
    payload = bytearray(image[native-BASE:native-BASE+16] + struct.pack('<III', desc, native, 0))
    payload += struct.pack('<IIIIHHI', bitmap, metrics, mapping, 0, 0, 0x401, 0)
    payload += struct.pack('<IHHIIHBx', codes[0], codes[-1] - codes[0] + 1, 1, unicode_list, 0, len(codes), 3)
    payload += struct.pack(f'<{len(codes)}H', *(code - codes[0] for code in codes))
    payload = payload.ljust(metrics - start_addr + 8, b'\0')
    raster = bytearray()
    for code in codes:
        width, height, left, bottom, advance, mask = masks[chr(code)]
        payload += struct.pack('<IBBbb', (advance << 20) | len(raster), width, height, left, bottom)
        raster += mask
    return payload + raster


def unique(image, pattern):
    assert image.count(pattern) == 1, pattern
    return image.index(pattern)


def apply(mount, image, nikon):
    _, pin, font_pointer, native, start = MOUNTS[mount]
    if sha(image) != pin or sha(nikon) != NIKON:
        raise ValueError(f'{mount}: expected pinned live base and hardware-verified Nikon RC9')
    assert struct.unpack_from('<I', image, font_pointer)[0] == BASE + start
    old_native, masks, old_end = unpack_face(image, start, '神牛精准性')
    assert old_native == native
    _, donor_masks, _ = unpack_face(nikon, 0x7c0e0, FIVE_GLYPHS)
    assert all(masks[char] == donor_masks[char] for char in '精准性')
    font = encode_face(image, start, native, donor_masks)
    new_end = start + len(font)
    assert new_end <= start + 1032
    assert image[old_end:new_end] == b'\xff' * max(0, new_end - old_end)

    zh = unique(image, '+神牛TTL\0'.encode())
    en = unique(image, b'+TTL TX OEM\0')
    old_linear = '+精准线性TTL\0'.encode()
    assert image[zh+16:zh+16+len(old_linear)] == old_linear
    table = unique(image, bytes.fromhex('001021314455626e'))
    mode_oem = '+Godox协议\0'.encode()
    mode_linear = '+精准线性协议\0'.encode()
    chinese = mode_oem + mode_linear
    assert len(chinese) == 33 and image[zh+16+len(old_linear):zh+35] == b'\0\0'
    edits = ((zh, chinese.ljust(35, b'\0')), (table + 3, bytes([0x21 + len(mode_oem)])),
             (en, b'+Godox\0'.ljust(12, b'\0')), (start, font.ljust(old_end-start, b'\0')))
    candidate = bytearray(image)
    spans = []
    for offset, payload in sorted(edits):
        end = offset + len(payload)
        assert 0x100 <= offset < end < 0xb8000 and (not spans or spans[-1][1] <= offset)
        candidate[offset:end] = payload
        spans.append((offset, end))
    candidate = bytes(candidate)
    assert unpack_face(candidate, start, FIVE_GLYPHS) == (native, donor_masks, new_end)
    assert candidate[:0x100] == image[:0x100] and candidate[0xb8000:] == image[0xb8000:]
    assert len(candidate) == len(image)
    if mount == 'S':
        for addr, expected in SONY_CAP.items():
            assert candidate[addr:addr + 2] == image[addr:addr + 2] == expected
    return candidate, spans


def input_name(mount):
    return f'V100{mount}_V{MOUNTS[mount][0]}.bin'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('live_v100', type=Path)
    args = parser.parse_args()
    nikon = (HERE / 'integration-n/candidate/V100N_V1.05.bin').read_bytes()
    for mount in MOUNTS:
        name = input_name(mount)
        path = args.live_v100 / name
        candidate, spans = apply(mount, path.read_bytes(), nikon)
        out = WORK / mount
        out.mkdir(parents=True, exist_ok=True)
        (out / (name + '.ttl-only')).write_bytes(candidate)
        record = dict(mount=mount, feature='TTL captions only, NOT RC9', base_commit=LIVE_COMMIT,
                      base_sha256=MOUNTS[mount][1], sha256=sha(candidate), changed_ranges=spans)
        (out / 'build.json').write_text(json.dumps(record, indent=2) + '\n')
        print(mount, record['sha256'])
