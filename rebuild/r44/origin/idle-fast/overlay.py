"""Install the foreground idle shortcuts on R2 before the caller updates MD5."""
from hashlib import sha256
from pathlib import Path
from struct import pack

BASE = 0x0800c000
START = 0x0808de20
MODEL = 0x0808de4a
CODE = Path(__file__).with_name('idle.bin').read_bytes()
DIGEST = '71fa6896561fd7f6849e523a2f58ee5244ab8d61ddfc24bcc9b958557f5bfe4b'
HOOKS = ((0x080ab152, bytes.fromhex('f8f79efa'), START),
         (0x0808b654, bytes.fromhex('2de9f047'), MODEL))

# Pin the displaced model ABI, context/ownership checks, tick side effect,
# pending write/coalescing logic, SR idle gate, and Gr's matching stack pop.
ABI = (
    (0x0808b654, 0x0808b6dc, 'ec89c3b3807b98e58e4a38e8d5f46c816d652f50319020193dafd625913c3220'),
    (0x0808b172, 0x0808b274, 'a36746b4ba6f4e5b17b5dc3123b7600795a60dd8593c8eeb51265f0aa5a39483'),
    (0x080533fc, 0x08053410, 'aff9d2e732719ef1fc6a61c76624f2a5e2491fec774da4bb3031556498be0375'),
    (0x080a3692, 0x080a36c6, '4a218128e7c808f00a3e8eda89349f2268d5fb2ef3cab4f59889b8b0d66436ad'),
    (0x080a37de, 0x080a3884, '09500afc4c19849ec23360fa44848bfb5ec13b55e35c3147f50da382abdb84eb'),
    (0x080a2c9e, 0x080a2cca, 'd794a4279d1dfddc833dca971808aa5bd297975a41ec1dd3c3ca7afbb7aa2e55'),
    (0x080a249c, 0x080a2500, 'c0e787df63523b10b6b18a5eeb4e9494c102f8f5e3b1e75a4fe391eeed53525e'),
    (0x080ab152, 0x080ab15c, 'dffa0fd182777215990d00ddcce00a2f24952a13daee5aa8bfe75efc15953a80'),
)


def branch(src, target):
    delta = target - src - 4
    if delta & 1 or not -(1 << 24) <= delta < (1 << 24):
        raise ValueError('invalid Thumb branch displacement')
    sign = delta >> 24 & 1
    j1 = 1 ^ sign ^ (delta >> 23 & 1)
    j2 = 1 ^ sign ^ (delta >> 22 & 1)
    return pack('<HH', 0xf000 | sign << 10 | (delta >> 12 & 1023),
                0x9000 | j1 << 13 | j2 << 11 | (delta >> 1 & 2047))


def apply(image):
    if not isinstance(image, bytearray) or len(image) != 0xe1028:
        raise ValueError('expected mutable R2 package')
    if sha256(CODE).hexdigest() != DIGEST or START + len(CODE) > 0x0808e000:
        raise ValueError('incompatible idle payload')
    for start, end, digest in ABI:
        if sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError(f'incompatible R2 routine at {start:#x}')
    edits = [(addr, old, branch(addr, target)) for addr, old, target in HOOKS]
    edits.append((START, b'\xff' * len(CODE), CODE))
    for addr, old, _ in edits:
        if image[addr-BASE:addr-BASE+len(old)] != old:
            raise ValueError(f'incompatible idle preimage at {addr:#x}')
    for addr, _, new in edits:
        image[addr-BASE:addr-BASE+len(new)] = new
