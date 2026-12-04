"""Extend each V100 receiver group selector to A–F and 0–9."""

from dataclasses import dataclass
from v100_group_font import receiver_fonts


@dataclass(frozen=True)
class Receiver:
    increase: int
    decrease: int
    saved_limit: int
    settings_address: int
    runtime_address: int
    badge_create: int
    badge_update: int
    popup_paint: int
    paint_return: int
    button_size: int
    select: int
    packet: int
    ui_shift: int
    group: int
    radio_group: int
    radio_config: int
    mode: int
    power: int


RECEIVERS = {
    "C": Receiver(0x8210, 0x393c, 0xcade, 0xcae8, 0x3264, 0x3c16e, 0x14270,
                  0x3f736, 0x3f7e0, 0x413ea, 0x15b56, 0xed6a, 0x7d4,
                  0x20000553, 0x2000038e, 0x2000133c, 0x20000511, 0x2000051e),
    "N": Receiver(0x7ef0, 0x3834, 0xccae, 0xccba, 0x319c, 0x3ba4a, 0x13668,
                  0x3ef9e, 0x3f048, 0x40c42, 0x15260, 0xf082, 0,
                  0x20000513, 0x2000034e, 0x20001300, 0x200004d3, 0x200004e0),
    "S": Receiver(0x8ce4, 0x4364, 0xd5ce, 0xd5da, 0x3cc8, 0x3c36a, 0x14530,
                  0x3f916, 0x3f9c0, 0x415ba, 0x15da4, 0xf88e, 0x920,
                  0x20000555, 0x2000038e, 0x20001340, 0x20000513, 0x20000520),
    "F": Receiver(0x8cec, 0x3dd0, 0xd85c, 0xd86c, 0x3740, 0x3c2fa, 0x143dc,
                  0x3f876, 0x3f920, 0x41562, 0x15c14, 0xfc8e, 0x8b0,
                  0x20000503, 0x2000033e, 0x200012f0, 0x200004c3, 0x200004d0),
    "O": Receiver(0x8098, 0x393c, 0xcdae, 0xcdba, 0x32a2, 0x3b7fe, 0x13790,
                  0x3ed4a, 0x3edf4, 0x409ee, 0x15188, 0xf192, -0x24c,
                  0x2000054d, 0x2000038e, 0x2000133c, 0x2000050d, 0x2000051a),
}


