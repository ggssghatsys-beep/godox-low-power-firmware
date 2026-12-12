.syntax unified
.cpu cortex-m4
.thumb
.section .mounted,"ax",%progbits

.macro entry name
    .global \name
    .type \name,%function
    .thumb_func
\name:
.endm

// Entry replaces MOV r3,r0 / CMP r3,#3. r4 is the native task-flags pointer.
// Only r0-r3 are scratch. The two IRQ vectors and their register frames are untouched.
entry mounted_route
    mov r3, r0
    cmp r0, #0
    bne old_route
    ldr r0, =0x20000a00
    ldrb r1, [r0, #0x23]
    cmp r1, #0
    beq detached
    cmp r1, #1
    bne.w fallback
    ldrb r1, [r0, #0x24]
    cmp r1, #3
    bne.w fallback
    ldr r1, =0x200000bc
    ldrb r2, [r1]
    // Native 0x08013a44..0x08013a6e dispatches brands 1..5 and 7.
    cmp r2, #7
    beq 1f
    subs r3, r2, #1
    cmp r3, #4
    bhi.w fallback
1:
    ldrb r3, [r1, #1]          // foreground camera-role mirror
    cmp r3, #0
    bne.w fallback
    ldr r1, =0x200009ec
    ldrb r3, [r1, #10]         // recognized camera brand
    cmp r3, r2
    bne.w fallback
    ldrb r2, [r1, #6]          // manual single-contact override
    ldrb r3, [r1, #0x1d]       // native shutter sequencer stage
    orrs r2, r3
    ldrb r3, [r0, #0x170]      // foreground STOP or shutdown in progress
    orrs r2, r3
    ldrb r3, [r0, #0x173]
    orrs r2, r3
    bne.w fallback
    ldrb r2, [r0, #0xf9]
    cmp r2, #1                 // ordinary TTL or manual only
    bhi.w fallback
    ldr r1, =0x200000a4
    ldrb r1, [r1]
    tst r1, #4
    beq.w fallback

    // Keep both receive interfaces running under their native active setup.
    ldr r1, =0x40023830
    ldr r2, [r1]
    and r2, #6
    cmp r2, #6                 // GPIOB and GPIOC registers accessible
    bne.w fallback
    ldr r2, [r1, #0x10]
    tst r2, #0x4000            // SPI2 APB1 clock
    beq.w fallback
    ldr r2, [r1, #0x14]
    tst r2, #0x4000            // SYSCFG APB2 clock
    beq.w fallback
    ldr r1, =0x40003800
    ldrh r2, [r1]
    movw r3, #0x8343           // native slave, soft NSS deselected, SPI enabled
    cmp r2, r3
    bne.w fallback
    ldr r1, =0x40013814
    ldrh r2, [r1]
    movw r3, #0xf0f0
    ands r2, r3
    movw r3, #0x1020           // EXTI15 from PB15 and EXTI13 from PC13
    cmp r2, r3
    bne.w fallback
    ldr r1, =0x40013c00
    ldr r2, [r1]
    ldr r3, [r1, #12]
    ands r2, r3
    and r2, #0xa000
    cmp r2, #0xa000            // native falling PB15 and PC13
    bne.w fallback
    ldr r2, [r1, #8]
    and r2, #0xa000
    cmp r2, #0x2000            // native rising PC13, no rising PB15 IRQ
    bne.w fallback
    movs r3, #0x80            // distinguish mounted role 0 across common checks
    movs r1, #0
    b.w common_inputs         // partial/active frame, optics, probe, IRQ36/40, clocks and TIM4

detached:
    movs r0, #0
old_route:
    cmp r3, #3                // preserve the displaced flags (role still in r0/r3)
    b.w previous_route

entry mounted_final
    cmp r3, #0x80
    beq mounted_check
    tst.w r0, #(1<<30)        // replay displaced TIM4 IRQ enable test
    b.w previous_final
mounted_check:
    tst r0, #(1<<30)
    beq fallback
    ldr r0, =0x40003808
    ldr r1, [r0]
    and r1, #0xc3              // TXE alone; no busy, overrun or pending RX
    cmp r1, #2
    bne fallback
    ldr r0, =0x40013c14
    ldr r1, [r0]
    tst r1, #0xa000
    bne fallback
    ldr r0, =0x40020410
    ldr r1, [r0]
    tst r1, #0x8000            // direct sync idle high
    beq fallback
    ldr r1, [r0, #0x400]
    tst r1, #0x2000            // select idle high
    beq fallback
    ldr r0, =0x20000b44
    ldrb r1, [r0]
    cbz r1, not_ready
    cmp r1, #1
    bne fallback

    // Ready flashes still accept standalone PB15 sync. Keep the CPU and IRQs
    // live. Short ALU-only intervals reduce repeated SRAM reads between jobs.
entry mounted_poll
    ldrb r0, [r4]
    tst r0, #9
    bne go_dispatch
    movs r1, #4
1:  subs r1, #1
    bne 1b
    b mounted_poll

not_ready:
    ldr r0, =0x200009f6
    ldrb r0, [r0]
    subs r0, #2
    cmp r0, #1                 // Protocol timing evidence covers Nikon and Sony.
    bhi fallback
    // Keep the flash interface clocked in Sleep to avoid a Flash power-up delay.
    ldr r0, =0x40023850
    ldr r1, [r0]
    tst r1, #(1<<15)
    beq fallback
    ldrb r0, [r4]
    tst r0, #9
    bne go_dispatch
    dsb sy
entry mounted_wait
    // No CPSID or event clear. An exception return that races the final loads
    // sets the Cortex-M4 event register. WFE then returns directly to dispatch.
    wfe
    isb sy

go_dispatch:
    b.w redispatch
fallback:
    movs r3, #0                // native dispatch shares the master role restart hook
    b.w original_busy
    .ltorg
