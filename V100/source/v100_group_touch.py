"""Use the native Sender mode change when its group badge or value is tapped."""


GROUP_BADGES = {
    "C": (0xdcc2, 0x7d4),
    "N": (0xdfb8, 0),
    "S": (0xe7c4, 0x920),
    "F": (0xebd8, 0x8b0),
    "O": (0xe0dc, -0x24c),
}

def sender_ui_address(image, mount, shift, offset):
    # Canon uses a separate displacement for these LVGL group entry points.
    if mount == "C" and offset in (0x2d718, 0x2e240, 0x2e348, 0x2e354,
                                  0x2e360, 0x2e3d0, 0x2e420, 0x2e4fc, 0x2e508):
        shift -= 4
    return image.addr(offset + shift)


def add_sender_confirmation(image, mount):
    _, shift = GROUP_BADGES[mount]

    def ui(offset):
        return sender_ui_address(image, mount, shift, offset)

    source = f"""
        push {{r4-r6,lr}}
        mov r4, r0
        bl {ui(0x32e1c)}
        movs r5, r0
        beq no_group
        bl {ui(0x2e360)}
        cmp r0, r4
        ite eq
        moveq r6, #1
        movne r6, #0
        mov r0, r4
        bl {ui(0x2e240)}
        mov r0, r5
        movs r1, #1
        bl {ui(0x2e508)}
        mov r0, r6
    no_group:
        pop {{r4-r6,pc}}
    """
    return image.addr(image.inject(source, "Share Sender row tap selection across all groups"))


def add_group_touch(image, mount, confirm_sender_row):
    finish, shift = GROUP_BADGES[mount]
    original = image.instruction(finish)
    assert original.mnemonic == "bl" and original.op_str.startswith("#0x")
    next_call = original.op_str[1:]

    def ui(offset):
        return sender_ui_address(image, mount, shift, offset)

    send = ui(0x2d718)
    row_index = "r5" if mount == "C" else "r4"

    # The constructor has five native rows at this point. The native
    # held-row handler applies mode, enable and wireless dirty bits
    # together. Event 5 resets its repeat counter. The synthetic hold
    # omits the touch device because the native handler filters out
    # holds from that device.
    source = f"""
        cmp {row_index}, #5
        bne native_finish
        push {{r0-r3,r4,r5,r7,lr}}
        mov r5, r6
        movs r4, #0
    row:
        add.w r7, r5, r4, lsl #2
        @ A touch can focus a row without setting FOCUS_KEY. Both focus
        @ variants stay white. The original SET workflow sets CHECKED;
        @ direct group-name taps use the LVGL group's EDITED state.
        ldr r0, [r7,#4]
        movw r1, #0xffff
        movs r2, #2
        bl {ui(0x35e58)}
        ldr r0, [r7,#4]
        movw r1, #0xfce1
        movs r2, #7
        bl {ui(0x35e58)}
        ldr r0, [r7,#4]
        movw r1, #0xfce1
        movs r2, #10
        bl {ui(0x35e58)}
        ldr r0, [r7,#0x18]
        movs r1, #2
        bl {ui(0x3182a)}
        ldr r0, [r7,#0x18]
        @ Leave group focus to the short-click handler so it can check
        @ which row was current before the touch.
        movw r1, #0x4004
        bl {ui(0x32152)}
        ldr r0, [r7,#0x18]
        adr.w r1, badge_tap
        adds r1, #1
        movs r2, #4
        ldr r3, [r7,#4]
        bl {ui(0x3178c)}
        @ Also register short-click on the row's native slider (list_root+0x68+28*i+0x10)
        @ so tapping the central mode/power-text region cycles mode without breaking
        @ horizontal power drag or vertical list scroll.
        rsb r0, r4, r4, lsl #3
        lsls r0, r0, #2
        add r0, r0, r5
        ldr r0, [r0,#0x78]
        cbz r0, skip_slider
        adr.w r1, badge_tap
        adds r1, #1
        movs r2, #4
        ldr r3, [r7,#4]
        bl {ui(0x3178c)}
    skip_slider:
        adds r4, #1
        cmp r4, #5
        blo row
        pop {{r0-r3,r4,r5,r7,lr}}
    native_finish:
        b.w {next_call}

    badge_tap:
        push {{r4,lr}}
        ldr r4, [r0,#0xc]
        mov r0, r4
        bl {confirm_sender_row}
        cbz r0, badge_done
        mov r0, r4
        movs r1, #5
        movs r2, #0
        bl {send}
        mov r0, r4
        movs r1, #6
        movs r2, #0
        bl {send}
        ldr r0, [r4,#8]
        ldr r0, [r0,#8]
        movs r1, #1
        bl {ui(0x2e508)}
    badge_done:
        pop {{r4,pc}}
    """
    at = image.inject(source, "Tap the original Sender group badges to change flash mode")
    image.change(finish, image.assemble(finish, f"bl {image.addr(at)}"), "Register native group badge taps")

    # The stock encoder handler toggles CHECKED. Touch enters LVGL
    # editing without setting CHECKED, so SET must recognize either.
    set_check = {
        "C": (0x13b92, 0x0803c544, 0x20000a2c, 0x20001600),
        "N": (0x12f64, 0x0803bd70, 0x200009f0, 0x200015c4),
        "S": (0x13e2c, 0x0803c690, 0x20000a30, 0x20001604),
        "F": (0x13cfe, 0x0803c620, 0x200009e0, 0x200015b4),
        "O": (0x130b2, 0x0803bb24, 0x20000a2c, 0x20001600),
    }[mount]
    check_state, native_check_addr, encoder, stock_list = set_check
    native_check = image.instruction(check_state)
    assert (native_check.mnemonic, native_check.op_str) == ("bl", f"#{native_check_addr:#x}")
    at = image.inject(f"""
        push {{r4-r6,lr}}
        bl {native_check_addr:#x}
        mov r6, r0
        ldr r0, ={encoder:#x}
        ldr r0, [r0]
        cmp r4, r0
        bne checked
        ldr r0, ={stock_list:#x}
        ldr r0, [r0]
        ldr r1, [r5,#4]
        cmp r0, r1
        bne checked
        mov r0, r5
        bl {ui(0x32e1c)}
        movs r4, r0
        beq checked
        bl {ui(0x2e354)}
        cbz r0, checked
        movs r6, #1
        mov r0, r4
        movs r1, #0
        bl {ui(0x2e508)}
    checked:
        mov r0, r6
        pop {{r4-r6,pc}}
    """, "SET recognizes a native Sender row already editing after a touch")
    image.change(check_state, image.assemble(check_state, f"bl {image.addr(at)}"),
                 "Exit native Sender editing with one SET press")
