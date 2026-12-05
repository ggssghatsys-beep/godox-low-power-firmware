"""Add a switch for shot-time group sync to V100's native quick menu."""

import re
import struct

from v100_sender_e import SENDERS, SENDER_ALL_SHOOT

# Full TEST sync, its caller, D5 dispatcher and quick-menu builder call.
SITES = {
    "C": (0x80180dc, 0x801069a, 0x80143cc, 0x801d02a),
    "N": (0x801774c, 0x801040a, 0x80145f8, 0x801c422),
    "S": (0x8017f58, 0x80111fe, 0x8014f18, 0x801d2ea),
    "F": (0x8018358, 0x8011206, 0x80151a0, 0x801d196),
    "O": (0x801785c, 0x80105b2, 0x80146fc, 0x801c54a),
}

# Native hot-shoe preparation and preflash sends. Keep UI and periodic updates native.
SHOT_PARAM_SITES = {
    "C": (0x0801987e,),
    "N": (
        0x0800ee9c, 0x0800eeac, 0x0800eebe, 0x0800eed2,
        0x0800ef12, 0x0800ef22, 0x0800ef2e, 0x0800ef42,
        0x08018d1e, 0x0801c654, 0x0801c678,
    ),
    "S": (
        0x0800f928, 0x0800f938, 0x0800f94a, 0x0800f95e,
        0x0800f99e, 0x0800f9ae, 0x0800f9ba, 0x0800f9ce,
        0x080198dc, 0x08019b0a,
    ),
    "F": (
        0x0800fa80, 0x0800fa90, 0x0800faa2, 0x0800fab6,
        0x0800faf6, 0x0800fb06, 0x0800fb12, 0x0800fb26,
        0x08019736, 0x080199f4, 0x08019a0c,
    ),
    "O": (
        0x0800f014, 0x0800f024, 0x0800f036, 0x0800f04a,
        0x0800f08a, 0x0800f09a, 0x0800f0a6, 0x0800f0ba,
        0x08018be4, 0x08018eac, 0x08018ec2, 0x0801c858,
        0x0801c8d2, 0x0801c8f6,
    ),
}
ACTIVE = 0x41534f4e


