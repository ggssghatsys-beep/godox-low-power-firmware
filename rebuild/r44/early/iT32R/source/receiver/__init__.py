"""iT32R V1.02 receiver port of upstream/iT32/source/it32_receiver_e.py.
All code offsets, LVGL calls, fonts and globals below refer to R stock only.
"""
import struct
import re
from hashlib import sha256
from copy import copy
from power.manual_r import BASE, SHA, assemble

from group_font_glyphs import extend_group_font, scaled_group_font
from receiver_group_palette import paint_group_picker


MANUAL = 0x1000ff20
MULTI = 0x1000ff34
METERING = 0x1000ff48


def emit(img, source, label):
    # Use the checked Thumb branch encoder for external jumps.
    source = re.sub(r"(bl|b\.w) (0x[0-9a-f]+)", r"\1 @\2", source)
    return img.reserve(assemble(img.base + img.free, source), label)


def extend_receiver_arrays(img):
    # Each native array needs seventeen slots including the local one.
    # Leave the sender's state at 0x1000ffa0 and its working records intact.
    img.change(0x3f2ee, img.assemble(0x3f2ee, "movw r1, #0xff20"),
               "Reserve six-letter and ten-digit receiver state after the display heap")
    # Rewrite only R factory literals.
    reference_area = range(0x260, 0x54500, 4)
    for original, extended in (
        (0x20000b07, MANUAL),
        (0x20000b13, MULTI),
        (0x20000b4d, METERING),
        (0x2000098c, 0x1000ff5c),
        (0x20000992, 0x1000ff70),
    ):
        for offset in range(6):
            pointer = struct.pack("<I", original + offset)
            for at in reference_area:
                if img.data[at:at+4] == pointer:
                    img.change(at, struct.pack("<I", extended + offset),
                               "Point firmware at the expanded receiver group array")

    defaults = emit(img, f"""
        push {{r0-r4,lr}}
        movs r0, #70
        ldr r1, ={MANUAL+6:#x}
        ldr r2, ={MULTI+6:#x}
        movs r3, #11
        movs r4, #0
        ldr ip, ={METERING+6:#x}
    next_slot:
        strb r0, [r1], #1
        strb r0, [r2], #1
        strb r4, [ip], #1
        subs r3, #1
        bne next_slot
        pop.w {{r0-r4,lr}}
        ldr ip, =0x20000ae2
        b.w 0x801512c
    """, "Initialize the receiver's additional groups to the native manual and Multi defaults")
    img.jump(0x9128, defaults, "Initialize all seventeen receiver group slots")

    for at, start, zero, continuation in (
        (0x2391a, "r1", "r0", 0x802f924),
        (0x24f9c, "r0", "r4", 0x8030fa6),
    ):
        for offset in range(0, 10, 2):
            assert img.instruction(at + offset).mnemonic == "strb"
        clear = emit(img, f"""
            push {{r2,r3}}
            mov r2, {start}
            movs r3, #17
        next_slot:
            strb {zero}, [r2], #1
            subs r3, #1
            bne next_slot
            pop {{r2,r3}}
            b.w {continuation:#x}
        """, "Clear all seventeen TTL metering slots during receiver reset")
        img.jump(at, clear, "Reset TTL metering for all receiver groups")


