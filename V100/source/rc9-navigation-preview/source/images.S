.syntax unified
.cpu cortex-m4
.thumb

.section .image_hook,"ax"
    b.w decode_indices

.section .image_code,"ax"
.thumb_func
decode_indices:
    addw r7,r6,#768
    ldr r1,=picture_a
    cmp r6,r1
    beq 1f
    ldr r1,=picture_b
    cmp r6,r1
    bne.w native_indices
    movs r4,#107
    b 2f
1:  movs r4,#112
2:  add r5,r0             // one past the RGB565+A output
3:  ldrb r1,[r7],#1
    movs r3,#1
    cmp r1,#128
    blo 4f
    and r3,r1,#63
    adds r3,#1
    cmp r1,#192
    ite hs
    movhs r1,r4
    movlo r1,#0
4:  add.w r1,r1,r1,lsl #1
    add r1,r6
    ldrb r2,[r1]
    ldrb.w ip,[r1,#1]
    ldrb r1,[r1,#2]
5:  strb r2,[r0],#1
    strb ip,[r0],#1
    strb r1,[r0],#1
    subs r3,#1
    bne 5b
    cmp r0,r5
    blo 3b
    b.w native_success
    .ltorg
