.syntax unified
.thumb
.cpu cortex-m4
/* Unused bytes after TTL->tx in the reserved TTL allocation. The boot hook
   clears byte 23. Byte 24 is consulted only with a live OEM HSS report. */
.equ shown, 0x1000fa57
.equ fresh, 0x1000fa58
.global hss_report, check_sync, displayed_sync, layout_sync
.thumb_func
hss_report:
    ldr r0, =fresh
    movs r1, #1
    strb r1, [r0]
    ldr r0, =0x20000b4a
    movs r1, #0x1a
    bx lr

.thumb_func
check_sync:
    movs r2, #0
    ldr r3, =0x20000a23  /* OEM X5 attachment */
    ldrb r0, [r3]
    cbnz r0, attached
    ldr r3, =fresh
    strb r2, [r3]
    b compare
attached:
    ldr r3, =0x2000083e /* native alternate sync UI owns its label */
    ldrb r0, [r3]
    cbnz r0, compare
    ldr r3, =0x20000af9
    ldrb r0, [r3]
    ands r0, #3
    cmp r0, #1
    bhi compare
    ldr r3, =0x20000b56
    ldrb r0, [r3]
    cmp r0, #1
    beq compare
    ldr r3, =0x2000010b /* current native HSS power-limit flag */
    ldrb r2, [r3]
    cbnz r2, compare
    ldr r3, =0x20000b4a
    ldrb r0, [r3]
    cmp r0, #0x1a
    bne compare
    ldr r3, =fresh
    ldrb r2, [r3]
compare:
    ldr r3, =shown
    ldrb r0, [r3]
    cmp r2, r0
    strb r2, [r3]
    ite eq
    ldrbeq.w r1, [r9,#14]
    movne r1, #255  /* force exactly one native label update */
    bx lr

.thumb_func
displayed_sync:
    ldr r0, =shown
    ldrb r0, [r0]
    cmp r0, #0
    it eq
    ldrbeq.w r0, [r8,#14]
    bx lr

.thumb_func
layout_sync:
    /* r0-r3, ip and lr carry live OEM layout inputs at this branch. */
    push {r0,r1}
    ldrb.w r1, [r8]
    cmp r1, #1
    bne original
    ldr r1, =shown
    ldrb r1, [r1]
    cbz r1, original
    pop {r0,r1}
    cmp r0, #0
    beq.w layout_ttl_visible
    cmp r0, #1
    beq.w layout_visible
    b.w layout_other
original:
    pop {r0,r1}
    cmp r0, #1
    beq.w layout_manual
    b.w layout_other
.ltorg
