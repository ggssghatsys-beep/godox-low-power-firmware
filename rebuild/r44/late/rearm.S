/* 仅在通过完整帧校验、原生应答之后执行。r4 接收区只读，r6 为状态，
 * r8 为原品牌地址。位序及恢复点由本次原件核对。D、5 为 C17 高态相位，
 * 原底座重启首高为 D，相位 5 原本能区分，不参与暂记。 */
.syntax unified
.cpu cortex-m4
.thumb
.text
.global c17_reattach
.type c17_reattach,%function
.thumb_func
c17_reattach:
    push {r1,r2,r3,lr}
    ldrb r0,[r4]
    movs r3,#COPY_FROM_RAW
    ldrb r2,[r4,r3]
    lsrs r1,r2,#5
    cmp r1,#(FIRST_HIGH >> 5)     /* C、D 才需判断 */
    bne .Lout
    bl c17_role                    /* 01 的关机、角色、槽和品牌资格函数 */
    beq .Lout
    ldrb r1,[r4,#1]
    cmp r0,#BA
    bne .Lnot_ba
    cmp r1,#ATTACH
    bne .Lrestore
    bic r2,r2,#FORMAT              /* D→C，暂记 BA20，只动历史中的本项目位 */
    b .Lsave
.Lnot_ba:
    cmp r2,#FIRST_HIGH
    bhs .Lout
    cmp r0,#BB
    it eq
    cmpeq r1,#ATTACH_BB
    beq .Lout
    cmp r0,#HELLO
    bne .Lrestore
    cmp r1,#HELLO_VALUE
    bne .Lrestore
    ldrh r1,[r6,#BUSY_PAIR]
    cbnz r1,.Lrestore
    ldrb.w r1,[r8,#BA_LOW]
    cbnz r1,.Lrestore
    ldrh.w r1,[r6,#BA_PAIR]       /* BA20 写 02,02。BB 已消费则为 00,02 */
    cmp.w r1,#CONSUMED
    bne .Lrestore
    bic r2,r2,#PHASE               /* C→4，只撤旧相位。仍为高，不产生测光 */
    b .Lsave
.Lrestore:
    orr r2,r2,#FORMAT              /* 其他已收帧含 B0 先还原 D，续高不重唤 */
.Lsave:
    strb r2,[r4,r3]
.Lout:
    pop.w {r1,r2,r3,lr}
    cmp r0,#HELLO
    b.w resume
.size c17_reattach,.-c17_reattach
