"""Rebuild the Nikon TTL TX captions and its existing supplemental face."""

from struct import pack, unpack_from

FACE, NATIVE, DONOR = 0x080840e0, 0x0805a28c, 0x080b9290


def protocol_mask(source, pack_mask):
    _, width, height, _, _, raster = source
    side = 21
    mask = []
    for row in range(side):
        line = []
        for col in range(side):
            coverage = sum(
                raster[y][x]
                * max(0, min((row+1)*height, (y+1)*side) - max(row*height, y*side))
                * max(0, min((col+1)*width, (x+1)*side) - max(col*width, x*side))
                for y in range(row*height//side, ((row+1)*height-1)//side+1)
                for x in range(col*width//side, ((col+1)*width-1)//side+1)
            )
            line.append(round(3 * (coverage / (15*width*height)) ** 0.85))
        mask.append(line)
    columns, rows = zip(*((x, y) for y, line in enumerate(mask) for x, level in enumerate(line) if level))
    left, right, top, bottom = min(columns), max(columns), min(rows), max(rows)
    cropped = [line[left:right+1] for line in mask[top:bottom+1]]
    return right-left+1, bottom-top+1, 1+left, side-bottom-3, 384, pack_mask(cropped, 2)


def patch_labels(image, put, fonts):
    base = fonts['BASE']
    zh, zh_end = 0x438f5, 0x43918
    oem = '+Godox协议\0'.encode()
    linear = '+精准线性协议\0'.encode()
    assert image[zh:zh+11] == '+神牛TTL\0'.encode()
    assert image[0x43905:0x43916] == '+精准线性TTL\0'.encode()
    assert image[0x43a74:0x43a7c] == bytes.fromhex('001021314455626e')
    put('TTL TX Chinese captions', zh, (oem+linear).ljust(zh_end-zh, b'\0'), zh_end)
    put('TTL TX Chinese Linear index', 0x43a77, bytes([0x21 + len(oem)]), 0x43a78)
    en, en_end = 0x43936, 0x43942
    assert image[en:en_end] == b'+TTL TX OEM\0'
    put('TTL TX English Godox caption', en, b'+Godox\0'.ljust(en_end-en, b'\0'), en_end)

    start, end = FACE-base, 0x7c3bc
    assert unpack_from('<I', image, 0x43810)[0] == FACE
    assert image[start:start+16] == image[NATIVE-base:NATIVE-base+16]
    depth, records, _ = fonts['inventory'](image, FACE)
    assert depth == 2 and set(records) == set('神牛精准性')
    glyphs = {}
    for char in '精准性':
        slot, lo, hi = records[char]
        value, width, height, left, bottom = unpack_from('<IBBbb', image, slot)
        glyphs[char] = width, height, left, bottom, value >> 20, image[lo:hi]
    for char in '协议':
        glyphs[char] = protocol_mask(fonts['samples'](image, DONOR, char), fonts['pack'])

    codes = sorted(map(ord, glyphs))
    descriptor = FACE+28
    cmap = descriptor+24
    unicode_list = cmap+20
    metrics = (unicode_list+2*len(codes)+3) & ~3
    bitmap = metrics+8*(1+len(codes))
    payload = bytearray(image[start:start+16] + pack('<III', descriptor, NATIVE, 0))
    payload += pack('<IIIIHHI', bitmap, metrics, cmap, 0, 0, 0x401, 0)
    payload += pack('<IHHIIHBx', codes[0], codes[-1]-codes[0]+1, 1, unicode_list, 0, len(codes), 3)
    payload += pack(f'<{len(codes)}H', *(code-codes[0] for code in codes))
    payload = payload.ljust(metrics-FACE+8, b'\0')
    pixels = bytearray()
    for code in codes:
        width, height, left, bottom, advance, raster = glyphs[chr(code)]
        assert len(raster) == (width*height+3)//4 and any(raster)
        payload += pack('<IBBbb', (advance << 20) | len(pixels), width, height, left, bottom)
        pixels.extend(raster)
    put('TTL TX supplemental 26px font', start, (payload+pixels).ljust(end-start, b'\0'), end)
