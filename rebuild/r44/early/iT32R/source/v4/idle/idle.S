.syntax unified
.cpu cortex-m4
.thumb
// Adapted from iT32 V1.18 mounted-idle/{it32-mounted-idle,it32-shallow-idle}
// and modeling-standby/layers/it32-master-idle. All ROM continuations and
// live state offsets are iT32R V1.02. R4 is 0x2000009c.
.section .text.master,"ax",%progbits
.global select_idle
.type select_idle,%function
.thumb_func
// Only immutable peripheral addresses survive a no-work interrupt. Loads of
// all register values remain inside the loop; exceptions preserve r0-r3/r12.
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

dispatcher:
    ldr pc,=0x08055ccd
fast_task:
    ldr pc,=0x08055cd5
maintenance_task:
    ldr pc,=0x08055d11
    .ltorg

.macro entry name
  .global \name
  .type \name,%function
  .thumb_func
\name:
.endm

// The native IRQ qualifies a flash through the currently selected menu slot.
// EXTI2 itself is also enabled by the cold GPIO initialization with S1/S2 off.
.macro optical_config reject
    ldrb r1, [r0, #0xfb]
    and r1, #3
    cmp r1, #1
    bne 1f
    ldrb r1, [r0, #0x185]      // selected optical option, even before IRQ setup
    cmp r1, #0
    bne.w \reject
    ldr r1, =0x200000d2
    ldrb r1, [r1]
    ldr r2, =0x20001570
    ldrb r1, [r2, r1]
    subs r1, #1                 // S1 and S2 are precisely values 1 and 2
    cmp r1, #1
    bls.w \reject
1:
.endm

// The native dispatcher owns r4 (task flags). Only use caller-scratch registers.
// Keep the role in r3 across the common clock and timer checks.
.section .text.shallow,"ax",%progbits
previous_route:
    beq.w native_guard
    cbz r0, check_inputs
    cmp r3, #4
    bne.w busy

check_inputs:
    ldr r0, =0x20000a00
    ldrb r1, [r0, #0x23]       // attached X5 or recognition in progress
    ldrb r2, [r0, #0x24]
    orrs r1, r2
common_inputs:
    ldrb r2, [r0, #5]          // partial shoe frame
    orrs r1, r2
    ldrb r2, [r0, #0xe5]       // camera metering
    orrs r1, r2
    ldrb r2, [r0, #0x19e]      // native optical listener installed
    orrs r1, r2
    bne.w busy
    optical_config busy
    ldr r0, =0x1000f900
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
    ldr r0, =0xe000e100
    ldr r0, [r0]
    b.w mounted_final
    .ltorg

previous_final:
    beq.w busy
    // Only the new roles need a final check of ISR-owned state. IRQs arriving
    // after CPSID stay pending through the native DSB/WFI/reenable sequence.
    cmp r3, #3
    beq.w native_mask
    cpsid i
    ldr r0, =0x20000a00
    ldrb r1, [r0, #5]
    ldrb r2, [r0, #0xe5]
    orrs r1, r2
    ldrb r2, [r0, #0x23]
    orrs r1, r2
    ldrb r2, [r0, #0x24]
    orrs r1, r2
    ldrb r2, [r0, #0x19e]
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
    ldr r0, =0x1000f900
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

.section .text.common_idle,"ax",%progbits
native_guard:
    mrs r0,PRIMASK
    cbnz r0,dispatch_again
    mrs r0,BASEPRI
    cbnz r0,dispatch_again
    mrs r0,FAULTMASK
    cbnz r0,dispatch_again
    ldr r0,=0xe000ed10
    ldr r0,[r0]
    tst r0,#6
    bne dispatch_again
    ldr r0,=0x40023830
    .macro check_sleep_clock offset
    ldr r1,[r0,#\offset]
    ldr r2,[r0,#(\offset+32)]
    bics r1,r2
    bne busy
    .endm
    check_sleep_clock 0
    check_sleep_clock 16
    check_sleep_clock 20
    ldr r1,[r0,#16]
    tst r1,#4
    beq busy
    ldr r0,=0x40000800
    b.w check_timer
native_mask:
    cpsid i
native_flags:
    ldrb r0,[r4]
    tst r0,#9
    bne restore_irq
    dsb sy
    wfi
restore_irq:
    cpsie i
    isb sy
dispatch_again:
    b.w resume_dispatch
original_busy:
busy:
    ldrb r0,[r4]
    tst r0,#9
    beq busy
    b dispatch_again
    .ltorg

.section .text.mounted,"ax",%progbits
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
    ldrb r3, [r0, #0x172]      // foreground STOP or shutdown in progress
    orrs r2, r3
    ldrb r3, [r0, #0x175]
    orrs r2, r3
    bne.w fallback
    ldrb r2, [r0, #0xfb]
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
    ldr r0, =0x20000b46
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
    b.w dispatcher
fallback:
    movs r3, #0                // native dispatch shares the master role restart hook
    b.w original_busy
    .ltorg

.section .text.sender,"ax",%progbits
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
    ldr     r1, =0x20000b85
    ldrb    r2, [r1]             // Optical setting.
    cbnz    r2, ordered_timer
    ldrb    r2, [r1, #25]        // Installed optical listener at 0x20000b9e.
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
    ldr pc,=0x801bc5b          // Native HAL_TIM_IRQHandler.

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
    ldr pc,=0x801bd87 // Resume at 0x0801bd86 (trigger and commutation).
channel1:
    ldr pc,=0x801bc67
channel2:
    ldr pc,=0x801bca1
channel3:
    ldr pc,=0x801bcdb
channel4:
    ldr pc,=0x801bd15
update:
    ldr pc,=0x801bd4f
break_event:
    ldr pc,=0x801bd6d
    .ltorg
