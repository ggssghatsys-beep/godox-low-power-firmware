.syntax unified
.cpu cortex-m4
.thumb
.section .text.hooks,"ax",%progbits
.global api,pack,after_fifo
.thumb_func
api:
    b.w get
    b.w set
    b.w boot
    b.w poll_fast
    b.w pack
    b.w after_fifo
    b.w gate_d5
    b.w gate_normal
    b.w gate_fast
    b.w gate_pulse
    b.w fifo_byte
    b.w drawer
    b.w key_exit
    b.w sync_end
    b.w refresh
    b.w settings_test
.thumb_func
pack:
    // r0 already contains the native wire address modulo 256.
    cmp r1,#0xbd
    bne 1f
    uxtb r0,r0
    cmp r0,#13
    bne 1f
    push {r0,r1,r3,lr}
    mov r0,r2
    mov r1,lr
    bl native_d
    mov r2,r0
    cmp r2,#255
    pop {r0,r1,r3,lr}
    it hi
    bxhi lr
1:  strb r0,[r3,#1]
    strb r1,[r3,#2]
    b.w pack_tail
.thumb_func
after_fifo:
    push {r4,lr}
    bl finish_tx
    pop {r4,lr}
    b.w observed

.macro admission test
    push {r0-r3,r12,lr}
    movs r0,#\test
    bl trigger
    cmp r0,#0
    pop {r0-r3,r12,lr}
    it eq
    bxeq lr
.endm
.thumb_func
gate_d5:
    cmp r0,#9
    bne 1f
    admission 1
    b 2f
1:  cmp r0,#0x19
    bne 2f
    admission 0
2:  movs r2,#0xd5
    ldr r1,=0x20000863
    b.w d5_tail
.thumb_func
gate_normal:
    cmp r1,#0xb4
    bne 1f
    admission 0
1:  mov.w r12,#0xa9
    b.w normal_tail
.thumb_func
gate_fast:
    cmp r1,#0xb4
    bne 1f
    admission 0
1:  mov.w r12,#0xa9
    b.w fast_tail
.thumb_func
gate_pulse:
    admission 0
    push {r4,r5,r6,lr}
    bl start_tx
    b.w pulse_tail

.thumb_func
fifo_byte:
    ldr r2,=0x1000fc80
    strb r0,[r2,r4]
    b.w r2_fifo_byte

.thumb_func
drawer:
    strb r0,[r3]
    bl prepare
    b.w drawer_tail
.thumb_func
key_exit:
    strb r0,[r1]
    b.w prepare
.thumb_func
sync_end:
    mov.w r0,#500
    ldr r1,=0x0803042f
    cmp lr,r1
    beq.w delay
    push {r4,lr}
    bl delay
    pop {r4,lr}
    b.w prepare

.thumb_func
refresh:
    push {r4,lr}
    bl prepare
    pop {r4,lr}
    push.w {r4-r11,lr}
    b.w refresh_tail

// Ordinary Gr foreground tick. Preserve LR for R2's own return to the scheduler.
.thumb_func
poll_fast:
    ldr r0,=0x1000fc5e
    ldrb r0,[r0]
    cbnz r0,1f
    ldr r0,=0x20000af9
    ldrb r0,[r0]
    and r0,r0,#3
    cmp r0,#2
    bne.w r2_poll
1:  b.w poll

.section .linkcode,"ax",%progbits
.thumb_func
settings_test:
    bl test_preflight
    cmp r0,#0
    beq.w test_local
    ldr r0,=0x200009f6
    movs r1,#0xc0
    b.w test_sender
