// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m0
#include "x5.inc"

.section .seg_8003372,"ax",%progbits
seg_8003372:
    nop

.section .seg_80066d4,"ax",%progbits
seg_80066d4:
    bl copy_config

.section .seg_8007058,"ax",%progbits
seg_8007058:
    bl channel_zero

.section .seg_80071c6,"ax",%progbits
seg_80071c6:
    bl channel_one

.section .seg_800ab44,"ax",%progbits
seg_800ab44:
    bl receive_config

.section .seg_800b030,"ax",%progbits
seg_800b030:
    config_entry r0, r6, r7, 0x20000469, 0x0800a8cd
    push {r4, r5, r6, lr}
    mov r5, r2
    mov r4, r0
    ldr r0, loc_800b0e0
    ldrb r0, [r0]
    cmp r1, #0xb9
    bne loc_800b08c
    cmp r0, #0xa5
    bne loc_800b08c
    ldr r0, loc_800b0e4
    ldrb r1, [r0]
    subs r1, #0x1a
    rsbs r2, r1, #0
    adcs r2, r1
    cmp r4, #0x50
    bne loc_800b092
    movs r6, #0
    b loc_800b0b0
loc_800b08c:
    mov r0, r4
    mov r2, r5
    b loc_800b0da
loc_800b092:
    mov r1, r0
    adds r1, #0x34
    cmp r3, #0
    bne loc_800b09c
    adds r1, r4, r1
loc_800b09c:
    ldrb r1, [r1]
    adds r0, r0, r4
    movs r3, #0x28
    ldrsb r0, [r0, r3]
    subs r6, r1, r0
    asrs r0, r6, #0x1f
    bics r6, r0
    cmp r6, #0xff
    blt loc_800b0b0
    movs r6, #0xff
loc_800b0b0:
    adds r2, #0x10
    movs r0, #0x50
    movs r1, #0xe0
    bl send_prop
    movs r0, #0x14
    bl delay_us
    movs r1, #0xb9
    mov r0, r4
    mov r2, r5
    bl send_prop
    cmp r4, #0x50
    beq loc_800b0de
    movs r0, #0x14
    bl delay_us
    movs r1, #0xe5
    mov r0, r4
    mov r2, r6
loc_800b0da:
    bl send_prop
loc_800b0de:
    pop {r4, r5, r6, pc}
loc_800b0e0:
    .word 0x20000479
loc_800b0e4:
    .word 0x20000154
