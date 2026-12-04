"""Add manual transmitter groups supported by the Godox X radio protocol."""
from dataclasses import dataclass
import struct
from v100_group_font import FONTS, group_font
from v100_group_touch import sender_ui_address
from v100_receiver_f import RECEIVERS
from v100_sender_power import MOUNT_FONTS, native_power_draw


SENDER_MENU_STATE = 0x1000FFD0
SENDER_MENU_MAGIC = 0x5343524C
SENDER_SET_HELD = 0x1000FFD8
SENDER_DRAG_TARGET = 0x1000FFDC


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


def add_sender_rows(image, mount, step, confirm_sender_row):
    sender = SENDERS[mount]
    addr = image.addr
    font, _ = group_font(image, mount, sender.ui_shift)

    def ui(offset):
        return sender_ui_address(image, mount, sender.ui_shift, offset)

    def target(offset, mnemonic):
        instruction = image.instruction(offset)
        assert instruction.mnemonic == mnemonic and instruction.op_str.startswith("#0x")
        return instruction.op_str[1:]

    focus_add = target(sender.focus_call, "bl")
    rx_tiles = RECEIVERS[mount].button_size
    palette_load = image.instruction(RECEIVERS[mount].popup_paint + 0x10)
    assert palette_load.mnemonic == "ldr" and palette_load.op_str.startswith("r0, [pc, #")
    palette_literal = ((palette_load.address + 4) & ~3) + int(palette_load.op_str.split("#")[1][:-1], 0)
    palette = struct.unpack_from("<I", image.original, palette_literal - image.base)[0]
    assert 0x20000000 <= palette < 0x20001000
    make_tile = target(rx_tiles + 0x16, "bl")
    make_label = target(rx_tiles + 0x60, "bl")
    assert make_tile == target(sender.row_loop + 0x1a, "bl")
    stock_power_controls = int(target(sender.row_loop + 0xce, "bl"), 16) - image.base
    make_slider = target(stock_power_controls + 0x1e, "bl")
    create_slider = target(int(make_slider, 16) - image.base + 0xe, "bl")
    create_object = target(int(make_tile, 16) - image.base + 0x12, "bl")
    value_font = MOUNT_FONTS[mount][2]
    load_direct = 0x3704a + sender.ui_shift
    load_animated = {"C": 0x405de, "N": 0x3fe2e, "S": 0x407a6, "F": 0x4074e, "O": 0x3fbda}[mount]
    leave_sender = {"C": 0x14ec4, "N": 0x142bc, "S": 0x15184, "F": 0x15030, "O": 0x143e4}[mount]
    invalidate_screen = target(load_direct, "bl")
    assert invalidate_screen == target(load_animated, "b.w") == ui(0x343f0)
    prepare_transition = target(leave_sender, "bl")
    assert prepare_transition == ui(0x2e3d0)
    assert image.instruction(leave_sender - 0x1c).op_str == "r6, r0"
    assert image.instruction(0x358aa + sender.ui_shift).op_str == "r0, [r2, #0x12]"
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

    stock_rows = 5
    extra_letters = 1 if mount == "C" else 2
    extra_rows = extra_letters + 10
    row_count = stock_rows + extra_rows
    e_font = FONTS[mount][1]
    letter_e_setup = "" if mount == "C" else f"""
        cmp r5, #0
        it eq
        ldreq r1, ={e_font:#x}
    """
    e_state = "" if mount == "C" else f"""
        cbnz r0, state_high
        ldr r0, ={sender.group_mode + 5:#x}
        ldr r1, ={sender.group_power + 5:#x}
        bx lr
    state_high:
        subs r0, #1
    """
    group_offset = 10 if mount == "C" else 9
    bar_shift = sender.ui_shift - (4 if mount == "C" else 0)
    for offset in (0x27840, 0x278dc):
        assert image.instruction(offset + bar_shift).mnemonic == "push"
    sync_extra_e = "" if mount == "C" else f"""
        ldr r0, ={sender.group_mode + 5:#x}
        ldrb r1, [r0]
        ldr r0, ={sender.group_power + 5:#x}
        ldrb r6, [r0]
        ldr r5, =0x1000ffb3
        movs r0, #5
        bl sync_manual
    """
    # The independent group state and touch confirmation sit beyond the
    # native LVGL pool. The lighter numeric rows share the same pool as A–F.
    heap_size = 0x31402 + sender.ui_shift
    assert image.instruction(heap_size).op_str == "r1, #0x10000"
    image.change(heap_size, image.assemble(heap_size, "movw r1, #0xff80"),
                 "Reserve display RAM for added transmitter and receiver groups")
    source = f"""
        .cpu cortex-m4
        b.w periodic_finish
        b.w full_finish
        b.w encoder_positive
        b.w encoder_negative
        b.w strip_after_load
        b.w strip_before_leave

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
    strip_after_load:
        @ The native transition releases the previous screen before this
        @ invalidate call. Keep the extra buttons out of the overlap peak.
        push {{r3-r8,r12,lr}}
        mov r5, r0
        ldr r0, ={sender.screen:#x}
        ldrb r0, [r0]
        cmp r0, #1
        bne strip_ready
        ldr r0, ={sender.list_root:#x}
        ldr r4, [r0]
        cbz r4, strip_ready
        mov r0, r4
        bl {ui(0x3450c)}
        cbz r0, strip_ready
        mov r1, r4
    parent_screen:
        cbz r1, strip_ready
        cmp r1, r5
        beq strip_on_screen
        ldr r1, [r1,#4]
        b parent_screen
    strip_on_screen:
        movs r0, #0
        bl get_number
        cbnz r0, strip_ready
        movs r6, #0
    clear_stock_slider_gesture:
        movs r1, #28
        mul r0, r6, r1
        adds r0, #0x78
        ldr r1, ={sender.list_root:#x}
        ldr r0, [r1, r0]
        cbz r0, next_stock_slider
        mov.w r1, #0x8000
        bl {ui(0x32152)}
    next_stock_slider:
        adds r6, #1
        cmp r6, #5
        blo clear_stock_slider_gesture
        bl build_numeric_rows
        ldr r0, ={SENDER_MENU_STATE:#x}
        ldr r1, [r0]
        ldr r2, ={SENDER_MENU_MAGIC:#x}
        cmp r1, r2
        bne strip_ready
        movs r1, #0
        str r1, [r0]
        ldrb r6, [r0, #4]
        cmp r6, #{row_count}
        bhs strip_ready
        ldrb r7, [r0, #5]
        ldrsh r8, [r0, #6]
        mov r0, r4
        mov r1, r6
        bl {ui(0x32c54)}
        cbz r0, strip_ready
        mov r6, r0
        bl {ui(0x2e240)}
        mov r0, r6
        bl {ui(0x32e1c)}
        cbz r0, strip_ready
        mov r1, r7
        bl {ui(0x2e508)}
        mov r0, r4
        mov r1, r8
        movs r2, #0
        bl {ui(0x35898)}
    strip_ready:
        mov r0, r5
        pop.w {{r3-r8,r12,lr}}
        b.w {invalidate_screen}

    strip_before_leave:
        @ The role transition has passed its early exits. Release the
        @ extra controls before the destination and old screen coexist.
        push {{r0-r8,lr}}
        ldr r0, ={sender.screen:#x}
        ldrb r0, [r0]
        cmp r0, #1
        bne leaving_another_screen
        ldr r0, ={SENDER_DRAG_TARGET:#x}
        movs r1, #0
        str r1, [r0]
        ldr r0, ={sender.list_root:#x}
        ldr r4, [r0]
        cbz r4, clear_saved_without_list
        mov r0, r4
        bl {ui(0x3450c)}
        cbz r0, clear_saved_without_list
        cmp r6, #5
        bne clear_saved_focus
        movs r8, #0
        ldr r0, [r4, #8]
        cbz r0, capture_focus
        ldrsh r8, [r0, #0x12]
        rsbs r8, r8, #0
    capture_focus:
        mov r0, r4
        movs r1, #0
        bl {ui(0x32c54)}
        cbz r0, clear_saved_focus
        bl {ui(0x32e1c)}
        cbz r0, clear_saved_focus
        mov r5, r0
        bl {ui(0x2e360)}
        movs r6, r0
        beq clear_saved_focus
        movs r7, #0
    find_focused_row:
        mov r0, r4
        mov r1, r7
        bl {ui(0x32c54)}
        cmp r0, r6
        beq save_focused_row
        adds r7, #1
        cmp r7, #{row_count}
        blo find_focused_row
    clear_saved_focus:
        ldr r0, ={SENDER_MENU_STATE:#x}
        movs r1, #0
        str r1, [r0]
        b delete_number
    save_focused_row:
        mov r0, r5
        bl {ui(0x2e354)}
        ldr r1, ={SENDER_MENU_STATE:#x}
        ldr r2, ={SENDER_MENU_MAGIC:#x}
        str r2, [r1]
        strb r7, [r1, #4]
        strb r0, [r1, #5]
        strh r8, [r1, #6]
    delete_number:
        movs r0, #0
        bl get_number
        cbz r0, leave_ready
        bl {ui(0x3228c)}
        b delete_number
    leaving_another_screen:
        cmp r6, #0
        beq clear_saved_without_list
        cmp r6, #2
        bne leave_ready
    clear_saved_without_list:
        ldr r0, ={SENDER_MENU_STATE:#x}
        movs r1, #0
        str r1, [r0]
    leave_ready:
        pop.w {{r0-r8,lr}}
        b.w {prepare_transition}

    build_numeric_rows:
        push {{r4-r7,lr}}
        sub sp, #12
        ldr r0, ={SENDER_DRAG_TARGET:#x}
        movs r1, #0
        str r1, [r0]
        bl initialize_high_groups
        movs r5, #0
    next_number:
        mov r0, r4
        bl {create_object}
        movs r6, r0
        beq rows_ready
        mov.w r1, #480
        movs r2, #82
        bl {ui(0x35b44)}
        mov r0, r6
        add.w r2, r5, #{stock_rows}
        movs r1, #86
        mul r2, r2, r1
        movs r1, #0
        bl {ui(0x35a94)}
        mov r0, r6
        movs r1, #0x14
        bl {ui(0x32152)}
        mov r0, r6
        movs r1, #2
        bl {ui(0x3182a)}
        mov r0, r6
        movw r1, #0x2945
        movs r2, #0
        bl {ui(0x35e36)}
        mov r0, r6
        movs r1, #255
        movs r2, #0
        bl {ui(0x35e4e)}
        mov r0, r6
        movs r1, #0
        movs r2, #0
        bl {ui(0x35f80)}
        mov r0, r6
        bl numeric_border
        mov r0, r6
        movs r2, #4
        bl attach_number
        mov r0, r6
        movs r2, #5
        bl attach_number
        mov r0, r6
        movs r2, #6
        bl attach_number
        mov r0, r4
        movs r1, #0
        bl {ui(0x32c54)}
        bl {ui(0x32e1c)}
        cbz r0, create_labels
        mov r1, r6
        bl {focus_add}
    create_labels:
        ldr r1, ={font:#x}
        {letter_e_setup}
        movw ip, #0xce59
        mvn r2, #3
        movs r3, #11
        bl number_label
        cmp r5, #{extra_letters}
        ite lo
        addlo.w r2, r5, #{0x47 - extra_letters}
        addhs.w r2, r5, #{0x30 - extra_letters}
        adr.w r1, group_fmt
        bl {ui(0x30ce6)}
        ldr r1, ={value_font:#x}
        movw ip, #0xffff
        movs r2, #190
        movs r3, #11
        bl number_label
        @ Register only the row as a wheel focus target. Suppress the
        @ stock slider class's automatic group membership at construction.
        bl {ui(0x2e348)}
        str r0, [sp,#0]
        movs r0, #0
        bl {ui(0x2e4fc)}
        mov r0, r6
        bl {create_slider}
        mov r7, r0
        ldr r0, [sp,#0]
        bl {ui(0x2e4fc)}
        cmp r7, #0
        beq rows_ready
        mov r0, r7
        mov.w r1, #432
        movs r2, #77
        bl {ui(0x35b44)}
        mov r0, r7
        movs r1, #30
        mvn r2, #8
        bl {ui(0x35a94)}
        mov r0, r7
        movs r1, #0
        movs r2, #0
        bl {ui(0x35e4e)}
        mov r0, r7
        movs r1, #0
        mov.w r2, #0x20000
        bl {ui(0x35e4e)}
        mov r0, r7
        movs r1, #0
        mov.w r2, #0x30000
        bl {ui(0x35e4e)}
        mov r0, r7
        movs r1, #9
        movs r2, #0
        bl {ui(0x35f76)}
        mov r0, r7
        movs r1, #9
        movs r2, #0
        bl {ui(0x35f44)}
        mov r0, r7
        ldrb.w r1, [r0,#0x74]
        orr r1, r1, #12
        strb.w r1, [r0,#0x74]
        movw r1, #0x8004
        bl {ui(0x32152)}
        mov r0, r7
        adr.w r1, numeric_power_input
        adds r1, #1
        movs r2, #0
        mov r3, r5
        bl {ui(0x3178c)}
        mov r0, r6
        adr.w r1, draw_number_power
        adds r1, #1
        movs r2, #0x16
        mov r3, r5
        bl {ui(0x3178c)}
        mov r0, r6
        adr.w r1, group_color_mark
        adds r1, #1
        movs r2, #0x16
        mov r3, r5
        bl {ui(0x3178c)}
        mov r0, r6
        mov r1, r5
        bl refresh_number
        adds r5, #1
        cmp r5, #{extra_rows}
        blo next_number
    rows_ready:
        add sp, #12
        pop {{r4-r7,pc}}

    group_color_mark:
        @ Draw the native 14-by-4 group accent without another widget.
        push {{r4-r7,lr}}
        sub sp, #68
        ldr r4, [r0,#0x10]
        ldr r5, [r0,#0xc]
        ldr r6, [r0,#4]
        movs r0, #0
        movs r1, #0
        movs r2, #0
        movs r3, #0
        mov r7, sp
        stmia r7!, {{r0-r3}}
        stmia r7!, {{r0-r3}}
        stmia r7!, {{r0-r3}}
        strd r0, r1, [r7]
        cmp r5, #{extra_letters}
        ite lo
        addlo.w r1, r5, #{16 - extra_letters}
        subhs.w r1, r5, #{extra_letters}
        ldr r2, ={palette:#x}
        ldrh.w r1, [r2,r1,lsl #1]
        strh.w r1, [sp,#4]
        movs r1, #255
        strb.w r1, [sp,#3]
        add r2, sp, #56
        ldrh r0, [r6,#0x14]
        adds r0, #18
        strh r0, [r2]
        adds r0, #13
        strh r0, [r2,#4]
        ldrh r0, [r6,#0x16]
        adds r0, #62
        strh r0, [r2,#2]
        adds r0, #3
        strh r0, [r2,#6]
        mov r0, r4
        mov r1, sp
        ldr r3, [r4,#0x10]
        blx r3
        add sp, #68
        pop {{r4-r7,pc}}

    {native_power_draw(mount, SENDER_DRAG_TARGET)}

    number_label:
        push {{r4,lr}}
        sub sp, #16
        strd r1, ip, [sp]
        adr.w r0, blank_text
        str r0, [sp,#8]
        mov r0, r6
        movs r1, #1
        bl {make_label}
        add sp, #16
        pop {{r4,pc}}

    attach_number:
        adr.w r1, numeric_event
        adds r1, #1
        mov r3, r5
        b.w {ui(0x3178c)}

    get_number:
        add.w r1, r0, #{stock_rows}
        mov r0, r4
        b.w {ui(0x32c54)}

    numeric_border:
        push {{r4,lr}}
        mov r4, r0
        movs r1, #2
        movs r2, #0
        bl {ui(0x35e7a)}
        mov r0, r4
        movw r1, #0x2945
        movs r2, #0
        bl {ui(0x35e58)}
        mov r0, r4
        movw r1, #0xffff
        movs r2, #2
        bl {ui(0x35e58)}
        mov r0, r4
        movw r1, #0xfce1
        movs r2, #10
        pop.w {{r4,lr}}
        b.w {ui(0x35e58)}

    added_group_state:
        {e_state}
        ldr r1, =0x1000ff88
        add r0, r1
        add.w r1, r0, #16
        bx lr

    numeric_event:
        push.w {{r4-r8,lr}}
        ldr r2, [r0,#0x10]
        ldr r4, [r0,#0xc]
        ldr r5, [r0,#4]
        ldrb r6, [r0,#8]
        cmp r6, #4
        blo number_state
        cmp r6, #6
        bhi number_state
        cmp r2, #0
        beq number_state
        ldr r0, [r2]
        ldrb r0, [r0]
        and r0, r0, #0xf
        cmp r0, #4
        beq numeric_physical_event
        cmp r0, #2
        beq numeric_physical_event
        cmp r6, #4
        bne number_state
        bl check_side_tap
        cmp r0, #2
        blo number_side_step
        b number_state
    numeric_physical_event:
        ldr r0, ={sender.control:#x}
        ldrb r0, [r0]
        and r0, r0, #3
        cmp r0, #2
        beq number_done
        cmp r6, #4
        beq numeric_physical_short
        cmp r6, #5
        beq numeric_physical_long
        cmp r6, #6
        beq numeric_physical_repeat
        b number_done
    numeric_physical_short:
        mov r0, r5
        bl {ui(0x32e1c)}
        cmp r0, #0
        beq number_done
        mov r4, r0
        bl {ui(0x2e354)}
        cmp r0, #0
        ite eq
        moveq r1, #1
        movne r1, #0
        mov r0, r4
        bl {ui(0x2e508)}
        b number_done
    numeric_physical_long:
        ldr r0, ={SENDER_SET_HELD:#x}
        movs r1, #0
        strb r1, [r0]
        b number_done
    numeric_physical_repeat:
        ldr r0, ={SENDER_SET_HELD:#x}
        ldrb r1, [r0]
        cmp r1, #0
        bne number_done
        movs r1, #1
        strb r1, [r0]
        mov r0, r4
        bl added_group_state
        mov r7, r0
        mov r8, r1
        b toggle_number_mode
    numeric_power_pressed:
        ldr r1, ={SENDER_DRAG_TARGET:#x}
        movs r2, #0
        str r2, [r1]
        bx lr

    numeric_power_input:
        ldrb r1, [r0,#8]
        cmp r1, #0x1c
        beq.w numeric_event
        cmp r1, #1
        beq numeric_power_pressed
        cmp r1, #4
        it ne
        bxne lr
    numeric_power_tap:
        @ The stock-width hit area handles drag under the power readout.
        @ A short tap changes mode only if the slider never handled a drag.
        push.w {{r4-r8,lr}}
        ldr r2, [r0,#4]
        ldr r1, ={SENDER_DRAG_TARGET:#x}
        ldr r3, [r1]
        cmp r2, r3
        itt eq
        moveq r3, #0
        streq r3, [r1]
        beq number_done
        ldr r2, [r0,#0x10]
        cmp r2, #0
        beq number_done
        ldr r4, [r0,#0xc]
        ldr r5, [r0,#4]
        ldr r5, [r5,#4]
        bl check_side_tap
        cmp r0, #2
        blo number_side_step
        ldrsh r0, [r2,#0xa]
        ldrsh r1, [r5,#0x16]
        subs r0, r0, r1
        cmp r0, #59
        bhs number_done
        ldrsh r0, [r2,#8]
        ldrsh r1, [r5,#0x14]
        subs r0, r0, r1
        subs r0, #150
        cmp r0, #195
        bhs number_done
        movs r6, #4
    number_state:
        mov r0, r4
        bl added_group_state
        mov r7, r0
        mov r8, r1
        ldr r1, ={sender.control:#x}
        ldrb r1, [r1]
        and r1, r1, #3
        cmp r1, #2
        beq number_done
        cmp r6, #4
        beq number_tap
        cmp r6, #0x1c
        beq number_slide
        b number_done
    number_tap:
        mov r0, r5
        bl {confirm_sender_row}
        cbz r0, number_done
    toggle_number_mode:
        ldrb r0, [r7]
        cmp r0, #1
        ite eq
        moveq r0, #2
        movne r0, #1
        strb r0, [r7]
        b number_repaint
    number_slide:
        ldr r0, ={SENDER_DRAG_TARGET:#x}
        str r5, [r0]
        ldrb r0, [r7]
        cmp r0, #1
        bne number_done
        ldr r0, [r5,#0x24]
        ldr r1, =0x2000005a
        ldrb r1, [r1]
        cbz r1, number_slide_depth
        cmp r0, #30
        bhi number_done
        adr.w r1, thirds
        ldrb r0, [r1,r0]
    number_slide_depth:
        cmp r0, #100
        bhi number_done
        rsb.w r0, r0, #100
        ldrb.w r1, [r8]
        cmp r1, r0
        beq number_done
        strb.w r0, [r8]
        ldr r5, [r5,#4]
        mov r0, r5
        bl {confirm_sender_row}
        b number_repaint
    number_set_power:
        ldrb.w r1, [r8]
        cmp r1, r0
        beq number_done
        strb.w r0, [r8]
    number_repaint:
        mov r0, r5
        mov r1, r4
        bl refresh_number
    number_done:
        pop.w {{r4-r8,pc}}

    check_side_tap:
        @ Route stock-geometry minus (x46..113) and plus (x410..477), y13..69
        @ without toggling M/OFF. Return 2 outside both rectangles.
        ldrsh r0, [r2,#0xa]
        ldrsh r1, [r5,#0x16]
        subs r0, r0, r1
        subs r0, #13
        cmp r0, #57
        bhs check_side_none
        ldrsh r0, [r2,#8]
        ldrsh r1, [r5,#0x14]
        subs r0, r0, r1
        subs r1, r0, #46
        cmp r1, #68
        blo side_minus
        subs r1, r0, #410
        cmp r1, #68
        blo side_plus
    check_side_none:
        movs r0, #2
        bx lr
    side_minus:
        movs r0, #1
        bx lr
    side_plus:
        movs r0, #0
        bx lr
    number_side_step:
        ldr r1, ={sender.control:#x}
        ldrb r1, [r1]
        and r1, r1, #3
        cmp r1, #2
        beq number_done
        mov r6, r0
        mov r0, r4
        bl added_group_state
        mov r7, r0
        mov r8, r1
        ldrb r0, [r7]
        cmp r0, #1
        bne number_done
        mov r0, r6
        ldrb.w r1, [r8]
        bl step_numeric_power
        b number_set_power

    step_numeric_power:
        push {{r3,lr}}
        ldr r2, =0x2000005a
        ldrb r2, [r2]
        cmp r2, #0
        ite eq
        moveq r2, #1
        movne r2, #3
        bl {addr(step)}
        cmp r0, #100
        it hi
        movhi r0, #100
        pop {{r3,pc}}

    refresh_number:
        push {{r4-r7,lr}}
        sub sp, #4
        mov r4, r0
        mov r0, r1
        bl added_group_state
        mov r7, r0
        ldrb r6, [r1]
        cmp r6, #100
        itt hi
        movhi r6, #80
        strbhi r6, [r1]
        mov r0, r4
        movs r1, #0
        bl {ui(0x32c54)}
        ldrb r2, [r7]
        cmp r2, #1
        ite eq
        moveq r2, #255
        movne r2, #127
        movs r1, #0x56
        movs r3, #0
        bl {ui(0x3597a)}
        mov r0, r4
        movs r1, #1
        bl {ui(0x32c54)}
        ldrb r1, [r7]
        cmp r1, #1
        bne number_off
        adr.w r1, blank_text
        bl {ui(0x30ce6)}
        rsb.w r6, r6, #100
        b number_bar
    number_off:
        adr.w r1, off_text
        bl {ui(0x30ce6)}
        movs r6, #0
    number_bar:
        mov r0, r4
        movs r1, #2
        bl {ui(0x32c54)}
        ldr r1, =0x2000005a
        ldrb r1, [r1]
        mov r2, r6
        cmp r1, #0
        beq number_tenths
        movs r1, #77
        mul r2, r2, r1
        adds r2, #128
        lsrs r2, #8
        movs r1, #30
        b number_slider_ready
    number_tenths:
        movs r1, #100
    number_slider_ready:
        bl bar_value
        mov r0, r4
        bl {ui(0x343f0)}
        add sp, #4
        pop {{r4-r7,pc}}

    off_text:
        .asciz "OFF"
    .align 1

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
        movs r0, #0
        bl adjust_edited_group
        cmp r0, #0
        pop {{r1-r3,lr}}
        bne consume_native_step
        ldr r0, ={sender.selector:#x}
        ldrb r0, [r0]
        b.w {addr(sender.encoder_positive + 4)}
    encoder_negative:
        push {{r1-r3,lr}}
        movs r0, #1
        bl adjust_edited_group
        cmp r0, #0
        pop {{r1-r3,lr}}
        bne consume_native_step
        ldr r0, ={sender.selector:#x}
        ldrb r0, [r0]
        b.w {addr(sender.encoder_negative + 4)}
    consume_native_step:
        pop {{r4,pc}}
    adjust_edited_group:
        @ The native hardware consumer can run before LVGL gets a turn.
        @ Apply the detent here once, only to the current manual group.
        push.w {{r4-r8,lr}}
        mov r8, r0
        ldr r0, ={sender.screen:#x}
        ldrb r0, [r0]
        cmp r0, #1
        bne no_edit
        ldr r0, ={sender.list_root:#x}
        ldr r4, [r0]
        cbz r4, no_edit
        mov r0, r4
        movs r1, #0
        bl {ui(0x32c54)}
        cbz r0, no_edit
        bl {ui(0x32e1c)}
        movs r5, r0
        beq no_edit
        bl {ui(0x2e360)}
        cbz r0, no_edit
        mov r6, r0
        movs r7, #{stock_rows}
    editing_next:
        mov r0, r4
        mov r1, r7
        bl {ui(0x32c54)}
        cmp r0, r6
        beq edit_added_row
        adds r7, #1
        cmp r7, #{row_count}
        blo editing_next
        b no_edit
    edit_added_row:
        mov r0, r5
        bl {ui(0x2e354)}
        cbz r0, no_edit
        ldr r0, ={sender.control:#x}
        ldrb r0, [r0]
        and r0, r0, #3
        cmp r0, #2
        beq adjusted_or_disabled
        subs r7, #{stock_rows}
        mov r0, r7
        bl added_group_state
        ldrb r0, [r0]
        cmp r0, #1
        bne adjusted_or_disabled
        mov r5, r1
        ldrb r1, [r5]
        mov r0, r8
        bl step_numeric_power
        strb r0, [r5]
        mov r0, r6
        mov r1, r7
        bl refresh_number
    adjusted_or_disabled:
        movs r0, #1
        pop.w {{r4-r8,pc}}
    no_edit:
        movs r0, #0
        pop.w {{r4-r8,pc}}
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
    image.jump(sender.periodic_end, start, "Sync the added groups after the stock Sender group update")
    image.jump(sender.full_loop_end, start + 4, "Send the added groups on full Sender radio initialization")
    image.change(load_direct, image.assemble(load_direct, f"bl {addr(start + 16)}"),
                 "Build the vertical Sender groups after an immediate screen load")
    image.jump(load_animated, start + 16, "Build the vertical Sender groups after the old screen is freed")
    image.change(leave_sender, image.assemble(leave_sender, f"bl {addr(start + 20)}"),
                 "Release the vertical Sender groups before constructing the next mode screen")
    for at, entry in ((sender.encoder_positive, start + 8), (sender.encoder_negative, start + 12)):
        assert image.instruction(at + 2).op_str == "r0, [r0]"
        image.jump(at, entry, "Route encoder edits exclusively to the focused added row")
