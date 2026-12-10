"""Localize the two TX captions in the published menu's fixed-size slots."""
import json
from pathlib import Path
from struct import pack

from local_ttl import BASE, apply

# Per mount: TTL constructor's font literal, OEM 26 px font, first unused
# byte after the RC2 scanline code in picture bank 6 (1032 bytes available).
LAYOUT = {
    'C': (0x4404c, 0x0805ad94, 0x7cbe8),
    'F': (0x44278, 0x0805ad80, 0x7cbd4),
    'N': (0x43810, 0x0805a28c, 0x7c0e0),
    'O': (0x435ac, 0x0805a03c, 0x7be90),
    'S': (0x4421c, 0x0805ad10, 0x7cb64),
}


def supplemental_font(image, native, address):
    glyphs = json.loads(Path(__file__).with_name('tx_glyphs.json').read_text())
    codes = [g['cp'] for g in glyphs]
    if codes != sorted(map(ord, '神牛精准性')):
        raise ValueError('unexpected supplemental character set')
    # Native compact fmt_txt ABI, with the original menu font as fallback.
    header = image[native-BASE:native-BASE+16]
    font_size, descriptor_size, cmap_size = 28, 24, 20
    descriptor = address + font_size
    cmap = descriptor + descriptor_size
    unicode_list = cmap + cmap_size
    metrics = (unicode_list + 2*len(codes) + 3) & ~3
    bitmap = metrics + 8*(1+len(codes))
    payload = header + pack('<III', descriptor, native, 0)
    payload += pack('<IIIIHHI', bitmap, metrics, cmap, 0, 0, 0x401, 0)
    payload += pack('<IHHIIHBx', codes[0], codes[-1]-codes[0]+1, 1, unicode_list, 0, len(codes), 3)
    payload += b''.join(pack('<H', cp-codes[0]) for cp in codes)
    payload = payload.ljust(metrics-address+8, b'\0')  # glyph ID zero
    pixels = bytearray()
    for g in glyphs:
        ink = bytes.fromhex(g['bitmap'])
        if len(ink) != (g['w']*g['h']+3)//4:
            raise ValueError('glyph size mismatch')
        payload += pack('<IBBbb', g['adv'] << 20 | len(pixels), g['w'], g['h'], g['ofs_x'], g['ofs_y'])
        pixels.extend(ink)
    return payload + pixels


def localize(mount, image):
    literal, native, start = LAYOUT[mount]
    font = supplemental_font(image, native, BASE+start)
    if len(font) > 1032:
        raise ValueError('font exceeds picture bank reservation')
    edits = {literal: (pack('<I', native), pack('<I', BASE+start)),
             start: (b'\xff'*len(font), font)}
    for old, new in [('TTL 发射 OEM', '神牛TTL'), ('TTL 发射 Linear', '精准线性TTL')]:
        slot = ('+'+old+'\0').encode()
        caption = ('+'+new+'\0').encode()
        if len(caption) > len(slot) or image.count(slot) != 1:
            raise ValueError(f'{mount}: caption slot mismatch for {old}')
        edits[image.index(slot)] = slot, caption.ljust(len(slot), b'\0')
    return apply(image, edits)
