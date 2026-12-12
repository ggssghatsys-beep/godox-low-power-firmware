.syntax unified
.thumb
.cpu cortex-m4

.macro entry name,section
.section \section,"ax",%progbits
.global \name
.type \name,%function
.thumb_func
\name:
.endm

entry update_caption,.label
    cbz r0,caption_done
    ldr r2,[r0,#36]
    cmp r2,r1
    bne.w set_static_text
caption_done:
    bx lr

// The original constructor always passes Flash strings for these two cards.
// Retain its stack/register layout and share the native alignment and return.
entry static_caption,.caption
    push.w {r4-r10,lr}
    mov r8,r3
    ldrd r5,r6,[sp,#32]
    mov r9,r2
    mov r4,r1
    ldr r7,[sp,#40]
    bl new_label
    mov r10,r0
    movs r2,#0
    mov r1,r5
    bl set_font
    movs r2,#0
    mov r1,r6
    mov r0,r10
    bl set_color
    mov r1,r7
    mov r0,r10
    bl set_static_text
    b.w align_caption

// Called with IRQs masked by the firmware's 20 ms dispatcher.
entry camera_tick,.tick
    ldr r0,=0x1000fa38
    ldr r1,=0x20000828
    ldrb r1,[r1]
    ldrb r2,[r0,#5]
    cmp r2,r1
    bne role_changed
    ldrb r1,[r0,#6]
    cbz r1,probe_tick
    subs r1,#1
    strb r1,[r0,#6]
probe_tick:
    b.w tick_probe
role_changed:
    mov.w r2,#-1
    str r2,[r0]         // Five history bytes, then owner, activity, valid_touch.
    strb r2,[r0,#4]
    movs r2,#0
    strb r2,[r0,#6]
    strb r1,[r0,#5]
    b probe_tick
.ltorg

// All branches of native_charge_activity zero the three native auto-off
// counters. This is its debounced caller only. Raw attach, RTC and STOP use
// the release's full counter clear, including cancellation of a queued off.
entry charge_tick,.charge
    ldr r1,=0x1000fa60
    movs r0,#0
    strh r0,[r1]
    str r0,[r1,#12]
    b.w native_charge_activity
.ltorg

// Test PH0 and the release debounce inline on the frequent PM pass.
// Keep LR intact on the detached path. On the connected path the native
// decision pops PC directly from the PM frame when r0 is zero.
entry foreground_off,.off
    ldr r0,=0x40021c10
    ldr r0,[r0]
    lsls r0,#31
    beq usb
    ldr r0,=0x200000a1
    ldrb r0,[r0]
    lsls r0,#28
    bpl detached
usb:
    bl clear_usb_ages
    cmp r0,#1
    b.w off_decision
detached:
    b.w native_off_request
.ltorg
