from pathlib import Path
import hashlib
import json
import re

import firmware_work as stock
from group_font_glyphs import extend_group_font
from it32_r3_platform import lower_table_it32, stride_it32, patch_bars, patch_display, patch_group_touch, patch_sender_d_link
from it32_receiver_e import patch_receiver_e


def install_power_step(img, entry, tail, stock_max):
    source = """
        cmp r1, #70
        blo stock_step
        cmp r1, #255
        beq stock_step
        cmp r1, #100
        it hi
        movhi r1, #100
        cmp r2, #3
        beq third
        cmp r2, #1
        beq linear
        cmp r2, #10
        bne finish
    linear:
        cmp r0, #0
        beq brighter_linear
        adds r1, r1, r2
        cmp r1, #100
        it hi
        movhi r1, #100
        b finish
    brighter_linear:
        subs r1, r1, r2
        b finish
    third:
        push {r2,r3}
        adr r3, grid
        cbz r0, brighter
        movs r2, #0
    darker_loop:
        ldrb r0, [r3,r2]
        cmp r0, r1
        bhi choose
        adds r2, #1
        cmp r2, #11
        blo darker_loop
        b restore
    brighter:
        movs r2, #10
    brighter_loop:
        ldrb r0, [r3,r2]
        cmp r0, r1
        blo choose
        subs r2, #1
        bpl brighter_loop
        b restore
    choose:
        mov r1, r0
    restore:
        pop {r2,r3}
    finish:
        b.w 0x802e676
    stock_step:
        cmp r0, #0
        bne stock_darker
        b.w 0x802e518
    stock_darker:
        cmp r1, #255
        b.w 0x802e508
    .align 2
    grid:
        .byte 67,70,73,77,80,83,87,90,93,97,100
    """
    assert (entry, tail, stock_max) == (0x22504, 0x22676, 70)
    img.jump(entry, img.inject(source, "Extended adjustment preserves r2/r3"), "Manual power step entry")
    # The stock full-EV path below 70 already reaches the extension at 79.
    # The stock 1/3-EV negative branch must return through the original table.


