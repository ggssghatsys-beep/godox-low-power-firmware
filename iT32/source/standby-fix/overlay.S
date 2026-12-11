.syntax unified
.thumb
.cpu cortex-m4
.text

.equ PROBE,           0x1000fa34
.equ CAMERA_ACTIVE,   0x1000fa3e
.equ RTC_CARRY,       PROBE + 2
.equ SHUTTER_PENDING, PROBE + 3
.equ PC13_SAMPLE,     0x1000fa67
.equ SELECT_STATUS,   0x20000ab0
.equ ROLE,            0x20000828
.equ LEGACY_OFF,      0x20000b71
.equ SHUTDOWN,        0x20000b73
.equ SHOT_READY,      0x20000b44
.equ RTC_HANDLE,      0x20001618
.equ SHOE_IRQ_LATCH,  0x200009ed
.equ RTC_IRQ,         41
.equ GREEN,           0x40
.equ PROBE_TICKS,     30
.equ IDLE_TICKS,      4

.macro entry name
.global \name
.type \name,%function
.thumb_func
\name:
.endm

entry init_probe
    ldr r3,=PROBE
    movs r0,#0
    str r0,[r3]
    b.w native_init_camera

// Preserve the stock SP, LR, registers and flags at the native entry.
.macro observe_shot name, target
entry \name
    push {r0,r1}
    ldr r0,=SHOT_READY
    ldrb r1,[r0]
    eor.w r1,r1,#1
    cbnz r1,1f
    ldr r0,=SHUTTER_PENDING
    mov.w r1,#1
    strb r1,[r0]
1:
    pop {r0,r1}
    b.w \target
.endm

observe_shot shoe_brand_fire, native_brand_fire
observe_shot shoe_single_fire, native_single_fire

entry finish_shoe_irq
    ldr r0,=SHOE_IRQ_LATCH
    strb r4,[r0]
    ldr r0,=SHUTTER_PENDING
    ldrb r1,[r0]
    cbz r1,finish_shoe_return
    movs r1,#0
    strb r1,[r0]
    ldr r0,=ROLE
    ldrb r0,[r0]
    cbz r0,finish_shoe_role
    cmp r0,#3
    bne finish_shoe_return
finish_shoe_role:
    ldr r0,=SHUTDOWN
    ldrb r0,[r0]
    cbnz r0,finish_shoe_return
    bl accept_wake
finish_shoe_return:
    b.w shoe_irq_continue