def install_v100_all_shoot(img, mount, *, preset_cb=None, preset_state=None, preset_backend=None):
    sender = SENDERS[mount]
    full, test_call, fire, menu_call = SITES[mount]

    def target(address, opcode="bl"):
        ins = img.instruction(address - img.base)
        assert ins.mnemonic == opcode and ins.op_str.startswith("#0x"), ins
        return int(ins.op_str[1:], 16)

    def literal(address):
        ins = img.instruction(address - img.base)
        relative = re.search(r"\[pc, #(0x[0-9a-f]+)\]", ins.op_str)
        assert relative, ins
        at = ((address + 4) & ~3) + int(relative.group(1), 16) - img.base
        return struct.unpack_from("<I", img.data, at)[0]

    assert target(test_call) == full and target(test_call + 6) == fire
    assert img.data[fire - img.base:fire - img.base + 4] == bytes.fromhex("05 49 49 78")
    radio = img.base + sender.radio
    for address in SHOT_PARAM_SITES[mount]:
        assert target(address) == radio, (mount, hex(address))
    role = literal(full)
    inhibit = literal(fire)
    test_tail = img.base + sender.full_loop_end + 4
    all_shoot_test = "cbnz r0, stock_test"
    forget_pending = ""
    follow_toggle = ""
    if preset_backend is not None:
        forget_pending = f"""
        ldr r0, ={preset_state:#x}
        movs r1, #0
        strb r1, [r0, #3]"""
        all_shoot_test = "cbnz r0, sync_preset_test"
        follow_toggle = f"""
        bl all_shoot_enabled
        cbnz r0, toggle_done
        movs r0, #5
        bl {img.addr(preset_backend)}
    toggle_done:"""
    sync_preset_test = f"""
    sync_preset_test:
    bl {full:#x}{forget_pending}
    pop {{r0-r2, pc}}
    """ if preset_backend is not None else ""
    assert literal(test_tail) == sender.radio_config
    menu = target(menu_call)
    button = target(menu + 0x102)
    label = target(menu + 0x138)
    text = target(label + 0x2c)
    event = target(menu + 0x3ce, "b.w")
    white = target(menu + 0x13e)
    font = literal(menu + 0x128)
    menu_tiles = sender.screen - 7 + 0x8c
    stock_width = int(img.instruction(menu + 0xea - img.base).op_str.split("#")[1], 0)
    stock_height = int(img.instruction(menu + 0xee - img.base).op_str.split("#")[1], 0)
    clear_flag = 0x0803a152 + sender.ui_shift
    get_child = 0x0803ac54 + sender.ui_shift
    get_style = 0x0803b9e4 + sender.ui_shift
    set_bg_color = 0x0803de36 + sender.ui_shift
    set_size = 0x0803db44 + sender.ui_shift

    preset_row_code = ""
    preset_strings = ""
    gate_all_shoot_tap = ""
    if preset_cb is not None:
        gate_all_shoot_tap = """
    bl gr_active
    cbz r0, tap_done"""
        focus_default = 0x08036348 + sender.ui_shift - (4 if mount == "C" else 0)
        focus_add = target(img.base + sender.focus_call)
        # Keep gestures begun on a preset button from reaching the drawer.
        gesture_bubble_flag = 0x8000
        preset_row_code = f"""
    ldr r5, ={menu_tiles:#x}
    ldr r5, [r5]
    movs r6, #0
    resize_loop:
    mov r0, r5
    mov r1, r6
    bl {get_child:#x}
    cbz r0, resize_next
    movs r1, #{stock_width}
    movs r2, #116
    bl {set_size:#x}
    resize_next:
    adds r6, #1
    cmp r6, #6
    blo resize_loop

    push.w {{r8-r10,lr}}
    mov r8, r5
    bl {white:#x}
    mov r5, r0
    adr.w r9, preset_labels
    adr.w r10, preset_actions
    next_preset:
    mov r0, r8
    movs r1, #81
    movs r2, #68
    bl preset_button
    movs r4, r0
    beq end_presets
    movw r1, #{gesture_bubble_flag:#x}
    bl {clear_flag:#x}
    mov r6, r9
    movs r3, #0
    bl make_label
    cbz r0, end_presets
    ldrb r3, [r10], #1
    ldrb r2, [r10], #1
    mov r0, r4
    ldr r1, ={img.base + preset_cb | 1:#x}
    bl {event:#x}
    bl {focus_default:#x}
    mov r1, r4
    bl {focus_add:#x}
    skip_label:
    ldrb r0, [r9], #1
    cmp r0, #0
    bne skip_label
    adr.w r0, preset_labels_end
    cmp r9, r0
    blo next_preset
    mov r0, r4
    bl {img.addr(preset_cb+4)}
    end_presets:
    pop.w {{r8-r10,lr}}"""
        preset_strings = """
    preset_labels:
    .asciz "P1"
    .asciz "Go"
    .asciz "Save"
    .asciz "Del"
    .asciz "Clear"
    preset_labels_end:
    preset_actions:
    @ Backend action and native LVGL event for each button.
    .byte 0,4  @ Slot, short click
    .byte 1,4  @ Go, short click
    .byte 2,4  @ Save, short click
    .byte 6,5  @ Del, long press only
    .byte 7,7  @ Clear, release after a short or long press
    """

    make_button = f"""
    preset_button:
    push {{r4,lr}}
    sub sp, #16
    strd r1, r2, [sp]
    movs r1, #1
    str r1, [sp,#8]
    movs r1, #9
    movs r2, #0
    movs r3, #0
    bl {button:#x}
    add sp, #16
    pop {{r4,pc}}
    """ if preset_cb is not None else ""
    make_all_shoot_tile = f"""
    sub sp, #16
    movs r1, #{stock_width}
    str r1, [sp]
    movs r1, #{stock_height}
    str r1, [sp, #4]
    movs r1, #1
    str r1, [sp, #8]
    movs r1, #9
    movs r2, #0
    movs r3, #0
    bl {button:#x}
    add sp, #16
    """ if preset_cb is None else f"""
    movs r1, #{stock_width}
    movs r2, #{stock_height}
    bl preset_button
    """

    branch = "b.n" if preset_cb is not None else "b.w"
    step_bytes = 2 if preset_cb is not None else 4
    payload = img.inject(f"""
    {branch} test_sync
    {branch} trigger
    {branch} add_menu_tile
    {branch} gate_shot_params

    gr_active:
    ldr r0, ={role:#x}
    ldrb r0, [r0]
    cmp r0, #3
    bne outside_gr
    ldr r0, ={sender.control:#x}
    ldrb r0, [r0]
    ands r0, r0, #3
    cmp r0, #2
    beq outside_gr
    movs r0, #1
    bx lr
    outside_gr:
    movs r0, #0
    bx lr

    all_shoot_enabled:
    ldr r0, =0x1000ff80
    ldr r1, [r0]
    ldr r2, =0x56463032
    cmp r1, r2
    bne outside_gr
    ldr r0, ={SENDER_ALL_SHOOT:#x}
    ldr r1, [r0]
    ldr r2, ={ACTIVE:#x}
    cmp r1, r2
    bne outside_gr
    movs r0, #1
    bx lr

    test_sync:
    push {{r0-r2, lr}}
    bl gr_active
    cbz r0, stock_test
    bl all_shoot_enabled
    {all_shoot_test}
    pop.w {{r0-r2, lr}}
    @ Skip the groups, run the native tail that sends wireless control state.
    push {{r4-r6, lr}}
    b.w {test_tail:#x}
    stock_test:
    pop.w {{r0-r2, lr}}
    b.w {full:#x}
    {sync_preset_test}
    trigger:
    cmp r0, #0x19
    beq maybe_sync
    cmp r0, #9
    bne fire_stock
    maybe_sync:
    ldr r1, ={test_call+11:#x}
    cmp lr, r1
    beq fire_stock
    push.w {{r0-r3, r12, lr}}
    bl gr_active
    cbz r0, finish_sync
    bl all_shoot_enabled
    cbz r0, finish_sync
    @ Leave normal camera TTL timing to the stock path when any native group is TTL.
    ldr r1, ={sender.group_mode + (0 if mount == 'C' else 1):#x}
    movs r2, #{5 if mount == 'C' else 4}
    check_group_mode:
    ldrb r0, [r1], #1
    cbz r0, finish_sync
    subs r2, #1
    bne check_group_mode
    bl {full:#x}{forget_pending}
    finish_sync:
    pop.w {{r0-r3, r12, lr}}
    fire_stock:
    ldr r1, ={inhibit:#x}
    ldrb r1, [r1, #1]
    b.w {fire+4:#x}

    gate_shot_params:
    @ ABI: r0 is the group, r1 the command, r2 the value.
    cmp r1, #0xbc
    beq check_shot_off
    cmp r1, #0xb1
    bne send_stock_radio
    cbz r2, send_stock_radio
    check_shot_off:
    push {{r0-r2, lr}}
    bl gr_active
    cbz r0, restore_stock_radio
    bl all_shoot_enabled
    cbnz r0, restore_stock_radio
    pop {{r0-r2, pc}}
    restore_stock_radio:
    pop.w {{r0-r2, lr}}
    send_stock_radio:
    b.w {radio:#x}

    add_menu_tile:
    push {{r4-r6, lr}}
    bl {menu:#x}
    bl gr_active
    cmp r0, #0
    beq menu_done
    ldr r0, ={menu_tiles:#x}
    ldr r0, [r0]
    cmp r0, #0
    beq menu_done
    mov r5, r0
    {make_all_shoot_tile}
    movs r4, r0
    beq menu_done
    mov r0, r5
    movs r1, #0
    bl {get_child:#x}
    cbz r0, label_color
    movs r1, #0
    movs r2, #0x20
    bl {get_style:#x}
    mov r1, r0
    mov r0, r4
    movs r2, #0
    bl {set_bg_color:#x}
    label_color:
    bl {white:#x}
    mov r5, r0
    adr.w r6, title
    mvn r3, #21
    bl make_label
    bl select_status
    mov r6, r1
    movs r3, #22
    bl make_label
    cbz r0, menu_done
    mov r3, r0
    mov r0, r4
    adr.w r1, on_tap
    orr r1, r1, #1
    movs r2, #4
    bl {event:#x}{preset_row_code}
    menu_done:
    pop {{r4-r6, pc}}

    {make_button}
    make_label:
    push {{r4, lr}}
    sub sp, #16
    ldr r0, ={font:#x}
    str r0, [sp]
    str r5, [sp, #4]
    str r6, [sp, #8]
    mov r0, r4
    movs r1, #9
    movs r2, #0
    bl {label:#x}
    add sp, #16
    pop {{r4, pc}}

    on_tap:
    push {{r4, lr}}
    ldr r4, [r0, #12]{gate_all_shoot_tap}
    bl all_shoot_enabled
    ldr r1, ={SENDER_ALL_SHOOT:#x}
    cmp r0, #0
    ite eq
    ldreq r2, ={ACTIVE:#x}
    movne r2, #0
    str r2, [r1]
    bl select_status
    mov r0, r4
    bl {text:#x}{follow_toggle}
    tap_done:
    pop {{r4, pc}}

    select_status:
    push {{r4, lr}}
    bl all_shoot_enabled
    cmp r0, #0
    ite eq
    adreq r1, off_text
    adrne r1, on_text
    pop {{r4, pc}}

    .balign 4
    title:
    .asciz "All-Shoot"
    .balign 4
    off_text:
    .asciz "OFF"
    .balign 4
    on_text:
    .asciz "ON"{preset_strings}
    .ltorg
    """, "V100 All-Shoot quick-menu switch and shot synchronization")
    for address, entry in ((test_call, 0), (menu_call, 2 * step_bytes)):
        at = address - img.base
        img.change(at, img.assemble(at, f"bl {img.addr(payload + entry)}"), "Route V100 All-Shoot through native entry")
    for address in SHOT_PARAM_SITES[mount]:
        at = address - img.base
        img.change(at, img.assemble(at, f"bl {img.addr(payload + 3 * step_bytes)}"),
                   "Gate repeated hot-shoe manual group parameters")
    img.jump(fire - img.base, payload + step_bytes, "Prepare groups before V100 wireless trigger")
