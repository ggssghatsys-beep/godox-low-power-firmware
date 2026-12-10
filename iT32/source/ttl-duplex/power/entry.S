.syntax unified
.thumb
.cpu cortex-m4
.text
.macro fn name
.global \name
.thumb_func
\name:
.endm
fn arm
 push {r4,lr}
 bl rtc_rearm
 pop.w {r4,lr}
 b.w monitor_arm
fn rearm_cleanup
 push {r0-r3,r12,lr}
 bl monitor_disarm
 pop {r0-r3,r12,lr}
 b.w account
fn restore_start
 push {r0-r3,r12,lr}
 bl monitor_disarm
 pop {r0-r3,r12,lr}
 ldr r0,=0x20000b8e
 strb r5,[r0]
 b.w after_restore
fn group_irq
 push.w {r4-r8,lr}
 movs r0,#0
 bl monitor_irq
 mov r8,r0
 b.w group_body
fn group_end
 mov r0,r8
 bl monitor_irq
 pop.w {r4-r8,lr}
 b.w group_tail
.ltorg
