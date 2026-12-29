.syntax unified
.thumb
.text

/* The stock D0 response is complete at 0x080287f6. SP points at the
 * 23 payload bytes, then the checksum seed. Select the first pair's
 * interpretation exactly as the X5 S receiver does at 0x0800b7ea and
 * 0x0800b900. Other pairs always have explicit mode bytes. */
.pushsection .reclaim.drag,"ax",%progbits
.balign 4
.global sony_d0_report
.thumb_func
sony_d0_report:
    strb.w r0, [sp, #23]       /* displaced stock write, r0 = 0xd1 */
    ldr r0, =0x200000bc
    ldrb r0, [r0]
    cmp r0, #3
    bne .Lsony_done
    add r1, sp, #12
    movs r2, #5
    ldrb r0, [sp, #0]
    lsrs r0, r0, #4
    cmp r0, #1
    beq .Lsony_group
    cmp r0, #2
    beq .Lsony_group
    ldrb r0, [sp, #2]         /* single mode */
    and r0, r0, #3
    b .Lsony_mode
.Lsony_group:
    ldrb r0, [r1, #1]
.Lsony_mode:
    cmp r0, #1
    bne .Lsony_next
    ldrb r0, [r1, #2]
    cmp r0, #80
    bls .Lsony_next
    cmp r0, #100               /* reserved / OFF values pass through */
    bhi .Lsony_next
    movs r0, #80
    strb r0, [r1, #2]
.Lsony_next:
    adds r1, #2
    subs r2, #1
    bne .Lsony_group
.Lsony_done:
    bx lr                      /* stock starts summing at 0x080287fa */
    .ltorg
.popsection

/* B6 tail, after the last group parameter. r10 points at the received
 * command. Return the displaced interface type in r0 and the initial
 * prepare flag in r1. Stock tests B6[1] and RF master before setup. */
.pushsection .reclaim.journal,"ax",%progbits
.balign 2
.global sony_b6_prepare_flag
.thumb_func
sony_b6_prepare_flag:
    ldrb r0, [r0, #10]
    cmp r0, #3
    bne .Lb6_native
    ldrb.w r1, [r10, #2]
    cmp r1, #1
    bne .Lb6_native
#if SELECTIVE_RADIO_ENABLE
    /* muted_mask / active / closing own the radio during selective TEST. */
    ldr r1, =0x1000fd14
    ldr r1, [r1]
    cbnz r1, .Lb6_native
#endif
    push {r4, lr}
    bl it32_all_shoot_state
    lsrs r1, r0, #1            /* 0 unqualified, 1 off, 2 on */
    movs r0, #3
    pop {r4, pc}
.Lb6_native:
    movs r1, #0
    bx lr
    .ltorg
.popsection

.global link_card_activate_hook
.thumb_func
link_card_activate_hook:
    bl handle_native_link_card_click
    add sp, #0x14
    pop.w {r4, r5, r6, r7, r8, sb, sl, fp, pc}

.global logical_touch_hook
.thumb_func
logical_touch_hook:
    push.w {r0-r3,r12,lr}
    add r0, sp, #24
    bl logical_touch
    pop.w {r0-r3,r12,lr}
    ldrb.w r0, [sp, #0x0e]
    strb r0, [r4,#4]
    ldr r0, [r4]
    ldr r0, [r0,#0x10]
    ldr r12, =0x080496e5
    bx r12

.global native_encoder
.thumb_func
native_encoder:
    push.w {r4-r10,lr}
    ldr r12, =0x0803b675
    bx r12

.global power_limit_hook
.thumb_func
power_limit_hook:
    push {r1-r3,lr}
    mov r0, r1
    bl clamp_power
    pop {r1-r3,pc}

.global before_power_commit
.thumb_func
before_power_commit:
    push {r0-r4,lr}
    bl clamp_raw_groups_or_block
    cmp r0, #0
    pop.w {r0-r4,lr}
    bne .L_skip_power_commit
    ldr r0, =0x20000828
    movs r1, #0xfa
    ldr r12, =0x0802a1d9
    bx r12
.L_skip_power_commit:
    bx lr

.global idle_zoom_hook
.thumb_func
idle_zoom_hook:
    bl service_zoom
    ldr r12, =0x080a249d
    bx r12

.global tx_direct_observer_hook
.thumb_func
tx_direct_observer_hook:
    push {r4, r5, r6, lr}
    push.w {r0-r3, r12, lr}
    bl note_direct_tx
    pop.w {r0-r3, r12, lr}
    ldr r12, =0x08022455
    blx r12
    ldr r12, =0x08030b4f
    bx r12

.global native_bar_sync_hook
.thumb_func
native_bar_sync_hook:
    push {r0-r3, r12, lr}
    mov r0, r6
    bl sync_native_row_bar
    pop {r0-r3, r12, lr}
    ldr r12, =0x080597e3
    bx r12

.global native_slider_power_hook
.thumb_func
native_slider_power_hook:
    bl native_slider_power
    cbz r0, .L_native_slider_unchanged
    ldr r12, =0x08025b2b
    bx r12
.L_native_slider_unchanged:
    ldrb r1, [r7, #7]
    ldrb.w r0, [r8]
    strb r1, [r5, r0]
    pop.w {r3, r4, r5, r6, r7, r8, sb, sl, fp, pc}

/* Native numeric rows already draw the +/- and the bar. On Zoom, r6
 * holds the focal choice set by numeric_controls_hook before this point. */
.global numeric_bar_width_hook
.thumb_func
numeric_bar_width_hook:
    ldr r1, =0x1000fda3
    ldrb r1, [r1]
    cmp r1, #1
    beq .L_numeric_zoom_width
    bl numeric_bar_width
    mov r6, r0
    ldr pc, =0x0809defb
.L_numeric_zoom_width:
    cmp r6, #0
    beq .L_numeric_no_bar
    movs r0, #30
    muls r6, r0
    mov r0, r5
    bl zoom_bar_color
    ldr pc, =0x0809df03
.L_numeric_no_bar:
    ldr pc, =0x0809df29

.global ext_slide_scale_hook
.thumb_func
ext_slide_scale_hook:
    mov r0, r6
    bl ext_slide_scale
    mov r6, r0
    ldr r12, =0x0809e4b5
    bx r12

.global numeric_drag_scale_hook
.thumb_func
numeric_drag_scale_hook:
    mov r0, r8
    bl numeric_drag_scale
    mov r6, r0
    ldr r12, =0x0809e4b5
    bx r12

.global adaptive_press_hook
.thumb_func
adaptive_press_hook:
    push {r0-r3, r12, lr}
    mov r1, r4
    bl adaptive_drag_pressing
    cbnz r0, .L_adaptive_swallow
    pop {r0-r3, r12, lr}
    ldr r12, =0x080a1fe1
    bx r12
.L_adaptive_swallow:
    pop {r0-r3, r12, lr}
    ldr r12, =0x0803f93d
    bx r12

.global adaptive_release_hook
.thumb_func
adaptive_release_hook:
    push {r0-r3, r12, lr}
    mov r0, r4
    bl adaptive_drag_release
    pop {r0-r3, r12, lr}
    ldr r12, =0x080a2141
    bx r12

/* Group name and badge use the enabled appearance on the Zoom page.
 * This supplies the displayed mode without writing the live RF mode. */
.macro numeric_badge_entry symbol, resume
.global \symbol
.thumb_func
\symbol:
    ldr r12, =\resume
    b .L_numeric_badge_mode
.endm

numeric_badge_entry numeric_badge_background_hook, 0x0809de73
numeric_badge_entry numeric_badge_text_hook, 0x0809df4b
.L_numeric_badge_mode:
    ldr r0, =0x1000fda3
    ldrb r0, [r0]
    cmp r0, #1
    itt ne
    ldrne r0, [r4, #0x1c]
    ldrbne r0, [r0]
    bx r12

.global numeric_controls_hook
.thumb_func
numeric_controls_hook:
    ldr r0, =0x1000fda3
    ldrb r0, [r0]
    cmp r0, #1
    beq .L_numeric_zoom_controls
    ldr r0, [r4, #0x1c]
    ldrb r0, [r0]
    ldr pc, =0x0809deb1
.L_numeric_zoom_controls:
    mov r0, r4
    bl zoom_numeric_choice
    mov r6, r0
    ldr pc, =0x0809deb5

.global numeric_readout_hook
.thumb_func
numeric_readout_hook:
    ldr r0, =0x1000fda3
    ldrb r0, [r0]
    cmp r0, #1
    beq .L_numeric_zoom_value
    ldr r0, [r4, #0x1c]
    ldrb r0, [r0]
    ldr pc, =0x0809dfa1
.L_numeric_zoom_value:
    mov r0, r8
    mov r1, r5
    mov r2, r4
    mov r3, sp
    bl draw_zoom_numeric_value
    ldr pc, =0x0809e08b

.global ext_refresh_hook
.thumb_func
ext_refresh_hook:
    ldr r1, =0x1000fda3
    ldrb r1, [r1]
    cmp r1, #1
    beq .L_ext_refresh_zoom
    ldr r1, [r0, #0x28]
    cmp r1, #0
    ldr r12, =0x0809dbf7
    bx r12
.L_ext_refresh_zoom:
    b zoom_refresh_ext_rec

.global native_badge_refresh_hook
.thumb_func
native_badge_refresh_hook:
    ldr r1, =0x1000fda3
    ldrb r1, [r1]
    cmp r1, #1
    beq .L_native_badge_zoom
    push.w {r3, r4, r5, r6, r7, r8, sb, lr}
    ldr r12, =0x08024fd5
    bx r12
.L_native_badge_zoom:
    b zoom_refresh_native_rows

/* Route the native Gr painters to their Zoom owner at the first row write.
 * Preserve the native RF prelude and the layout routine's non-row footer. */
.global native_gr_progress_hook
.thumb_func
native_gr_progress_hook:
    push.w {r0-r3,r12,lr}
    bl zoom_native_widgets_active
    cmp r0, #0
    pop.w {r0-r3,r12,lr}
    bne .L_progress_zoom
    movs r6, #0
    mov sb, r0
    ldr pc, =0x08059301
.L_progress_zoom:
    pop.w {r4-r11,r12,pc}

/* Skip only the stock master-row visibility loop while Zoom owns the rows.
 * The non-row controls at 0x0802542a still follow the original code. */
.global native_gr_visibility_hook
.thumb_func
native_gr_visibility_hook:
    push {r4,lr}
    bl lv_obj_clear_flag
    bl zoom_native_widgets_active
    cbnz r0, .L_visibility_zoom
    pop {r4,pc}
.L_visibility_zoom:
    pop.w {r4,lr}
    ldr pc, =0x0802542b

.global native_gr_layout_hook
.thumb_func
native_gr_layout_hook:
    push.w {r0-r3,r12,lr}
    bl zoom_native_widgets_active
    cmp r0, #0
    pop.w {r0-r3,r12,lr}
    bne .L_layout_zoom
    mvn sb, #1
    ldr pc, =0x080254bd
.L_layout_zoom:
    bl zoom_refresh_native_rows
    ldr pc, =0x080255f9

/* The native getter normally resolves a child index first. Enter its
 * record validator directly when we already have the live child pointer. */
.global native_ext_record_from_row
.thumb_func
native_ext_record_from_row:
    push {r4, lr}
    ldr pc, =0x0809da71

/* The Zoom owner writes its value labels directly. Stock callers may go
 * through a formatter or call LVGL themselves, so check both boundaries. */
.macro reject_zoom_label_write
    push {r0-r3, r12, lr}
    bl zoom_owns_power_label
    cmp r0, #0
    pop {r0-r3, r12, lr}
    it ne
    bxne lr
.endm

.macro zoom_format_guard symbol, resume
.global \symbol
.thumb_func
\symbol:
    reject_zoom_label_write
    push.w {r3-r11,lr}
    ldr pc, =\resume
.endm

zoom_format_guard zoom_manual_label_guard, 0x08020015
zoom_format_guard zoom_ttl_label_guard, 0x080300fd

.global zoom_off_label_guard
.thumb_func
zoom_off_label_guard:
    reject_zoom_label_write
    push.w {r3-r8,sb,lr}
    ldr pc, =0x08021c2d

.global stock_label_text_guard
.thumb_func
stock_label_text_guard:
    reject_zoom_label_write
    push {r4,r5,r6,lr}
    mov r5, r1
    ldr pc, =0x0804ab91

.global stock_label_format_guard
.thumb_func
stock_label_format_guard:
    reject_zoom_label_write
    push {r0-r3}
    push {r4,r5,r6,lr}
    ldr pc, =0x0804ac0f

.global stock_label_static_guard
.thumb_func
stock_label_static_guard:
    reject_zoom_label_write
.global zoom_label_set_text
.thumb_func
zoom_label_set_text:
    push {r4,r5,r6,lr}
    mov r6, r0
    ldr pc, =0x0804ac77

.global screen_standby_tick_hook
.thumb_func
screen_standby_tick_hook:
    push {r1, r2, r3, ip, lr}
    bl screen_standby_multiplier
    pop {r1, r2, r3, ip, lr}
    cbz r0, 1f
    ldr pc, =0x0802f2a5
1:
    str.w r1, [sb]
    ldr pc, =0x0802f2c7

.global screen_standby_load_clamp
.thumb_func
screen_standby_load_clamp:
    ldrb.w r1, [r4, #0x39]
    cmp r1, #4
    it hi
    movhi r1, #1
    ldr pc, =0x0804096b

.global screen_standby_build_hook
.thumb_func
screen_standby_build_hook:
    str.w sb, [r5, #0xc4]
    push {r1-r3, ip}
    bl screen_standby_add_follow_option
    pop {r1-r3, ip}
    movs r0, #0x69
    ldr pc, =0x0805cb7d

.global screen_standby_align_hook
.thumb_func
screen_standby_align_hook:
    cmp r7, #5
    blo 1f
    bl screen_standby_align_follow
    ldr pc, =0x0805cbdf
1:
    ldr pc, =0x0805cbbf

.global screen_standby_focus_hook
.thumb_func
screen_standby_focus_hook:
    bl screen_standby_focus_and_scroll
    ldr pc, =0x0805cc3f

.global screen_standby_click_hook
.thumb_func
screen_standby_click_hook:
    mov r0, r4
    bl screen_standby_handle_tail_click
    cbnz r0, 1f
    pop {r4, r5, r6, pc}
1:
    ldr pc, =0x0802b1c9

.global screen_standby_click_finish_hook
.thumb_func
screen_standby_click_finish_hook:
    bl screen_standby_sync_unit_label
    mov r0, r6
    ldr r3, =0x08047881
    blx r3
    ldr pc, =0x0802b1cf

.global screen_standby_scroll_hook
.thumb_func
screen_standby_scroll_hook:
    mov r0, r4
    bl screen_standby_set_choice
    ldr pc, =0x0802b2bf

.global screen_standby_unit_hook
.thumb_func
screen_standby_unit_hook:
    bl screen_standby_sync_unit_label
    pop.w {r4, r5, r6, r7, r8, pc}
.global drawer_fresh_open_hook
.thumb_func
drawer_fresh_open_hook:
    push {r4,lr}
    bl drawer_fresh_open
    pop {r4,lr}
    ldr pc, =0x08015b1f

.global menu_key_hook
.thumb_func
menu_key_hook:
    push {r0-r3, r12, lr}
    bl handle_physical_menu_key
    cmp r0, #0
    pop {r0-r3, r12, lr}
    bne 1f
    ldr pc, =0x080209f9
1:
    bx lr

#if SELECTIVE_RADIO_ENABLE
.global d5_gate_hook
.thumb_func
d5_gate_hook:
    push {r0-r3, r12, lr}
    bl selective_radio_gate_trigger
    cmp r0, #0
    pop {r0-r3, r12, lr}
    beq 1f
    ldr r1, =0x08023110
    ldr r1, [r1]
    ldrb r1, [r1, #1]
    ldr pc, =0x080230fd
1:
    bx lr

.global a9_normal_filter_hook
.thumb_func
a9_normal_filter_hook:
    push {r0-r3, r12, lr}
    add r2, sp, #8
    bl selective_radio_filter_a9
    cmp r0, #0
    pop {r0-r3, r12, lr}
    beq .L_sr_drop_a9
    ldr r3, =0x08022df0
    ldr r3, [r3]
    ldrb r3, [r3, #1]
    ldr pc, =0x08022dc1

.global a9_fast_filter_hook
.thumb_func
a9_fast_filter_hook:
    push {r0-r3, r12, lr}
    add r2, sp, #8
    bl selective_radio_filter_a9
    cmp r0, #0
    pop {r0-r3, r12, lr}
    beq .L_sr_drop_a9
    ldr r3, =0x08022e30
    ldr r3, [r3]
    ldrb r3, [r3, #1]
    ldr pc, =0x08022e01

.L_sr_drop_a9:
    bx lr

.global sr_rollover_guard_hook
.thumb_func
sr_rollover_guard_hook:
    push {r0-r3, r12, lr}
    bl sr_journal_has_pending
    cmp r0, #0
    pop {r0-r3, r12, lr}
    beq 1f
    ldr r0, =0x2000081e
    ldrb r0, [r0]
    cmp r0, #24
    bcc 1f
    ldr pc, =0x0801ff49
1:
    strb r5, [r4, #4]
    ldr r0, =0x200011f8
    ldr pc, =0x0801fefd

.global sr_boot_repair_guard_hook
.thumb_func
sr_boot_repair_guard_hook:
    push {r0-r3, r12, lr}
    bl sr_journal_has_pending
    cmp r0, #0
    pop {r0-r3, r12, lr}
    beq 1f
    ldr pc, =0x08023aad
1:
    ldr lr, =0x08023aa3
    ldr pc, =0x0809fbdd

.global test_local_gate_hook
.thumb_func
test_local_gate_hook:
    push {r0-r3, r12, lr}
    bl selective_radio_gate_local_test
    cmp r0, #0
    pop {r0-r3, r12, lr}
    beq 1f
    ldr r0, =0x20000085
    ldr r1, =0x20000084
    ldr pc, =0x08018265
1:
    ldr pc, =0x080182c1

#endif /* SELECTIVE_RADIO_ENABLE */
.ltorg

/* Reuse the entire retired force-M routine. The preceding restore call
 * falls through to this first branch on both valid and absent memory. */
.pushsection .reclaim.menu,"ax",%progbits
.balign 4
    b.w menu_finish_invalidate
.thumb_func
.global menu_sender_load
menu_sender_load:
    push {r3,lr}
    bl menu_memory_matches
    pop {r3,lr}
    it eq
    moveq r1, #126          /* sender entry, native lifecycle in one dispatch */
    b.w native_screen_load
.thumb_func
menu_memory_matches:
    push {r0,r1}
    ldr r0, =0x1000ffbb
    ldrb r0, [r0]
    bic r0, r0, #2           /* exclude editing flag */
    ldr r1, =0x200000bc
    ldrb r1, [r1]
    lsls r1, #2
    adds r1, #1              /* mount plus valid bit */
    cmp r0, r1
    pop {r0,r1}
    bx lr
.ltorg
.thumb_func
.global menu_load_dispatch
menu_load_dispatch:
    mov r0, sp               /* native animation descriptor with new screen */
    cmp r5, #126
    bne 1f
    bl native_load_start
    mov r0, sp
    bl native_load_done      /* deletes outgoing screen, appends rows, restores */
    b.w native_load_return
1:  bl native_anim_start
    b.w native_schedule_old
.popsection
.text
.thumb_func
.global menu_initial_focus
menu_initial_focus:
    push {r3,lr}
    bl menu_memory_matches
    pop {r3,lr}
    beq 1f
    b.w stock_lv_group_focus_obj
1:  bx lr
.thumb_func
.global drawer_restore_first
drawer_restore_first:
    bl menu_saved_restore
    cmp r0, #0
    bne.w drawer_close_tail
    ldrb r0, [r5]
    add.w r0, r6, r0, lsl #2
    b.w drawer_stock_row
