.syntax unified
.cpu cortex-m4
.thumb
/* R2 drawer card +0xf4 already owns a native button, label and group slot. */
.macro entry name
.global \name
.thumb_func
\name:
.endm

entry configure
    bl step_role
    cbnz r0, enable_step
    mov r0, r4
    movs r1, #0x26
    b.w disable_card_continue
enable_step:
    mov r0, r4
    movs r1, #128
    bl clear_state
    mov r0, r5
    movs r1, #128
    bl clear_state
    mov r0, r4
    movs r1, #2
    bl add_flag
    bl language
    cbnz r0, english
    ldr r1, =zh_font
    adr r6, zh_text
    b.w style_label_continue
english:
    ldr r1, =0x08078024
    ldr r6, =0x080abda6        /* same "Step" string as the homepage shortcut */
    b.w style_label_continue

/* Called only at the power encoder's card eligibility check, r0 = NULL.
 * Rejoin the existing drawer-open, card-valid and parent checks. */
entry wheel_bounds
    push {r4, lr}
    bl step_role
    cmp r0, #0
    pop {r4, lr}
    mov.w r0, #0
    beq.w link_bounds
    push {r4,r5,r6,lr}
    movs r5, #0
    ldr r1, =0x20000c88
    ldr r6, [r1]
    ldr.w r4, [r1,#0xcc0]
    b.w bounds_continue

entry activate
    push {r4,lr}
    bl step_role
    cmp r0,#0
    pop {r4,lr}
    beq.w link_click
    ldr r1, =0x20000db4
    ldrb r0,[r1]
    cbz r0, done
    ldr r1, =0x20000bdd
    ldrb r0,[r1]       /* scene transition */
    cbnz r0, done
    ldrb r0,[r1,#1]
    cbnz r0, done
    movs r0,#2
    b.w change_page
done:
    bx lr

.thumb_func
step_role:
    ldr r1, =0x20000be3
    ldrb r0, [r1]
    ldr r1, =0x20000828
    ldrb r1, [r1]
    cbz r0, on_camera
    cmp r0,#2
    bne no
    cmp r1,#4
    b answer
on_camera:
    cmp r1,#0
answer:
    beq yes
no:
    movs r0,#0
    bx lr
yes:
    movs r0,#1
    bx lr
.ltorg

.balign 4
zh_text: .asciz "步长"
.balign 4
/* One glyph in the OEM fmt_txt format. The existing 20px font supplies 步. */
zh_font:
    .word 0x08047a95,0x08047999
    .short 20,4
    .word 0x1fe00,zh_desc,0x080679f0,0
zh_desc:
    .word bitmap,records,cmap,0
    .short 0,0x801
    .word 0
cmap:
    .word 0x957f
    .short 1,1
    .word 0,0
    .short 0
    .byte 2,0
records:
    .space 16
    .word 0,288
    .short 18,18,0,-2
bitmap:
    .include "chang.inc"