def add_receiver_f(image, mount):
    rx = RECEIVERS[mount]
    canon = mount == "C"
    first_slot = 0 if canon else 1
    extra_slot = first_slot + 5
    address_offset = 10 - first_slot
    addr = image.addr
    child = addr(0x32c54 + rx.ui_shift)
    badge_font, grid_font, set_font = receiver_fonts(image, mount, rx.ui_shift)

    def replace_immediate(offset, old, new, message):
        ins = image.instruction(offset)
        assert ins.size == 2 and ins.bytes[0] == old
        assert int(ins.op_str.rsplit("#", 1)[1], 0) == old
        image.change(offset, bytes((new, ins.bytes[1])), message)

    def call_target(offset):
        ins = image.instruction(offset)
        assert ins.mnemonic == "bl" and ins.op_str.startswith("#0x")
        return ins.op_str[1:]

    def install(at, source, message):
        image.jump(at, image.inject(source, message), message)

    # Store the actual wire address in the separate field the stock firmware
    # already saves alongside the group slot. All additional manual groups
    # use one active slot, because a receiver follows one group at a time.
    functions = image.inject(f"""
        b.w select_group
        b.w current_group
        b.w wire_from_slot

    select_group:
        cmp r0, #6
        ite lo
        addlo r1, r0, #10
        subhs r1, r0, #6
        ldr r2, ={rx.radio_group:#x}
        cmp r0, #5
        blo store
        ldrb r3, [r2]
        cmp r3, r1
        beq manual
        ldr r3, ={rx.power + extra_slot:#x}
        movs r0, #255
        strb r0, [r3]
    manual:
        ldr r3, ={rx.mode:#x}
        ldrb r0, [r3]
        and r0, r0, #0xe4
        orr r0, r0, #0x11
        strb r0, [r3]
        movs r0, #5
    store:
        strb r1, [r2]
        ldr r2, ={rx.radio_config:#x}
        strb r1, [r2,#0x17]
        ldr r2, ={rx.group:#x}
        adds r0, #{first_slot}
        strb r0, [r2]
        mov r0, r1
        bx lr

    current_group:
        ldr r0, ={rx.group:#x}
        ldrb r0, [r0]
        push {{r3,lr}}
        bl wire_from_slot
        cmp r0, #10
        ite lo
        addlo r0, #6
        subhs r0, #10
        pop {{r3,pc}}

    wire_from_slot:
        cmp r0, #{extra_slot}
        bne native_address
        ldr r0, ={rx.radio_config:#x}
        ldrb r0, [r0,#0x17]
        cmp r0, #9
        bls valid_wire
        movs r0, #15
    valid_wire:
        bx lr
    native_address:
        adds r0, #{address_offset}
        bx lr
    """, "Map all Receiver groups with a separate wire address and one safe manual slot")
    set_group = addr(functions)
    current_group = addr(functions + 4)
    wire_from_slot = addr(functions + 8)

    replace_immediate(rx.saved_limit, extra_slot - 1, extra_slot, "Accept the extra Receiver slot on reload")

    # Keep group and channel settings in the stock storage format. The group
    # wire byte at settings +0x17 is already restored by the stock loader.
    settings_reg = "r2" if mount in "NS" else "r1"
    expected_add = "0xa" if canon else "9"
    assert image.instruction(rx.settings_address).op_str == f"{settings_reg}, #{expected_add}"
    settings_target = image.instruction(rx.settings_address + 2).op_str
    destination_reg = "r2" if mount == "O" else "r3"
    assert settings_target == f"{settings_reg}, [{destination_reg}]"
    install(rx.settings_address, f"""
        push {{r0,r1,r2,lr}}
        mov r0, {settings_reg}
        bl {wire_from_slot}
        mov ip, r0
        pop.w {{r0,r1,r2,lr}}
        mov {settings_reg}, ip
        strb {settings_target}
        b.w {addr(rx.settings_address + 4)}
    """, "Restore the persisted Receiver wire address")

    assert image.instruction(rx.runtime_address + 2).op_str == "r0, [r1]"
    install(rx.runtime_address, f"""
        push {{r1-r3,lr}}
        bl {wire_from_slot}
        pop.w {{r1-r3,lr}}
        strb r0, [r1]
        b.w {addr(rx.runtime_address + 4)}
    """, "Retain the active Receiver wire address during settings refresh")

    # Both native direct rotary group operations share the same selection as
    # the picker. The native caller has already saved r4 and lr.
    for at, step in ((rx.increase, "adds"), (rx.decrease, "subs")):
        assert image.instruction(at).mnemonic == "ldr"
        install(at, f"""
            bl {current_group}
            {step} r0, #1
            and r0, r0, #15
            bl {set_group}
            pop {{r4,pc}}
        """, "Cycle through all 16 Receiver groups with the rotary controls")

    # The front badge already renders numeric group letters. Use the
    # retained wire byte for the extended selection before applying colors.
    start_badge = rx.badge_create - 10
    assert image.instruction(start_badge).op_str == "r0, [r1]"
    install(start_badge, f"""
        push {{r1-r3,lr}}
        ldrb r0, [r1]
        bl {wire_from_slot}
        pop.w {{r1-r3,lr}}
        b.w {addr(start_badge + 4)}
    """, "Read the actual group for the Receiver badge")
    for limit, source in ((rx.badge_create, "r4"), (rx.badge_update, "r4"), (rx.popup_paint, "r5")):
        assert image.instruction(limit - 4).op_str == f"r0, {source}, #0xa"
        image.change(limit - 4, image.assemble(limit - 4, f"mov r0, {source}\nnop"), "Validate the full Receiver address range")
        replace_immediate(limit, 5, 16, "Accept letter and numeric Receiver groups")

    size = rx.button_size
    assert image.instruction(size).op_str == "r8, #0x53"
    image.change(size, image.assemble(size, "mov.w r8, #60"), "Use native 60-pixel group tiles in a four-by-four layout")
    replace_immediate(size + 0x76, 5, 16, "Create one Receiver tile for each of the 16 groups")

    # Leave the five native lookups intact. The extended cells are owned by
    # their popup and accessed through LVGL's ordered child list.
    for offset, field in ((size + 0x24, 0x88), (size + 0x6a, 0x9c)):
        assert image.instruction(offset).op_str == f"r0, [r5, #{field:#x}]"
        install(offset, f"""
            cmp r4, #5
            it lo
            strlo.w r0, [r5,#{field}]
            b.w {addr(offset + 4)}
        """, "Keep the native Receiver widget pointers intact")

    format_label_at = size + 0x6e
    format_label = call_target(format_label_at)
    font_badge = image.inject(f"""
        push {{r0-r2,lr}}
        ldr r1, ={badge_font:#x}
        movs r2, #0
        bl {set_font}
        pop.w {{r0-r2,lr}}
        b.w {format_label}
    """, "Use the original bold style for the Receiver badge")
    for start in (rx.badge_create + 0xb6, rx.badge_update + 0x3c):
        for at in (start, start + 0xe):
            assert call_target(at) == format_label
            image.change(at, image.assemble(at, f"bl {addr(font_badge)}"),
                         "Render the active Receiver group's letter or digit")
    set_position = call_target(size + 0xb6)
    layout = image.inject(f"""
        push {{r0-r2,lr}}
        ldr r1, ={grid_font:#x}
        movs r2, #0
        bl {set_font}
        pop.w {{r0-r2,lr}}
        push {{r4,lr}}
        cmp r4, #6
        it hs
        addhs r2, r4, #42
        bl {format_label}
        and r1, r4, #3
        movs r2, #106
        movs r3, #50
        mla r1, r1, r2, r3
        lsrs r2, r4, #2
        movs r3, #69
        mul r2, r2, r3
        adds r2, #61
        mov r0, sl
        bl {set_position}
        pop {{r4,pc}}
    """, "Label and position each Receiver tile in the four-by-four grid")
    image.change(format_label_at, image.assemble(format_label_at, f"bl {addr(layout)}"), "Lay out the Receiver groups using the native tiles")
    assert image.instruction(size + 0x7a).op_str == "r2, #0x8b"
    image.jump(size + 0x7a, size + 0xba, "Skip the five fixed positions after laying out all 16 groups")

    assert image.instruction(rx.select).op_str == "r1, [r5, #0x88]"
    callback_body = rx.select + 0x52
    if canon:
        callback_body -= 2
    assert image.instruction(callback_body).op_str == "r0, [r5, #0x84]"
    refresh_call = call_target(callback_body - 4)

    install(rx.select, f"""
        movs r6, #0
    next:
        ldr.w r0, [r5,#0x84]
        adds r1, r6, #2
        bl {child}
        cmp r0, r4
        beq found
        adds r6, #1
        cmp r6, #16
        blo next
        pop {{r4-r6,pc}}
    found:
        mov r0, r6
        bl {set_group}
        bl {refresh_call}
        movs r6, #0
        b.w {addr(callback_body)}
    """, "Select any Receiver tile through the native popup and settings flow")

    paint_index = rx.popup_paint + 0x20
    assert image.instruction(paint_index).op_str == "r7, r5, #0xa"
    install(paint_index, f"""
        cmp r5, #10
        ite lo
        addlo.w r7, r5, #6
        subhs.w r7, r5, #10
        b.w {addr(paint_index + 4)}
    """, "Match the saved Receiver wire address to its grid position")
    paint_return = rx.paint_return
    set_background = call_target(paint_return - 0x40)
    text_color = call_target(paint_return + 0x16)
    selected_text = call_target(paint_return + 4)
    regular_text = call_target(paint_return - 0x1e)
    convert_color = call_target(paint_return - 0x66)
    assert image.instruction(paint_return).mnemonic == "pop.w"
    install(paint_return, f"""
        movs r5, #5
    next:
        ldr.w r0, [r8,#0x84]
        cbz r0, paint_done
        adds r1, r5, #2
        bl {child}
        cbz r0, paint_done
        mov r4, r0
        cmp r7, r5
        beq selected
        mov r0, sb
        bl {convert_color}
        mov r6, r0
        b background
    selected:
        mov r6, sl
    background:
        mov r0, r4
        mov r1, r6
        movs r2, #0
        bl {set_background}
        mov r0, r4
        mov r1, r6
        movs r2, #1
        bl {set_background}
        mov r0, r4
        movs r1, #0
        bl {child}
        mov r4, r0
        cmp r7, r5
        bne regular
        cmp r5, #5
        beq light
        @ The stock badge style uses light-colored text for wires 4, 5, 7 and 9.
        cmp r5, #10
        beq light
        cmp r5, #11
        beq light
        cmp r5, #13
        beq light
        cmp r5, #15
        beq light
    regular:
        bl {regular_text}
        b apply_text
    light:
        bl {selected_text}
    apply_text:
        mov r1, r0
        movs r2, #0
        mov r0, r4
        bl {text_color}
        adds r5, #1
        cmp r5, #16
        blo next
    paint_done:
        pop.w {{r4-r10,pc}}
    """, "Use the original Receiver selection colors for the whole grid")

    # All added receiver groups are manual groups. Reject unsupported
    # TTL/Multi updates before they can index a legacy measurement table.
    assert image.instruction(rx.packet).op_str == "r0, r1, #0xb0"
    assert image.instruction(rx.packet - 6).op_str == "r3, [r4, #2]"
    install(rx.packet, f"""
        ldrb r3, [r4]
        cmp r3, #4
        bne stock_packet
        ldrb r3, [r4,#2]
        cmp r3, #10
        blo added
        cmp r3, #15
        bne stock_packet
    added:
        cmp r1, #0xb9
        beq ignore
        cmp r1, #0xbd
        beq ignore
        cmp r1, #0xb1
        bne stock_packet
        cmp r2, #1
        bne ignore
    stock_packet:
        sub.w r0, r1, #0xb0
        b.w {addr(rx.packet + 4)}
    ignore:
        pop {{r4,pc}}
    """, "Keep newly selectable Receiver groups in the manual radio path")
