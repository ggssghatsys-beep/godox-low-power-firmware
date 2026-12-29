/* C17。经原长度、校验及协议分派的 B0。资格常量和跳回点由模块表生成。
 * 保持原 .6 和两处测光存储。无写数据，无新增常驻内存，不碰显示和同步。 */
.syntax unified
.cpu cortex-m4
.thumb
.text
.macro entry name
.global \name
.type \name,%function
.thumb_func
\name:
.endm

/* 原应用阶段 r0 为正规化测光、r5 为设备状态基址。此处 LR 已入原栈。
 * 已有的低电平清理照常完成。原条件返回时跳回原 POP，否则回到原字段应用。 */
entry c17_apply
    cbnz r0, .Lapply
    ldrb.w r1, [r5, #COPY_FROM_STATE]
    bl .Lconfig
    beq .Lend
.Lapply:
    b.w apply_continue
.Lend:
    b.w apply_return

/* 原解析器的 r7 恒为 0，r9 仅 .6，r2 来自合格的 B0[8]。只交回 Z 标志，
 * r1 在后续解析入口重新载入。低位仅认可本版 GX 配置角色和品牌槽。 */
entry c17_decode
    cmp r9,r7
    bne .Lreturn
    mov r1,r2
.Lconfig:
    lsrs r1,#4
    cmp r1,#GX_LOW
    bne .Ldeny
    ldr r1,=BRAND
    ldrb.w r1,[r1,#OFF_FROM_BRAND]
    cbnz r1,.Ldeny
    ldr r1,=BRAND
    ldrb.w r1,[r1,#ROLE_FROM_BRAND]
    cbz r1,.Lnikon
    cmp r1,#MASTER
    bne .Ldeny
.Lnikon:
    ldr r1,=BRAND
    ldrb r1,[r1,#SLOT_FROM_BRAND]
    cmp r1,#NIKON_SLOT
    bne .Ldeny
    ldr r1,=BRAND
    ldrb r1,[r1]
    cmp r1,#NIKON
    bne .Ldeny
    cmp r1,#0
.Lreturn:
    bx lr
.Ldeny:
    cmp r1,r1
    bx lr

/* 仅从原角色、未关机且真实 .6 为高的唤醒支路进入。前一份的完整 [8]
 * 还在原 23 字节判重副本内。仅 5/D 以高半字节相同作为续高，其余保持
 * 原 100 拍判据。相同高保持非零，换相得零。随后原存储和原电源策略执行。 */
entry c17_edge
    push {r1,lr}
    bl .Lnikon
    pop {r1,lr}
    beq .Lold
    ldrb r3,[r4,#WIRE]
    lsrs r3,#4
    bic CNT,r3,#PHASE
    cmp CNT,#HIGH
    bne .Lold
    ldrb.w CNT,[r4,#COPY_FROM_RAW]
    subs.w PREVIOUS,r3,CNT,lsr #4
    subs PREVIOUS,#1
    sbcs PREVIOUS,PREVIOUS
.Lold:
    movs CNT,#SILENCE
    cmp PREVIOUS,#0
    b.w edge_continue
.ltorg
