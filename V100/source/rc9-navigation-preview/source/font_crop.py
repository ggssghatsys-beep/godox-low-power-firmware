"""Trim only transparent border pixels of a contiguous 4-bit LVGL face."""
import struct
from portable import BASE

METRIC = struct.Struct('<IBBbb')


def compress(image, record):
    face = record['crop_face'] - BASE
    descriptor = struct.unpack_from('<I', image, face + 16)[0] - BASE
    bitmap, metrics, _, _, _, flags, _ = struct.unpack_from('<IIIIHHI', image, descriptor)
    start, end = bitmap - BASE, metrics - BASE
    if flags >> 9 != 4 or end - start != 16388:
        raise ValueError('Unexpected donor font')
    result = bytearray(image)
    pixels = bytearray()
    previous = start
    for index in range(1, 92):
        at = end + 8 * index
        packed, width, height, left, bottom = METRIC.unpack_from(image, at)
        origin = start + (packed & 0xfffff)
        size = (width * height + 1) // 2
        if origin != previous or origin+size > end:
            raise ValueError('Noncontiguous donor glyphs')
        previous = origin + size
        if not size:
            continue
        source = image[origin:previous]
        values = [(source[i//2] >> (0 if i&1 else 4)) & 15 for i in range(width*height)]
        positions = [divmod(i, width) for i, value in enumerate(values) if value]
        if not positions:
            raise ValueError('Unexpected empty glyph')
        ys, xs = zip(*positions)
        x, y = min(xs), min(ys)
        w, h = max(xs)-x+1, max(ys)-y+1
        cropped = [values[(y+j)*width+x+i] for j in range(h) for i in range(w)]
        bearing_y = bottom + height - y - h
        METRIC.pack_into(result, at, (packed & ~0xfffff) | len(pixels), w, h, left+x, bearing_y)
        if len(cropped)&1:
            cropped.append(0)
        pixels.extend((a<<4)|b for a,b in zip(cropped[::2],cropped[1::2]))
    first = start + len(pixels)
    if previous != end or end-first != 364 or first%4 or end%4:
        raise ValueError('Unexpected cropped size')
    result[start:end] = pixels.ljust(end-start, b'\xff')
    return bytes(result), (first,end)
