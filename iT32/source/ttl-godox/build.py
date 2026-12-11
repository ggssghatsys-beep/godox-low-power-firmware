"""Relabel the duplex TTL page in the pinned half-shutter wake firmware."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / 'halfshutter-wake/candidate/iT32_V1.18.bin'
IMAGE = HERE / 'candidate' / PARENT.name
PARENT_SHA256 = 'ee780c4a671153646109c7c5e4d63c130181fbfe63f9a370138f438eb051d0bc'
BASE, APP_SIZE, SEAL, SIZE = 0x0800C000, 0xA0000, 0xE1000, 0xE1028
TTL_FONT, NATIVE_FACE = 0x08096C2C, 0x0806AC48

# These are the linked string slots and lv_font_t::fallback for the page
# inherited from it32-ttl-duplex/page.c.
PATCHES = (
    (0x08096B84, '原厂协议\0'.encode(), 'Godox协议\0\0'.encode()),
    (0x08096BE3, b'Stock\0', b'Godox\0'),
    (TTL_FONT + 0x14, bytes(4), pack('<I', NATIVE_FACE)),
)


def overlay(parent):
    if len(parent) != SIZE or sha256(parent).hexdigest() != PARENT_SHA256:
        raise ValueError('Expected the pinned half-shutter-wake image')
    if md5(parent[:SEAL]).digest() != parent[SEAL:SEAL + 16]:
        raise ValueError('Invalid parent MD5 seal')
    image = bytearray(parent)
    last = 0
    for address, before, after in PATCHES:
        offset = address - BASE
        end = offset + len(before)
        if (len(before) != len(after) or not last <= offset < end <= APP_SIZE
                or parent[offset:end] != before):
            raise ValueError(f'Patch preimage or bounds mismatch at {address:#010x}')
        image[offset:end] = after
        last = end
    image[SEAL:SEAL + 16] = md5(image[:SEAL]).digest()
    return bytes(image)


def changed_ranges(before, after):
    """Yield half-open file-offset ranges of bytes that actually differ."""
    if len(before) != len(after):
        raise ValueError('Images differ in length')
    start = None
    for offset, (old, new) in enumerate(zip(before, after)):
        if old != new and start is None:
            start = offset
        elif old == new and start is not None:
            yield start, offset
            start = None
    if start is not None:
        yield start, len(after)


def build(base=PARENT, output=IMAGE):
    parent = base.read_bytes()
    image = overlay(parent)
    digest = sha256(image).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.sealed-', dir=output.parent) as directory:
        staged = Path(directory) / output.name
        manifest = staged.with_name('SHA256SUMS.txt')
        staged.write_bytes(image)
        manifest.write_text(f'{digest}  {output.name}\n')
        staged.replace(output)
        manifest.replace(output.with_name(manifest.name))
    for start, end in changed_ranges(parent, image):
        region = f'flash [{BASE + start:#010x}, {BASE + end:#010x})' if start < APP_SIZE else 'MD5 seal'
        print(f'{region}, file [{start:#07x}, {end:#07x}) '
              f'{parent[start:end].hex()} -> {image[start:end].hex()}')
    print(f'SHA-256 {digest}  {output.name}')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=PARENT, help='input firmware image')
    parser.add_argument('--output', type=Path, default=IMAGE, help='output firmware image')
    args = parser.parse_args()
    build(args.base, args.output)