def install_native_d(img):
    group_font = extend_group_font(img, 0x08078DA4, 0x0807A6E8, "0123456789F")
    edit_outline = img.inject("""
        push {r4-r6,lr}
        mov r4, r0
        ldr r0, =0x00fd9f0a
        bl 0x8042aa0
        mov r5, r0
        mov r0, r4
        mov r1, r5
        movs r2, #14
        bl 0x804fdea
        mov r0, r4
        movs r1, #0x36
        mov r2, r5
        movs r3, #14
        pop.w {r4-r6,lr}
        b.w 0x804f900
    """, "Keep the stock white focus outline and use yellow while editing")
    badge_target = img.inject("""
        @ Cover the visible name pane with a transparent click target above
        @ the neighboring plus button's extended hit area.
        push {r4-r6,lr}
        sub sp, #8
        mov r5, r1
        bl 0x804c1e0
        mov r4, r0
        movs r1, #0x14
        bl 0x804c0be
        mov r0, r4
        movs r1, #2
        bl 0x804b792
        mov r0, r4
        movs r1, #46
        movs r2, #65
        bl 0x804fae0
        movs r0, #0
        str r0, [sp]
        mov r0, r4
        mov r1, r5
        movs r2, #9
        movs r3, #0
        bl 0x804b8e6
        mov r0, r4
        movs r1, #0
        movs r2, #0
        bl 0x804fde0
        mov r0, r4
        movs r1, #0
        movs r2, #0x20
        bl 0x804fde0
        mov r0, r4
        movs r1, #0
        movs r2, #0
        bl 0x804fe0c
        mov r0, r4
        add sp, #8
        pop {r4-r6,pc}
    """, "Cover the entire visible Gr name pane with a transparent touch target")
    source = """
    start_row:
        cmp r4, #5
        beq finish_row
        push {r0-r3,r5,lr}
        movs r5, #3
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #1
        blo no_row
        it eq
        moveq r5, #4
        cmp r0, #7
        bhi no_row
        cmp r0, #6
        beq no_row
        ldr r0, =0x200000c9
        ldrb r0, [r0]
        cmp r0, #1
        bne no_row
        @ During an animated entry to Gr, the previous screen still owns
        @ its widgets. Wait for LVGL to delete it before appending rows.
        ldr r0, =0x20000bdc
        ldrb r1, [r0,#1]
        cbz r1, allocate_row
        ldrb r1, [r0,#7]
        cmp r1, #1
        bne allocate_row
        ldrb r1, [r0,#9]
        cbz r1, allocate_row
        ldr r1, [r0,#0x78]
        ldr r0, =0x1000ffbc
        str r1, [r0]
        b no_row
    allocate_row:
        movw r0, #0x124
        bl 0x804b18c
        cbz r0, no_row
        ldr r1, =0x200019e8
        ldr r1, [r1]
        mov r6, r0
        str r1, [r6]
        movs r1, #0
        str.w r1, [r6,#0x118]
        str.w r1, [r6,#0x11c]
        strb.w r5, [r6,#0x115]
        mov r1, r5
        cmp r5, #5
        bne first_group
        ldr r0, =0x1000ffb8
        ldrb r1, [r0]
        cmp r1, #5
        it lo
        movlo r1, #5
        cmp r1, #15
        it hi
        movhi r1, #5
        strb r1, [r0]
    first_group:
        mov r0, r6
        bl bind_group
        pop {r0-r3,r5,lr}
        @ Reuse stock row index four for all private control pointers.
        @ Pass each private slot's vertical position to the row constructor.
        movs r4, #4
        movs r1, #0x45
        mov.w r0, #0x13c
        strd r0, r1, [sp]
        movs r2, #2
        str r2, [sp,#8]
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        ldrb.w r3, [r6,#0x115]
        cmp r0, #1
        it ne
        addne r3, #1
        rsb r0, r3, r3, lsl #3
        add.w r3, r0, r3, lsl #6
        movs r1, #0
        b.w 0x8025192

    bind_group:
        strb.w r1, [r0,#0x114]
        mov r3, r1
        cmp r3, #3
        bne extra_state
        ldr r1, =0x20000afe
        ldr r2, =0x20000b09
        b row_state
    extra_state:
        ldr r1, =0x1000ffa0
        subs r2, r3, #4
        add.w r1, r1, r2, lsl #1
        adds r2, r1, #1
    row_state:
        strd r1, r2, [r0,#0x10c]
        bx lr
    no_row:
        pop {r0-r3,r5,lr}
    finish_rows:
        ldr r6, =0x200019e8
        b.w 0x8024fd0

    finish_row:
        push {r4-r6,lr}
        mov r4, r6
        ldr r5, [r4, #0x14]
        adr.w r1, d_event
        adds r1, #1
        mov r0, r5
        movs r2, #0
        mov r3, r4
        bl 0x804b6f0
        mov r0, r5
        bl SENDER_EDIT_OUTLINE
        @ Use the native D/E/F palette entries for the three private row
        @ slots, independently of the constructor index and focus outline.
        ldrb.w r2, [r4,#0x115]
        ldr r1, =0x20000d88
        ldrh.w r1, [r1,r2,lsl #1]
        ldr r0, [r4,#0x54]
        movs r2, #0
        bl 0x804fdc8
        mov r0, r5
        ldr r1, [r4,#0x24]
        bl SENDER_BADGE_TARGET
        str.w r0, [r4,#0x120]
        ldrb.w r2, [r4,#0x115]
        cmp r2, #5
        ite eq
        moveq r2, #0
        movne r2, #4
        bl attach_event
        ldrb.w r1, [r4,#0x115]
        cmp r1, #5
        bne show_group_name
        @ Keep the native group font's size and add only missing glyphs.
        ldr r0, [r4,#0x44]
        ldr r1, =SENDER_GROUP_FONT
        movs r2, #0
        bl 0x804ff04
    show_group_name:
        bl render_group_name
        @ The invisible touch slider spans x=50 through 317, under both
        @ 48-pixel buttons. Map the range to the free space between them
        @ (x=96 through 268) using the native slider's main-part padding.
        ldr r0, [r4, #0xd4]
        movs r1, #46
        movs r2, #0
        bl 0x804feba
        ldr r0, [r4, #0xd4]
        movs r1, #50
        movs r2, #0
        bl 0x804fec4
        ldr r0, [r4, #0xd4]
        adr.w r1, d_event
        adds r1, #1
        movs r2, #0x1c
        mov r3, r4
        bl 0x804b6f0
        ldr r0, [r4, #0xd4]
        bl attach_click
        ldr r0, [r4, #0xe4]
        bl attach_click
        ldr r0, [r4, #0x104]
        bl attach_click

        bl normalize_mode
        bl d_count
        mov r0, r4
        bl render
        ldrb.w r0, [r4,#0x115]
        cmp r0, #5
        bne register_row_focus
        bl build_group_strip
    register_row_focus:
        ldr r6, =0x200019e8
        ldr r0, [r6, #16]
        bl 0x804cd88
        cbz r0, init_done
        mov r1, r5
        bl 0x8048330
    init_done:
        ldrb.w r0, [r4,#0x115]
        pop {r4-r6,lr}
        cmp r0, #5
        beq finish_rows
        push {r0-r3,r5,lr}
        adds r5, r0, #1
        b allocate_row

    normalize_mode:
        ldrd r1, r0, [r4,#0x10c]
        ldrb r1, [r1]
        ldrb r2, [r0]
        cmp r2, #100
        bhi init_default_power
        cbnz r1, init_valid_power
        ldrb.w r3, [r4,#0x114]
        cmp r3, #3
        beq init_off
    init_default_power:
        movs r2, #70
        strb r2, [r0]
        b init_off
    init_valid_power:
        cmp r1, #1
        beq init_mode
        @ Turn old TTL and invalid states off, keeping any stored manual power.
    init_off:
        movs r1, #2
    init_mode:
        b store_mode

    render_group_name:
        push {r4,lr}
        sub sp, #8
        ldr r0, [r4,#0x44]
        ldrb.w r2, [r4,#0x114]
        cmp r2, #5
        ite ls
        addls r2, #65
        addhi r2, #42
        adr.w r1, group_format
        bl 0x804ac0a
        @ Restore the stock label alignment after changing its width.
        mvn r0, #2
        str r0, [sp]
        ldr r0, [r4,#0x44]
        ldr r1, [r4,#0x24]
        movs r2, #9
        movs r3, #0
        bl 0x804b8e6
        add sp, #8
        pop {r4,pc}

    build_group_strip:
        push.w {r4-r8,lr}
        sub sp, #16
        movw r0, #316
        movs r1, #32
        strd r0, r1, [sp]
        movs r0, #1
        str r0, [sp,#8]
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #1
        ite eq
        movweq r3, #426
        movwne r3, #497
        movs r1, #0
        movs r2, #2
        ldr r0, [r4]
        bl 0x805712c
        mov r5, r0
        str.w r5, [r4,#0x11c]
        movs r1, #0x12
        bl 0x804c0be
        mov r0, r5
        movw r1, #0x18c3
        movs r2, #0
        bl 0x804fdc8
        movs r6, #0
    build_group_chip:
        mov r0, r5
        bl 0x8049e04
        mov r7, r0
        movs r1, #0x14
        bl 0x804c0be
        mov r0, r7
        movs r1, #2
        bl 0x804b792
        mov r0, r7
        ldr r1, =SENDER_GROUP_FONT
        movs r2, #0
        bl 0x804ff04
        mov r0, r7
        movs r1, #2
        movs r2, #0
        bl 0x804fee2
        mov r0, r7
        movs r1, #28
        movs r2, #26
        bl 0x804fae0
        rsb r1, r6, r6, lsl #3
        lsls r1, r1, #2
        adds r1, #4
        mov r0, r7
        movs r2, #3
        bl 0x804fa1a
        mov r0, r7
        cmp r6, #0
        ite eq
        moveq r2, #70
        addne r2, r6, #47
        adr.w r1, group_format
        bl 0x804ac0a
        mov r0, r7
        adr.w r1, group_chip_event
        adds r1, #1
        movs r2, #4
        mov r3, r4
        bl 0x804b6f0
        adds r0, r6, #5
        ldrb.w r1, [r4,#0x114]
        cmp r0, r1
        ite eq
        movweq r1, #0xfce1
        movwne r1, #0xffff
        mov r0, r7
        movs r2, #0
        bl 0x804feec
        adds r6, #1
        cmp r6, #11
        blo build_group_chip
        add sp, #16
        pop.w {r4-r8,pc}

    group_chip_event:
        push {r4-r6,lr}
        ldr r4, [r0,#12]
        ldr r6, [r0,#4]
        ldr r0, =0x20000bde
        ldrb r0, [r0]
        cbnz r0, group_chip_done
        movs r5, #5
    find_group_chip:
        subs r1, r5, #5
        ldr r0, [r4,#0x11c]
        bl 0x804cbc0
        cmp r0, r6
        beq group_chip_selected
        adds r5, #1
        cmp r5, #16
        blo find_group_chip
    group_chip_done:
        pop {r4-r6,pc}
    group_chip_selected:
        mov r1, r5
        bl choose_display_group
        ldr r5, [r4,#0x14]
        bl select_d
        bl browse_power_row
        b group_chip_done

    browse_power_row:
        push {r4,lr}
        mov r0, r5
        bl 0x804cd88
        cbz r0, browse_power_done
        movs r1, #0
        bl 0x80486f4
    browse_power_done:
        pop {r4,pc}

    choose_display_group:
        push {r4-r6,lr}
        mov r6, r1
        ldrb.w r5, [r4,#0x114]
        cmp r5, r6
        beq group_choice_done
        ldr r0, =0x1000ffb8
        strb r6, [r0]
        mov r0, r4
        mov r1, r6
        bl bind_group
        bl normalize_mode
        bl render_group_name
        mov r0, r4
        bl render
        ldr r0, [r4,#0x11c]
        cbz r0, group_choice_done
        subs r1, r5, #5
        bl 0x804cbc0
        movw r1, #0xffff
        movs r2, #0
        bl 0x804feec
        ldr r0, [r4,#0x11c]
        subs r1, r6, #5
        bl 0x804cbc0
        movw r1, #0xfce1
        movs r2, #0
        bl 0x804feec
    group_choice_done:
        pop {r4-r6,pc}

    attach_click:
        movs r2, #4
    attach_event:
        adr.w r1, d_event
        adds r1, #1
        mov r3, r4
        b.w 0x804b6f0

    d_count:
        ldrb.w r0, [r4,#0x114]
        cmp r0, #3
        it ne
        bxne lr
        ldr r0, =0x200000cf
        ldrb r1, [r0]
        cmp r1, #3
        itt eq
        moveq r1, #4
        strbeq r1, [r0]
        ldr r0, =0x1000ffdb
        ldrb r1, [r0]
        orr r1, r1, #0x80
        strb r1, [r0]
        bx lr

    find_table:
        push {r4,lr}
        mov r1, r0
        ldr r0, =0x200019e8
        ldr r0, [r0]
        cbz r0, absent
        bl 0x804cbc0
        cbz r0, absent
        ldr r0, [r0,#8]
        cbz r0, absent
        ldr r0, [r0,#12]
        cbz r0, absent
        ldr r2, [r0]
        adr.w r1, d_event
        adds r1, #1
        cmp r1, r2
        bne absent
        ldr r0, [r0,#4]
        pop {r4,pc}
    absent:
        movs r0, #0
        pop {r4,pc}

    add_to_stock_focus:
        bl add_focus
        b.w 0x803e1b0
    add_focus:
        push {r4-r6,lr}
        movs r4, #4
    add_focus_next:
        mov r0, r4
        bl find_table
        cbz r0, focus_done
        ldr r1, [r0, #0x14]
        ldr r0, =0x20001058
        ldr r0, [r0]
        bl 0x8048330
        adds r4, #1
        cmp r4, #7
        blo add_focus_next
    focus_done:
        pop {r4-r6,pc}

    refresh_screen:
        push {r4,lr}
        bl 0x8024fd0
        movs r4, #4
    refresh_next:
        mov r0, r4
        bl find_table
        cbz r0, refresh_done
        bl render
        adds r4, #1
        cmp r4, #7
        blo refresh_next
    refresh_done:
        pop {r4,pc}

    after_screen_load:
        push {r4-r6,lr}
        mov r4, r0
        ldr r5, =0x1000ffbc
        ldr r6, [r5]
        cmp r4, r6
        bne finish_screen_load
        cbz r6, finish_screen_load
        movs r0, #0
        str r0, [r5]
        ldr r0, =0x20000bdc
        ldr r1, [r0,#0x78]
        cmp r1, r4
        bne finish_screen_load
        ldrb r0, [r0,#7]
        cmp r0, #1
        bne finish_screen_load
        bl append_loaded_rows
        bl 0x803e128
    finish_screen_load:
        mov r0, r4
        pop.w {r4-r6,lr}
        b.w 0x804e398

    leave_sender:
        @ Release the selector before the next screen allocates its focus
        @ list. LVGL keeps the outgoing group's power rows for the animation.
        push {r4,lr}
        bl 0x80485bc
        ldr r0, =0x20000be4
        ldrb r0, [r0]
        cmp r0, #1
        bne leave_sender_done
        ldr r0, =0x200019e8
        ldr r0, [r0]
        cbz r0, leave_sender_done
        bl 0x804e4b4
        cbz r0, leave_sender_done
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #1
        ite eq
        moveq r0, #5
        movne r0, #6
        bl find_table
        cbz r0, leave_sender_done
        ldrb.w r1, [r0,#0x115]
        cmp r1, #5
        bne leave_sender_done
        ldr.w r1, [r0,#0x11c]
        cbz r1, leave_sender_done
        movs r2, #0
        str.w r2, [r0,#0x11c]
        mov r0, r1
        bl 0x804c1f8
    leave_sender_done:
        pop {r4,pc}

    append_loaded_rows:
        @ Supply the stock Gr builder's saved registers, local arguments
        @ and continuation while keeping the native four rows intact.
        push.w {r4-r11,lr}
        sub sp, #12
        ldr r6, =0x200019e8
        ldr r8, =0x20000d74
        ldr sl, =0x00383838
        ldr fp, =0x20000bdc
        ldr lr, =0x802535f
        push {r0-r3,r5,lr}
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #1
        ite eq
        moveq r5, #4
        movne r5, #3
        b allocate_row

    render:
        push {r4-r6,lr}
        sub sp, #24
        mov r4, r0
        ldr r0, [r4,#0x10c]
        ldrb r5, [r0]
        ldr r0, [r4,#0x110]
        ldrb r0, [r0]
        cmp r5, #1
        it ne
        movne r0, #255
        str r0, [sp,#16]
        add r0, sp, #16
        str r0, [sp,#12]
        ldrd r1, r2, [r4,#0xd4]
        strd r1, r2, [sp]
        ldr r0, [r4,#0xdc]
        str r0, [sp,#8]
        add.w r0, r4, #0xc4
        ldm r0, {r0,r1,r2,r3}
        bl 0x8020010
        mov r0, r4
        mov r1, r5
        bl set_d_bars
        movw r6, #0x39c7
        cmp r5, #2
        it eq
        movweq r6, #0x2945
        ldr r0, [r4,#0x24]
        mov r1, r6
        movs r2, #0
        bl 0x804fdc8
        ldr r0, [r4,#0x34]
        mov r1, r6
        movs r2, #0
        bl 0x804fdc8
        add sp, #24
        pop {r4-r6,pc}

    set_d_bars:
        push {r4-r7,lr}
        sub sp, #4
        mov r4, r0
        mov r5, r1
        cmp r5, #1
        bne off_bars
        ldr r0, [r4,#0x110]
        ldrb r0, [r0]
        rsb.w r7, r0, #100
        movs r6, #101
        ldr r0, [r4,#0xd8]
        mov r1, r6
        adds r2, r7, #1
        bl bar_value
        ldr r0, =0x20000115
        ldrb r0, [r0]
        cbz r0, tenth_bar
        movs r0, #77
        muls r7, r0, r7
        adds r7, #128
        lsrs r7, r7, #8
        movs r6, #30
        b write_slider
    tenth_bar:
        movs r6, #100
        b write_slider
    off_bars:
        movs r6, #100
        movs r7, #0
        ldr r0, [r4,#0xd8]
        mov r1, r6
        mov r2, r7
        bl bar_value
    write_slider:
        ldr r0, [r4,#0xd4]
        mov r1, r6
        mov r2, r7
        bl bar_value
        add sp, #4
        pop {r4-r7,pc}
    bar_value:
        push {r4,r5,r6,lr}
        mov r4, r0
        mov r5, r2
        mov r2, r1
        movs r1, #0
        bl 0x804193c
        mov r0, r4
        mov r1, r5
        movs r2, #0
        pop.w {r4-r6,lr}
        b.w 0x80419d8

    d_event:
        push.w {r4-r8,lr}
        mov r8, r0
        ldr r4, [r0,#12]
        bl 0x8047854
        mov r6, r0
        mov r0, r8
        bl 0x804785c
        ldr r5, [r4,#0x14]
        cmp r0, r5
        bne child_click
        cmp r6, #0x21
        beq delete
        cmp r6, #14
        beq focused
        cmp r6, #15
        beq defocused
        cmp r6, #4
        beq click_row
        cmp r6, #5
        beq toggle_mode
        cmp r6, #13
        bne event_done
        ldr r0, [r8,#16]
        cbz r0, event_done
        ldr r0, [r0]
        cmp r0, #19
        beq darker
        cmp r0, #20
        beq brighter_power
        cmp r0, #10
        beq click_row
        b event_done
    delete:
        mov r0, r5
        bl 0x804860c
        ldr r0, [r4,#0x11c]
        cbz r0, delete_table
        bl 0x804e4b4
        cbz r0, delete_table
        ldr r0, [r4,#0x11c]
        bl 0x804c1f8
    delete_table:
        mov r0, r4
        bl 0x804b33c
        b event_done
    focused:
        mov r0, r5
        movs r1, #6
        bl 0x804b806
        mov r0, r5
        movs r1, #1
        bl 0x804f7b0
        b event_done
    defocused:
        mov r0, r5
        movs r1, #6
        bl 0x804c138
        b event_done
    click_row:
        mov r0, r5
        bl 0x804cd88
        movs r7, r0
        beq event_done
        bl 0x804854c
        cmp r0, r5
        bne set_focus
        mov r0, r7
        bl 0x8048540
        eor r1, r0, #1
        mov r0, r7
        bl 0x80486f4
        b event_done
    set_focus:
        bl select_d
        b event_done
    child_click:
        cmp r6, #0x1c
        beq slide_event
        cmp r6, #5
        beq browse_group
        cmp r6, #6
        beq browse_group
        cmp r6, #4
        bne event_done
        ldr r1, [r4,#0xd4]
        cmp r0, r1
        beq confirm_power_row
        ldr r1, [r4,#0xe4]
        cmp r0, r1
        beq touch_darker
        ldr r1, [r4,#0x104]
        cmp r0, r1
        beq touch_brighter
        bl confirm_group_focus
        b toggle_mode
    confirm_power_row:
        bl confirm_group_focus
        b event_done
    confirm_group_focus:
        push {r4,lr}
        bl select_d
        mov r0, r5
        bl 0x804cd88
        cbz r0, confirm_group_done
        movs r1, #1
        bl 0x80486f4
    confirm_group_done:
        pop {r4,pc}
    browse_group:
        ldr r1, [r4,#0x120]
        cmp r0, r1
        bne event_done
        ldrb.w r1, [r4,#0x115]
        cmp r1, #5
        bne event_done
        ldr r2, =0x20000bde
        ldrb r2, [r2]
        cmp r2, #0
        bne event_done
        bl 0x80533fc
        cmp r6, #5
        beq browse_advance
        ldr r1, [r4,#0x118]
        subs r1, r0, r1
        cmp.w r1, #300
        blo event_done
    browse_advance:
        str.w r0, [r4,#0x118]
        ldrb.w r1, [r4,#0x114]
        adds r1, #1
        cmp r1, #15
        it hi
        movhi r1, #5
        bl choose_display_group
        bl browse_power_row
        b event_done
    touch_darker:
        bl select_d
    darker:
        movs r1, #1
        b adjust
    touch_brighter:
        bl select_d
    brighter_power:
        movs r1, #0
    adjust:
        mov r0, r4
        bl power_change
        b event_done
    slide_event:
        ldr r1, [r4,#0xd4]
        cmp r0, r1
        bne.w event_done
        bl 0x8041918
        mov r6, r0
        ldr r0, [r4,#0x10c]
        ldrb r0, [r0]
        cmp r0, #1
        bne event_done
        ldr r0, =0x20000115
        ldrb r0, [r0]
        cbz r0, slide_tenth
        cmp r6, #30
        it hi
        movhi r6, #30
        adr.w r0, slide_depths
        ldrb r6, [r0,r6]
    slide_tenth:
        cmp r6, #100
        it hi
        movhi r6, #100
        rsb.w r6, r6, #100
        ldr r0, [r4,#0x110]
        ldrb r1, [r0]
        cmp r1, r6
        beq event_done
        strb r6, [r0]
        bl select_d
        mov r0, r4
        bl render
        mov r2, r6
        bl send_group_power
        b event_done
    toggle_mode:
        mov r0, r4
        bl mode_change
    event_done:
        pop.w {r4-r8,pc}

    select_d:
        push {r4,lr}
        mov r0, r5
        bl 0x804cd88
        movs r4, r0
        beq select_done
        bl 0x804854c
        cmp r0, r5
        beq select_done
        mov r0, r4
        movs r1, #0
        bl 0x80483ec
        ldr r0, =0x20000b1a
        movs r1, #0
        strb r1, [r0]
        mov r0, r5
        bl 0x804842c
    select_done:
        pop {r4,pc}

    power_change:
        push {r4-r6,lr}
        mov r4, r0
        mov r0, r1
        ldr r1, [r4,#0x10c]
        ldrb r1, [r1]
        cmp r1, #1
        bne adjusted
        ldr r5, [r4,#0x110]
        ldr r2, =0x20000115
        ldrb r1, [r5]
        ldrb r2, [r2]
        cmp r2, #0
        ite eq
        moveq r2, #1
        movne r2, #3
        bl 0x802e504
        strb r0, [r5]
        bl d_count
        mov r0, r4
        bl render
        ldrb r2, [r5]
        bl send_group_power
    adjusted:
        pop {r4-r6,pc}

    mode_change:
        push {r4-r6,lr}
        mov r4, r0
        ldr r0, [r4,#0x10c]
        ldrb r5, [r0]
        cmp r5, #1
        ite eq
        moveq r5, #2
        movne r5, #1
        mov r1, r5
        bl store_mode
        bl d_count
        mov r0, r4
        bl render
        ldrb.w r0, [r4,#0x114]
        movs r1, #0xb1
        movs r2, #1
        bl send_group
        movs r0, #200
        bl 0x8036c28
        ldr r0, [r4,#0x110]
        cmp r5, #1
        ite eq
        ldrbeq r2, [r0]
        movne r2, #255
        bl send_group_power
        pop {r4-r6,pc}

    store_mode:
        ldr r0, [r4,#0x10c]
        strb r1, [r0]
        ldrb.w r0, [r4,#0x114]
        cmp r0, #3
        it ne
        bxne lr
        cmp r1, #1
        ite eq
        moveq r2, #1
        movne r2, #0
        ldr r0, =0x20000b40
        strb r2, [r0]
        ldr r0, =0x200009fa
        ldrb r1, [r0]
        cbz r2, disable_d
        orr r1, r1, #16
        b save_mask
    disable_d:
        bic r1, r1, #16
    save_mask:
        strb r1, [r0]
        bx lr

    send_group_power:
        ldrb.w r0, [r4,#0x114]
        movs r1, #0xbc
    send_group:
        @ A-F use wire 0x0a-0x0f. Logical ordinals 6-15 use wire 0x00-0x09.
        cmp r0, #5
        it hi
        subhi r0, #16
        ldr r3, =0x200000c9
        ldrb r3, [r3]
        add r0, r3
        b.w 0x8022dbc

    sync_extra:
        @ The original group-count loop ends before E/F and the numeric
        @ groups. Sync the private entries separately after the stock loop.
        ldr r0, =0x20000be3
        ldrb r0, [r0]
        cmp r0, #1
        bne sync_done
        ldr r0, =0x20000af9
        ldrb r0, [r0]
        and r0, r0, #3
        cmp r0, #2
        beq sync_done
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #1
        blo sync_done
        cmp r0, #7
        bhi sync_done
        cmp r0, #6
        beq sync_done
        ldr r0, =0x200000c9
        ldrb r0, [r0]
        cmp r0, #1
        bne sync_done
        movs r4, #4
        ldr r5, =0x1000ffa0
    sync_next:
        movs r0, #200
        bl 0x8036c28
        mov r0, r4
        movs r1, #0xb1
        movs r2, #1
        bl send_group
        movs r0, #200
        bl 0x8036c28
        movs r2, #255
        ldrb r0, [r5]
        cmp r0, #1
        bne sync_power
        ldrb r0, [r5,#1]
        cmp r0, #100
        it ls
        movls r2, r0
    sync_power:
        mov r0, r4
        movs r1, #0xbc
        bl send_group
        adds r5, #2
        adds r4, #1
        cmp r4, #16
        blo sync_next
    sync_done:
        pop.w {r4-r8,sb,sl,lr}
        b.w 0x8019058

    .align 2
    group_format:
        .asciz "%c"
    .align 2
    slide_depths:
        .byte 0,3,7,10,13,17,20,23,27,30,33,37,40,43,47,50
        .byte 53,57,60,63,67,70,73,77,80,83,87,90,93,97,100
    .align 2
    """
    source = (source.replace("SENDER_GROUP_FONT", f"{group_font:#x}")
              .replace("SENDER_BADGE_TARGET", img.addr(badge_target))
              .replace("SENDER_EDIT_OUTLINE", img.addr(edit_outline)))
    # Assemble a small branch table to recover the internal entry points.
    entries = ("start_row", "add_to_stock_focus", "refresh_screen", "sync_extra", "after_screen_load", "leave_sender")
    table = "".join(f"b.w {entry}\n" for entry in entries)
    at = img.inject(table + source, "Build extra groups with the stock Gr row constructor")

    def hook_call(offset, dest, target, note):
        assert img.instruction(offset).op_str == f"#{img.addr(target)}"
        img.change(offset, img.assemble(offset, f"bl {img.addr(dest)}"), note)

    hook_call(0x1935A, at, 0x18FD0, "Append sender groups after the original Gr rows")
    hook_call(0x195F8, at + 8, 0x18FD0, "Refresh extended sender groups with the Gr panel")
    hook_call(0x2164C, at + 20, 0x3C5BC, "Release the outgoing Gr selector before constructing the next screen")
    assert img.instruction(0xd054).mnemonic.startswith("pop")
    img.jump(0xd054, at + 12, "Sync extra groups without increasing stock sender array bounds")
    assert img.instruction(0x4df3a).op_str == "#0x804e398"
    img.jump(0x4df3a, at + 16, "Append the extra sender rows after the old screen is deleted")
    # Use the existing two-byte gap before the alternate Multi handler by
    # replacing the branch and preceding conditional branch as a pair.
    assert img.instruction(0x32172).mnemonic == "blo"
    assert img.instruction(0x32174).op_str == "#0x803e1b0"
    trampoline = img.inject(f"""
        bhs append_d
        b.w 0x803e160
    append_d:
        b.w {img.addr(at + 4)}
    """, "Register the extended rows after the stock Gr focus loop")
    img.jump(0x32172, trampoline, "Append the extended groups to the stock focus order")
    # At the continuation, the function restores the saved caller LR.
    assert img.instruction(0x321B6).mnemonic.startswith("pop")
    patch_group_touch(img, badge_target, edit_outline)


