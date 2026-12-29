"""R2 Multi grid post-overlay. The caller updates container MD5 after layering."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

HERE = Path(__file__).resolve().parent
BASE = 0x0800C000
START = 0x0808e800
CODE = (HERE / 'grid.bin').read_bytes()
META = json.loads((HERE / 'entries.json').read_text())
HOOKS = (
    (0x0805A6A2, 0x08058FEC, 'install', False),
    (0x0803F448, 0x080A05DC, 'prev', True),
    (0x0803F472, 0x080A05D8, 'next', True),
)
ABI = (
    (0x0805a48c, 0x0805a700, '23bb1249d4c4bfeaa66ae29c93926236c83cad947edff570d22b3deea44d45ee'),
    (0x0802eb10, 0x0802ec1c, '9284cc8646dfaee3453f7082438c6761161f693b45b0ca4a1187c34b94f752fc'),
    (0x0808c8fa, 0x0808c95a, '58515934b2251f6049f44eb6e644d42df7825232bef1bce75f6004cc426640ca'),
    (0x080a70ac, 0x080a70f0, 'ec9fa1b064a8012bd29a987ca46505a0e21ffc5017c237e4318eacb6ec20c3a8'),
    (0x080abb60, 0x080abb82, '453691d21ea91414f3f57f3f3f4be619e28a0be12fc70f2f3bda291c028f09f3'),
)

def branch(site, target, link):
    delta = target - site - 4
    if delta & 1 or not -(1<<24) <= delta < (1<<24):
        raise ValueError('Thumb branch displacement')
    sign = delta >> 24 & 1
    j1 = 1 ^ sign ^ (delta >> 23 & 1)
    j2 = 1 ^ sign ^ (delta >> 22 & 1)
    return pack('<HH', 0xf000 | sign << 10 | (delta >> 12 & 1023),
                (0xd000 if link else 0x9000) | j1 << 13 | j2 << 11 | (delta >> 1 & 2047))

def apply(image: bytearray) -> None:
    if not isinstance(image, bytearray):
        raise TypeError('Expected mutable bytearray')
    if len(image) != 0xe1028 or sha256(CODE).hexdigest() != META['sha256']:
        raise ValueError('Package length or payload mismatch')
    for start, end, digest in ABI:
        if sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError(f'Incompatible grid ABI at {start:#x}')
    edits = [(START, b'\xff'*len(CODE), CODE)]
    for site, old, name, link in HOOKS:
        target = META[name]
        if not START <= target < START+len(CODE):
            raise ValueError('Unexpected grid entry')
        edits.append((site, branch(site, old, link), branch(site, target, link)))
    for address, expected, _ in edits:
        offset = address-BASE
        if image[offset:offset+len(expected)] != expected:
            raise ValueError(f'Unexpected preimage at {address:#x}')
    for address, _, replacement in edits:
        offset = address-BASE
        image[offset:offset+len(replacement)] = replacement
