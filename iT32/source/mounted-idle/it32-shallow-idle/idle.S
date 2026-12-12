.syntax unified
.cpu cortex-m4
.thumb
.text

.macro entry name
  .global \name
  .type \name,%function
  .thumb_func
\name:
.endm

// The native IRQ qualifies a flash through the currently selected menu slot.
// EXTI2 itself is also enabled by the cold GPIO initialization with S1/S2 off.
.macro optical_config reject
    ldrb r1, [r0, #0xf9]
    and r1, #3
    cmp r1, #1
    bne 1f
    ldrb r1, [r0, #0x183]      // selected optical option, even before IRQ setup
    cmp r1, #0
    bne.w \reject
    ldr r1, =0x200000d2
    ldrb r1, [r1]
    ldr r2, =0x2000152c
    ldrb r1, [r2, r1]
    subs r1, #1                 // S1 and S2 are precisely values 1 and 2
    cmp r1, #1
    bls.w \reject
1:
.endm

// The native dispatcher owns r4 (task flags). Only use caller-scratch registers.
// Keep the role in r3 across the common clock and timer checks.
entry check_role
    mov r3, r0
    cmp r3, #3
    beq.w native_guard
    cbz r0, check_inputs
    cmp r3, #4
    bne.w busy

check_inputs:
    ldr r0, =0x20000a00
    ldrb r1, [r0, #0x23]       // attached X5 or recognition in progress
    ldrb r2, [r0, #0x24]
    orrs r1, r2
    ldrb r2, [r0, #5]          // partial shoe frame
    orrs r1, r2
    ldrb r2, [r0, #0xe3]       // camera metering
    orrs r1, r2
    ldrb r2, [r0, #0x19c]      // native optical listener installed
    orrs r1, r2
    bne.w busy
    optical_config busy
    ldr r0, =0x1000fa34
    ldr r1, [r0]               // STOP camera probe, carried RTC, pending shutter
    ldrb r2, [r0, #10]         // live camera activity window
    orrs r1, r2
    bne.w busy
    cmp r3, #4
    bne shoe_clock

    // The OEM receive-ready configuration uses a falling edge on PC8.
    // The temporary rising-edge phase and post-packet recovery stay awake.
    ldr r0, =0x40013c00
    ldr r1, [r0]
    tst r1, #0x100
    beq.w busy
    ldr r1, [r0, #12]          // FTSR
    tst r1, #0x100
    beq.w busy
    ldr r1, [r0, #8]           // RTSR
    tst r1, #0x100
    bne.w busy
    ldr r1, =0x20000841
    ldrb r1, [r1]
    cmp r1, #0
    bne.w busy
    ldr r0, =0x40023830
    ldr r1, [r0]               // native FIFO uses GPIOA and GPIOC
    and r1, #5
    cmp r1, #5
    bne.w busy
    ldr r1, [r0, #0x14]
    tst r1, #0x4000            // SYSCFG register is readable
    beq.w busy
    ldr r1, =0x40013810        // EXTICR3: line 8 routed to port C
    ldr r1, [r1]
    and r1, #15
    cmp r1, #2
    bne.w busy
    ldr r1, =0xe000e100
    ldr r1, [r1]
    tst r1, #(1 << 23)
    beq.w busy

shoe_clock:
    ldr r0, =0x40023840
    ldr r1, [r0]
    tst r1, #0x4000            // SPI2 APB clock
    beq.w native_guard
    ldr r0, =0x40003800
    ldr r1, [r0, #8]           // RX pending, overrun or peripheral busy
    tst r1, #0xc1
    bne.w busy
    ldr r1, [r0]
    tst r1, #0x40              // SPE
    beq.w native_guard
    ldr r1, [r0, #4]
    tst r1, #0x40              // RXNEIE
    beq.w busy
    ldr r0, =0xe000e104
    ldr r1, [r0]
    and r1, #0x110             // SPI2 IRQ36 and select IRQ40
    cmp r1, #0x110
    bne.w busy
    ldr r0, =0x40023844
    ldr r1, [r0]
    tst r1, #0x4000
    beq.w busy
    ldr r0, =0x40013814
    ldr r1, [r0]
    and r1, #0xf0              // EXTI13 mapped to PC13
    cmp r1, #0x20
    bne.w busy
    ldr r0, =0x40013c00
    ldr r1, [r0]
    ldr r2, [r0, #8]
    ands r1, r2
    ldr r2, [r0, #12]
    ands r1, r2
    tst r1, #0x2000            // native select asserts and releases on both edges
    beq.w busy
    ldr r0, =0x40020810
    ldr r1, [r0]
    tst r1, #0x2000            // PC13 software chip select is idle high
    beq.w busy
    ldr r0, =0x40013c14
    ldr r1, [r0]
    tst r1, #0x2000
    bne.w busy
    b.w native_guard

entry check_timer
    // TIM4 must produce recurring updates from its internal clock.
    ldr r1, [r0]
    and r1, #0x0b              // CEN, UDIS, OPM
    cmp r1, #1
    bne.w busy
    ldr r1, [r0, #8]
    movw r2, #0x4007           // external clock or slave mode
    tst r1, r2
    bne.w busy
    ldrh r1, [r0, #0x2c]       // TIM4 is a 16-bit timer
    cmp r1, #0
    beq.w busy
    ldr r1, [r0, #12]
    tst r1, #1
    beq.w busy
    b.w native_nvic
    .ltorg

.section .final,"ax",%progbits
entry final_check
    tst r0, #(1 << 30)         // displaced native TIM4 NVIC test
    beq.w busy
    // Only the new roles need a final check of ISR-owned state. IRQs arriving
    // after CPSID stay pending through the native DSB/WFI/reenable sequence.
    cmp r3, #3
    beq.w native_mask
    cpsid i
    ldr r0, =0x20000a00
    ldrb r1, [r0, #5]
    ldrb r2, [r0, #0xe3]
    orrs r1, r2
    ldrb r2, [r0, #0x23]
    orrs r1, r2
    ldrb r2, [r0, #0x24]
    orrs r1, r2
    ldrb r2, [r0, #0x19c]
    orrs r1, r2
    bne cancel
    optical_config cancel
    cmp r3, #4
    bne final_shoe
    ldr r0, =0x20000841
    ldrb r1, [r0]
    cbnz r1, cancel
    ldr r0, =0x40013c00
    ldr r1, [r0]
    ldr r2, [r0, #12]
    ands r1, r2
    ldr r2, [r0, #8]
    bics r1, r2
    tst r1, #0x100
    beq cancel
final_shoe:
    ldr r0, =0x1000fa34
    ldr r1, [r0]
    ldrb r2, [r0, #10]
    orrs r1, r2
    bne cancel
    ldr r0, =0x40023840
    ldr r1, [r0]
    tst r1, #0x4000
    beq.w native_flags
    ldr r0, =0x40003800
    ldr r1, [r0, #8]
    tst r1, #0xc1
    bne cancel
    ldr r1, [r0]
    tst r1, #0x40
    beq.w native_flags
    ldr r0, =0x40020810
    ldr r1, [r0]
    tst r1, #0x2000
    beq cancel
    ldr r0, =0x40013c14
    ldr r1, [r0]
    tst r1, #0x2000
    bne cancel
    b.w native_flags
cancel:
    cpsie i
    isb sy
    b.w busy
    .ltorg
