.syntax unified
.cpu cortex-m4
.thumb
.section .text.hooks,"ax",%progbits
.global dispatch, fifo_byte
.thumb_func
dispatch:
    bl send_phase
    cmp r0, #0
    beq.w release_busy
    bl tick
    b.w accept_phase

.thumb_func
fifo_byte:
    // The normal transmitter saved its original caller's LR at sp+12.
    // Only the synchronous checked call owns a capture word above that frame.
    ldr r1, [sp,#12]
    adr r2, checked_return
    adds r2, #1
    cmp r1, r2
    bne 1f
    add r1, sp, #16
    strb r0, [r1,r4]
1:  b.w spi_byte

.global checked_a9
.thumb_func
checked_a9:
    push {r4,lr}
    sub sp, #8
    movs r4, #0
    str r4, [sp]
    movs r4, #0xa9
    orr r4, r4, r3, lsl #8
    orr r4, r4, r1, lsl #16
    orr r4, r4, r2, lsl #24
    bl native_a9
checked_return:
    ldr r0, [sp]
    cmp r0, r4
    ite eq
    moveq r0, #1
    movne r0, #0
    add sp, #8
    pop {r4,pc}
