"""Manage extended Gr rows across Multi transitions in the V1.18 wake2 layout."""
from hashlib import sha256
from struct import pack

BASE = 0x0800C000
START = 0x0808D100
# Linked lifecycle.S, with lifecycle.ld. No assembler required by the caller.
CODE = bytes.fromhex(
    "1948007800f00300022817f4618f10f0b9ba1548007800f00300022850f05385"
    "704770b5bef735fb10f035bd13b50f4a1268a2b9bff757fd042810d10c4a1278"
    "531e062b0bd8062a09d0012a0cbf00230123084a12789a4201d110f034fdbde8"
    "13401ef0a9b800bff90a0020bcff0010bc000020c9000020"
)
# Site, required old callee, new callee.
HOOKS = (
    (0x0802535A, 0x0809D684, START),
    (0x0809DAF4, 0x0809DBC6, START + 0x12),
    (0x0802544C, 0x0804B792, START + 0x22),
    (0x080253EC, 0x080AB2B8, START + 0x2C),
)
ABI_RANGES = (
    (0x0809DB96, 0x0809DBF2, "6bec369a98565af14ff7fa677093e7e6d99c140df67a7fc25d6091c24b5f41d0"),
    (0x0809DA5E, 0x0809DA8C, "94971bc089d690260c38599a9c99eebc9d06e6c4a91cd2355cc64aebc64497ef"),
    (0x0809D684, 0x0809D768, "6668e5ee1fcd74d5eb78518134b1dc2593391969b5415c2dc7844dc6780200a0"),
    (0x080AB2B8, 0x080AB2CE, "80a273a450ebec68f08af596816fa17ccc3d687f452e000b95374afa87a49f5a"),
    (0x080253D6, 0x080253EC, "f2f9884a38daefe8443c96dba7d6f5daac761d2bbe22329c0a4fa499664c2020"),
    (0x0802543E, 0x0802544C, "1ee6735c35b5930c7536aeb3aac7fbf18f77ce256395b4f522d1c5fcdd7664be"),
)


def _bl(site, target):
    delta = target - site - 4
    if delta & 1 or not -(1 << 24) <= delta < (1 << 24):
        raise ValueError("Invalid Thumb BL displacement")
    sign = (delta >> 24) & 1
    j1 = 1 ^ sign ^ ((delta >> 23) & 1)
    j2 = 1 ^ sign ^ ((delta >> 22) & 1)
    return pack("<HH", 0xF000 | sign << 10 | (delta >> 12 & 1023),
                0xD000 | j1 << 13 | j2 << 11 | (delta >> 1 & 2047))


def apply(image: bytearray) -> None:
    """Validate all dependencies, then edit in place. Caller owns the container MD5."""
    if not isinstance(image, bytearray):
        raise TypeError("apply requires a bytearray")
    if len(image) != 0xE1028:
        raise ValueError("Unexpected iT32 package length")
    for start, end, digest in ABI_RANGES:
        if sha256(image[start-BASE:end-BASE]).hexdigest() != digest:
            raise ValueError(f"Unexpected routine at {start:#010x}")
    edits = [(site, _bl(site, old), _bl(site, new)) for site, old, new in HOOKS]
    edits.append((START, b"\xff" * len(CODE), CODE))
    for address, expected, _ in edits:
        offset = address - BASE
        if image[offset:offset+len(expected)] != expected:
            raise ValueError(f"Unexpected preimage at {address:#010x}")
    for address, _, replacement in edits:
        offset = address - BASE
        image[offset:offset+len(replacement)] = replacement
