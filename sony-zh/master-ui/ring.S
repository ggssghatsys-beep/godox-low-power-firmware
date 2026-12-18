.syntax unified
.cpu cortex-m4
.thumb
.text
.global restoreY
.thumb_func
restoreY:
 push {r0-r3,r4,lr}
 mov r0,r5
 mov r1,r4
 mov r2,r6
 bl refreshY
 mov r6,r0
 pop.w {r0-r3,r4,lr}
 ldrh r0,[r4,#20]
 subs r0,r7,r0
 b.w returnY
.section .text.pulseDrag,"ax",%progbits
.global pulseDrag
.thumb_func
pulseDrag:
 add r0,ip,r3
 ldrb r1,[r5,#23]
 bl pulse_slide
 mov r4,r0
 b.w pulseResume
.section .text.localPulseDrag,"ax",%progbits
.global localPulseDrag
.thumb_func
localPulseDrag:
 add r0,ip,r3
 ldrb r1,[r5,#21]
 bl pulse_slide
 mov r4,r0
 b.w localPulseResume
.section .text.direct_rx,"ax",%progbits
.balign 4
.global direct_rx
.thumb_func
direct_rx:
 push {r0-r3,ip,lr}
 bl direct_ev
 cmp r0,#1
 pop.w {r0-r3,ip,lr}
 blo.w previous_rx
 bhi.w finished_rx
 // Use the existing linear receiver, including its brand save/restore.
 b.w linear_rx

.section .text.it_multi_dec_tramp,"ax",%progbits
.global it_multi_dec_tramp
.thumb_func
it_multi_dec_tramp:
 push {r4,lr}
 bl it_lv_label_set_text
 mov r0,r8
 ldrb r1,[r7]
 mov r2,r4
 bl it_multi_dec
 pop {r4,pc}

// return_to_drawer uses r4 both now and for the deferred nav_card focus.
// Keep the original scene test, but return TX Settings to the middle row.
.section .text.resumeDrawer,"ax",%progbits
.global resumeDrawer
.thumb_func
resumeDrawer:
 ldrb r0,[r5,#6]
 cmp r0,#1
 it eq
 cmpeq r4,#0x34
 it eq
 moveq r4,#0xd4
 cmp r0,#2
 bx lr
