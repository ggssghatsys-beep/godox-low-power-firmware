"""Filter center touches on the native and extended iT32 sliders.

The binder takes the slider in r0 and the native row index (0–3) or the
extension sentinel (0xff) in r1. Both use the same gesture classifier.
The native path calls its mode adapter, while extended sliders expose the
matched short tap through the eligibility function (slider r0, boolean r0).
"""

LV_OBJ_CLEAR_FLAG = 0x0804C0BE
LV_OBJ_ADD_EVENT_CB = 0x0804B6F0
LV_INDEV_GET_ACT = 0x080494CC
LV_INDEV_GET_POINT = 0x08049500


def _build_event_cb_asm(mode_callback_abs):
    """Build Thumb-2 assembly for the LV_EVENT_ALL center-touch filter.

    State is stored in slider->user_data at [obj, #0x10]:
      bit 0: pressed in center (96 <= x <= 267)
      bit 1: dragged (>=5px) or press_lost / value_changed
      bit 2: eligible short-click
      bit 3: gesture bubbling temporarily disabled
      bit 4: horizontal adjustment recognized
      bits 8..19: start_x (12-bit)
      bits 20..31: start_y (12-bit)
    """
    return f"""
    push {{r4, r5, r6, lr}}
    sub sp, #8
    mov r4, r0
    ldrb r5, [r4, #8]
    bic r5, r5, #0x80
    ldr r6, [r4, #4]

    cmp r5, #1
    beq .L_pressed
    cmp r5, #2
    beq .L_pressing
    cmp r5, #3
    beq .L_press_lost
    cmp r5, #8
    beq .L_released
    cmp r5, #0x1c
    beq .L_invalidate
    cmp r5, #4
    beq .L_short_clicked
    b .L_done

.L_pressed:
    ldr r5, [r6,#0x10]
    bl .L_restore_bubble
    movs r0, #0
    str r0, [r6, #0x10]
    bl 0x{LV_INDEV_GET_ACT:08x}
    cmp r0, #0
    beq .L_done
    mov r1, sp
    bl 0x{LV_INDEV_GET_POINT:08x}
    ldrsh r2, [sp, #0]
    ldrsh r3, [sp, #2]
    cmp r2, #96
    blt .L_done
    cmp r2, #268
    bge .L_done
    ubfx r2, r2, #0, #12
    ubfx r3, r3, #0, #12
    lsls r2, r2, #8
    lsls r3, r3, #20
    orrs r2, r2, r3
    orrs r2, r2, #1
    str r2, [r6, #0x10]
    b .L_done

.L_pressing:
    ldr r5, [r6, #0x10]
    tst r5, #1
    beq .L_done
    bl 0x{LV_INDEV_GET_ACT:08x}
    cmp r0, #0
    beq .L_mark_drag
    mov r1, sp
    bl 0x{LV_INDEV_GET_POINT:08x}
    ldrsh r2, [sp, #0]
    ldrsh r3, [sp, #2]
    ubfx r0, r5, #8, #12
    ubfx r1, r5, #20, #12
    subs r2, r2, r0
    it mi
    rsbmi r2, r2, #0
    subs r3, r3, r1
    it mi
    rsbmi r3, r3, #0
    cmp r2, r3
    blo .L_vertical_drag
    cmp r2, #5
    blo .L_done
    orr r5, r5, #2
    tst r5, #0x10
    bne .L_store_done
    orr r5, r5, #0x10
    ldr r0, [r4, #12]
    cmp r0, #0xff
    beq .L_keep_drag_focus
    ldr r0, [r6, #4]
    bl 0x0804842c
.L_keep_drag_focus:
    mov r0, r6
    mov.w r1, #0x8000
    bl 0x0804dd00
    cbz r0, .L_store_done
    mov r0, r6
    mov.w r1, #0x8000
    bl 0x0804c0be
    orr r5, r5, #8
    b .L_store_done
.L_vertical_drag:
    cmp r3, #5
    blo .L_done
.L_mark_drag:
    orr r5, r5, #2
    b .L_store_done

.L_press_lost:
    ldr r5, [r6, #0x10]
    bl .L_restore_bubble
    b .L_press_invalidate
.L_released:
    ldr r5, [r6, #0x10]
    bl .L_restore_bubble
    b .L_store_done
.L_invalidate:
    ldr r5, [r6, #0x10]
.L_press_invalidate:
    orr r5, r5, #2
    bic r5, r5, #4
    b .L_store_done

.L_short_clicked:
    ldr r5, [r6, #0x10]
    bic r5, r5, #4
    and r0, r5, #3
    cmp r0, #1
    bne .L_store_done
    bl 0x{LV_INDEV_GET_ACT:08x}
    cmp r0, #0
    beq .L_store_done
    mov r1, sp
    bl 0x{LV_INDEV_GET_POINT:08x}
    ldrsh r2, [sp, #0]
    ldrsh r3, [sp, #2]
    cmp r2, #96
    blt .L_store_done
    cmp r2, #268
    bge .L_store_done
    ubfx r0, r5, #8, #12
    ubfx r1, r5, #20, #12
    subs r2, r2, r0
    bpl .L_sc_dx_pos
    rsbs r2, r2, #0
.L_sc_dx_pos:
    cmp r2, #5
    bge .L_sc_dragged
    subs r3, r3, r1
    bpl .L_sc_dy_pos
    rsbs r3, r3, #0
.L_sc_dy_pos:
    cmp r3, #5
    bge .L_sc_dragged
    orr r5, r5, #4
    str r5, [r6, #0x10]
    ldr r0, [r4, #12]
    cmp r0, #0xff
    beq .L_done
    ldr r3, =0x{mode_callback_abs:08x}
    mov r0, r4
    add sp, #8
    pop {{r4, r5, r6, lr}}
    bx r3
.L_sc_dragged:
    orr r5, r5, #2
.L_store_done:
    str r5, [r6, #0x10]
.L_done:
    add sp, #8
    pop {{r4, r5, r6, pc}}

.L_restore_bubble:
    tst r5, #8
    it eq
    bxeq lr
    bic r5, r5, #8
    mov r0, r6
    mov.w r1, #0x8000
    b.w 0x0804b792
"""


