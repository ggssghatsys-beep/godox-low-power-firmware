.syntax unified
.thumb
.cpu cortex-m4
.global heap_tail,rx,stock_brand
.thumb_func
heap_tail:
 ldr r0,=0x1000fa40
 movs r1,#0
 str r1,[r0]
 str r1,[r0,#4]
 str r1,[r0,#8]
 str r1,[r0,#12]
 str r1,[r0,#16]
 str r1,[r0,#20]
 push {r4,lr}
 bl read_settings
 pop {r4,lr}
 movw r1,#0xfc90
 b.w native_heap
.thumb_func
stock_brand:
 ldr r0,=0x1000fa40
 ldrb r1,[r0,#17]
 cbz r1,1f
 ldrb r1,[r0,#18]
 ldr r2,=0x20000b87
 strb r1,[r2]
 movs r1,#0
 strb r1,[r0,#17]
1: bx lr
.thumb_func
rx:
 ldr.w ip,=0x1000fa40
 ldrb.w ip,[ip,#12]
 cmp.w ip,#1
 bne.w old_rx
 cmp r1,#0xe0
 blo legacy
 cmp r1,#0xe5
 bhi.w old_rx
 ldr r3,=0x1000fa40
 cmp r1,#0xe5
 beq eff
 cmp r0,#0x50
 bne.w end_rx
 cmp r1,#0xe0
 it eq
 strbeq r2,[r3,#19]
 cmp r1,#0xe1
 it eq
 strbeq r2,[r3,#20]
 b.w end_rx
eff:
 cmp r0,#0x50
 itt eq
 strbeq r2,[r3,#21]
 beq.w end_rx
 ldr r0,=0x20000b87
 ldrb r1,[r3,#17]
 cbnz r1,brand_ok
 ldrb r1,[r0]
 strb r1,[r3,#18]
brand_ok:
 movs r1,#1
 strb r1,[r0]
 strb r1,[r3,#17]
 // Dispatch via the sleep build's accepted B9 path, preserving its timer reset.
 movs r1,#0xb9
 b.w old_rx
legacy:
 cmp r1,#0xb9
 beq restore
 cmp r1,#0xc0
 bne.w old_rx
restore:
 push {r0-r3,ip,lr}
 bl stock_brand
 pop {r0-r3,ip,lr}
 b.w old_rx
.ltorg
