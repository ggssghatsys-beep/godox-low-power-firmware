// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m0
#include "x5.inc"

.section .seg_80028d8,"ax",%progbits
seg_80028d8:
    subs r0, #0x10

.section .seg_800292e,"ax",%progbits
seg_800292e:
    nop

.section .seg_8002a5e,"ax",%progbits
seg_8002a5e:
    nop

.section .seg_8002e4a,"ax",%progbits
seg_8002e4a:
    nop

.section .seg_8005fa4,"ax",%progbits
seg_8005fa4:
    bl copy_config

.section .seg_8006a58,"ax",%progbits
seg_8006a58:
    bl channel_zero

.section .seg_8006ace,"ax",%progbits
seg_8006ace:
    bl channel_one

.section .seg_800920e,"ax",%progbits
seg_800920e:
    bl receive_config

.section .seg_80097a8,"ax",%progbits
seg_80097a8:
    config_entry r0, r3, r4, 0x20000531, 0x08008ff1
    push {r4, r5, r6, lr}
    mov r5, r2
    mov r4, r0
    ldr r0, loc_800986c
    ldrb r0, [r0]
    cmp r1, #0xb9
    bne loc_80097fa
    cmp r0, #0xa5
    bne loc_80097fa
    cmp r4, #0x50
    bne loc_8009800
    movs r6, #0
    b loc_8009838
loc_80097fa:
    mov r0, r4
    mov r2, r5
    b loc_8009866
loc_8009800:
    movs r0, #0xa
    mvns r0, r0
    cmp r3, #0
    beq loc_800980a
    adds r0, #9
loc_800980a:
    adds r0, r0, r5
    asrs r1, r0, #0x1f
    mov r2, r0
    eors r2, r1
    subs r1, r2, r1
    ldr r2, loc_8009870
    muls r2, r1, r2
    ldr r1, loc_8009874
    adds r1, r2, r1
    lsrs r1, r1, #0xe
    rsbs r6, r1, #0
    movs r2, #0x6f
    mvns r2, r2
    cmp r6, r2
    bgt loc_800982a
    mov r6, r2
loc_800982a:
    cmp r0, #0
    bmi loc_8009830
    mov r6, r1
loc_8009830:
    adds r6, #0x70
    cmp r6, #0xff
    blo loc_8009838
    movs r6, #0xff
loc_8009838:
    movs r0, #0x40
    orrs r3, r0
    movs r0, #0x50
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
    beq loc_800986a
    movs r0, #0x14
    bl delay_us
    movs r1, #0xe5
    mov r0, r4
    mov r2, r6
loc_8009866:
    bl send_prop
loc_800986a:
    pop {r4, r5, r6, pc}
loc_800986c:
    .word 0x20000541
loc_8009870:
    .word 0x00003334
loc_8009874:
    .word 0x0000199a
