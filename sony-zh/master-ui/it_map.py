"""iT32 / iT32R address maps, ROM call tables, and single-pass source relocator."""

import re
from toolchain import BASE_RMAP, IT_GLYPH_BYTES, PARENT_GLYPH_BYTES, require, branch, branch_target

TEST7 = [
    (0x8083F70, 572),
    (0x8086820, 1096),
    (0x80783B8, 452),
    (0x8074E38, 236),
    (0x807B6AC, 372),
    (0x806E4D8, 4644),
    (0x8088998, 1172),
    (0x8079AE4, 2596),
    (0x8064820, 652),
    (0x8066E30, 1184),
    (0x8069BBC, 2372),
    (0x8078A54, 636),
]
# Thumb destinations decoded from the parents.json iT32 image. R uses the
# separate manifest-backed hooks below. Each tuple pins the opcode as well.
RADIO = {
    0x8027252: ("multi_gr_sync", 0x806a1a2, False),
    0x80274aa: ("multi_gr_periodic", 0x806a194, False),
    0x80272d0: ("multi_sync", 0x806a164, False),
    0x802761a: ("multi_periodic", 0x806a16e, False),
    0x80275fa: ("multi_rearm", 0x806a178, True),
    0x804fb6c: ("drawer_state", 0x806a1b8, False),
    0x808d518: ("queue6", 0x806a268, False),
    0x80a08f6: ("shoot6", 0x806a28e, True),
    0x8094000: ("fields6", 0x8064a68, False),
    0x8094004: ("save6", 0x80783b8, False),
    0x8094008: ("apply6", 0x8078c60, False),
    0x8094010: ("clear6", 0x809506c, False),
    0x809498c: ("aux6", 0x806a1ec, False),
    0x8090bcc: ("action6", 0x806a1fe, False),
    0x8090972: ("savemask6", 0x806a21e, False),
    0x809085a: ("toggle6", 0x806a234, False),
}

# File offsets in the five parents.json V100 images, including the Gr paint
# helper (first in each row) which must stay native.

RMAP = {
    **BASE_RMAP,
    **{a: a - 0x78 for a in (
        0x8048330, 0x80483ec, 0x80486f4, 0x804f900, 0x8048540, 0x804e5a4,
        0x804e4b4, 0x804cbe6, 0x804b792, 0x804c0be, 0x804842c, 0x804854c,
        0x804d15c, 0x804feb0, 0x805005c, 0x804f844, 0x80419d8, 0x804ac0a,
        0x804e40c, 0x804b806, 0x804c138, 0x8047998,
    )},
    **{a: a + 0x44 for a in (
        0x20001968, 0x20001ba8, 0x20001e98, 0x20001854, 0x200018a8, 0x200019e8,
        0x200019ec, 0x20001eb0,
    )},
    **{a: a + 0x2 for a in (
        0x20000b18, 0x20000b1a, 0x20000afa, 0x20000b26, 0x20000ae9,
    )},
    **{a: a - 0x3a0 for a in (
        0x807ecc8, 0x807bee4, 0x807a6e8,
    )},
    0x8020df0: 0x8020e80,
    0x8014982: 0x80148ee,
    0x801d860: 0x801d7f4,
    0x8059290: 0x8059214,
    0x20001058: 0x20001054,
    0x20001469: 0x200014ad,
    0x1000fce8: 0x1000fcda,
    0x803e128: 0x803e118,
    0x808c964: 0x80a9444,
    0x8020ef4: 0x8020f84,
    0x808c826: 0x8097d14,
    0x80a9f58: 0x80a4480,
    0x8091000: 0x808abd8,
    0x809647e: 0x809f868,
    0x802e504: 0x802e4e4,
    0x808e008: 0x80a8140,
    0x8019da8: 0x8019cf0,
    0x80a85d8: 0x80aa1d0,
    0x802a204: 0x802a1b0,
    0x80a429a: 0x80a6764,
    0x809c1cb: 0x809be3f,
    0x80ab650: 0x80aa080,
    0x80aac5c: 0x80a8a30,
    0x80948bc: 0x80a9372,
    0x806b22c: 0x806afb4,
}


# Phase 5 iT32 NATIVE call sites, using the Test7 addresses before relocation.
# R destinations are the same ones used by prepare_source, resolved only once.
IT_ROM = {
    "it_send": 0x8022dbc,
    "it_wait": 0x8036c28,
    "it_display": 0x8042f54,
    "it_invalidate": 0x804e398,
    "it_valid": 0x804e4b4,
    "scroll_y": 0x804d15c,
    "scroll_to": 0x804f844,
    "it_child": 0x804cbc0,
    "it_editing": 0x8048540,
    "it_focused": 0x804854c,
    "it_focus": 0x804842c,
    "it_clear_flag": 0x804c0be,
    "it_add_flag": 0x804b792,
    "it_refresh_local": 0x8059290,
    "it_set_style": 0x804f900,
}


def rom_calls(img, r):
    calls = {}
    for name, pc in IT_ROM.items():
        target = RMAP[pc] if r else pc
        require(img.base <= target < img.base + img.limit and
                all(not (a <= target < h) for a, h in img.pool), (name, "native destination"))
        # Both extremes must be reachable by direct Thumb BL without veneers.
        for site in (img.base, img.base + img.limit - 4):
            branch(site, target, True)
        calls[name] = target | 1
    return calls


def replace_once(text, old, new, file):
    if text.count(old) != 1:
        raise RuntimeError(f"{file} expected exactly one {old!r}")
    return text.replace(old, new, 1)


# Match whole address tokens only, leaving comments, strings and other
# constants unchanged. The scratch layout moves down by 768 - 480 bytes.
ADDRESS = re.compile(
    r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\b(?P<addr>0[xX][0-9a-fA-F]{7,8})(?=[uUlL]*\b)',
    re.S,
)
SCRATCH = {a: a - (IT_GLYPH_BYTES - PARENT_GLYPH_BYTES) for a in (0x1000F670, 0x1000F6C0, 0x1000F710, 0x1000F720)}


def prepare_source(file, r):
    text = file.read_text()
    # live.c embeds two address operands inside quoted inline assembly.
    if r and file.name == "live.c":
        for address in (0x20000BE3, 0x20000AF9):
            text = replace_once(text, f'"ldr ip, ={address:#x}\\n"',
                                f'"ldr ip, ={RMAP[address]:#x}\\n"', file)
    if r and file.name == "quick.h":
        text = replace_once(text, "!PTR(0x1000fa78)", "!MEM8(0x1000fcda)", file)
    if file.name == "native.h":
        text = replace_once(text, "static int active_cap(",
                            "static __attribute__((noinline)) int active_cap(", file)
        for fn in ("label_font", "fill", "fill_opa", "label_font_align"):
            text = replace_once(text, f"static void {fn}(",
                                f"static __attribute__((noinline)) void {fn}(", file)
    if file.name in ("glyph.c", "glyphR.c"):
        guard = "if(n>{}-(unsigned)(d-base))return 0;"
        text = replace_once(text, guard.format(PARENT_GLYPH_BYTES),
                            guard.format(IT_GLYPH_BYTES), file)

    def relocate(match):
        if not match["addr"]:
            return match[0]
        address = int(match[0], 16)
        target = SCRATCH.get(address, RMAP.get(address) if r else None)
        return hex(target) if target is not None else match[0]

    return ADDRESS.sub(relocate, text)



