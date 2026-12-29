// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m4

.section .seg_8015144,"ax",%progbits
seg_8015144:
    b.w reset_camera

.section .seg_8023a18,"ax",%progbits
seg_8023a18:
    b.w reset_radio

.section .seg_80274ce,"ax",%progbits
seg_80274ce:
    b.w dispatch_mode

.section .seg_802760c,"ax",%progbits
seg_802760c:
    b.w send_if_ready

.section .seg_80276ba,"ax",%progbits
seg_80276ba:
    b.w send_confirmed

.section .seg_80276de,"ax",%progbits
seg_80276de:
    b.w sync_group

.section .seg_8027700,"ax",%progbits
seg_8027700:
    b.w sync_group

.section .seg_8027722,"ax",%progbits
seg_8027722:
    b.w flush_pending

.section .seg_809e5ea,"ax",%progbits
seg_809e5ea:
    nop.w

.section .seg_809e5f0,"ax",%progbits
seg_809e5f0:
    nop.w

.section .seg_809e636,"ax",%progbits
seg_809e636:
    b.w mark_pending

.section .seg_80a238c,"ax",%progbits
seg_80a238c:
// 总线忙时跳回原重试入口。
send_if_ready:
    ldr r3, loc_80a23a4
    ldrb r3, [r3]
    tst.w r3, #0x80
    bne loc_80a239e
    bl radio_send
    b.w fn_8027610
loc_80a239e:
    b.w fn_80274e4
    nop
loc_80a23a4:
    .word 0x200000a5
send_confirmed:
    ldr r3, loc_80a23c0
    ldrb r3, [r3]
    tst.w r3, #0x80
    bne loc_80a23ba
    bl radio_send
    b.w fn_80276be
loc_80a23ba:
    b.w fn_8027714
    nop
loc_80a23c0:
    .word 0x200000a5
send_b1:
    push {r4, lr}
    ldr r3, loc_80a23e0
    ldrb r3, [r3]
    tst.w r3, #0x80
    bne loc_80a23dc
    movs r1, #0xb1
    movs r2, #1
    bl radio_send
    movs r0, #1
    pop {r4, pc}
loc_80a23dc:
    movs r0, #0
    pop {r4, pc}
loc_80a23e0:
    .word 0x200000a5
legacy_b1:
    bl send_b1
    cbz r0, loc_80a23ee
    b.w fn_80274d2
loc_80a23ee:
    b.w fn_80274e4

.section .seg_80a23f4,"ax",%progbits
seg_80a23f4:
sync_value:
    b.w send_pair
    mov r4, r0
    mov r5, r2
    mov r6, r3
    ldr r7, loc_80a2438
    ldrb r0, [r6]
    cmp r0, r5
    beq loc_80a242c
    cmp r0, #0xff
    bne loc_80a2418
    mov r0, r4
    bl send_b1
    cbz r0, loc_80a2432
    movs r0, #0xc8
    bl delay_us
loc_80a2418:
    ldrb r1, [r7]
    tst.w r1, #0x80
    bne loc_80a2432
    mov r0, r4
    movs r1, #0xbc
    mov r2, r5
    bl radio_send
    strb r5, [r6]
loc_80a242c:
    movs r0, #1
    pop.w {r4, r5, r6, r7, r8, pc}
loc_80a2432:
    movs r0, #0
    pop.w {r4, r5, r6, r7, r8, pc}
loc_80a2438:
    .word 0x200000a5
sync_group:
    add.w r3, r6, r0
    bl sync_value
    b.w fn_8027714
