.syntax unified
.cpu cortex-m4
.thumb

.macro block name
.section .rc9.\name,"ax",%progbits
.endm

.equ EDGE_LEFT,32
.equ EDGE_RIGHT,456

#ifndef RC9_GR_LIST
#define RC9_GR_LIST 0x200015c4
#endif
#ifndef RC9_CF5_DATA
#define RC9_CF5_DATA 0x08083390
#endif
#ifndef RC9_ZOOM_HEAD
#define RC9_ZOOM_HEAD 0x200004da
#endif
#ifndef RC9_ZOOM_ROWS
#define RC9_ZOOM_ROWS 17
#endif
#ifndef RC9_ZOOM_SIGNS
#define RC9_ZOOM_SIGNS 0x0806dea4
#endif
#ifndef RC9_ZOOM_DIGITS
#define RC9_ZOOM_DIGITS 0x08063fe0
#endif
#ifndef RC9_ZOOM_UNIT
#define RC9_ZOOM_UNIT 0x080608e0
#endif
#ifndef RC9_ZOOM_AUTO
#define RC9_ZOOM_AUTO 0x0805a28c
#endif
#ifndef RC9_ZOOM_TILE
#define RC9_ZOOM_TILE 0x20001768
#endif

block gr_edge
    b.w gr_edge_gate