def build():
    original_image = stock.Image

    class It32Image(original_image):
        def assemble(self, at, source):
            fixups = []

            def mark(match):
                placeholder = bytes((0x5a, 0xa6, len(fixups), 0xce))
                fixups.append((placeholder, match.group(1), int(match.group(2), 16)))
                return ".byte " + ",".join(hex(x) for x in placeholder)

            code = re.sub(r"(?m)^\s*(bl|b\.w)\s+(0x[0-9a-f]+)\s*$", mark, source)
            data = bytearray(super().assemble(at, code))
            for placeholder, opcode, destination in fixups:
                assert data.count(placeholder) == 1
                offset = data.index(placeholder)
                branch = super().assemble(at + offset, f"{opcode} {destination:#x}")
                assert len(branch) == 4
                ins = next(stock.DIS.disasm(branch, self.base + at + offset))
                assert int(ins.op_str[1:],16) == destination
                data[offset:offset+4] = branch
            return bytes(data)

        def imm(self, old, new, offsets, desc):
            offsets = [p for p in offsets if p not in (0x18d70,0x18d82,0x17b62,0x17b66)]
            target = {90:100,91:101}.get(new,new)
            return super().imm(old,target,offsets,desc)

    stock.Image = It32Image
    stock.new_power_step = install_power_step
    stock.install_nikon_d_group = install_native_d
    stock.lower_table = lower_table_it32
    stock.change_stride = stride_it32
    image = stock.build_it32()
    image.imm(70, 90, [0x13d86, 0x13de8, 0x13dfc, 0x13e5e], "Periodic manual power validation")
    image.imm(70, 90, [0x15208, 0x15210], "Manual radio receiver power display")
    image.imm(70, 90, [0x17f02, 0x17f06], "Restore saved local manual power")
    patch_bars(image)
    patch_display(image)
    patch_sender_d_link(image)
    patch_receiver_e(image)
    digest_offset = 0xe1000
    image.change(digest_offset, hashlib.md5(image.data[:digest_offset]).digest(), "G3 trailer MD5")
    assert len(image.data) == len(image.original)
    assert image.data[:0x260] == image.original[:0x260]
    assert image.data[0xe1010:] == image.original[0xe1010:]
    return image


if __name__ == "__main__":
    result = build()
    output = Path(__file__).resolve().parent
    (output / "iT32-r3.candidate.bin").write_bytes(result.data)
    (output / "iT32-r3.patches.json").write_text(json.dumps(result.changes, indent=2), encoding="utf-8")
    print(hex(result.free), hashlib.sha256(result.data).hexdigest())
