.syntax unified
.thumb
.cpu cortex-m4
.text
.macro function name
.global \name
.thumb_func
\name:
.endm
// +7 is the unused byte in role-idle's private, cold-cleared state.
.equ event,0x1000fa67
function arm
 ldr r0,=event
 movs r1,#0
 strb r1,[r0]
 b.w rtc_rearm

// In the native EXTI13 handler, after its delay, capture the SAME GPIO read
// returned to the handler. Encoding: 0=no IRQ, 1=low, 2=high.
function sample_irq
 push {r4,lr}
 bl read_pin
 ldr r1,=event
 adds r2,r0,#1
 strb r2,[r1]
 pop {r4,pc}

function decide
 bl local_wake
 ldr r1,=event
 ldrb r2,[r1]
 movs r3,#0
 strb r3,[r1]
 // 0 delegates receiver and powered-off roles. 1 grants local input. 2
 // runs the real RTC maintenance. 3 would ordinarily return to WFI.
 cmp r0,#3
 bne.w old_decision
 cmp r2,#1
 beq irq_low
 cmp r2,#2
 beq.w maintenance
 b.w old_decision
irq_low:
 ldrb r0,[r6]   // native AB0 arbitration if another interrupt also fired
 cmp r0,#1
 beq.w maintenance
 b grant

function sampled
 cmp r4,#2      // original threshold after all 600 samples
 blo.w rearm
 ldrb.w r0,[r9] // powered-off flow keeps OEM semantics
 cbnz r0,native_restore
 ldr r0,=0x20000828
 ldrb r0,[r0]
 cbz r0,grant
 cmp r0,#3
 bne native_restore
grant:
 ldr r0,=0x1000fa60
 movs r1,#0
 str r1,[r0]    // reset standby ticks, contact and touch IRQ
 str r1,[r0,#12] // reset automatic shutdown deadline
 movs r1,#1
 strb r1,[r0,#4] // existing one-shot display grant at restore completion
native_restore:
 b.w restore
.ltorg
