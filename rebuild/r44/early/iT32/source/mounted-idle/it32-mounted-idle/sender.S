.syntax unified
.cpu cortex-m4
.thumb

.section .sender,"ax",%progbits
.global tim6_tail
.type tim6_tail,%function
.thumb_func
tim6_tail:
    // The shared IRQ has already sampled the encoder, serviced the optical
    // countdown, acknowledged the timer and called the full DAC handler.
    ldr     r1, =0x20000828
    ldrb    r1, [r1]
    cmp     r1, #3
    bne     ordered_timer
    ldr     r1, =0x20000b83
    ldrb    r2, [r1]             // Optical setting.
    cbnz    r2, ordered_timer
    ldrb    r2, [r1, #25]        // Installed optical listener at 0x20000b9c.
    cbnz    r2, ordered_timer
    ldr     r1, [r0]
    ldr     r2, =0x40001000
    cmp     r1, r2
    bne     original_timer
    ldr     r2, [r1, #12]        // DIER: only the periodic update is enabled.
    cmp     r2, #1
    bne     original_timer
    ldr     r2, [r1, #16]        // SR: preserve late updates and every other flag.
    cbnz    r2, original_timer
    bx      lr                   // A subsequent update remains pending for IRQ54.
original_timer:
    b.w     native_timer          // Native HAL_TIM_IRQHandler.

ordered_timer:
    // Keep the native frame, handle reloads and individual SR samples. Zero
    // excludes the flag under test at that instant. A nonzero snapshot joins
    // the original TST with exactly that snapshot in r1.
    push    {r4, r5, r6, lr}
    mov     r4, r0
    movs    r5, #0
.macro status_sample target
    ldr     r0, [r4]
    ldr     r1, [r0, #16]
    cbnz    r1, \target
.endm
    status_sample channel1
    status_sample channel2
    status_sample channel3
    status_sample channel4
    status_sample update
    status_sample break_event
    b.w     native_timer + 0x12c // Resume at 0x0801bdde (trigger and commutation).
channel1:
    b.w     native_timer + 0x00c
channel2:
    b.w     native_timer + 0x046
channel3:
    b.w     native_timer + 0x080
channel4:
    b.w     native_timer + 0x0ba
update:
    b.w     native_timer + 0x0f4
break_event:
    b.w     native_timer + 0x112
    .ltorg
