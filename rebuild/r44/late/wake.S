/*
 * 同一个汇编单元，定制版和通用版分别放入独立节区。
 * 位置和立即数均由底座.py 校验母版后传入。只接受原生测光确认点。
 */
.syntax unified
.cpu cortex-m0
.thumb
.macro X5N_WAKE name, custom
.if \custom
/* 首条半字用掉定制原有 2B 对齐空隙，余下代码和池均按字对齐。 */
.section .\name\()_head,"ax",%progbits
.p2align 1
.else
.section .\name,"ax",%progbits
.p2align 2
.endif
.global \name\()_rise, \name\()_tail, \name\()_mark, \name\()_miss
.type \name\()_rise,%function
.thumb_func
\name\()_rise:
    movs  r0,#1                     /* 6336..38 原操作，r6 指向测光标志 */
.if \custom
.section .\name,"ax",%progbits
.p2align 2
.endif
0:  strb  r0,[r6]
    ldrb  r1,[r6,#ATTACHED]
    cmp   r1,#1
    bne   1f
    ldr   r1,2f
    ldrb  r2,[r1,#FIELD]
    lsls  r3,r2,#REUSE             /* 尚有未尝试的资格时复用原相位 */
    eors  r2,r3
    lsrs  r2,r2,#PHASE
    lsls  r2,r2,#PHASE
    adds  r2,#ARMED                 /* 仅取最高位并翻转，其余放本次资格 */
    strb  r2,[r1,#FIELD]
    ldr   r1,3f
    strb  r0,[r1]
1:  bx    lr
.size \name\()_rise, 2 + (. - 0b)

.type \name\()_tail,%function
.thumb_func
\name\()_tail:
    ldr   r1,2f
    ldrb  r0,[r1,#FIELD]
    /* LSLS 的 C 是资格位，Z 表示剩余次数为零。实发未答由 6ef8 单独结算。
     * 这里只跟进仍按住且尚有次数的未尝试请求，保留 D0 变化的优先级。 */
    lsls  r2,r0,#COUNT_SIGN
    bls   1f
    ldr   r2,3f
    ldrb  r3,[r2,#LEVEL]
    cmp   r3,#0
    beq   1f
    strb  r3,[r2]
    subs  r0,#1
    strb  r0,[r1,#FIELD]
1:
.if \custom
    .type x5n_next,%function
    b.n   x5n_next
.else
    b.n   4f
.endif
.size \name\()_tail, .-\name\()_tail

.type \name\()_mark,%function
.thumb_func
\name\()_mark:
    ldr   r3,2f                     /* 9566 原动作，恢复判重影子指针 */
    ldrb  r2,[r1,#FIELD]
    lsls  r2,r2,#METER_SIGN
    bpl   1f                        /* 真实测光低，保留原生或 GX 配置 */
    lsrs  r2,r2,#METER_SIGN
    ldrb  r4,[r3,#FIELD]
    lsrs  r4,r4,#PHASE
    lsls  r4,r4,#PHASE
    adds  r4,#NEW_HIGH
    orrs  r2,r4
    strb  r2,[r1,#FIELD]
1:  pop   {r0,r4,r5,r6,r7}          /* 9564 原动作，仍在 9568 清索引 */
    bx    lr
.size \name\()_mark, .-\name\()_mark

/* 真实 B0 收尾。通用版仅接替原 6ef8 的 BL，先原封执行 71ac。
 * 定制版由既有 6ef8 失答分支进入，不重复调用 71ac，原掩码在 r3。
 * 只有高帧且仍带本次资格才结算。剩余为零时也登记实发，但不再催下一轮。
 * r6 指向实际 B0，r7 在无答时等于 1。无栈叶函数只借用 r0/r1/r2。 */
.type \name\()_miss,%function
.thumb_func
\name\()_miss:
.if !\custom
    push  {r4,lr}
    .type x5n_native_close,%function
    bl    x5n_native_close
    cmp   r7,#0
    beq   6f
.endif
    ldrb  r2,[r6,#FIELD]
    lsls  r2,r2,#METER_SIGN
    bpl   6f
    ldr   r1,2f
    ldrb  r0,[r1,#FIELD]
    lsls  r2,r0,#COUNT_SIGN
    bcc   6f
    beq   5f
    ldr   r2,3f
    strb  r7,[r2]
    subs  r0,#1
5:  subs  r0,#EXTRA
    strb  r0,[r1,#FIELD]
6:
.if \custom
    bx    lr
.else
    pop   {r4,pc}
.endif
.size \name\()_miss, .-\name\()_miss
.balign 4
2:  .word PREVIOUS
3:  .word DUE
.if !\custom
4:  ldr   r0,5f                     /* 通用版原生入口在窄跳范围外 */
    bx    r0
5:  .word GENERIC_TAIL+1
.endif
.endm

X5N_WAKE x5n_general, 0
/* C17 复接复制段，24 字节继承自原 7a98 计数。 */
#define COUNT 24
#include "rejoin.S"
