.syntax unified
.thumb
.cpu cortex-m4
.text

.macro entry name
.global \name
.type \name,%function
.thumb_func
\name:
.endm

// Replace inline clamps without disturbing the live OEM parser registers.
entry canon_group
    push {r0,r2,r3,lr}
    mov r0,r1
    movs r3,#0
    mov r1,r2
    movs r2,#0
    bl camera_power
    mov r1,r0
    pop {r0,r2,r3,lr}
    b.w canon_group_continue

entry canon_single
    push {r1-r3,lr}
    movs r1,#0
    movs r2,#1
    movs r3,#0
    bl camera_power
    pop {r1-r3,lr}
    b.w canon_single_continue

entry fuji_single
    push {r2,r3,r12,lr}
    ldrb r1,[r2]
    movs r2,#2
    movs r3,#0
    bl camera_power
    pop {r2,r3,r12,lr}
    b.w fuji_single_continue  // reload slot and write both representations

entry sony_single
    push {r2,r3,r12,lr}
    ldrb r1,[r2]
    movs r2,#3
    movs r3,#0
    bl camera_power
    pop {r2,r3,r12,lr}
    b.w sony_single_continue  // reload slot for the unscaled power table

entry sony_group_mode
    ldrb.w r2,[r12,r1]        // capture mode before the native store
    strb.w r4,[r12,r1]
    b.w sony_group_input

entry sony_group
    push {r1-r3,lr}
    mov r3,r2
    movs r2,#4
    bl camera_power
    pop {r1-r3,lr}
    b.w sony_group_continue

entry parsed_b0
    push {r0-r3,r12,lr}
    mov r0,r4
    bl camera_b0
    pop {r0-r3,r12,lr}
    strb r7,[r6,#0x1e]
    movs r2,#0x17
    b.w b0_continue

entry frame_dispatch
    ldrb r0,[r4]
    cmp r0,#0xc7
    b.w frame_continue

entry init_after_clear
    push {r0,r1,r2,lr}
    bl init_camera
    pop {r0,r1,r2,lr}
    subs r1,#8             // reserve the last eight bytes of the previous CCM heap
    b.w native_heap

entry finish_shutter
    // Enter by branch from the existing EXTI15 and driver provenance checks.
    bl accept_wake
    pop {r4,pc}

entry activity_registers
    // The dispatcher has live values in caller-saved registers across its OEM
    // activity call. Preserve the observable return registers without writes.
    ldr r2,=0x200009ec
    ldr r3,=0x20000120
    ldrb r1,[r2]
    cmp r1,#2
    it ne
    ldrne r1,=0x20000b73
    mov.w r0,#0
    bx lr
.ltorg

entry touch_read
    ldr r0,=0x1000fa3f
    movs r1,#0
    strb r1,[r0]
    b.w native_touch_read

entry touch_irq_finish
    ldr r0,=0x1000fa3f
    ldrb r0,[r0]
    cmp r0,#0
    beq.w touch_irq_end
    b.w touch_irq_accept

entry restore_clock
    ldrb.w r1,[r9]
    cbnz r1,restore_reset
    ldr r1,=0x1000fa64
    ldrb r1,[r1]
    cbz r1,restore_done
restore_reset:
    strh r5,[r6,#14]
    strb r5,[r6,#1]
restore_done:
    ldrb r1,[r0]
    bx lr
.ltorg

entry key_chord
    push {r1-r3,lr}
    bl accept_wake
    pop {r1-r3,lr}
    ldr r0,=0x2000009d
    ldrb r0,[r0]
    b.w key_chord_continue
.ltorg

entry canon_group_commit
    // The OEM group loop copies every mirror, including entries this B0
    // did not fill. Commit power only for the M input accepted above.
    push {r3,lr}
    ldr r3,=0x20001476
    ldrb.w r3,[r3,r0,lsl #1]
    cmp r3,#1
    bne canon_group_commit_done
    cmp r0,#3
    blo canon_group_write
    ldrb.w r3,[r5,#0x21]
    cmp r3,#1
    beq canon_group_commit_done
canon_group_write:
    strb.w r2,[r11,r0]
canon_group_commit_done:
    pop {r3,lr}
    b.w canon_group_commit_continue

entry camera_post_apply
    // The OEM refresh has a separate HSS cap. On a B0 refresh preserve M
    // table values up to 100, rather than applying that cap to saved power.
    tst.w r10,#0x10
    beq.w generic_power_limit
    ldr.w r12,[sp,#32]        // saved LR of 0x0801fca4
    push {r2,r3}
    ldr r2,=0x0801d3d5
    cmp r12,r2
    bne native_hss_cap
    cbz r1,b0_single_cap
    cmp r1,#3
    bne native_hss_cap
    ldr r2,=0x20000afa
    ldrb r2,[r2,r0]
    b b0_cap_mode
b0_single_cap:
    and r2,r10,#3
b0_cap_mode:
    cmp r2,#1
    bne native_hss_cap
    pop {r2,r3}
    b.w generic_power_limit
native_hss_cap:
    pop {r2,r3}
    b.w native_hss_limit
.ltorg
