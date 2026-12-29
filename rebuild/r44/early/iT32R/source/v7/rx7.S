.syntax unified
.cpu cortex-m4
.thumb
.global receive7
.thumb_func
receive7:
 push {r0-r3,ip,lr}
 bl matched_ttl
 cmp r0,#0
 pop.w {r0-r3,ip,lr}
 bne 1f
 ldr pc,=0x0809c2e1
1:
 ldr pc,=0x08026f09
.ltorg
