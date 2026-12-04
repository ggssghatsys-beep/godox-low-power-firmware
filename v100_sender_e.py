"""Add manual transmitter groups supported by the Godox X radio protocol."""
from dataclasses import dataclass
from v100_group_font import group_font
from v100_group_touch import sender_ui_address
from v100_receiver_f import RECEIVERS


@dataclass(frozen=True)
class Sender:
    construct_call: int
    row_loop: int
    refresh_call: int
    focus_call: int
    periodic_end: int
    full_loop_end: int
    encoder_positive: int
    encoder_negative: int
    screen: int
    selector: int
    control: int
    mask: int
    group_mode: int
    group_power: int
    slider_state: int
    list_root: int
    radio_config: int
    radio: int
    delay: int
    format_power: int
    ui_shift: int


SENDERS = {
    "C": Sender(0xdcc2, 0xdb0c, 0xe028, 0x24b74, 0x104f6, 0x101ea, 0x7dd6, 0x3602,
                0x200005eb, 0x20000533, 0x20000511, 0x20000035, 0x20000512, 0x2000051e,
                0x20000530, 0x20001600, 0x2000133c, 0xc0f4, 0x1cf3c, 0x968c, 0x7d4),
    "N": Sender(0xdfb8, 0xddf6, 0xe32c, 0x243a4, 0xfbaa, 0xf86e, 0x7b84, 0x353a,
                0x200005af, 0x200004f5, 0x200004d3, 0x20000035, 0x200004d4, 0x200004e0,
                0x200004f2, 0x200015c4, 0x20001300, 0xc330, 0x1c760, 0x9670, 0),
    "S": Sender(0xe7c4, 0xe602, 0xeb38, 0x24d40, 0x103b6, 0x1007a, 0x8978, 0x406a,
                0x200005ef, 0x20000535, 0x20000513, 0x20000035, 0x20000514, 0x20000520,
                0x20000532, 0x20001604, 0x20001340, 0xcc50, 0x1d114, 0xa204, 0x920),
    "F": Sender(0xebd8, 0xea16, 0xef4c, 0x24cd8, 0x107ce, 0x1047a, 0x8980, 0x3ad6,
                0x2000059f, 0x200004e5, 0x200004c3, 0x20000035, 0x200004c4, 0x200004d0,
                0x200004e2, 0x200015b4, 0x200012f0, 0xced8, 0x1d094, 0xa49c, 0x8b0),
    "O": Sender(0xe0dc, 0xdf1a, 0xe450, 0x241dc, 0xfcd2, 0xf97e, 0x7d2c, 0x3642,
                0x200005eb, 0x2000052f, 0x2000050d, 0x20000035, 0x2000050e, 0x2000051a,
                0x2000052c, 0x20001600, 0x2000133c, 0xc434, 0x1c56c, 0x95c0, -0x24c),
}


