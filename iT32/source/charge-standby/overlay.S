.syntax unified
.thumb
.cpu cortex-m4
.text

.equ PH0_IDR,       0x40021c10
.equ CHARGE_FLAGS,  0x200000a1
.equ STANDBY_AGE,   0x1000fa60
.equ OFF_AGE,       0x1000fa6c
.equ OFF_COUNTERS,  0x20000ab0
.equ LCD_GRANT,     0x1000fa64
.equ RTC_CARRY,     0x1000fa36
.equ STOP_REQUEST,  0x20000b70
.equ SHUTDOWN,      0x20000b73
.equ ROLE,          0x20000828
.equ FLASH_MODE,    0x20000af9
.equ OPTICAL_MODE,  0x20000b83

.macro entry name
.global \name
.type \name,%function
.thumb_func
\name:
.endm

.thumb_func
usb_connected:
    // Cover the interval before the OEM debounce and the release debounce.
    ldr r0,=PH0_IDR
    ldr r0,[r0]
    tst r0,#1
    beq usb_asserted
    ldr r0,=CHARGE_FLAGS
    ldrb r0,[r0]
    ubfx r0,r0,#3,#1
    bx lr
usb_asserted:
    movs r0,#1
    bx lr

.thumb_func
clear_usb_ages:
    movs r0,#0
    ldr r1,=STANDBY_AGE
    strh r0,[r1]
    str r0,[r1,#OFF_AGE-STANDBY_AGE]
    ldr r1,=OFF_COUNTERS
    strh r0,[r1,#14]
    strb r0,[r1,#1]
    strb r0,[r1,#2]
    bx lr

entry charge_activity
    push {r4,lr}
    bl clear_usb_ages
    pop {r4,lr}
    b.w native_charge_activity

entry guard_stop
    // At the request consumer, before peripheral teardown.
    cmp r0,#1
    bne stop_return
    ldr r0,=SHUTDOWN
    ldrb r0,[r0]
    cbnz r0,stop_allowed
    mrs r5,primask
    cpsid i
    bl usb_connected
    cbz r0,check_optical
    bl clear_usb_ages
    b stop_blocked
check_optical:
    ldr r0,=ROLE
    ldrb r0,[r0]
    cbnz r0,stop_allowed
    ldr r0,=FLASH_MODE
    ldrb r0,[r0]
    and r0,r0,#3
    cmp r0,#1
    bne stop_allowed
    ldr r0,=OPTICAL_MODE
    ldrb r0,[r0]
    cbz r0,stop_allowed
    ldr r1,=STANDBY_AGE
    movs r0,#0
    strh r0,[r1]
stop_blocked:
    ldr r1,=STOP_REQUEST
    movs r0,#0
    strb r0,[r1]
    msr primask,r5
stop_return:
    pop.w {r4-r11,r12,pc}
stop_allowed:
    b.w enter_stop

entry guard_foreground_off
    push {r4,lr}
    bl usb_connected
    cbz r0,foreground_off_allowed
    bl clear_usb_ages
    pop {r4,lr}
    cmp r0,#1
    b.w off_decision
foreground_off_allowed:
    pop {r4,lr}
    b.w native_off_request

entry charge_stop_wake
    push {r4,lr}
    bl native_stop_wake
    // Preserve the local-input decision, including its LCD grant.
    cmp r0,#1
    beq stop_wake_done
    ldr r1,=SHUTDOWN
    ldrb r1,[r1]
    cbnz r1,stop_wake_done
    ldr r1,=PH0_IDR
    ldr r1,[r1]
    tst r1,#1
    bne stop_wake_done
    bl clear_usb_ages
    ldr r1,=RTC_CARRY
    strb r0,[r1]
    ldr r1,=LCD_GRANT
    strb r0,[r1]
    // Restore clocks and charge service through the native path.
    movs r0,#1
stop_wake_done:
    pop {r4,pc}

entry guard_rtc_off
    push {r4,lr}
    bl usb_connected
    cbz r0,rtc_off_allowed
    bl clear_usb_ages
    pop {r4,lr}
    b.w native_rtc_suspend
rtc_off_allowed:
    pop {r4,lr}
    b.w native_rtc_off

.ltorg
