/* 仅限 C17-01 的 5ac6。前序 5ac2 组帧在两个比较出口均保留
 * r1=实际数据，r3=历史影子。握手失答没有投递 B0，故仅第 FIELD
 * 个字节仍以原来的 ACK/实发/新按判据为准，复制本身不读写这个字节。
 * COUNT 与 FIELD 来自原 7a98 计数和现有测光偏移，在复接.py 复核原像。
 * 其余复制方向与末条 CMP 的条件码保持。计数不会越过 COUNT，省去 UXTB。*/
.syntax unified
.cpu cortex-m0
.thumb
.macro REJOIN name
.section .\name,"ax",%progbits
.p2align 1
.globl \name
.type \name,%function
.thumb_func
\name:
    mov  r2, r1
    mov  r1, r3
    movs r0, #0
1:  cmp  r0, #FIELD
    beq  2f
    ldrb r3, [r2, r0]
    strb r3, [r1, r0]
2:  adds r0, #1
    cmp  r0, #COUNT
    blo  1b
    bx   lr
.size \name, .-\name
.endm
REJOIN x5n_general_rejoin