def add_sender_rows(image, mount, step):
    sender = SENDERS[mount]
    addr = image.addr
    font, set_font = group_font(image, mount, sender.ui_shift)

    def ui(offset):
        return sender_ui_address(image, mount, sender.ui_shift, offset)

    def target(offset, mnemonic):
        instruction = image.instruction(offset)
        assert instruction.mnemonic == mnemonic and instruction.op_str.startswith("#0x")
        return instruction.op_str[1:]

    refresh = target(sender.construct_call, "bl")
    assert refresh == target(sender.refresh_call, "bl")
    focus_add = target(sender.focus_call, "bl")
    rx_tiles = RECEIVERS[mount].button_size
    make_tile = target(rx_tiles + 0x16, "bl")
    make_label = target(rx_tiles + 0x60, "bl")
    assert make_tile == target(sender.row_loop + 0x1a, "bl")
    load_direct = 0x3704a + sender.ui_shift
    load_animated = {"C": 0x405de, "N": 0x3fe2e, "S": 0x407a6, "F": 0x4074e, "O": 0x3fbda}[mount]
    leave_sender = {"C": 0x14ec4, "N": 0x142bc, "S": 0x15184, "F": 0x15030, "O": 0x143e4}[mount]
    invalidate_screen = target(load_direct, "bl")
    assert invalidate_screen == target(load_animated, "b.w") == ui(0x343f0)
    prepare_transition = target(leave_sender, "bl")
    assert prepare_transition == ui(0x2e3d0)
    continuation = image.instruction(sender.periodic_end)
    assert continuation.mnemonic == "ldr" and continuation.size == 2
    stock_wireless_rows = 5 if mount == "C" else 4
    assert image.instruction(sender.full_loop_end).op_str == f"r4, #{stock_wireless_rows}"
    full_loop = target(sender.full_loop_end + 2, "blo")
    assert image.instruction(sender.full_loop_end + 2).size == 2
    # The stock periodic tail reads the first auxiliary radio setting after
    # the group update, with N/S keeping its cache in r7 and F/O in r6.
    cache = {"C": "r5", "N": "r7", "S": "r7", "F": "r6", "O": "r6"}[mount]
    assert image.instruction(sender.periodic_end + 2).op_str == f"r1, [{cache}, #0xd]"

    row_index = "r5" if mount == "C" else "r4"
    row_limit = 6 if mount == "C" else 7
    group_offset = 10 if mount == "C" else 9
    bar_shift = sender.ui_shift - (4 if mount == "C" else 0)
    for offset in (0x27840, 0x278dc):
        assert image.instruction(offset + bar_shift).mnemonic == "push"
    storage_setup = "" if mount == "C" else f"""
        cmp r7, #5
        bne setup_f
        ldr r0, ={sender.group_mode + 5:#x}
        ldr r1, ={sender.group_power + 5:#x}
        b store_state
    """
    sync_extra_e = "" if mount == "C" else f"""
        ldr r0, ={sender.group_mode + 5:#x}
        ldrb r1, [r0]
        ldr r0, ={sender.group_power + 5:#x}
        ldrb r6, [r0]
        ldr r5, =0x1000ffb3
        movs r0, #5
        bl sync_manual
    """
    # Reserve the end of the display heap for F and 0–9. Keep one native row
    # and bind it to the selected group's state to stay inside the 64 KiB heap.
    heap_size = 0x31402 + sender.ui_shift
    assert image.instruction(heap_size).op_str == "r1, #0x10000"
    image.change(heap_size, image.assemble(heap_size, "movw r1, #0xff80"),
                 "Reserve display RAM for added transmitter and receiver groups")
    # Each constructor iteration uses its own pointer table. Save the native
    # controls in fixed locations once the iteration has populated the table.
    source = f"""
        b.w add_row
        b.w add_focus
        b.w periodic_finish
        b.w full_finish
        b.w encoder_positive
        b.w encoder_negative
        b.w refresh_e
        b.w strip_after_load
        b.w strip_before_leave
    add_row:
        cmp {row_index}, #5
        bls allocate_row
        push {{r0-r3,r4-r6,lr}}
        subs r0, {row_index}, #1
        mov r4, r6
        bl row_ready
        pop {{r0-r3,r4-r6,lr}}
        cmp {row_index}, #{row_limit}
        bhs native_finish
    allocate_row:
        push {{r0-r3,r5,lr}}
        movs r0, #0
        movw r1, #0x180
        bl {ui(0x3141c)}
        cbz r0, allocation_failed
        ldr r1, [r6]
        mov r6, r0
        str r1, [r6]
        pop {{r0-r3,r5,lr}}
        b.w {addr(sender.row_loop)}
    allocation_failed:
        pop {{r0-r3,r5,lr}}
    native_finish:
        ldr r6, ={sender.list_root:#x}
        b.w {refresh}
    row_ready:
        push {{r4-r7,lr}}
        sub sp, #4
        mov r7, r0
        add.w r1, r4, r7, lsl #2
        ldr r0, [r1,#4]
        str.w r0, [r4,#0x160]
        ldr r0, [r1,#0x40]
        str.w r0, [r4,#0x15c]
        ldr r0, [r1,#0x18]
        str.w r0, [r4,#0x164]
        add.w r0, r4, #0xf4
        str.w r0, [r4,#0x168]
        add.w r0, r4, r7, lsl #3
        ldr.w r1, [r0,#0xf4]
        str.w r1, [r4,#0x16c]
        ldr.w r1, [r0,#0x11c]
        str.w r1, [r4,#0x170]
        strb.w r7, [r4,#0x174]
        {storage_setup}
    setup_f:
        ldr.w r0, [r4,#0x15c]
        ldr r1, ={font:#x}
        movs r2, #0
        bl {set_font}
        bl initialize_high_groups
        bl select_high_group
        ldr.w r0, [r4,#0x164]
        movs r2, #5
        bl attach
        b attach_controls
    store_state:
        str.w r0, [r4,#0x178]
        str.w r1, [r4,#0x17c]
    attach_controls:
        @ Focus browses in white. Confirmed edit mode uses Godox yellow.
        ldr.w r0, [r4,#0x160]
        movw r1, #0xffff
        movs r2, #2
        bl {ui(0x35e58)}
        ldr.w r0, [r4,#0x160]
        movw r1, #0xffff
        movs r2, #6
        bl {ui(0x35e58)}
        ldr.w r0, [r4,#0x160]
        movw r1, #0xfce1
        movs r2, #10
        bl {ui(0x35e58)}
        ldr.w r0, [r4,#0x160]
        movw r1, #0xfce1
        movs r2, #14
        bl {ui(0x35e58)}
        ldr.w r0, [r4,#0x160]
        movs r2, #0
        bl attach
        ldr.w r0, [r4,#0x164]
        movs r1, #2
        bl {ui(0x3182a)}
        ldr.w r0, [r4,#0x164]
        movw r1, #0x4000
        bl {ui(0x32152)}
        ldr.w r0, [r4,#0x164]
        movs r2, #4
        bl attach
        ldr.w r0, [r4,#0x16c]
        movs r2, #4
        bl attach
        ldr.w r0, [r4,#0x170]
        movs r2, #4
        bl attach
        @ Match the absolute slider range to the space between the buttons.
        ldr.w r0, [r4,#0x168]
        ldr r0, [r0,#0x10]
        movs r1, #80
        movs r2, #0
        bl {ui(0x35f58)}
        ldr.w r0, [r4,#0x168]
        ldr r0, [r0,#0x10]
        movs r1, #88
        movs r2, #0
        bl {ui(0x35f62)}
        @ Keep a horizontal power adjustment from opening the mode screen.
        ldr.w r0, [r4,#0x168]
        ldr r0, [r0,#0x10]
        movw r1, #0x8000
        bl {ui(0x32152)}
        ldr.w r0, [r4,#0x168]
        ldr r0, [r0,#0x10]
        movs r2, #0x1c
        bl attach
        bl render_e
        add sp, #4
        pop {{r4-r7,pc}}
    initialize_high_groups:
        ldr r0, =0x1000ff80
        ldr r1, [r0]
        ldr r2, =0x56463032
        cmp r1, r2
        beq high_ready
        str r2, [r0]
        movs r2, #0
        strb r2, [r0,#4]
        add.w r1, r0, #8
        add.w r3, r1, #11
    init_group:
        movs r2, #2
        strb r2, [r1]
        movs r2, #80
        strb r2, [r1,#16]
        movs r2, #0xfe
        strb r2, [r1,#32]
        adds r1, #1
        cmp r1, r3
        blo init_group
        @ Keep E's last sent value immediately after the eleven high groups.
        strb r2, [r3,#32]
    high_ready:
        bx lr
    select_high_group:
        push {{r4,lr}}
        sub sp, #8
        ldr r1, =0x1000ff80
        ldrb r2, [r1,#4]
        add r1, r2
        add.w r0, r1, #8
        str.w r0, [r4,#0x178]
        add.w r0, r1, #24
        str.w r0, [r4,#0x17c]
        cmp r2, #0
        ite eq
        moveq r2, #0x46
        addne r2, #0x2f
        ldr.w r0, [r4,#0x15c]
        adr.w r1, group_fmt
        bl {ui(0x30ce6)}
        @ The stock align-to call positions the glyph once. Repeat it after
        @ setting the text, now that this letter or digit has its real width.
        ldr.w r0, [r4,#0x15c]
        ldr.w r1, [r4,#0x164]
        movs r2, #9
        movs r3, #0
        mvn ip, #1
        str.w ip, [sp]
        bl {ui(0x3197e)}
        add sp, #8
        pop {{r4,pc}}

    strip_after_load:
        @ The native transition releases the previous screen before this
        @ invalidate call. Keep the extra buttons out of the overlap peak.
        push {{r4-r6,lr}}
        mov r5, r0
        ldr r0, ={sender.screen:#x}
        ldrb r0, [r0]
        cmp r0, #1
        bne strip_ready
        movs r0, #{row_limit - 1}
        bl find_row
        cbz r0, strip_ready
        mov r4, r0
        ldr.w r1, [r4,#0x160]
    parent_screen:
        cbz r1, strip_ready
        cmp r1, r5
        beq strip_on_screen
        ldr r1, [r1,#4]
        b parent_screen
    strip_on_screen:
        movs r0, #0
        bl get_chip
        cbnz r0, strip_ready
        bl build_group_strip
    strip_ready:
        mov r0, r5
        pop.w {{r4-r6,lr}}
        b.w {invalidate_screen}

    strip_before_leave:
        @ The role transition has passed its early exits. Release the
        @ extra controls before the destination and old screen coexist.
        push {{r0-r4,lr}}
        ldr r0, ={sender.screen:#x}
        ldrb r0, [r0]
        cmp r0, #1
        bne leave_ready
        movs r0, #{row_limit - 1}
        bl find_row
        cbz r0, leave_ready
        mov r4, r0
    delete_chip:
        movs r0, #0
        bl get_chip
        cbz r0, leave_ready
        bl {ui(0x3228c)}
        b delete_chip
    leave_ready:
        pop.w {{r0-r4,lr}}
        b.w {prepare_transition}

    build_group_strip:
        @ The final power row is shared. Its eleven touchscreen choices
        @ occupy one compact line below it and use the original label font.
        push {{r4-r7,lr}}
        sub sp, #12
        movs r5, #0
    next_chip:
        movs r0, #38
        movs r1, #42
        strd r0, r1, [sp]
        movs r2, #1
        str r2, [sp,#8]
        movs r0, #42
        movs r1, #11
        mla r2, r5, r0, r1
        movw r3, #{row_limit * 86}
        movs r1, #0
        ldr r0, [r4]
        bl {make_tile}
        mov r6, r0
        movs r1, #6
        movs r2, #0
        bl {ui(0x35f80)}
        mov r0, r6
        movs r1, #0
        movs r2, #0
        bl {ui(0x35e7a)}
        mov r0, r6
        adr.w r1, group_chip_clicked
        adds r1, #1
        movs r2, #4
        mov r3, r4
        bl {ui(0x3178c)}
        ldr r1, ={font:#x}
        movw r2, #0xffff
        adr.w r3, blank_text
        strd r1, r2, [sp]
        str r3, [sp,#8]
        mov r0, r6
        movs r1, #9
        movs r2, #0
        movs r3, #0
        bl {make_label}
        cmp r5, #0
        ite eq
        moveq r2, #0x46
        addne r2, r5, #0x2f
        adr.w r1, group_fmt
        bl {ui(0x30ce6)}
        ldr r0, =0x1000ff80
        ldrb r0, [r0,#4]
        movw r1, #0x2945
        cmp r0, r5
        it eq
        movweq r1, #0x528a
        mov r0, r6
        bl color_chip
        adds r5, #1
        cmp r5, #11
        blo next_chip
        add sp, #12
        pop {{r4-r7,pc}}

    color_chip:
        push {{r4-r6,lr}}
        mov r5, r0
        mov r4, r1
        movs r2, #0
        bl {ui(0x35e36)}
        mov r0, r5
        mov r1, r4
        movs r2, #1
        pop.w {{r4-r6,lr}}
        b.w {ui(0x35e36)}

    group_chip_clicked:
        push {{r4-r6,lr}}
        ldr r4, [r0,#0xc]
        ldr r6, [r0,#4]
        movs r5, #0
    find_chip:
        mov r0, r5
        bl get_chip
        cmp r0, r6
        beq chip_selected
        adds r5, #1
        cmp r5, #11
        blo find_chip
        pop {{r4-r6,pc}}
    chip_selected:
        mov r0, r5
        bl choose_high_group
        pop {{r4-r6,pc}}
    get_chip:
        add.w r1, r0, #{row_limit}
        ldr r0, [r4]
        b.w {ui(0x32c54)}

    choose_high_group:
        push {{r4-r6,lr}}
        mov r5, r0
        ldr r6, =0x1000ff80
        ldrb r0, [r6,#4]
        bl get_chip
        cbz r0, highlight_chip
        movw r1, #0x2945
        bl color_chip
    highlight_chip:
        strb r5, [r6,#4]
        mov r0, r5
        bl get_chip
        cbz r0, focus_high
        movw r1, #0x528a
        bl color_chip
    focus_high:
        movs r0, #0
        bl focus_power_row
        bl select_high_group
        bl render_e
        pop {{r4-r6,pc}}
    focus_power_row:
        push {{r4-r6,lr}}
        mov r6, r0
        ldr.w r5, [r4,#0x160]
        mov r0, r5
        bl {ui(0x2e240)}
        mov r0, r5
        bl {ui(0x32e1c)}
        cbz r0, focus_power_done
        mov r1, r6
        bl {ui(0x2e508)}
    focus_power_done:
        pop {{r4-r6,pc}}
    attach:
        adr.w r1, e_event
        adds r1, #1
        mov r3, r4
        b.w {ui(0x3178c)}

    find_row:
        push {{r4-r6,lr}}
        mov r5, r0
        ldr r0, ={sender.list_root:#x}
        ldr r0, [r0]
        cbz r0, missing
        mov r4, r0
        bl {ui(0x3450c)}
        cbz r0, missing
        mov r0, r4
        mov r1, r5
        bl {ui(0x32c54)}
        cbz r0, missing
        ldr r0, [r0,#8]
        cbz r0, missing
        ldr r0, [r0,#12]
        cbz r0, missing
        adr.w r1, e_event
        adds r1, #1
        ldr r2, [r0]
        cmp r1, r2
        bne missing
        ldr r0, [r0,#4]
        pop {{r4-r6,pc}}
    missing:
        movs r0, #0
        pop {{r4-r6,pc}}
    add_focus:
        push {{r0-r2,r4-r6,lr}}
        sub sp, #4
        mov r4, r0
        movs r5, #5
    focus_next:
        mov r0, r5
        bl find_row
        cbz r0, skip_focus
        ldr.w r1, [r0,#0x160]
        mov r0, r4
        bl {focus_add}
    skip_focus:
        adds r5, #1
        cmp r5, #{row_limit}
        blo focus_next
        add sp, #4
        pop.w {{r0-r2,r4-r6,lr}}
        b.w {focus_add}

    refresh_e:
        push {{r4-r6,lr}}
        bl {refresh}
        movs r5, #5
    refresh_next:
        mov r0, r5
        bl find_row
        cbz r0, skip_refresh
        mov r4, r0
        bl render_e
    skip_refresh:
        adds r5, #1
        cmp r5, #{row_limit}
        blo refresh_next
        pop {{r4-r6,pc}}

    e_event:
        push {{r4-r7,lr}}
        sub sp, #4
        mov r7, r0
        ldr r4, [r0,#0xc]
        ldr r6, [r0,#4]
        ldrb r5, [r0,#8]
        bic r5, r5, #0x80
        ldr.w r0, [r4,#0x160]
        cmp r5, #0x21
        beq deleted
        ldr r1, ={sender.control:#x}
        ldrb r1, [r1]
        and r1, r1, #3
        cmp r1, #2
        beq event_exit
        cmp r0, r6
        bne child_event
        cmp r5, #5
        beq toggle
        cmp r5, #4
        beq focus_row
        cmp r5, #13
        bne event_exit
        ldr r0, [r7,#0x10]
        cbz r0, event_exit
        ldr r0, [r0]
        cmp r0, #19
        beq darker
        cmp r0, #20
        beq brighter
        b event_exit
    deleted:
        cmp r0, r6
        bne event_exit
        bl {ui(0x2e420)}
        mov r0, r4
        bl {ui(0x313d8)}
        b event_exit
    focus_row:
        mov r6, r0
        bl {ui(0x32e1c)}
        movs r7, r0
        beq event_exit
        bl {ui(0x2e360)}
        cmp r0, r6
        bne set_row_focus
        mov r0, r7
        bl {ui(0x2e354)}
        eor r1, r0, #1
        mov r0, r7
        bl {ui(0x2e508)}
        b event_exit
    set_row_focus:
        mov r0, r6
        bl {ui(0x2e240)}
        b event_exit
    child_event:
        cmp r5, #0x1c
        beq slider
        cmp r5, #5
        beq next_group
        cmp r5, #4
        bne event_exit
        ldr.w r1, [r4,#0x164]
        cmp r6, r1
        beq toggle
        ldr.w r1, [r4,#0x16c]
        cmp r6, r1
        beq darker
        ldr.w r1, [r4,#0x170]
        cmp r6, r1
        beq brighter
        b event_exit
    next_group:
        ldr r0, =0x1000ff80
        ldrb r0, [r0,#4]
        adds r0, #1
        cmp r0, #11
        it hs
        movhs r0, #0
        bl choose_high_group
        b event_exit
    toggle:
        movs r0, #1
        bl focus_power_row
        ldr.w r0, [r4,#0x178]
        ldrb r1, [r0]
        cmp r1, #1
        ite eq
        moveq r1, #2
        movne r1, #1
        strb r1, [r0]
        b repaint
    brighter:
        movs r0, #0
        b adjust
    darker:
        movs r0, #1
    adjust:
        ldr.w r1, [r4,#0x178]
        ldrb r1, [r1]
        cmp r1, #1
        bne event_exit
        ldr.w r5, [r4,#0x17c]
        ldrb r1, [r5]
        ldr r2, =0x2000005a
        ldrb r2, [r2]
        cmp r2, #0
        ite eq
        moveq r2, #1
        movne r2, #3
        bl {addr(step)}
        strb r0, [r5]
        b repaint
    slider:
        ldr.w r0, [r4,#0x178]
        ldrb r0, [r0]
        cmp r0, #1
        bne event_exit
        ldr r0, [r6,#0x24]
        ldr r1, =0x2000005a
        ldrb r1, [r1]
        cbz r1, slider_depth
        cmp r0, #30
        bhi event_exit
        adr.w r1, thirds
        ldrb r0, [r1,r0]
    slider_depth:
        cmp r0, #100
        bhi event_exit
        rsb.w r0, r0, #100
        ldr.w r1, [r4,#0x17c]
        ldrb r2, [r1]
        cmp r2, r0
        beq event_exit
        strb r0, [r1]
    repaint:
        bl render_e
    event_exit:
        add sp, #4
        pop {{r4-r7,pc}}

    render_e:
        push {{r4-r7,lr}}
        sub sp, #4
        sub sp, #24
        ldr.w r7, [r4,#0x168]
        ldr.w r0, [r4,#0x178]
        ldrb r6, [r0]
        ldr.w r5, [r4,#0x17c]
        ldrb r0, [r5]
        cmp r0, #100
        itt hi
        movhi r0, #80
        strbhi r0, [r5]
        cmp r6, #1
        it ne
        movne r0, #255
        str r0, [sp,#16]
        ldr r0, ={sender.slider_state:#x}
        ldrh r0, [r0]
        str r0, [sp,#20]
        add r0, sp, #16
        str r0, [sp,#12]
        ldrd r1, r2, [r7,#0x10]
        strd r1, r2, [sp]
        ldr r0, [r7,#0x18]
        str r0, [sp,#8]
        mov r0, r7
        ldm r0, {{r0-r3}}
        bl {addr(sender.format_power)}
        ldr r0, ={sender.slider_state:#x}
        ldr r1, [sp,#20]
        strh r1, [r0]
        ldrb r5, [r5]
        rsb.w r5, r5, #100
        cmp r6, #1
        it ne
        movne r5, #0
        ldr r0, [r7,#0x14]
        movs r1, #101
        adds r2, r5, #1
        cmp r6, #1
        it ne
        movne r2, #0
        bl bar_value
        ldr r0, =0x2000005a
        ldrb r0, [r0]
        movs r1, #100
        cbz r0, slider_bar
        movs r0, #77
        muls r5, r0, r5
        adds r5, #128
        lsrs r5, r5, #8
        movs r1, #30
    slider_bar:
        ldr r0, [r7,#0x10]
        mov r2, r5
        bl bar_value
        add sp, #28
        pop {{r4-r7,pc}}
    bar_value:
        push {{r4-r6,lr}}
        mov r5, r0
        mov r4, r2
        mov r2, r1
        movs r1, #0
        bl {addr(0x27840 + bar_shift)}
        mov r0, r5
        mov r1, r4
        movs r2, #0
        pop {{r4-r6,lr}}
        b.w {addr(0x278dc + bar_shift)}

    full_finish:
        cmp r4, #{stock_wireless_rows}
        bhs full_e
        b.w {full_loop}
    full_e:
        push {{r0-r3,r4,lr}}
        movs r4, #1
        bl sync_e
        pop {{r0-r3,r4,lr}}
        b.w {addr(sender.full_loop_end + 4)}
    periodic_finish:
        push {{r0-r3,r4,lr}}
        movs r4, #0
        bl sync_e
        pop {{r0-r3,r4,lr}}
        ldr r4, ={sender.radio_config:#x}
        ldrb r1, [{cache},#0xd]
        b.w {addr(sender.periodic_end + 4)}
    sync_e:
        push {{r4-r7,lr}}
        sub sp, #4
        ldr r0, ={sender.mask:#x}
        ldrb r0, [r0]
        tst r0, #0x80
        bne sync_done
        ldr r0, ={sender.control:#x}
        ldrb r0, [r0]
        and r0, r0, #3
        cmp r0, #2
        beq sync_done
        @ Radio initialization can precede the Sender page and must also
        @ work when its widgets are absent. Read the retained group state.
        bl initialize_high_groups
        {sync_extra_e}
        movs r7, #0
    sync_high_group:
        ldr r2, =0x1000ff80
        add r2, r7
        ldrb r1, [r2,#8]
        ldrb r6, [r2,#24]
        add.w r5, r2, #40
        cbnz r7, numeric_address
        movs r0, #{15 - group_offset}
        b sync_high_address
    numeric_address:
        sub.w r0, r7, #{group_offset + 1}
    sync_high_address:
        bl sync_manual
        adds r7, #1
        cmp r7, #11
        blo sync_high_group
    sync_done:
        add sp, #4
        pop {{r4-r7,pc}}

    sync_manual:
        push {{r4-r7,lr}}
        sub sp, #4
        mov r7, r0
        cmp r1, #1
        it ne
        movne r6, #0xff
        cbnz r4, send_manual
        ldrb r0, [r5]
        cmp r0, r6
        beq manual_synced
    send_manual:
        mov r0, r7
        movs r1, #0xb1
        movs r2, #1
        bl {addr(sender.radio)}
        mov.w r0, #500
        bl {addr(sender.delay)}
        mov r0, r7
        movs r1, #0xbc
        mov r2, r6
        bl {addr(sender.radio)}
        mov.w r0, #500
        bl {addr(sender.delay)}
        strb r6, [r5]
    manual_synced:
        add sp, #4
        pop {{r4-r7,pc}}

    encoder_positive:
        push {{r1-r3,lr}}
        bl editing_e
        cmp r0, #0
        pop {{r1-r3,lr}}
        bne consume_native_step
        ldr r0, ={sender.selector:#x}
        ldrb r0, [r0]
        b.w {addr(sender.encoder_positive + 4)}
    encoder_negative:
        push {{r1-r3,lr}}
        bl editing_e
        cmp r0, #0
        pop {{r1-r3,lr}}
        bne consume_native_step
        ldr r0, ={sender.selector:#x}
        ldrb r0, [r0]
        b.w {addr(sender.encoder_negative + 4)}
    consume_native_step:
        pop {{r4,pc}}
    editing_e:
        push {{r4,r5,r6,lr}}
        ldr r0, ={sender.screen:#x}
        ldrb r0, [r0]
        cmp r0, #1
        bne no_edit
        movs r6, #5
    editing_next:
        mov r0, r6
        bl find_row
        cbz r0, no_edit
        ldr.w r4, [r0,#0x160]
        mov r0, r4
        bl {ui(0x32e1c)}
        movs r5, r0
        beq no_edit
        bl {ui(0x2e360)}
        cmp r0, r4
        bne try_following_row
        mov r0, r5
        bl {ui(0x2e354)}
        pop {{r4,r5,r6,pc}}
    try_following_row:
        adds r6, #1
        cmp r6, #{row_limit}
        blo editing_next
    no_edit:
        movs r0, #0
        pop {{r4,r5,r6,pc}}
    .align 2
    group_fmt:
        .asciz "%c"
    blank_text:
        .asciz ""
    .align 2
    thirds:
        .byte 0,3,7,10,13,17,20,23,27,30,33,37,40,43,47,50
        .byte 53,57,60,63,67,70,73,77,80,83,87,90,93,97,100
    .align 2
    """
    start = image.inject(source, "V100 added Sender rows and group-specific radio sync")
    if mount != "C":
        controls = sender.row_loop + (0xdeb6 - 0xddf6)
        assert image.instruction(controls).op_str == "r0, r4, r4, lsl #3"
        controls_shim = image.inject(f"""
            cmp r4, #5
            it hs
            movhs r0, #35
            blo native_stride
            b.w {addr(controls + 4)}
        native_stride:
            rsb r0, r4, r4, lsl #3
            b.w {addr(controls + 4)}
        """, "Keep each added row's slider controls clear of the button pointers")
        image.jump(controls, controls_shim, "Reuse the private manual power control offsets")
    for at, entry, label in (
        (sender.construct_call, start, "Construct the Sender rows through F"),
        (sender.focus_call, start + 4, "Insert the added rows into the Sender focus group"),
        (sender.refresh_call, start + 24, "Refresh the added rows with the Sender group controls"),
    ):
        image.change(at, image.assemble(at, f"bl {addr(entry)}"), label)
    image.jump(sender.periodic_end, start + 8, "Sync the added groups after the stock Sender group update")
    image.jump(sender.full_loop_end, start + 12, "Send the added groups on full Sender radio initialization")
    image.change(load_direct, image.assemble(load_direct, f"bl {addr(start + 28)}"),
                 "Build the Sender group strip after an immediate screen load")
    image.jump(load_animated, start + 28, "Build the Sender group strip after the old screen is freed")
    image.change(leave_sender, image.assemble(leave_sender, f"bl {addr(start + 32)}"),
                 "Release the Sender group strip before constructing the next mode screen")
    for at, entry in ((sender.encoder_positive, start + 16), (sender.encoder_negative, start + 20)):
        assert image.instruction(at + 2).op_str == "r0, [r0]"
        image.jump(at, entry, "Route encoder edits exclusively to the focused added row")
