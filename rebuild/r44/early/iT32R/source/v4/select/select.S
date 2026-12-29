.syntax unified
.cpu cortex-m4
.thumb
.section .text.qs_asm,"ax",%progbits
.macro entry sym
.global qs_\sym
.thumb_func
qs_\sym:
.endm
entry ttl
 ldr ip,=0x0800ed11
 b 1f
entry manual
 ldr ip,=0x0801081d
1:
 push.w {r0-r3,ip,lr}
 ldr r0,=0x1000fcda
 ldrb r0,[r0]
 cmp r0,#4
 bne 2f
 mov.w r0,#256
 bl qs_gate
 cbnz r0,2f
 pop.w {r0-r3,ip,lr}
 ldr pc,=0x08013d7d
2:
 pop.w {r0-r3,ip,lr}
 bx ip
entry test
 push.w {r0-r3,ip,lr}
 mov.w r0,#256
 bl qs_gate
 cbnz r0,1f
 pop.w {r0-r3,ip,lr}
 ldr pc,=0x08018125
1:
 pop.w {r0-r3,ip,lr}
 ldr r0,=0x20000085
 ldr r1,=0x20000084
 ldr pc,=0x080180c9
entry d5
 push {r0,r1,r2,lr}
 mov r1,lr
 bl qs_gate
 cbnz r0,1f
 pop {r0,r1,r2,pc}
1:
 pop.w {r0,r1,r2,lr}
 movs r2,#0xd5
 ldr r1,=0x20000863
 ldr pc,=0x080231cd
entry normal
 ldr ip,=0x08022e91
 b 1f
entry fast
 ldr ip,=0x08022ed1
1:
 push.w {r0-r3,ip,lr}
 bl qs_filter
 cmp r0,#0
 bmi 2f
 str r0,[sp,#8]
 pop.w {r0-r3,ip,lr}
 mov r3,ip
 mov.w ip,#0xa9
 bx r3
2:
 pop.w {r0-r3,ip,pc}
/* Check bytes at the actual serializer call as in donor 0808d326.
 * Only the sender with this exact return address has the stack buffer. */
entry send
 push {r4,lr}
 sub sp,#8
 movs r4,#0
 str r4,[sp]
 movs r4,#0xa9
 orr r4,r4,r3,lsl #8
 orr r4,r4,r1,lsl #16
 orr r4,r4,r2,lsl #24
 ldr ip,=0x08022e81
 blx ip
.Lsent:
 ldr r0,[sp]
 subs r0,r0,r4
 clz r0,r0
 lsrs r0,r0,#5
 add sp,#8
 pop {r4,pc}
entry observe
 ldr r1,[sp,#12]
 adr r2,.Lsent
 adds r2,#1
 cmp r1,r2
 bne 1f
 add r1,sp,#16
 strb r0,[r1,r4]
1:
 ldr pc,=0x0803e469
