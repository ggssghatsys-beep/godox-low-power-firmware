"""Pinned iT32 resource reader and lossless codecs, adapted from work/space50."""
import hashlib
import struct
from dataclasses import dataclass


BASE, END = 0x0800C000, 0x080AC000
OEM_FONTS_END = 0x080943C0
DESCRIBE, BITMAP = 0x08047A95, 0x08047999


def align4(n):
    return (n + 3) & ~3


class App:
    def __init__(self, path):
        data = path.read_bytes()
        if len(data) != 0xe1028:
            raise ValueError("expected an iT32 V1.18 BIN (0xe1028 bytes)")
        self.sha = hashlib.sha256(data).hexdigest()
        self.raw = data[:END - BASE]

    def view(self, address, length):
        assert BASE <= address <= END - length and length >= 0, (hex(address), length)
        return self.raw[address - BASE:address - BASE + length]

    def unpack(self, fmt, address):
        return struct.unpack("<" + fmt, self.view(address, struct.calcsize("<" + fmt)))

    def u32(self, address):
        return self.unpack("I", address)[0]


@dataclass
class Picture:
    descriptor: int
    data: int
    header: int
    width: int
    height: int
    raw: bytes
    palette: bytes
    indices: bytes
    colors: int

    @property
    def indexed(self):
        return self.palette + self.indices

def pictures(app):
    for addr in range(BASE, END - 11, 4):
        head, size, p = app.unpack("III", addr)
        if head & 0x3ff != 5:
            continue
        w, h = (head >> 10) & 0x7ff, head >> 21
        if not (w and h and size == 3 * w * h and BASE <= p <= END - size):
            continue
        raw = app.view(p, size)
        pixels = [raw[i:i + 3] for i in range(0, size, 3)]
        mapping = {pixel: i for i, pixel in enumerate(sorted(set(pixels)))}
        assert len(mapping) <= 256
        palette = bytearray(1024)
        for pixel, index in mapping.items():
            c = int.from_bytes(pixel[:2], "little")
            # Enough bits to reconstruct the exact native RGB565 on open.
            palette[4 * index:4 * index + 4] = bytes((
                (c & 31) << 3, ((c >> 5) & 63) << 2, ((c >> 11) & 31) << 3, pixel[2]))
        indices = bytes(mapping[pixel] for pixel in pixels)
        yield Picture(addr, p, head, w, h, raw, bytes(palette), indices, len(mapping))


def lz_encode(src):
    """Independent glyph. Eight token flags, then literals or 12:4 backreferences."""
    out = bytearray()
    pos = 0
    while pos < len(src):
        flag = len(out)
        out.append(0)
        for bit in range(8):
            if pos == len(src):
                break
            distance, length = 0, 1
            for n in range(3, min(18, len(src) - pos) + 1):
                at = src.rfind(src[pos:pos + n], max(0, pos - 4096), pos + n - 1)
                if at < 0:
                    break
                distance, length = pos - at, n
            if distance:
                out[flag] |= 1 << bit
                out += struct.pack("<H", ((length - 3) << 12) | (distance - 1))
            else:
                out.append(src[pos])
            pos += length
    return bytes(out)


def lz_decode(src, n):
    out = bytearray()
    pos = 0
    while len(out) < n:
        flags = src[pos]
        pos += 1
        for bit in range(8):
            if flags & (1 << bit):
                pair, = struct.unpack_from("<H", src, pos)
                pos += 2
                distance = (pair & 4095) + 1
                assert distance <= len(out)
                for _ in range((pair >> 12) + 3):
                    out.append(out[-distance])
            else:
                out.append(src[pos])
                pos += 1
            if len(out) >= n:
                break
    assert len(out) == n and pos == len(src)
    return bytes(out)


@dataclass
class Glyph:
    record: int
    address: int
    code: int
    raw: bytes
    lz: bytes


@dataclass
class Face:
    font: int
    desc: int
    bitmap: int
    records: int
    glyphs: list

    @property
    def raw(self):
        return sum(len(g.raw) for g in self.glyphs)

def glyph_codes(app, desc):
    cmap = app.u32(desc + 8)
    flags, = app.unpack("H", desc + 18)
    assert flags >> 14 == 0 and ((flags >> 9) & 15) == 4
    codes = {}
    for i in range(flags & 511):
        start, length, first, cp, offsets, count, kind = app.unpack("IHHIIHBx", cmap + 20 * i)
        assert kind in (2, 3) and offsets == 0
        seq = range(length) if kind == 2 else app.unpack(f"{count}H", cp)
        for j, off in enumerate(seq):
            assert off < length and first + j not in codes
            codes[first + j] = start + off
    assert sorted(codes) == list(range(1, 1 + len(codes)))
    return codes


def faces(app):
    pair = struct.pack("<II", DESCRIBE, BITMAP)
    for font in range(BASE, OEM_FONTS_END, 4):
        if app.raw[font - BASE:font - BASE + 8] != pair:
            continue
        desc = app.u32(font + 16)
        bitmap, records = app.unpack("II", desc)
        glyphs, end = [], bitmap
        for gid, code in sorted(glyph_codes(app, desc).items()):
            rec = records + 16 * gid
            index, advance, w, h, left, bottom = app.unpack("IIHHhh", rec)
            address = bitmap + index
            n = (w * h + 1) // 2
            assert address == end, (hex(font), gid, hex(address), hex(end))
            raw = app.view(address, n)
            lz = lz_encode(raw)
            assert lz_decode(lz, n) == raw
            glyphs.append(Glyph(rec, address, code, raw, lz))
            end += n
        assert end <= records <= end + 3, (hex(font), hex(end), hex(records))
        yield Face(font, desc, bitmap, records, glyphs)


def direct_refs(app, start, end):
    """Count aligned flash words pointing inside a span, including its base."""
    for i, (word,) in enumerate(struct.iter_unpack("<I", app.raw)):
        if start <= word < end:
            yield BASE + i * 4, word


def verify_font_extent(app, f):
    bitmap, rec, maps, kern, scale, flags, cache = app.unpack("IIIIHHI", f.desc)
    spans = [(bitmap, bitmap + f.raw), (rec, rec + (1 + len(f.glyphs)) * 16),
             (maps, maps + 20 * (flags & 511)), (f.desc, f.desc + 24), (f.font, f.font + 28)]
    for m in range(flags & 511):
        _, _, _, cp, _, n, kind = app.unpack("IHHIIHBx", maps + m * 20)
        if kind == 3:
            spans.append((cp, cp + n * 2))
    if kern:
        ids, vals, n = app.unpack("III", kern)
        assert not (flags & 0x2000) and 0 < n < 256  # 8-bit glyph ID pairs here
        spans.extend([(ids, ids + 2 * n), (vals, vals + n), (kern, kern + 12)])
    spans.sort()
    assert spans[0][0] == bitmap and spans[-1][1] == f.font + 28
    for (_, end), (next_start, _) in zip(spans, spans[1:]):
        gap = next_start - end
        assert 0 <= gap <= 3 and app.view(end, gap) == bytes(gap)
