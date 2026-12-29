"""Install the native Gr mode comparison layer before the package MD5 is updated."""
from hashlib import sha256
from pathlib import Path

BASE = 0x0800c000
HOOK = 0x080274b0
START = 0x0808df20
END = 0x0808e000
CODE = Path(__file__).with_name('groups.bin').read_bytes()
DIGEST = '96d11afb43be0490342a5b55489722e8ef42da79226f595e8d46d2f4ca936d04'
ABI = (
    (0x080273d0, 0x08027526, '226383deacc45878fcd928e7fed0e9168ebee3038b7c87af059f3d09b64f47fe'),
    (0x08027728, 0x08027760, '08a59701e10693ca18095b7bf45eaa5e684be2d4735fdb280ca9ee58a14e617b'),
)


def apply(image):
    if not isinstance(image, bytearray) or len(image) != 0xe1028:
        raise ValueError('expected a mutable iT32 release package')
    if not 0 < len(CODE) <= END - START or sha256(CODE).hexdigest() != DIGEST:
        raise ValueError('incompatible groups.bin')
    for start, end, digest in ABI:
        if sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError(f'incompatible native scan at {start:#x}')
    if image[START-BASE:END-BASE] != b'\xff' * (END-START):
        raise ValueError('reserved native scan area is occupied')
    image[HOOK-BASE:HOOK-BASE+4] = bytes.fromhex('66f036bd')  # B.W 0808df20
    image[START-BASE:START-BASE+len(CODE)] = CODE