entry clear_probe_on_accept
    // The inherited accept_wake already holds PRIMASK here.
    strh r1,[r0]
    str r1,[r0,#12]
    bl clear_probe
    b.w accept_continue

entry clear_probe_on_local_reset
    // These callers own their native display grant and flag sequence.
    push {r4,lr}
    mrs r4,primask
    cpsid i
    bl clear_probe
    bl native_key_reset
    msr primask,r4
    pop {r4,pc}

.type clear_probe,%function
.thumb_func
clear_probe:
    ldr r0,=PROBE
    ldrb r2,[r0,#2]
    movs r1,#0
    strh r1,[r0]
    strb r1,[r0,#2]
    cbz r2,clear_probe_return
    ldr r0,=RTC_HANDLE
    b.w native_rtc_disable
clear_probe_return:
    bx lr

entry stop_entry
    ldr r0,=CAMERA_ACTIVE
    movs r1,#0
    strb r1,[r0]
    ldr r0,=PROBE
    strh r1,[r0]
    movw r7,#0xaaaa
    bx lr

entry pc13_debounce
    // The OEM configures PC13 falling-only in STOP. Sample it immediately
    // for the camera roles, while keeping local-input validation independent.
    ldr r1,=SHUTDOWN
    ldrb r1,[r1]
    cbnz r1,stock_debounce
    ldr r1,=ROLE
    ldrb r1,[r1]
    cbz r1,skip_debounce
    cmp r1,#3
    bne stock_debounce
skip_debounce:
    bx lr
stock_debounce:
    b.w native_delay

entry stop_decision
    bl native_stop_wake
    ldr r1,=PC13_SAMPLE
    ldrb r2,[r1]
    movs r3,#0
    strb r3,[r1]
    cmp r0,#2
    beq rtc_due
    cmp r0,#3
    bne.w native_decision
    cmp r2,#1
    bne.w native_decision
    // Early selected PC13 is a restore hint. The LCD still requires one
    // of the four accepted sources after native restore.
    ldr r1,=SELECT_STATUS
    ldrb r1,[r1]
    cmp r1,#1
    beq.w native_decision
    b begin_probe
rtc_due:
    ldr r1,=RTC_CARRY
    strb r3,[r1]
    b.w native_decision

begin_probe:
    ldr r1,=LEGACY_OFF
    movs r0,#0
    strb r0,[r1]
    ldr r1,=PROBE
    movs r0,#PROBE_TICKS
    strb r0,[r1]
    movs r0,#1
    strb r0,[r1,#1]
    strb r0,[r1,#2]
    b.w restore

entry restore_rtc
    // Keep a running alarm across a dark probe. Defer its IRQ until STOP.
    ldr r1,=RTC_CARRY
    ldrb r1,[r1]
    cbz r1,restore_rtc_native
    movs r0,#RTC_IRQ
    b.w nvic_disable
restore_rtc_native:
    b.w native_rtc_disable

entry enable_rtc
    ldr r0,=RTC_CARRY
    ldrb r0,[r0]
    cbz r0,enable_rtc_native
    movs r0,#RTC_IRQ
    b.w nvic_enable
enable_rtc_native:
    b.w native_rtc_enable

entry rearm_rtc
    ldr r0,=RTC_CARRY
    ldrb r0,[r0]
    cbz r0,rearm_rtc_native
    bx lr
rearm_rtc_native:
    b.w native_rtc_rearm

entry stop_wait
    ldr r2,=RTC_CARRY
    ldrb r2,[r2]
    cbz r2,stop_wait_native
    // IRQ41 can be pending the instant it is enabled. A PRIMASK-masked
    // pending interrupt wakes WFI. Check the handled marker under the same mask.
    push {r4,lr}
    mrs r4,primask
    cpsid i
    ldrh r2,[r6,#16]
    cbnz r2,stop_wait_done
    bl native_wfi
stop_wait_done:
    msr primask,r4
    pop {r4,pc}
stop_wait_native:
    b.w native_wfi

entry probe_role_zero
    ldr r0,=PROBE
    ldrb r0,[r0]
    cbnz r0,stop_deferred
    b.w native_request_stop
stop_deferred:
    movs r0,#0
    bx lr

entry probe_role_three
    cmp r7,r3
    blo.w role_three_done
    ldr r0,=PROBE
    ldrb r0,[r0]
    cmp r0,#0
    mov.w r0,#1  // Restore the tick result without changing the probe comparison flags.
    bne.w role_three_done
    b.w role_three_stop

entry tick_probe
    // The existing 20 ms camera wrapper calls this tail with IRQs masked.
    ldr r0,=PROBE
    ldrb r1,[r0]
    cbz r1,probe_elapsed
    subs r1,#1
    strb r1,[r0]
    it eq
    strbeq r1,[r0,#1]
    b run_native_tick
probe_elapsed:
    ldrb r1,[r0,#2]
    cbz r1,run_native_tick
    // The foreground can stay active if its role or standby setting
    // changed during the probe. Release any orphaned alarm on this tick.
    push {r4,lr}
    bl clear_probe
    pop {r4,lr}
run_native_tick:
    b.w native_tick

entry idle_b0
    // Entered only after the inherited parser's validity, role and bit tests.
    movs r0,#0
    strb r0,[r1,#6]
    ldr r1,=PROBE
    ldrb r2,[r1,#1]
    cbz r2,idle_return
    ldrb r2,[r1]
    cmp r2,#IDLE_TICKS
    itt hi
    movhi r2,#IDLE_TICKS
    strbhi r2,[r1]
idle_return:
    bx lr

entry ready_green
    ldr r1,=PROBE
    ldrb r1,[r1,#1]
    cmp r1,#0
    ite eq
    orreq r0,r0,#GREEN
    bicne r0,r0,#GREEN
    b.w native_green_store
.ltorg