def install_it32_center_touch(img, mode_callback):
    """Inject center-touch gesture filter and slider binders into img."""
    mode_callback_abs = img.base + mode_callback + 1

    event_cb = img.inject(
        _build_event_cb_asm(mode_callback_abs),
        "Filter center touches on all slider widgets",
    )

    bind_center = img.inject(
        f"""
        push {{r4, r5, r6, lr}}
        mov r4, r0
        mov r5, r1
        movs r1, #4
        bl 0x{LV_OBJ_CLEAR_FLAG:08x}
        mov r0, r4
        ldr r1, =0x{img.base + event_cb + 1:08x}
        movs r2, #0
        mov r3, r5
        bl 0x{LV_OBJ_ADD_EVENT_CB:08x}
        pop {{r4, r5, r6, pc}}
        """,
        "Bind the common slider touch handler",
    )

    eligible_off = img.inject(
        """
        ldr r0, [r0, #0x10]
        ubfx r0, r0, #2, #1
        bx lr
        """,
        "it32_center_touch_eligible",
    )
    # The stock Gr driver explicitly focuses the slider's row on PRESS,
    # even with CLICK_FOCUSABLE cleared. Leave that focus to short release
    # for center taps while preserving the other stock press actions.
    defer_press_focus = img.inject("""
        ldr r1, =0x20000be3
        ldrb r1, [r1]
        cmp r1, #1
        bne stock_focus
        ldr r1, =0x20000af9
        ldrb r1, [r1]
        ands r1, r1, #3
        cmp r1, #2
        beq stock_focus
        ldr.w r1, [sl,#0x10]
        tst r1, #1
        it ne
        bxne lr
    stock_focus:
        b.w 0x0804842c
    """, "Defer native Gr center focus until short release")
    press_focus = 0x19DFC
    assert img.instruction(press_focus).op_str == "#0x804842c"
    img.change(press_focus, img.assemble(press_focus, f"bl {img.addr(defer_press_focus)}"),
               "Prevent native Gr slider presses from changing the selected row")

    return bind_center, eligible_off
