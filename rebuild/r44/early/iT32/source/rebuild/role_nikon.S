// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m0
#include "x5.inc"

.section .seg_80028fa,"ax",%progbits
seg_80028fa:
    ldrb r2, [r2]
    sxtb r2, r2
    movs r3, #0x1e
    subs r2, r3, r2
    lsls r2, r2, #1
    adds r0, r0, r2
    sxtb r1, r1
    movs r2, #0x12
    subs r1, r2, r1
    lsls r1, r1, #1
    adds r0, r0, r1
    ldr r2, [pc, #0x30]
    ldrb r2, [r2]
    movs r3, #0x60
    subs r2, r3, r2
    lsls r2, r2, #1
    adds r0, r0, r2
    subs r0, #0xc8
    bpl loc_8002922
    movs r0, #0
loc_8002922:
    cmp r0, #0xff
    bls loc_8002928
    movs r0, #0xff
loc_8002928:
    sxth r0, r0
    bx lr
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop
    nop

.section .seg_800294e,"ax",%progbits
seg_800294e:
    ldrb r2, [r2]
    sxtb r2, r2
    movs r3, #0x1e
    subs r2, r3, r2
    lsls r2, r2, #1
    adds r0, r0, r2
    sxtb r1, r1
    movs r2, #0x12
    subs r1, r2, r1
    lsls r1, r1, #1
    adds r0, r0, r1
    ldr r2, [pc, #0x30]
    ldrb r2, [r2]
    movs r3, #0x60
    subs r2, r3, r2
    lsls r2, r2, #1
    adds r0, r0, r2
    subs r0, #0x38
    cmp r0, #0xc0
    bge loc_8002978
    movs r0, #0xc0
loc_8002978:
    movs r1, #0xff
    adds r1, #0x80
    cmp r0, r1
    ble loc_8002982
    mov r0, r1
loc_8002982:
    uxtb r0, r0
    bx lr
    nop
    nop
    nop
    nop
    nop
    nop
    nop

.section .seg_8002ce6,"ax",%progbits
seg_8002ce6:
    nop

.section .seg_8005ec8,"ax",%progbits
seg_8005ec8:
    bl copy_config

.section .seg_800660a,"ax",%progbits
seg_800660a:
    bl channel_zero

.section .seg_800667e,"ax",%progbits
seg_800667e:
    bl channel_one

.section .seg_8008d58,"ax",%progbits
seg_8008d58:
    bl receive_config

.section .seg_8009264,"ax",%progbits
seg_8009264:
    config_entry r6, r3, r5, 0x20000565, 0x08008b61
    push {r4, r5, r6, lr}
    mov r5, r2
    mov r4, r0
    ldr r0, loc_8009338
    ldrb r0, [r0]
    cmp r1, #0xb9
    bne loc_80092b6
    cmp r0, #0xa5
    bne loc_80092b6
    cmp r4, #0x50
    bne loc_80092bc
    movs r6, #0
    b loc_8009304
loc_80092b6:
    mov r0, r4
    mov r2, r5
    b loc_8009332
loc_80092bc:
    uxtb r1, r5
    movs r0, #0x80
    eors r0, r1
    movs r1, #0x4a
    mvns r2, r1
    mov r1, r2
    adds r1, #0x10
    cmp r3, #0
    beq loc_80092d0
    mov r1, r2
loc_80092d0:
    mov r2, r5
    beq loc_80092d6
    mov r2, r0
loc_80092d6:
    adds r0, r1, r2
    asrs r1, r0, #0x1f
    mov r2, r0
    eors r2, r1
    subs r1, r2, r1
    ldr r2, loc_800933c
    muls r2, r1, r2
    ldr r1, loc_8009340
    adds r1, r2, r1
    lsrs r1, r1, #0xb
    rsbs r6, r1, #0
    movs r2, #0x6f
    mvns r2, r2
    cmp r6, r2
    bgt loc_80092f6
    mov r6, r2
loc_80092f6:
    cmp r0, #0
    bmi loc_80092fc
    mov r6, r1
loc_80092fc:
    adds r6, #0x70
    cmp r6, #0xff
    blo loc_8009304
    movs r6, #0xff
loc_8009304:
    movs r0, #0x30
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
    beq loc_8009336
    movs r0, #0x14
    bl delay_us
    movs r1, #0xe5
    mov r0, r4
    mov r2, r6
loc_8009332:
    bl send_prop
loc_8009336:
    pop {r4, r5, r6, pc}
loc_8009338:
    .word 0x20000575
loc_800933c:
    .word 0x00000556
loc_8009340:
    .word 0x000002ab
