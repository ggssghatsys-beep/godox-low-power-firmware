"""Checked post-overlay for iT32 V1.18 selective RF phases. Caller updates MD5."""
from hashlib import sha256
from pathlib import Path

BASE = 0x0800C000
START = 0x0808D300
CODE = Path(__file__).with_name('radio.bin').read_bytes()
END = START + len(CODE)
DIGEST = 'f2da8a836c011d7c2eaff3107deadb31821fe363b6c1087d92318b1666a79ff1'
HOOKS = (
    (0x08030B62, bytes.fromhex('0df08ffc'), bytes.fromhex('5cf0d6fb')),
    (0x080A2D88, bytes.fromhex('00f036f8'), bytes.fromhex('eaf7baba')),
)
ABI = (
    (0x08030B4E, 0x08030BB4, 'fc32b73ca0fe68c7a18bb100a3840ac5630443c450b428da579df29d63a9fb3a'),
    (0x080A2D54, 0x080A2DC0, 'f3d5c7316c952c67fcfed1406d71362b1feaf79530cf598c23eab024908dbafd'),
    (0x080AB15C, 0x080AB162, '35dcdc9fb1f01b8d2f658ba2ea8f23514d7f50907ecb8fa6895e45b6062b51a9'),
    (0x080AB166, 0x080AB176, 'bb9abcf4c3081464363ffb2b76ceb16067c2e62e7e5bcc93658dcfc794253df9'),
)


def apply(image: bytearray) -> None:
    if not isinstance(image, bytearray):
        raise TypeError('Expected mutable bytearray')
    if len(image) != 0xE1028 or sha256(CODE).hexdigest() != DIGEST:
        raise ValueError('Package length or radio payload mismatch')
    for start, end, digest in ABI:
        if sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError(f'Incompatible radio ABI at {start:#x}')
    edits = (*HOOKS, (START, b'\xff'*len(CODE), CODE))
    for address, before, _ in edits:
        offset = address-BASE
        if image[offset:offset+len(before)] != before:
            raise ValueError(f'Unexpected preimage at {address:#x}')
    for address, _, after in edits:
        offset = address-BASE
        image[offset:offset+len(after)] = after
