.syntax unified
.cpu cortex-m4
.thumb
.section .dispatch_hook,"ax",%progbits
    bpl.w select_idle
.section .master,"ax",%progbits

// Only immutable peripheral addresses survive a no-work interrupt. Loads of
// all register values remain inside the loop; exceptions preserve r0-r3/r12.
.global master_enter
.type master_enter,%function
.thumb_func
select_idle:
    ldrb r0, [r4, #0x78c]
    cmp r0, #3
    bne.w mounted_route
master_enter:
    ldr r12, =0x40023830           // RCC AHB1ENR
    ldr r1, =0x40000800            // TIM4
    ldr r3, =0xe000e100            // NVIC_ISER0, also addresses SCB_SCR
    b check_live

.global resume_dispatch
.type resume_dispatch,%function
.thumb_func
resume_dispatch:
    // All other roles arrive with their zero-extended role byte in r3.
    cmp r3, #0
    bpl.w dispatcher
    ldrb r0, [r4]
    cbz r0, check_role
    // Enter the same read/clear handlers, with bit 0 first when both are ready.
    lsls r2, r0, #31
    bmi.w fast_task
    tst r0, #8
    bne.w maintenance_task
check_role:
    ldrb r0, [r4, #0x78c]         // 0x20000828 relative to task flags
    cmp r0, #3
    bne.w dispatcher

check_live:
    mrs r0, PRIMASK
    cbnz r0, run_dispatch
    mrs r0, BASEPRI
    cbnz r0, run_dispatch
    mrs r0, FAULTMASK
    cbnz r0, run_dispatch
    ldr r0, [r3, #0xc10]
    cbz r0, check_clocks
    tst r0, #6
    bne run_dispatch
check_clocks:
    ldr r0, [r12]
    ldr r2, [r12, #32]
    bics r0, r2
    bne keep_running
    ldr r0, [r12, #16]             // same live APB1 sample for both tests
    tst r0, #4
    beq keep_running
    ldr r2, [r12, #48]
    bics r0, r2
    bne keep_running
    ldr r0, [r12, #20]
    ldr r2, [r12, #52]
    bics r0, r2
    bne keep_running
    ldr r0, [r1]
    cmp r0, #0x81                  // native 1 ms timer, preload and CEN
    bne other_control
control_ok:
    ldr r0, [r1, #8]
    cbnz r0, other_source          // native TIM4_SMCR is zero
source_ok:
    ldrh r0, [r1, #44]
    cbz r0, keep_running
    ldr r0, [r1, #12]
    lsls r0, #31                  // DIER.UIE
    beq keep_running
    ldr r0, [r3]
    lsls r0, #1                   // IRQ30 enabled
    bmi.w native_mask
keep_running:
    // A later task re-enters through the main dispatcher with fresh constants.
    movs r3, #3
    b.w busy
run_dispatch:
    b.w dispatcher
other_control:
    and r0, #0x0b                 // support every other valid CR1 setting
    cmp r0, #1
    beq control_ok
    b keep_running
other_source:
    movw r2, #0x4007              // require internal clock, slave mode disabled
    tst r0, r2
    beq source_ok
    b keep_running
    .ltorg
