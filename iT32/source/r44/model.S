/* R42 两版的原生造型目标 bit0 一直是机顶，bit1 起才是 A。
 * 仅本页单目标读取时补入无 M 闪光槽的佳能本机。公共组表原样保留。
 * 普通 808b05e 取当前槽到 ip，808b0c4 返回时仍保留。
 * 圆头 80a7e0a 令 lr 指向 C9，80a7e7c 直接 pop pc，不改该指针。
 * 两条独立入口只多占 8B 调用栈，不改写组表、队列或状态。
 */
.syntax unified
.cpu cortex-m4
.thumb
.macro start name
.global \name
.thumb_func
\name:
.endm
.macro single name,live,r
start \name
    push {r4,lr}
    bl \live
.if \r
    ldrb.w r1,[lr]
.else
    mov r1,ip
.endif
    cbnz r1,1f
    adds r0,#1             /* C9=0 时原 bit0 必为零 */
1:  pop {r4,pc}
.endm

/* 仅绘制单独方块时调用原亮度条的逐组判据，ALL 保留原快照。 */
.section .text.normal_draw,"ax"
start normal_draw
    mov r0,r6
    bl slider_mask
    cmp r0,#0

/* 原 slider_mask 在 id=0 的 20B 分支，改为共用单组 targets(0)。
 * 其余 id 仍就地执行原指令，末端保留原 OFF 返回。 */
.section .text.normal_row,"ax"
start normal_row
    b.w single_target
single normal_local,normal_live,0
    nop

/* 圆头的开关回调 r4=逻辑 id。ALL 必须继续走原函数。 */
.section .text.round_rows,"ax"
start round_toggle
    cmp r4,#17
    beq.w round_live
single round_local,round_live,1
/* 复现首页原 ldr.w sb,[sp,#20]。圆头首页和亮度页共享一份可见掩码，
 * 只在绘制 ALL 之前还原佳能原目标。r0 随后由 807b38c 无条件重新赋值。 */
start round_home
    ldr.w sb,[sp,#20]
    cmp r5,#17
    bne 2f
    ldr r0,=mount_slot
    ldrb r0,[r0]
    cbnz r0,2f
    bic sb,sb,#1
2:  bx lr
    .ltorg