def patch_receiver_addressing(img):
    # R has two additional +/- paths that maintain both the UI slot and
    # the persisted radio address. The native bias is zero or one.
    for at, delta, resume in ((0x8e64, 15, 0x8014e86), (0x11ddc, 1, 0x801ddf6)):
        dest = emit(img, f"""
            subs r1, r1, r0
            adds r1, #{delta}
            and r1, r1, #15
            add r0, r1
            strb r0, [r2]
            cmp r1, #6
            ite lo
            addlo.w r0, r1, #10
            subhs.w r0, r1, #6
            ldr r1, =0x2000082a
            b.w {resume:#x}
        """, "Wrap the receiver group selector across A-F and 0-9")
        img.jump(at, dest, "Advance the logical slot and wire address together")
    # Keep the six original logical indices. The ten digits follow F in RAM
    # and in the popup. The wireless address itself stays 0–9 or 0x0a–0x0f.
    for at, prefix, suffix in (
        (0x8502, "subs r0, r0, r1", "ldr r1, =0x2000082a\nb.w 0x8014508"),
        (0x22c64, "ldrb r0, [r0]\nsubs r0, r0, r3", "b.w 0x802ec6e"),
        (0x49de0, "ldrb r0, [r2]\nsubs r0, r0, r1", "b.w 0x8055dea"),
    ):
        to_wire = emit(img, f"""
            {prefix}
            cmp r0, #6
            ite lo
            addlo r0, #10
            subhs r0, #6
            {suffix}
        """, "Encode the logical receiver group as the native wireless address")
        img.jump(at, to_wire, "Support digit addresses when updating the receiver group")

    for at, reg, prefix, suffix in (
        (0x17d0e, "r0", "", "add r0, r1\nb.w 0x8023d12"),
        (0x4988c, "r1", "", "add r0, r1\nldr r1, =0x20000b3d\nb.w 0x8055892"),
    ):
        to_index = emit(img, f"""
            {prefix}
            cmp {reg}, #16
            it hs
            movhs {reg}, #10
            cmp {reg}, #10
            ite lo
            addlo {reg}, #6
            subhs {reg}, #10
            {suffix}
        """, "Decode the native wireless address into the receiver group index")
        img.jump(at, to_index, "Restore or highlight any of the sixteen receiver groups")

    for at in (0x20c34, 0x49dec, 0x4d052):
        source = "r5" if at == 0x4d052 else "r4"
        assert img.instruction(at).op_str == f"r0, {source}, #0xa"
        img.change(at, img.assemble(at, f"mov.w r0, {source}"), "Validate the full receiver address byte")
        assert img.instruction(at + 4).op_str == "r0, #5"
        img.change(at + 4, img.assemble(at + 4, "cmp r0, #16"), "Allow receiver addresses 0 through 15")

    assert img.instruction(0x4d436).op_str == img.instruction(0x4d43a).op_str == "r0, #5"
    img.change(0x4d436, img.assemble(0x4d436, "cmp r0, #16"), "Preserve the selected receiver group across modes")
    img.change(0x4d43a, img.assemble(0x4d43a, "movs r0, #16"), "Clamp the receiver index to the last valid slot")


