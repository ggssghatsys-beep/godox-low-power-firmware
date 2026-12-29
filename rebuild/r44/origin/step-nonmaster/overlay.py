"""Install the R2 nonmaster Step drawer entry. The caller owns the package MD5."""
from struct import pack

BASE = 0x0800C000
START = 0x0808DC00
CODE = bytes.fromhex(
    "00f042f818b92046262116f05fb920468021bef791fa28468021bef78dfa20460221bdf7b6fd1df0"
    "6ff918b91e4926a616f07fb91d491e4e16f07bb910b500f023f80028bde810404ff000001af01980"
    "70b5002517490e68d1f8c04c1af028b810b500f011f80028bde810401bf071811149087838b11149"
    "087820b9487810b9022015f022bf70470d4908780d49097818b1022803d1042900e0002901d00020"
    "7047012070470000d0dc080824800708a6bd0a08880c0020b40d0020dd0b0020e30b002028080020"
    "e6ada5e995bf0000957a0408997904081400040000fe0100ecdc0808f07906080000000038dd0808"
    "18dd080804dd08080000000000000108000000007f95000001000100000000000000000000000200"
    "000000000000000000000000000000000000000020010000120012000000feff0000230000000110"
    "0000019c00000029800000019c000001ad500000019c00015cc4000000019c0039da30000000019c"
    "16ce7100000000019c0381000000001666be6666666666413deeffeeeeeeeeeea100019c002e7000"
    "000000019c0009c200000000019c0004d900000000019c00006e71000000019c000118e820000001"
    "9c259b418ec5000002cfedb72004beb20003b9630000001651000021000000000000"
)
# Original configure-disabled leg, native short-click, focused wheel eligibility, SET release.
HOOKS = (
    (0x080a3ec8, '20462621', 0x0808dc00, False),
    (0x080ab0fc, 'fdf729ff', 0x0808dc60, True),
    (0x080a7e0c, 'fff739ff', 0x0808dc3c, True),
    (0x080a7edc, 'fbf7f5fd', 0x0808dc60, True),
)


def branch(site, target, link):
    disp = target - site - 4
    if disp & 1 or not -(1 << 24) <= disp < 1 << 24:
        raise ValueError('unreachable Thumb branch')
    sign = disp >> 24 & 1
    j1 = 1 ^ sign ^ (disp >> 23 & 1)
    j2 = 1 ^ sign ^ (disp >> 22 & 1)
    return pack('<HH', 0xf000 | sign << 10 | (disp >> 12 & 1023),
                (0xd000 if link else 0x9000) | j1 << 13 | j2 << 11 | (disp >> 1 & 2047))


def apply(image):
    if not isinstance(image, bytearray):
        raise TypeError('expected mutable firmware image')
    if len(image) != 0xe1028 or START+len(CODE) > 0x0808e000:
        raise ValueError('unexpected package size or payload range')
    edits = [(addr,bytes.fromhex(old),branch(addr,target,link)) for addr,old,target,link in HOOKS]
    edits.append((START,b'\xff'*len(CODE),CODE))
    for addr, expected, _ in edits:
        if image[addr-BASE:addr-BASE+len(expected)] != expected:
            raise ValueError(f'nonmaster Step preimage mismatch at {addr:#010x}')
    for addr, _, new in edits:
        image[addr-BASE:addr-BASE+len(new)] = new