reset_radio:
    push {r0, r1}
    ldr r1, loc_80a2460
    movs r0, #0
    str r0, [r1]
    mvn r0, #0
    str r0, [r1, #4]
    str r0, [r1, #8]
    str r0, [r1, #0xc]
    pop {r0, r1}
    b.w fn_80a072c
loc_80a2460:
    .word 0x1000ff90
reset_camera:
    push {r0, r1}
    ldr r1, loc_80a247c
    movs r0, #0
    str r0, [r1]
    mvn r0, #0
    str r0, [r1, #4]
    str r0, [r1, #8]
    str r0, [r1, #0xc]
    pop {r0, r1}
    b.w fn_809f1ec
loc_80a247c:
    .word 0x1000ff90
// 扩展组 4…15 各占一个待发送位。
mark_pending:
    ldrb.w r0, [r4, #0x24]
    subs r0, #4
    cmp r0, #0xb
    bhi loc_80a2496
    movs r1, #1
    lsls r1, r0
    ldr r2, loc_80a2498
    ldrh r0, [r2]
    orrs r0, r1
    strh r0, [r2]
loc_80a2496:
    bx lr
loc_80a2498:
    .word 0x1000ff90
// 检查模式，取最低一个待发组。发送成功才清位。
flush_pending:
    ldr r0, loc_80a24f4
    ldrb r0, [r0]
    cmp r0, #3
    bne loc_80a24f0
    ldr r0, loc_80a24f8
    ldrb r0, [r0]
    and r0, r0, #3
    cmp r0, #2
    beq loc_80a24f0
    ldr r4, loc_80a24fc
    ldrh r0, [r4]
    cbz r0, loc_80a24f0
    rbit r1, r0
    clz r6, r1
    movs r7, #1
    lsls r7, r6
    adds r0, r6, #4
    cmp r0, #6
    it hs
    subhs r0, #0x10
    ldr r1, loc_80a2500
    ldrb r1, [r1]
    add r0, r1
    ldr r1, loc_80a2504
    add.w r1, r1, r6, lsl #1
    ldrb r2, [r1]
    cmp r2, #1
    ite eq
    ldrbeq r2, [r1, #1]
    movne r2, #0xff
    ldr r3, loc_80a2508
    add r3, r6
    bl sync_value
    cbz r0, loc_80a24f0
    ldrh r0, [r4]
    bics r0, r7
    strh r0, [r4]
loc_80a24f0:
    pop.w {r4, r5, r6, r7, r8, sb, sl, fp, ip, pc}
loc_80a24f4:
    .word 0x20000828
loc_80a24f8:
    .word 0x20000af9
loc_80a24fc:
    .word 0x1000ff90
loc_80a2500:
    .word 0x200000c9
loc_80a2504:
    .word 0x1000ffa0
loc_80a2508:
    .word 0x1000ff94
// 需要时先发两轮模式与功率，再更新组缓存。
send_pair:
    movs r1, #0
send_forced:
    push.w {r4, r5, r6, r7, r8, lr}
    mov r4, r0
    mov r5, r2
    mov r6, r3
    ldr r7, loc_80a2594
    mov r8, r1
    ldrb r0, [r6]
    cbnz r1, loc_80a253a
    cmp r0, r5
    beq loc_80a2554
    cmp r0, #0xff
    beq loc_80a253a
    cmp r5, #0xff
    beq loc_80a253a
loc_80a252c:
    bl send_bc
    cbz r0, loc_80a255a
    bl send_bc
    cbz r0, loc_80a255a
    b loc_80a2552
loc_80a253a:
    bl send_mode_then_power
    cbz r0, loc_80a255a
    bl send_mode_then_power
    cbz r0, loc_80a255a
    cmp.w r8, #2
    bne loc_80a2552
    ldrb r0, [r6]
    cmp r0, r5
    bne loc_80a252c
loc_80a2552:
    strb r5, [r6]
loc_80a2554:
    movs r0, #1
    pop.w {r4, r5, r6, r7, r8, pc}
loc_80a255a:
    movs r0, #0
    pop.w {r4, r5, r6, r7, r8, pc}
// B1 之后沿用 200 微秒间隔，再发 BC。
send_mode_then_power:
    push {r3, lr}
    mov r0, r4
    bl send_b1
    cbz r0, loc_80a2574
    movs r0, #0xc8
    bl delay_us
    bl send_bc
loc_80a2574:
    pop {r3, pc}
send_bc:
    ldrb r1, [r7]
    tst.w r1, #0x80
    bne loc_80a258e
    push {r3, lr}
    mov r0, r4
    movs r1, #0xbc
    mov r2, r5
    bl radio_send
    movs r0, #1
    pop {r3, pc}
loc_80a258e:
    movs r0, #0
    bx lr
    nop
loc_80a2594:
    .word 0x200000a5
// 从当前组模式、功率和缓存生成本次发送参数。
dispatch_mode:
    ldrb.w r1, [sb, r0]
    cmp r1, #2
    beq loc_80a25b0
    ldrb r3, [r6, r0]
    ldr r2, loc_80a25c8
    ldrb r2, [r2, r0]
    cmp r3, #0
    ite eq
    moveq r1, #2
    movne r1, #1
    b loc_80a25b4
loc_80a25b0:
    movs r2, #0xff
    movs r1, #1
loc_80a25b4:
    ldr r3, loc_80a25cc
    add r3, r0
    bl send_forced
    cbz r0, loc_80a25c2
    b.w fn_80274d2
loc_80a25c2:
    b.w fn_80274e4
    nop
loc_80a25c8:
    .word 0x1000ff20
loc_80a25cc:
    .word 0x20000859
