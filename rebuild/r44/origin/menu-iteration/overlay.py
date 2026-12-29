"""iT32 V1.18 quick drawer for the wake2 build. The caller owns the container MD5."""
from struct import pack

BASE = 0x0800C000
SIZE = 0xE1028
H = bytes.fromhex

# Offsets in the native widget table at 0x20001854.
SETTINGS, LINK, WIRELESS, ROLE = 0x34, 0xF4, 0x14, 0x74
MODEL, LOCK, SYNC, GR = 0xD4, 0x54, 0x94, 0xB4


def _branch(site, target, link=True):
    delta = target - site - 4
    if delta & 1 or not -(1 << 24) <= delta < (1 << 24):
        raise ValueError(f"Thumb BL out of range at {site:#x}")
    sign = (delta >> 24) & 1
    j1 = 1 ^ sign ^ ((delta >> 23) & 1)
    j2 = 1 ^ sign ^ ((delta >> 22) & 1)
    return pack('<HH', 0xF000 | sign << 10 | (delta >> 12 & 1023),
                (0xD000 if link else 0x9000) | j1 << 13 | j2 << 11 | (delta >> 1 & 2047))


def _wheel(slots):
    # The first group_add (settings) precedes this span. The last call tail
    # appends the two custom controls after the eighth native card.
    start = 0x0803E0DC
    code = bytearray()
    for i, slot in enumerate(slots):
        if slot < 128:
            code.extend(pack('<H', 0x6829 | (slot // 4) << 6))  # ldr r1,[r5,#slot]
        else:
            code.extend(pack('<HH', 0xF8D5, 0x1000 | slot))
        code.extend(H('2068'))  # ldr r0,[r4] (group)
        if i < len(slots) - 1:
            code.extend(_branch(start + len(code), 0x08048330))
    return bytes(code)


def _edits():
    # r3 is tile Y. Link used to copy its zero Y to the alignment argument
    # r1, which must stay zero when the card moves down to the third row.
    yield 0x080160F4, H('0023 a522 1946'), H('a223 a522 0021')
    yield 0x080162DE, H('a223'), H('0023')  # lock
    yield 0x080161C0, H('5123'), H('f323')  # sender/receiver mode
    yield 0x080163E0, H('f323'), H('5123')  # Gr/Multi
    yield 0x0803E0DC, _wheel((LINK, WIRELESS, ROLE, MODEL, LOCK, SYNC, GR)), _wheel(
        (LOCK, WIRELESS, GR, MODEL, LINK, SYNC, ROLE))

    # Preposition the hidden grid too, so the first frame of a pull starts
    # at the same row as scroll-end. Both original calls have a live card.
    align = 0x080A3AB2
    for site, reg in ((0x080164CC, 'd4'), (0x080159D6, 'd8')):
        yield site, H(reg + 'f83400') + _branch(site + 4, 0x0804F7B0), (
            H(reg + 'f8d400') + _branch(site + 4, align))

    # Fresh-open only. Leave LINK resume above this block and detail return
    # outside it. Fit the shared grid-position helper within the replaced code.
    old = H('6c6b f4b1 07f007fa d8b1 6568 4ff2b176 c0f60406 '
            '45b1 07f0d4fa 28b1 06f19403 2846 0021 0022 9847 '
            '2046 0021 b047 48f22d41 c0f60401 2046 8847 '
            '2046 0421 a8f73bfb')
    new = (H('d5f8d440 ecb1')       # ldr.w r4,[r5,#MODEL] / cbz r4,done
           + _branch(0x080A3A86, 0x080AAE96)  # is_valid(r4)
           + H('d0b1 6568 2db1')   # cbz r0,done / parent / cbz r5,focus
           + _branch(0x080A3A90, 0x080AB042)  # is_valid(r5)
           + H('10b1 2046')        # cbz r0,focus / mov r0,r4
           + _branch(0x080A3A98, align)
           + H('2046')             # focus the visible modeling-light card
           + _branch(0x080A3A9E, 0x0804842C)
           + H('2046 0421')        # clear LV_STATE_FOCUS_KEY as in OEM
           + _branch(0x080A3AA6, 0x0804C138)
           + H('0ae0 00bf 00bf 00bf')  # branch to existing configure-link tail
           + H('28b1 4068 18b1 a221 0022')   # align: grid=card->parent, y=162, no animation
           + _branch(0x080A3ABC, 0x0804F844, link=False)
           + H('7047'))
    yield 0x080A3A80, old, new


def apply(image: bytearray) -> None:
    """Preflight all menu edits, then apply in place. A mismatch leaves image intact."""
    if not isinstance(image, bytearray):
        raise TypeError("apply requires a bytearray")
    if len(image) != SIZE:
        raise ValueError(f"expected a {SIZE}-byte V1.18 package")
    edits = list(_edits())
    # Adjacent inherited entry/exit code used by the edits above.
    guards = [(0x08015A22, H('95f0f7bc')),  # branch to fresh-open wrapper
              (0x0803E118, H('bde87040 62f05aba')),  # tail -> extended group_add
              (0x080A3AC2, H('bde87040 00f0bab9'))]
    for address, expected in guards + [(a, old) for a, old, _ in edits]:
        offset = address - BASE
        if image[offset:offset + len(expected)] != expected:
            raise ValueError(f"menu preimage mismatch at {address:#010x}")
    if any(len(old) != len(new) for _, old, new in edits):
        raise ValueError("menu patch would change package size")
    for address, _, replacement in edits:
        offset = address - BASE
        image[offset:offset + len(replacement)] = replacement
