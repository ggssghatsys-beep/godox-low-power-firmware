// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m0
#include "x5.inc"

.section .seg_80028d2,"ax",%progbits
seg_80028d2:
    movs r2, #0
    subs r0, #0x1e
    bls #0

.section .seg_80028fa,"ax",%progbits
seg_80028fa:
    movs r1, r0

.section .seg_800291e,"ax",%progbits
seg_800291e:
    bl fn_8009300
    nop

.section .seg_800296c,"ax",%progbits
seg_800296c:
    bl fn_800930c

.section .seg_8002978,"ax",%progbits
seg_8002978:
    movs r2, #0
    subs r0, #0x1e
    bls #0

.section .seg_80029ba,"ax",%progbits
seg_80029ba:
    movs r2, #0
    subs r0, #0x1e
    bls #0

.section .seg_80029f6,"ax",%progbits
seg_80029f6:
    movs r1, #0
    subs r0, #0x1e
    bls #0

.section .seg_8002a0e,"ax",%progbits
seg_8002a0e:
    nop

.section .seg_8002a38,"ax",%progbits
seg_8002a38:
    movs r2, #0
    subs r0, #0x1e
    bls #0

.section .seg_8002f4e,"ax",%progbits
seg_8002f4e:
    nop

.section .seg_80061f8,"ax",%progbits
seg_80061f8:
    bl copy_config

.section .seg_8006a40,"ax",%progbits
seg_8006a40:
    bl channel_zero

.section .seg_8006ac4,"ax",%progbits
seg_8006ac4:
    bl channel_one

.section .seg_8008de6,"ax",%progbits
seg_8008de6:
    bl receive_config

.section .seg_8009300,"ax",%progbits
seg_8009300:
    subs r0, r2, r0
    subs r0, r0, r1
    bpl loc_8009308
    movs r0, #0
loc_8009308:
    uxth r1, r0
    bx lr
    subs r0, r1, r0
    bpl loc_8009312
    movs r0, #0
loc_8009312:
    uxth r2, r0
    bx lr
    .space 2,0xff
    config_entry r0, r3, r4, 0x200004cd, 0x08008bd9
    push {r4, r5, r6, lr}
    mov r5, r2
    mov r4, r0
    ldr r0, loc_80093dc
    ldrb r0, [r0]
    cmp r1, #0xb9
    bne loc_800936a
    cmp r0, #0xa5
    bne loc_800936a
    cmp r4, #0x50
    bne loc_8009370
    movs r6, #0
    b loc_80093a8
loc_800936a:
    mov r0, r4
    mov r2, r5
    b loc_80093d6
loc_8009370:
    movs r0, #9
    mvns r0, r0
    cmp r3, #0
    beq loc_800937a
    adds r0, r0, #5
loc_800937a:
    adds r0, r0, r5
    asrs r1, r0, #0x1f
    mov r2, r0
    eors r2, r1
    subs r1, r2, r1
    ldr r2, loc_80093e0
    muls r2, r1, r2
    ldr r1, loc_80093e4
    adds r1, r2, r1
    lsrs r1, r1, #0xe
    rsbs r6, r1, #0
    movs r2, #0x6f
    mvns r2, r2
    cmp r6, r2
    bgt loc_800939a
    mov r6, r2
loc_800939a:
    cmp r0, #0
    bmi loc_80093a0
    mov r6, r1
loc_80093a0:
    adds r6, #0x70
    cmp r6, #0xff
    blo loc_80093a8
    movs r6, #0xff
loc_80093a8:
    movs r0, #0x60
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
    beq loc_80093da
    movs r0, #0x14
    bl delay_us
    movs r1, #0xe5
    mov r0, r4
    mov r2, r6
loc_80093d6:
    bl send_prop
loc_80093da:
    pop {r4, r5, r6, pc}
loc_80093dc:
    .word 0x200004dd
loc_80093e0:
    .word 0x00003334
loc_80093e4:
    .word 0x0000199a
