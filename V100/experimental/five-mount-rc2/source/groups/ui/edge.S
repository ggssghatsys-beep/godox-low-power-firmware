.syntax unified
.thumb
.section .text.gr_hook,"ax",%progbits
.global gr_hook
.thumb_func
gr_hook:
 push {r0-r3,r4,lr}
 ldr r0,[r6]
 bl edge_install
 pop.w {r0-r3,r4,lr}
 b.w original_rows
