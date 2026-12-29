/* R native prologue already filtered the wire group and saved r4-r6,lr.
   R retains the selector in r3 for some original cases. */
.syntax unified
.thumb
.cpu cortex-m4
.global rx
.thumb_func
rx:
    ldr.w ip, =0x1000fc00
    ldrb.w ip, [ip]
    tst.w ip, #1
    bne native
    cmp r1, #0xe0
    blo legacy
    cmp r1, #0xe5
    bhi native
    ldr.w ip, =0x1000fc00
    cmp r0,#0x50
    bne direct
    cmp r1,#0xe0
    it eq
    strbeq.w r2,[ip,#3]
    cmp r1,#0xe1
    it eq
    strbeq.w r2,[ip,#4]
    cmp r1,#0xe5
    it eq
    strbeq.w r2,[ip,#5]
    b.w end_rx
direct:
    cmp r1,#0xe5
    bne.w end_rx
    ldr r0,=0x20000b3d
    ldrb r0,[r0]
    cmp r0,#16
    bhi.w end_rx
    ldr r0,=0x20000b89
    ldrb.w r1,[ip,#1]
    cbnz r1,active
    ldrb r1,[r0]
    strb.w r1,[ip,#2]
active:
    movs r1,#1
    strb r1,[r0]
    strb.w r1,[ip,#1]
    movs r1,#0xb9
    b native
legacy:
    cmp r1,#0xb9
    beq restore
    cmp r1,#0xc0
    bne native
restore:
    push {r0-r3,ip,lr}
    bl stock_brand
    pop {r0-r3,ip,lr}
native:
    sub.w r0,r1,#0xb0
    b.w resume_rx
.ltorg
