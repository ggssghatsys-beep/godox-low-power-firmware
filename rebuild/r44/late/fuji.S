/* 仅适配已锁 X5F 的 PB8 确认脱离。接收端只认通过校验的原生 D0 影子。
 * 入口 r7=连接、r6=组模式表、r4=0、r5=1，r0=总模式指针，各入口指令见交接。
 * 原判据 ldrb r1,[r7]; cmp r1,#1。返回 NE 保留 A，EQ 执行旧覆盖。
 * 镜像首字节为 D0 帧头，原机仅用于整帧比较。摘下后令下次有效帧重新解析。
 * 常量与字段取自 71d8/67d8、9108/87c4 及灯端手动强度 0..100 边界。
 */
.syntax unified
.cpu cortex-m0
.thumb
.equ D0, 0xd0
.equ MANUAL, 1
.equ TOP_POWER, 15
.equ A_MODE, 16
.equ A_POWER, 17
.equ LAST_POWER, 100
.equ CACHE_MODE, 1
.equ CACHE_POWER, 7
.equ CACHE_ENABLED, 27
#include "首高.S"
.macro handoff slot,mode
.section .site_\slot, "ax"
.balign 2
.thumb_func
.global site_\slot
site_\slot:
    bl detach_\slot
.size site_\slot, . - site_\slot
.section .part_\slot, "ax"
.balign 4
.thumb_func
.global detach_\slot
detach_\slot:
    push {r2,r3}
    /* F 的入参 r2、O 的 r1 都保留低两位的原始模式。 */
    .ifc \mode,r2
    mov r1,r2
    .endif
    /* 在唯一确认点消费后作废。SP 与真实调用方不符时退回最后有效 D0。 */
    ldr r3,=vectors
    ldr r3,[r3]
    add r2,sp,#(MAIN_FRAME+PB_FRAME+TEMP_FRAME)
    cmp r3,r2
    bne .Lno_high
    ldr r0,[sp,#(PB_FRAME+TEMP_FRAME)]
    str r4,[sp,#(PB_FRAME+TEMP_FRAME)]
    b .Lread_shadow
.Lno_high:
    movs r0,#0
.Lread_shadow:
    ldr r3,=shadow_\slot
    ldrb r2,[r3]
    strb r4,[r3]
    cmp r2,#D0
    bne 4f
    cmp r1,#MANUAL
    bhi 4f
    ldrb r1,[r7]
    cmp r1,#1
    bne 4f
    ldrb r2,[r3,#3]
    lsls r2,r2,#30
    lsrs r2,r2,#30
    cmp r2,#MANUAL
    bhi 4f
    ldrb r1,[r3,#1]
    lsrs r1,r1,#4
    beq 1f
    /* 已确认的主控 A 组，模式、启用、功率同时吻合才保留。 */
    cmp r1,#1
    bne 4f
    ldrb r1,[r3,#A_MODE]
    cmp r1,#MANUAL
    bne 4f
    ldrb r2,[r6,#CACHE_MODE]
    cmp r2,r1
    bne 4f
    ldrb r2,[r6,#CACHE_ENABLED]
    cmp r2,#1
    bne 4f
    ldrb r1,[r3,#A_POWER]
    cmp r1,#LAST_POWER
    bhi 4f
    ldrb r2,[r6,#CACHE_POWER]
    cmp r2,r1
    bne 4f
    b 3f
1:
    /* 单灯只信本次合体最后有效的机顶值。TTL 不把补偿当作 M 功率。 */
    cmp r2,#MANUAL
    beq .Llatest
    /* 仅末笔已经为单灯 TTL 且首高有同一连接的 M，才使用首高原值。
     * 持续合体的 TTL 或滤波期间恢复接触均无此值。最后明确的 M 始终优先。 */
    subs r0,#1
    cmp r0,#LAST_POWER
    bhi 2f
    movs r2,#MANUAL
    strb r0,[r6,#CACHE_POWER]
    b 2f
.Llatest:
    ldrb r1,[r3,#TOP_POWER]
    cmp r1,#LAST_POWER
    bhi 4f
    strb r1,[r6,#CACHE_POWER]
2:
    strb r2,[r6,#CACHE_MODE]
3:
    ldrb r1,[r7]
    cmp r4,r5
    b 5f
4:
    ldrb r1,[r7]
    cmp r1,#1
5:
    ldr r0,=global_mode
    pop {r2,r3}
    bx lr
.size detach_\slot, . - detach_\slot
.ltorg
.endm
handoff F,r2
