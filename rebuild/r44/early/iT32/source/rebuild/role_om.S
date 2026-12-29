// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m0
#include "x5.inc"

.section .seg_800288a,"ax",%progbits
seg_800288a:
    nop

.section .seg_800289a,"ax",%progbits
seg_800289a:
    movs r2, r0

.section .seg_80028aa,"ax",%progbits
seg_80028aa:
    nop

.section .seg_80028dc,"ax",%progbits
seg_80028dc:
    movs r0, r2

.section .seg_80028ec,"ax",%progbits
seg_80028ec:
    nop

.section .seg_8002a18,"ax",%progbits
seg_8002a18:
    movs r0, #0
    subs r1, #0x1e
    bls #0

.section .seg_8002a32,"ax",%progbits
seg_8002a32:
    movs r2, r0

.section .seg_8002a48,"ax",%progbits
seg_8002a48:
    movs r2, r0

.section .seg_8002a5a,"ax",%progbits
seg_8002a5a:
    nop

.section .seg_8002e42,"ax",%progbits
seg_8002e42:
    nop

.section .seg_8005efc,"ax",%progbits
seg_8005efc:
    bl copy_config

.section .seg_8006044,"ax",%progbits
seg_8006044:
    bl channel_zero

.section .seg_80060be,"ax",%progbits
seg_80060be:
    bl channel_one

.section .seg_80088ae,"ax",%progbits
seg_80088ae:
    bl receive_config

.section .seg_8008e64,"ax",%progbits
seg_8008e64:
    config_entry r3, r4, r7, 0x20000481, 0x080086a5
    push {r4, r5, r6, lr}
    mov r5, r2
    mov r4, r0
    ldr r0, loc_8008f28
    ldrb r0, [r0]
    cmp r1, #0xb9
    bne loc_8008eb6
    cmp r0, #0xa5
    bne loc_8008eb6
    cmp r4, #0x50
    bne loc_8008ebc
    movs r6, #0
    b loc_8008ef4
loc_8008eb6:
    mov r0, r4
    mov r2, r5
    b loc_8008f20
loc_8008ebc:
    movs r0, #9
    mvns r0, r0
    cmp r3, #0
    beq loc_8008ec6
    adds r0, r0, #1
loc_8008ec6:
    adds r0, r0, r5
    asrs r1, r0, #0x1f
    mov r2, r0
    eors r2, r1
    subs r1, r2, r1
    ldr r2, loc_8008f2c
    muls r2, r1, r2
    ldr r1, loc_8008f30
    adds r1, r2, r1
    lsrs r1, r1, #0xe
    rsbs r6, r1, #0
    movs r2, #0x6f
    mvns r2, r2
    cmp r6, r2
    bgt loc_8008ee6
    mov r6, r2
loc_8008ee6:
    cmp r0, #0
    bmi loc_8008eec
    mov r6, r1
loc_8008eec:
    adds r6, #0x70
    cmp r6, #0xff
    blo loc_8008ef4
    movs r6, #0xff
loc_8008ef4:
    movs r0, #0x50
    orrs r3, r0
    movs r1, #0xe0
    mov r2, r3
    bl send_prop
    movs r0, #0x14
    bl delay_us
    movs r1, #0xb9
    mov r0, r4
    mov r2, r5
    bl send_prop
    cmp r4, #0x50
    beq loc_8008f24
    movs r0, #0x14
    bl delay_us
    movs r1, #0xe5
    mov r0, r4
    mov r2, r6
loc_8008f20:
    bl send_prop
loc_8008f24:
    pop {r4, r5, r6, pc}
    mov r8, r8
loc_8008f28:
    .word 0x20000491
loc_8008f2c:
    .word 0x00003334
loc_8008f30:
    .word 0x0000199a