.section .text.gr_edge_gate,"ax",%progbits
.thumb_func
gr_edge_gate:
    ldrh r6,[r0,#16]
    cmp r3,#0
    bmi 1f
    cmp r6,#EDGE_LEFT
    bhs gr_pass
    b 2f
1:  cmp.w r6,#EDGE_RIGHT
    blo gr_pass
2:  cmp r2,#1
    bne gr_preset
    b.w gr_slide

block gr_direction
    .inst.n 0xd51f

block guard_direction
    .inst.n 0xdb01

block link_direction
    .inst.n 0xda0b

block link_edge
    b.w link_edge_gate
    nop

.section .text.link_edge_gate,"ax",%progbits
.thumb_func
link_edge_gate:
    ldrh r0,[r6,#16]
    cmp r2,#0
    bmi 1f
    cmp r0,#EDGE_LEFT
    bhs link_pass
    b 2f
1:  cmp.w r0,#EDGE_RIGHT
    blo link_pass
2:  ldrb.w r1,[r4,#92]
    cmp r2,#0
    b.w link_slide

block link_button
    b.w link_drawer

block picker_direction
    cmp r0,#4

block picker_edge
    b.w picker_edge_gate
    nop

.section .text.picker_edge_gate,"ax",%progbits
.thumb_func
picker_edge_gate:
    ldrh.w r1,[r4,#68]
    cmp r0,#2
    bne 1f
    cmp r1,#EDGE_LEFT
    bhs picker_pass
    b 2f
1:  cmp.w r1,#EDGE_RIGHT
    blo picker_pass
2:  ldr r1,=0x200005aa
    ldrb r1,[r1]
    cmp r1,#0
    bne picker_pass
    b.w picker_slide
    .ltorg

block lamp_direction
    .inst.w 0xf30080d0

block lamp_edge
    b.w lamp_edge_gate
    nop

.section .text.lamp_edge_gate,"ax",%progbits
.thumb_func
lamp_edge_gate:
    ldr r1,[r4,#28]
    cmp.w lr,#0
    bmi 1f
    cmp r1,#EDGE_LEFT
    bhs lamp_pass
    b 2f
1:  cmp.w r1,#EDGE_RIGHT
    blo lamp_pass
2:  ldrb r2,[r4,#25]
    cmp.w lr,#-1
    b.w lamp_slide

block lamp_card
    cmp r6,#EDGE_LEFT
    blo 2f
    cmp.w r6,#EDGE_RIGHT
    bhs 2f
    movs r1,#1
    strb.w r1,[r4,#186]
    movs r6,#0
    b 3f
2:  movs r6,#255
3:  .inst.n 0xe009

block lamp_initial
    mov r0,r6
    nop

block lamp_sensitivity
    movs r0,#10

block lamp_back
    movs r1,#0

block lamp_peak_hook
    b.w lamp_peak
    nop

.section .text.lamp_peak,"ax",%progbits
.thumb_func
lamp_peak:
    ldrb r6,[r4,#25]
    cmp r6,#2
    bne lamp_motion
    ldrsh.w r6,[r4,#188]
    cmp.w r6,#512
    beq lamp_motion
    add.w r1,r6,lr
    cmp r1,#12
    it gt
    movgt.w r6,#512
    bgt 1f
    rsb.w r1,lr,#0
    cmp r6,r1
    bge lamp_motion
    mov r6,r1
1:  strh.w r6,[r4,#188]
    b.w lamp_motion

block gr_bar_hook
    bl gr_bar_highlight

.section .text.gr_bar_highlight,"ax",%progbits
.thumb_func
gr_bar_highlight:
    push {r4-r6,lr}
    mov r5,r2
    bl gr_bar_style
    ldr r6,[r4,#4]
    cbz r6,1f
    ldr r0,[r6,#4]
    ldr r1,=RC9_GR_LIST
    ldr r1,[r1]
    cbz r1,1f
    cmp r0,r1
    bne 1f
    bl group
    bl focused
    cmp r0,r6
    it eq
    movweq r0,#0xfd20
    it eq
    strheq r0,[r5,#4]
1:  pop {r4-r6,pc}
    .ltorg

block lamp_distance
    cmp.w r3,#112

block lamp_ratio
    cmp.w r3,r0,lsl #2

block step_hook
    b.w step_swipe
    nop
    nop
    nop

block step_swipe_body
.global step_swipe
.thumb_func
step_swipe:
    cmp r2,#48
    ble 1f
    cmp r1,#EDGE_LEFT
    blo step_parent
    b 2f
1:
    cmn.w r2,#48
    bge 2f
    cmp.w r1,#EDGE_RIGHT
    blo 2f
    ldrb r1,[r4,#12]
    cmp r1,#5
    bne 2f
    subw r1,r7,#0x25c
    ldrb r1,[r1]
    cmp r1,#3
    bne 2f
    strb r0,[r4,#14]
    movs r0,#1
    b.w step_park
2:  b.w step_stay

.section .text.step_park,"ax",%progbits
.thumb_func
step_park:
    movs r1,#0x7f
    pop.w {r4-r8,lr}
    movs r2,#5
    b.w park_home

block picker_park
    b.w park_picker

.section .text.park_picker,"ax",%progbits
.thumb_func
park_picker:
    movs r2,#4
    b.w park_home

block lamp_park
    b.w park_lamp

.section .text.park_lamp,"ax",%progbits
.thumb_func
park_lamp:
    movs r2,#6
    b.w park_home

block restore_kind
    subs r2,#2
    cmp r2,#4
    bls 1f
    ldrh r2,[r0,#16]
    cmp r2,#32
    bhs 2f
1:  movs r1,#2
    .inst.n 0xe700
2:  movs r1,#0
    .inst.n 0xe68f

block restore_hook
    b.w restore_router

.section .text.restore_router,"ax",%progbits
.thumb_func
restore_router:
    cmp r7,#4
    bhs 1f
    movs r0,#5
    movs r1,#0
    b.w restore_continue
1:  mov r0,r4
    pop.w {r3-r7,lr}
    b.w restore_extra

block picker_back
    b.w picker_clear

.section .text.picker_clear,"ax",%progbits
.thumb_func
picker_clear:
    movs r0,#0
    strb.w r0,[r4,#0x49]
    movs r0,#2
    str r0,[r4,#0x2c]
    b.w picker_back_continue

block key_hook
    b.w key_parent

.section .text.key_parent,"ax",%progbits
.thumb_func
key_parent:
    bl hardware_back
    cbnz r0,1f
    ldr r2,=0x200005af
    ldrb r0,[r2]
    b.w key_continue
1:  b.w key_done

block zoom_dispatch_hook
    b.w zoom_dispatch

block zoom_entry
    b.w zoom_enter

block cf5_run
    b.w cf5_decode_run

.section .text.cf5_decode_run,"ax",%progbits
.thumb_func
cf5_decode_run:
    ldr r4,=RC9_CF5_DATA
    subs r4,r6,r4
    cmp.w r4,#1600
    bhs 3f
    ldrb r4,[r6],#1
    and r7,r4,#63
    lsrs r4,#6
    beq 1f
    movs r3,#255
    cmp r4,#1
    bne 2f
    mov r1,r3
    mov r2,r3
    ldrb r3,[r6],#1
    b.w cf5_pixels
1:  movs r1,#0
    movs r2,#0
    movs r3,#0
    b.w cf5_pixels
2:  ldrb r1,[r6],#1
    ldrb r2,[r6],#1
    cmp r4,#3
    it eq
    ldrbeq r3,[r6],#1
    b.w cf5_pixels
3:  ldm r6!,{r1}
    uxtb r7,r1
    lsrs r1,r1,#8
    lsrs r2,r1,#8
    lsrs r3,r2,#8
    b.w cf5_pixels
    .ltorg

.section .text.zoom_change,"ax",%progbits
.global zoom_change,zoom_step
.thumb_func
zoom_step:
    movs r2,#1
    b .Lzoom_set
.thumb_func
zoom_change:
    movs r2,#0
.Lzoom_set:
    push {r4,r5,r6,lr}
    mov r4,r0
    mov r5,r1
    mov r6,r2
    bl zoom_stop
    cbz r6,.Lzoom_bound
    adds r5,r5,r0
.Lzoom_bound:
#ifdef RC9_ZOOM_NO_HEAD
    movs r1,#9
#else
    cmp r4,#0
    ite eq
    moveq r1,#6
    movne r1,#9
#endif
    usat r5,#4,r5
    cmp r5,r1
    it gt
    movgt r5,r1
    cmp r5,r0
    beq .Lzoom_unchanged
#ifdef RC9_ZOOM_NO_HEAD
    mov r0,r4
#else
    subs r0,r4,#1
    bmi .Lzoom_head
#endif
    mov r1,r5
    bl set_zoom
#ifndef RC9_ZOOM_NO_HEAD
    b .Lzoom_redraw
.Lzoom_head:
    ldr r0,=RC9_ZOOM_HEAD
    cmp r5,#0
    ite eq
    ldrbeq r5,[r0,#2]
    addne r5,#17
    strb r5,[r0]
#endif
.Lzoom_redraw:
    ldr r0,=RC9_GR_LIST
    ldr r0,[r0]
    bl invalidate
.Lzoom_unchanged:
    pop {r4,r5,r6,pc}
    .ltorg

.section .text.zoom_stop,"ax",%progbits
.global zoom_stop
.thumb_func
zoom_stop:
#ifdef RC9_ZOOM_NO_HEAD
    push {r4,lr}
#else
    cbz r0,.Lhead_stop
    push {r4,lr}
    subs r0,#1
#endif
    bl get_zoom
    cmp r0,#9
    it hi
    movhi r0,#0
    pop {r4,pc}
#ifndef RC9_ZOOM_NO_HEAD
.Lhead_stop:
    ldr r0,=RC9_ZOOM_HEAD
    ldrb r0,[r0]
    subs r0,#17
    cmp r0,#6
    it hi
    movhi r0,#0
    bx lr
#endif
    .ltorg

.section .text.hardware_back,"ax",%progbits
.global hardware_back
.thumb_func
hardware_back:
    ldr r1,=0x200005aa
    ldrb r2,[r1,#5]
    cmp r2,#1
    beq .Lback_busy
    subs r0,r2,#5
    cmp r0,#1
    bhi .Lback_unhandled
.Lback_busy:
    ldrb r0,[r1]
    cbnz r0,.Lback_handled
    cmp r2,#5
    beq.w drawer_back
    cmp r2,#6
    beq .Lback_step
    ldr r1,=0x20000610
    ldr r1,[r1]
    cbz r1,.Lback_unhandled
    ldr r1,[r1,#16]
    lsrs r1,#25
    cmp r1,#45
    bne .Lback_unhandled
    push {r4,lr}
    bl zoom_leave
    b .Lback_done
.Lback_step:
    push {r4,lr}
    bl step_state
    cbz r0,.Lback_done
    ldrb r0,[r0,#12]
    movs r1,#6
    bl navigate
.Lback_done:
    movs r0,#1
    pop {r4,pc}
.Lback_unhandled:
    movs r0,#0
    bx lr
.Lback_handled:
    movs r0,#1
    bx lr
    .ltorg

.section .text.zoom_encoder,"ax",%progbits
.global zoom_encoder
.thumb_func
zoom_encoder:
    push {r0,r1,r2,r4,r5,lr}
    mov r4,r3
    cmp r1,#4
    bne .Lencoder_row
    ldr r3,=RC9_ZOOM_TILE
    ldr r3,[r3]
    cmp r0,r3
    bne .Lencoder_row
    bl zoom_leave
    b .Lencoder_done
.Lencoder_row:
    bl zoom_list_row
    cbz r0,.Lencoder_native
    ldr r1,[sp,#4]
    ldr r3,[r4,#16]
    cmp r1,#4
    bne .Lencoder_key
    eor r3,r3,#0x40000
    str r3,[r4,#16]
    ubfx r4,r3,#18,#1
    bl group
    mov r1,r4
    bl editing
    ldr r0,=RC9_GR_LIST
    ldr r0,[r0]
    bl invalidate
    b .Lencoder_done
.Lencoder_key:
    cmp r1,#13
    bne .Lencoder_done
    lsls r3,r3,#13
    bpl .Lencoder_done
    ldr r2,[sp,#8]
    cbz r2,.Lencoder_done
    ldr r5,[r2]
    subs r5,#19
    cmp r5,#1
    bhi .Lencoder_done
    bl zoom_row_index
    lsls r5,#1
    rsbs r1,r5,#1
    bl zoom_step
.Lencoder_done:
    movs r0,#1
    add sp,#12
    pop {r4,r5,pc}
.Lencoder_native:
    pop.w {r0,r1,r2,r4,r5,lr}
    b.w original_event
    .ltorg

.section .text.zoom_paint,"ax",%progbits
.global zoom_paint
.thumb_func
zoom_paint:
    ldrb r1,[r0,#8]
    cmp r1,#25
    bne .Lpaint_ignore
    ldrd r1,r2,[r0]
    cmp r1,r2
    bne .Lpaint_ignore
    push.w {r4-r10,lr}
    sub sp,#16
    ldr r4,[r0,#16]
    ldr r5,[r1,#8]
    ldr r5,[r5]
    movs r6,#0
    bl group
    bl focused
    mov r8,r0
.Lpaint_loop:
    ldr.w r0,[r5,r6,lsl #2]
    ldr r1,[r4,#8]
    ldrsh r7,[r0,#22]
    ldrsh.w r9,[r0,#26]
    ldrsh r2,[r1,#2]
    cmp r9,r2
    blt .Lpaint_next
    ldrsh r2,[r1,#6]
    cmp r7,r2
    bgt .Lpaint_done
    add r1,sp,#4
    ldrh r2,[r0,#20]
    adds r2,#46
    strh r2,[r1]
    adds r2,r7,#3
    strh r2,[r1,#2]
    ldrh r2,[r0,#24]
    subs r2,#1
    strh r2,[r1,#4]
    sub.w r9,r9,#1
    strh.w r9,[r1,#6]
    movw r2,#0x18c3
    mov r0,r4
    bl zoom_fill
    movs r0,#0
    str r0,[sp]
    adds r3,r7,#13
    lsls r3,r3,#16
    mov r10,r3
    adds r3,#79
    mov r0,r4
    ldr r1,=RC9_ZOOM_SIGNS
    movw r2,#0xe69f
    bl zoom_glyphs
    addw r3,r10,#425
    mov r0,r4
    ldr r1,=RC9_ZOOM_SIGNS
    movw r2,#0xe69e
    bl zoom_glyphs
    mov r0,r6
    bl zoom_stop
    mov r10,r0
    mov r3,r0
    mov r0,r4
    mov r1,r7
    mov r2,r6
    bl reading
    add r1,sp,#4
    movs r0,#52
    strh r0,[r1]
    sub.w r0,r9,#8
    strh r0,[r1,#2]
    movw r0,#474
    strh r0,[r1,#4]
    mov r0,r4
    movw r2,#0x2945
    bl zoom_fill
    cmp r10,#0
    beq .Lpaint_next
    movw r0,#423
    mul r0,r0,r10
#ifdef RC9_ZOOM_NO_HEAD
    movs r2,#9
#else
    cmp r6,#0
    ite eq
    moveq r2,#6
    movne r2,#9
#endif
    udiv r0,r0,r2
    adds r0,#51
    add r1,sp,#4
    strh r0,[r1,#4]
    mov r0,r4
    movw r2,#0x39e7
    ldr.w r3,[r5,r6,lsl #2]
    cmp r3,r8
    it eq
    movweq r2,#0xfd20
    bl zoom_fill
.Lpaint_next:
    adds r6,#1
    cmp r6,#RC9_ZOOM_ROWS
    blo .Lpaint_loop
.Lpaint_done:
    add sp,#16
    pop.w {r4-r10,pc}
.Lpaint_ignore:
    bx lr
    .ltorg

.section .text.zoom_fill,"ax",%progbits
.thumb_func
zoom_fill:
    push {r4,lr}
    sub sp,#56
    mov r12,r1
    mov r1,sp
    movs r3,#52
    movs r4,#0
1:  str r4,[r1,r3]
    subs r3,#4
    cmp r3,#8
    bhs 1b
    mov.w r3,#0xff000000
    strd r3,r2,[sp]
    mov r2,r12
    ldr r3,[r0,#16]
    blx r3
    add sp,#56
    pop {r4,pc}

.section .text.zoom_glyphs,"ax",%progbits
.thumb_func
zoom_glyphs:
    push {r4-r7,lr}
    sub sp,#68
    strd r3,r3,[sp]
    str r1,[sp,#8]
    mov r4,r0
    mov r5,r2
    ldr r6,[sp,#88]
    movs r0,#60
    movs r2,#0
    mov r1,sp
2:  str r2,[r1,r0]
    subs r0,#4
    cmp r0,#20
    bhs 2b
    mov.w r0,#-1
    strd r0,r0,[sp,#12]
    uxth r0,r0
    str r0,[sp,#20]
    mov.w r0,#0xff0000
    movw r1,#0x401
    strd r0,r1,[sp,#32]
    mov r3,r5
    cbz r6,3f
    ldrb r3,[r5]
    adds r5,#1
3:  mov r0,r4
    add r1,sp,#8
    mov r2,sp
    ldr r7,[r4,#32]
    blx r7
    cbz r6,4f
    ldr r0,[sp]
    adds r0,r6
    str r0,[sp]
    ldrb r3,[r5]
    adds r5,#1
    cmp r3,#0
    bne 3b
4:  add sp,#68
    pop {r4-r7,pc}

.section .text.reading,"ax",%progbits
.thumb_func
reading:
    push {r4-r6,lr}
    sub sp,#8
    mov r4,r0
    add.w r5,r1,#18
    lsls r5,#16
#ifdef RC9_ZOOM_LOCAL_TABLE
    adr r1,.Lreading_table
#else
    ldr r1,=0x08083108
#endif
    cbz r3,1f
#ifndef RC9_ZOOM_NO_HEAD
    cmp r2,#0
    it eq
    addeq r3,#1
#endif
    add.w r2,r3,r3,lsl #2
    adds r2,r1,r2
    cmp r3,#7
    ite lo
    movlo r3,#207
    movhs r3,#193
    ite lo
    movlo r6,#265
    movhs r6,#279
    adds r3,r5,r3
    movs r1,#28
    str r1,[sp]
    ldr r1,=RC9_ZOOM_DIGITS
    bl zoom_glyphs
    mov r0,r4
    adr r2,3f
    add.w r5,r5,#0xc0000
    adds r3,r5,r6
    movs r6,#28
    ldr r1,=RC9_ZOOM_UNIT
    b 2f
1:  mov r2,r1
    add.w r3,r5,#229
    movs r6,#16
    ldr r1,=RC9_ZOOM_AUTO
2:
    str r6,[sp]
    bl zoom_glyphs
    add sp,#8
    pop {r4-r6,pc}
    .align 2
3:  .asciz "MM"
#ifdef RC9_ZOOM_LOCAL_TABLE
    .align 2
.Lreading_table:
    .ascii "AUTO\0" "24\0\0\0" "28\0\0\0" "35\0\0\0" "50\0\0\0"
    .ascii "70\0\0\0" "80\0\0\0" "105\0\0" "135\0\0" "200\0\0"
#endif
    .ltorg

.section .text.zoom_touch,"ax",%progbits
.global zoom_touch
.thumb_func
zoom_touch:
    cmp r1,#1
    beq.w zoom_press
    ldr r12,[r3,#16]
    tst.w r12,#0x400000
    beq .Lzoom_handled
    cmp r1,#2
    beq .Lzoom_motion
    cmp r1,#3
    beq .Lzoom_motion
    cmp r1,#8
    bne .Lzoom_handled
.Lzoom_motion:
    push.w {r0,r4-r11,lr}
    mov r4,r2
    mov r5,r3
    mov r6,r12
    mov r7,r1
    bl zoom_list_row
    mov r8,r0
    ubfx r9,r6,#0,#9
    ubfx r3,r6,#9,#9
    ldrsh r2,[r4,#8]
    ldrsh r1,[r4,#10]
    subs r1,r1,r3
    it mi
    rsbmi r1,r1,#0
    subs.w r10,r2,r9
    mov r0,r10
    it mi
    rsbmi r0,r0,#0
    orr.w r11,r0,r1
    tst.w r6,#0x1800000
    bne .Lzoom_store
    cmp.w r11,#8
    blo .Lzoom_store
    cmp r1,r0
    itt hs
    orrhs r6,r6,#0x1000000
    bhs .Lzoom_store
    cmp r8,#0
    beq .Lzoom_store
    sub.w r0,r9,#56
    cmp.w r0,#418
    bhi .Lzoom_store
    ldrsh.w r0,[r8,#22]
    subs r3,r3,r0
    cmp r3,#21
    it ge
    orrge r6,r6,#0x800000
.Lzoom_store:
    cmp r7,#2
    ite eq
    moveq r0,r6
    movne.w r0,#0x5a000000
    str r0,[r5,#16]
    lsls r0,r6,#8
    bmi .Lzoom_drag
    cmp r7,#8
    bne .Lzoom_done
    tst.w r6,#0x1000000
    bne .Lzoom_done
    cmp.w r10,#48
    ble .Lzoom_try_tap
    cmp.w r10,r1,lsl #1
    ble .Lzoom_try_tap
    cmp r9,#EDGE_LEFT
    blo .Lzoom_back
.Lzoom_try_tap:
    cmp.w r11,#8
    bhs .Lzoom_done
    ldr r0,=RC9_ZOOM_TILE
    ldr r1,[r0]
    ldr r0,[sp]
    cmp r0,r1
    beq .Lzoom_back
    cmp r8,#0
    beq .Lzoom_done
    sub.w r0,r9,#49
    cmp r0,#96
    bls .Lzoom_decrement
    cmp.w r9,#384
    bls .Lzoom_done
    movs r5,#1
    b .Lzoom_step
.Lzoom_decrement:
    mov.w r5,#-1
.Lzoom_step:
    mov r0,r8
    bl zoom_row_index
    mov r1,r5
    bl zoom_step
    b .Lzoom_done
.Lzoom_drag:
    cmp r8,#0
    beq .Lzoom_done
    mov r0,r8
    bl zoom_row_index
    ldrsh r1,[r4,#8]
    subs r1,#52
    movs r2,#9
#ifndef RC9_ZOOM_NO_HEAD
    cmp r0,#0
    it eq
    moveq r2,#6
#endif
    muls r1,r2
    adds r1,#211
    movw r2,#422
    sdiv r1,r1,r2
    bl zoom_change
    b .Lzoom_done
.Lzoom_back:
    ldrb r0,[r4,#5]
    orr r0,r0,#2
    strb r0,[r4,#5]
    bl zoom_leave
.Lzoom_done:
    movs r0,#1
    add sp,#4
    pop.w {r4-r11,pc}
.Lzoom_handled:
    movs r0,#1
    bx lr
    .ltorg

.section .text.zoom_press,"ax",%progbits
.thumb_func
zoom_press:
    push {r4,lr}
    mov r4,r0
    ldr r12,[r3,#16]
    ldr r1,[r2,#8]
    uxth r0,r1
    lsrs r1,#16
    orr.w r0,r0,r1,lsl #9
    ldr r1,=0x5a400000
    orrs r0,r1
    str r0,[r3,#16]
    tst.w r12,#0x40000
    beq 1f
    bl group
    movs r1,#0
    bl editing
1:  mov r0,r4
    bl zoom_list_row
    cbz r0,2f
    bl focus
2:
    movs r0,#1
    pop {r4,pc}
    .ltorg

block caption_static
    bl static_text

block caption_init
    bl static_text

block preset_positive
    .inst.n 0xd5e2

block preset_action
    movs r1,#4
    .inst.n 0xe7b1

block legacy_link_only
    .inst.n 0xd13f

block preset_hook
    b.w preset_route

block drawer_ready
    b.w after_transition

block gr_capture
    movs r1,#1
    .inst.n 0xe6dd

block gr_owner
    ldr r2,[r1]
    ldr r3,1f
    cmp r2,r3
    .inst.n 0xd008
    mov r2,r1
    movs r1,#1
    .inst.n 0xe035
    .p2align 2
1:  .word 0x080bb940

block stop_release_body
.global stop_release
.thumb_func
stop_release:
    ldr r0,=0x200009ec
    ldr r0,[r0]
    cbz r0,1f
    ldrb r1,[r0,#5]
    orr r1,r1,#8
    strb r1,[r0,#5]
1:  bx lr
    .ltorg

.section .text.preset_route,"ax",%progbits
.global preset_route
.thumb_func
preset_route:
    cmp r0,#1
    beq.w preset_park
    cmp r0,#4
    bne 1f
    bl stop_release
    mov r0,r4
    pop.w {r3-r7,lr}
    b.w preset_close
1:  pop {r3-r7,pc}
