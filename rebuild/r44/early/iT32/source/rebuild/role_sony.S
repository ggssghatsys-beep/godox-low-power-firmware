// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m0
#include "x5.inc"

.section .seg_80030f6,"ax",%progbits
seg_80030f6:
    nop

.section .seg_8006ab8,"ax",%progbits
seg_8006ab8:
    bl copy_config

.section .seg_8007c52,"ax",%progbits
seg_8007c52:
    bl channel_zero

.section .seg_8007cca,"ax",%progbits
seg_8007cca:
    bl channel_one

.section .seg_800b8b6,"ax",%progbits
seg_800b8b6:
    bl receive_config

.section .seg_800bd64,"ax",%progbits
seg_800bd64:
    config_entry r2, r4, r5, 0x20000695, 0x0800b57d
    push {r4, r5, r6, lr}
    mov r5, r2
    mov r4, r0
    ldr r0, loc_800be30
    ldrb r0, [r0]
    cmp r1, #0xb9
    bne loc_800bdb6
    cmp r0, #0xa5
    bne loc_800bdb6
    cmp r3, #0
    beq loc_800bdbc
    movs r2, #0x21
    b loc_800bdc8
loc_800bdb6:
    mov r0, r4
    mov r2, r5
    b loc_800be2a
loc_800bdbc:
    ldr r0, loc_800be34
    ldrb r2, [r0]
    subs r2, #0x3c
    subs r0, r2, #1
    sbcs r2, r0
    adds r2, #0x20
loc_800bdc8:
    cmp r4, #0x50
    bne loc_800bdd0
    movs r6, #0
    b loc_800be02
loc_800bdd0:
    cmp r5, #0x11
    blt loc_800bdda
    mov r0, r5
    subs r0, #0x11
    b loc_800bdde
loc_800bdda:
    movs r0, #0x11
    subs r0, r0, r5
loc_800bdde:
    ldr r1, loc_800be38
    muls r1, r0, r1
    ldr r0, loc_800be3c
    adds r0, r1, r0
    lsrs r0, r0, #0xe
    rsbs r6, r0, #0
    movs r1, #0x6f
    mvns r1, r1
    cmp r6, r1
    bgt loc_800bdf4
    mov r6, r1
loc_800bdf4:
    cmp r5, #0x11
    blt loc_800bdfa
    mov r6, r0
loc_800bdfa:
    adds r6, #0x70
    cmp r6, #0xff
    blo loc_800be02
    movs r6, #0xff
loc_800be02:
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
    beq loc_800be2e
    movs r0, #0x14
    bl delay_us
    movs r1, #0xe5
    mov r0, r4
    mov r2, r6
loc_800be2a:
    bl send_prop
loc_800be2e:
    pop {r4, r5, r6, pc}
loc_800be30:
    .word 0x200006a5
loc_800be34:
    .word 0x200003fb
loc_800be38:
    .word 0x00003334
loc_800be3c:
    .word 0x0000199a
