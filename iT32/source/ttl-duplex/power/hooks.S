.syntax unified
.thumb
.cpu cortex-m4
.text
.macro fn name
.global \name
.thumb_func
\name:
.endm
fn init
 ldr r0,=0x1000fa60
 movs r1,#0
 str r1,[r0]
 str r1,[r0,#4]
 str r1,[r0,#8]
 str r1,[r0,#12]
 movw r1,#0xfcb0
 b.w init_return
fn tick
 push {r0-r3,r12,lr}
 mrs r2,primask
 cpsid i
 push {r2,r3}
 bl timer
 pop {r2,r3}
 msr primask,r2
 cmp r0,#2
 beq private_tick
 cmp r0,#0
 pop {r0-r3,r12,lr}
 bne.w next_tick
 orr.w r8,r8,r7
 b.w tick_return
private_tick:
 pop {r0-r3,r12,lr}
 b.w timer_exit
fn accepted
 ldr r1,=0x1000fa60
 movs r0,#0
 strh r0,[r1]
 str r0,[r1,#12]
 b.w native_reset
fn packet
 push {r0-r3,r12,lr}
 add r0,sp,#24
 bl touch_sample
 pop {r0-r3,r12,lr}
 ldrb.w r0,[sp,#2]
 b.w packet_return
fn touch_irq
 // r0=1, r4=0. Z still reflects the debounced touch IRQ line being low.
 ldr r2,=0x1000fa60
 it eq
 strbeq r0,[r2,#3]
 ldr r2,=0x20000b73
 ldrb r2,[r2]
 b.w irq_return
fn decide
 bl wake
 cmp r0,#1
 beq.w restore
 cmp r0,#2
 beq.w maintenance
 cmp r0,#3
 beq.w wait_again
 ldrb r0,[r6]
 cmp r0,#1
 b.w decide_return
fn sampled
 // OEM RTC maintenance has completed. Require local input even if PC13 bounced.
 ldr r0,=0x20000828
 ldrb r0,[r0]
 cbz r0,managed
 cmp r0,#3
 bne legacy
managed:
 ldrb.w r0,[r9]
 cbz r0,again
legacy:
 cmp r4,#2
 bhs.w restore
again: b.w rearm
fn finish
 ldr r0,=0x1000fa60
 ldrb r1,[r0,#4]
 cbz r1,done
 movs r1,#0
 strb r1,[r0,#4]
 ldr r0,=0x20000ab7
 movs r1,#0xa7
 strb r1,[r0]
done:
 ldr r0,=0x20000bdd
 strb r5,[r0]
 b.w finish_return
.ltorg
// Worker runs after the OEM display service. Its caller only consumes r0.
fn stop_request
 push {r1,lr}
 mrs r1,primask
 cpsid i
 push {r1,r2}
 bl request_stop
 pop {r1,r2}
 msr primask,r1
 pop {r1,lr}
 b.w stop_compare
fn off_request
 push {r1,lr}
 mrs r1,primask
 cpsid i
 push {r1,r2}
 bl consume_off
 pop {r1,r2}
 msr primask,r1
 pop {r1,lr}
 cmp r0,#1
 b.w off_compare_done
fn account_role
 push {r4,lr}
 bl rtc_idle
 cmp r0,#1
 beq rtc_off
 cmp r0,#0
 blt rtc_native
rtc_suspend:
 pop {r4,lr}
 b.w native_suspend
rtc_off:
 bl power_off
 b rtc_suspend
rtc_native:
 pop {r4,lr}
 b.w original_rtc
// At the parsed Bx frame, including camera sessions where OEM activity is gated.
fn shoe_frame
 push {r1,r2}
 ldrb r0,[r4]
 cmp r0,#0xb6
 bne frame_done
 ldr r1,=0x20000828
 ldrb r1,[r1]
 cbnz r1,frame_done
 ldr r1,=0x1000fa60
 movs r2,#0
 strh r2,[r1]
 str r2,[r1,#12]
frame_done:
 pop {r1,r2}
 cmp r0,#0xc7
 b.w frame_continue
// A9 has passed the native group/broadcast filter. r3 still holds our group.
fn rx_config
 cmp r1,#0xbc
 blo maybe_relative
 cmp r1,#0xbf
 bls config_activity
 cmp r1,#0xd3
 beq config_activity
 cmp r1,#0xd1
 bne relative
 subs r0,r2,#1
 cmp r0,#99
 bls config_activity
 b config_done
relative:
 cmp r1,#0xc2
 it eq
 cmpeq r3,#10
 beq config_activity
 b config_done
maybe_relative:
 cmp r1,#0xb9
 bne config_done
config_activity:
 ldr r0,=0x20000828
 ldrb r0,[r0]
 cmp r0,#4
 bne config_done
 ldr r0,=0x1000fa6c
 push {r1}
 movs r1,#0
 str r1,[r0]
 pop {r1}
config_done:
 sub.w r0,r1,#0xb0
 b.w config_continue
// Normal and Multi call sites have already passed flash-enable / group-power checks.
.macro rx_tail name, target
fn \name
 ldr.w ip,=0x20000828
 ldrb.w ip,[ip]
 cmp.w ip,#4
 bne 1f
 push {r0,r1}
 ldr r1,=0x1000fa6c
 movs r0,#0
 str r0,[r1]
 pop {r0,r1}
1: b.w \target
.endm
rx_tail rx_flash,normal_flash
rx_tail rx_multi,multi_flash
// D5 group-independent modeling light OFF/ON after receiver mode validation.
fn global_light
 cmp r1,#0x88
 it ne
 cmpne r1,#0x89
 bne global_done
 ldr r0,=0x20000828
 ldrb r0,[r0]
 cmp r0,#4
 bne global_done
 ldr r0,=0x1000fa6c
 push {r1}
 movs r1,#0
 str r1,[r0]
 pop {r1}
global_done:
 ldr r0,=0x20000ae8
 cmp r1,#0x88
 b.w global_continue
.ltorg
