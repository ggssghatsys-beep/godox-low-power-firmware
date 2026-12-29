/* 仅 X5F。90bc 为 5aec 唯一调用，9020 主循环压两字，5aec 压六字。
 * 首字由 907a 用作时钟读回，进入 90a0 后不再活跃。不改变帧布局。
 * 先看 PB8，再在将要触及栈字时按真实初始向量复核。早于第一个高的旧值不可用。
 * r0、r7 为被覆盖的两条原 LDR 目的寄存器。其他通用寄存器和 SP 不变。
 */
.equ PB_FRAME, 6*4
.equ MAIN_FRAME, 2*4
.equ TEMP_FRAME, 2*4
.equ HIGH_COUNT, 5
.section .sample_site, "ax"
.balign 2
.thumb_func
.global edge_site
edge_site:
    bl first_high
.size edge_site, . - edge_site
.section .sample, "ax"
.balign 4
.thumb_func
.global first_high
first_high:
    beq .Llow
    ldr r7,=sample_counter
    ldrb r0,[r7,#HIGH_COUNT]
    cmp r0,#0
    bne .Lhigh_done
    ldr r7,=vectors
    ldr r7,[r7]
    add r0,sp,#(MAIN_FRAME+PB_FRAME)
    cmp r7,r0
    bne .Lhigh_done
    str r4,[sp,#PB_FRAME]
    ldr r7,=contact
    ldrb r0,[r7]
    cmp r0,#1
    bne .Lhigh_done
    ldr r7,=shadow_F
    ldrb r0,[r7]
    cmp r0,#D0
    bne .Lhigh_done
    ldrb r0,[r7,#1]
    lsrs r0,r0,#4
    bne .Lhigh_done
    ldrb r0,[r7,#3]
    lsls r0,r0,#30
    lsrs r0,r0,#30
    cmp r0,#MANUAL
    bne .Lhigh_done
    ldrb r0,[r7,#TOP_POWER]
    cmp r0,#LAST_POWER
    bhi .Lhigh_done
    adds r0,#1
    str r0,[sp,#PB_FRAME]
.Lhigh_done:
    movs r0,#1
    b .Ldone
.Llow:
    ldr r7,=sample_counter
    ldrb r0,[r7,#HIGH_COUNT]
    cmp r0,#0
    beq .Ldone
    ldr r7,=vectors
    ldr r7,[r7]
    add r0,sp,#(MAIN_FRAME+PB_FRAME)
    cmp r7,r0
    bne .Llow_done
    str r4,[sp,#PB_FRAME]
.Llow_done:
    movs r0,#0
.Ldone:
    cmp r0,#0
    ldr r7,=contact
    ldr r0,=sample_counter
    bx lr
.size first_high, . - first_high
.ltorg