def patch_receiver_chooser(img):
    # The popup's original bold font already includes digits. The smaller
    # badge keeps its exact original A–F glyphs and receives matching digits.
    badge_pointer = 0x49f58
    assert struct.unpack_from("<I", img.data, badge_pointer)[0] == 0x80782dc
    # R uses the same 16-byte glyph records as the original iT32.
    font_image = copy(img)
    font_image.model = "iT32"
    badge = extend_group_font(font_image, 0x80782dc, 0x807a348, "0123456789", match_letter="D")
    img.change(badge_pointer, struct.pack("<I", badge), "Draw bold digits on the Receiver badge")
    grid_font = 0x807a348
    small_f = scaled_group_font(font_image, grid_font, grid_font, "F", f_adjustment=(0.92, 3))
    img.free = font_image.free
    format_label = emit(img, f"""
        cmp r4, #5
        bne original
        push {{r0-r2,lr}}
        ldr r1, ={small_f:#x}
        movs r2, #0
        bl 0x804fe8c
        pop.w {{r0-r2,lr}}
    original:
        b.w 0x804ab92
    """, "Align the smaller bold F with the other Receiver letters")
    # Keep the first four widget pointers in their native table. Find the
    # extra controls by walking the popup's child array after title/back.
    assert img.instruction(0x4e808).op_str == "r4, #4"
    img.change(0x4e808, img.assemble(0x4e808, "cmp r4, #16"), "Build sixteen receiver group buttons")
    img.change(0x4e798, img.assemble(0x4e798, "mov.w r8, #42"), "Fit two receiver group rows")
    img.change(0x4e79c, img.assemble(0x4e79c, "movs r0, #36\nstr r0, [sp]"),
               "Use equal-width group buttons")

    for at, slot, stock_call, target, continuation in (
        (0x4e7ba, 0x58, 0x804fe60, 0x804fe60, 0x805a7c0),
        (0x4e7fe, 0x68, 0x804ab92, img.base + format_label, 0x805a804),
    ):
        assert img.instruction(at).mnemonic == "str"
        assert img.instruction(at + 2).op_str == f"#{stock_call:#x}"
        gate = emit(img, f"""
            cmp r4, #4
            it lo
            strlo r0, [r5,#{slot}]
            bl {target:#x}
            b.w {continuation:#x}
        """, "Preserve the four original receiver widget slots")
        img.change(at, img.assemble(at, f"b.w {img.addr(gate)}\nnop"),
                   "Keep extra receiver group widgets in the popup child array")

    glyph = emit(img, """
        cmp r4, #6
        ite lo
        addlo.w r2, r4, #0x41
        addhs.w r2, r4, #0x2a
        b.w 0x805a7fc
    """, "Label the group buttons A–F and 0–9")
    img.jump(0x4e7f8, glyph, "Draw the native letter or digit for the group")

    position = emit(img, """
        movs r4, #0
    next_button:
        ldr r0, [r6,#0x54]
        adds r1, r4, #2
        bl 0x804cb48
        and r1, r4, #7
        movs r2, #39
        mul r1, r1, r2
        adds r1, #5
        lsrs r2, r4, #3
        movs r3, #48
        mul r2, r2, r3
        adds r2, #44
        bl 0x804f9a2
        adds r4, #1
        cmp r4, #16
        blo next_button
        b.w 0x805a834
    """, "Place sixteen receiver group buttons in two rows")
    img.jump(0x4e80c, position, "Lay out all receiver groups")

    select = emit(img, """
        ldr r2, [r5,#0x64]
        cmp r2, r4
        beq select_d
        push {r0,r1,r3,r6,r7,lr}
        movs r6, #4
        ldr r7, [r5,#0x54]
    next_button:
        mov r0, r7
        adds r1, r6, #2
        bl 0x804cb48
        cmp r0, r4
        beq select_extra
        adds r6, #1
        cmp r6, #16
        blo next_button
        pop.w {r0,r1,r3,r6,r7,lr}
        b.w 0x802ec5e
    select_extra:
        mov r2, r6
        pop.w {r0,r1,r3,r6,r7,lr}
        ldrb.w ip, [r1]
        add r2, ip
        b.w 0x802ec5c
    select_d:
        ldrb r2, [r1]
        adds r2, #3
        b.w 0x802ec5c
    """, "Route any extra receiver group through the native setter")
    img.jump(0x22c50, select, "Select the extra receiver group buttons")

    assert img.instruction(0x4d076).op_str == "r4, #0"
    assert img.instruction(0x4d078).op_str == "r7, r5, #0xa"
    assert img.instruction(0x43d82).op_str == "r1, #0x30"
    assert img.instruction(0x43d98).op_str == "r1, #0x32"
    body = paint_group_picker(0x54, "0x804cb48", "0x804fd50", "0x804fd72",
                             "0x804fd94", "0x804fe74")
    highlight = emit(img, body, "Color all Receiver groups from the original palette")
    img.jump(0x4d076, highlight, "Color all Receiver groups and outline the active tile")


def install(img):
    if not __debug__ or img.base != BASE or sha256(img.original).hexdigest() != SHA:
        raise ValueError("Expected iT32R V1.02 stock and assertions enabled")
    if not 0x8fee4 <= img.free < 0xa0000 or img.free % 4:
        raise ValueError("Invalid R code allocation")
    for at in (0x3f2ee, 0x9128, 0x2391a, 0x24f9c, 0x8502, 0x22c64, 0x49de0,
               0x17d0e, 0x4988c, 0x20c34, 0x49dec, 0x4d052, 0x4d436, 0x4d43a,
               0x49f58, 0x4e808, 0x4e798, 0x4e79c, 0x4e7ba, 0x4e7fe, 0x4e7f8,
               0x4e80c, 0x22c50, 0x4d076, 0x4d078, 0x43d82, 0x43d98, 0x8e64, 0x11ddc):
        if img.data[at:at+4] != img.original[at:at+4]:
            raise ValueError(f"RX hook already occupied at {at:#x}")
    extend_receiver_arrays(img)
    patch_receiver_addressing(img)
    patch_receiver_chooser(img)
