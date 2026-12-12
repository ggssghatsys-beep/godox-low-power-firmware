"""Link small Thumb overlays over exact, authenticated input images."""
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

BASE = 0x08008000
HERE = Path(__file__).resolve().parent


def digest(data):
    return sha256(data).hexdigest()


def sections(data):
    table, = struct.unpack_from('<I', data, 32)
    stride, count, strings = struct.unpack_from('<HHH', data, 46)
    headers = [struct.unpack_from('<10I', data, table + i * stride) for i in range(count)]
    start, size = headers[strings][4:6]
    names = data[start:start + size]
    for name, kind, flags, address, start, size, *_ in headers:
        if kind == 1 and flags & 2 and size:
            yield names[name:names.index(0, name)].decode(), address - BASE, data[start:start + size]


def link(name, spans, symbols, defines, clang, zig):
    with TemporaryDirectory() as temp:
        path = Path(temp)
        lines = [f'{key} = {value:#x};' for key, value in symbols.items()]
        lines += ['SECTIONS {']
        for section, (start, end) in sorted(spans.items(), key=lambda item: item[1][0]):
            inputs = '.power .text.power' if section == '.power' else section
            lines.append(f'{section} {BASE + start:#x} : {{ *({inputs}) }}')
        lines += ['/DISCARD/ : { *(.ARM.exidx* .ARM.attributes* .comment* .text) } }']
        (path / 'overlay.ld').write_text('\n'.join(lines))
        flags = [f'-D{key}={value:#x}' for key, value in defines.items()]
        subprocess.run([clang, '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', *flags,
                        '-c', HERE / name, '-o', 'part.o'], cwd=path, check=True)
        subprocess.run([zig, 'ld.lld', '-T', 'overlay.ld', '-e', '0', 'part.o', '-o', 'part.elf'],
                       cwd=path, check=True)
        result = {}
        for sec, offset, payload in sections((path / 'part.elf').read_bytes()):
            start, end = spans[sec]
            if offset != start or start + len(payload) > end:
                raise ValueError(f'{name} {sec} needs {len(payload)} bytes at {start:#x}, end {end:#x}')
            result[sec] = offset, payload
        if result.keys() != spans.keys():
            raise ValueError(f'Missing section in {name}')
        return result


def unique(image, pattern):
    offset = image.index(pattern)
    if image.find(pattern, offset + 1) >= 0:
        raise ValueError(f'Ambiguous signature {pattern.hex()}')
    return offset


def compress_images(image, record, clang, zig):
    result = bytearray(image)
    free = []
    saved = []
    for asset, end_color in zip(record['pictures'], (112, 107)):
        palette, raw_hash = asset
        start = palette + 768
        indices = image[start:start + 784]
        pixels = b''.join(image[palette + 3*i:palette + 3*i + 3] for i in indices)
        if max(indices) != end_color or digest(pixels) != raw_hash:
            raise ValueError('Unexpected menu image')
        packed = bytearray()
        for index, same in groupby(indices):
            count = sum(1 for _ in same)
            if index not in (0, end_color):
                packed.extend([index] * count)
                continue
            while count:
                n = min(64, count)
                packed.append(index if n == 1 else (128 if index == 0 else 192) + n - 1)
                count -= n
        recovered = bytearray()
        for val in packed:
            if val < 128:
                recovered.append(val)
            else:
                recovered.extend([end_color if val >= 192 else 0] * ((val & 63) + 1))
        if recovered != indices:
            raise ValueError('Index round-trip mismatch')
        result[start:start + 784] = packed.ljust(784, b'\xff')
        free.append(((start + len(packed) + 3) & ~3, start + 784))
        saved.append(784 - len(packed))
    # The original decoder already allocated its output and initialized the close record.
    body = unique(image, bytes.fromhex('06f2003717f8011b01eb410131440a78'))
    first, last = free[0]
    spans = {'.image_hook': (body, body + 4), '.image_code': (first, first + 96)}
    symbols = dict(picture_a=BASE+record['pictures'][0][0], picture_b=BASE+record['pictures'][1][0],
                   native_indices=BASE+body+5, native_success=BASE+body+0x25)
    code = link('images.S', spans, symbols, {}, clang, zig)
    for off, payload in code.values():
        result[off:off+len(payload)] = payload
    decoder = len(code['.image_code'][1])
    return bytes(result), [(first + 96, last), free[1]], dict(
        capacity_before=1568, packed_bytes=1568-sum(saved), decoder_bytes=decoder,
        net_resource_saving=sum(saved)-decoder, hook_bytes=4)
