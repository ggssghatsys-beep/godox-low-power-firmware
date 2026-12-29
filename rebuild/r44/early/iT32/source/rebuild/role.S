// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m4

.section .seg_8013b54,"ax",%progbits
seg_8013b54:
    bl fn_8095d8c

.section .seg_8013b64,"ax",%progbits
seg_8013b64:
    bl fn_8095d98

.section .seg_8013d7e,"ax",%progbits
seg_8013d7e:
    bl fn_8095d8c

.section .seg_8013d8c,"ax",%progbits
seg_8013d8c:
    bl fn_8095d98

.section .seg_8015e44,"ax",%progbits
seg_8015e44:
    bl refresh_drawer

.section .seg_8016894,"ax",%progbits
seg_8016894:
    bl fn_8095e3c

.section .seg_8028736,"ax",%progbits
seg_8028736:
    bl fn_809744e

.section .seg_802f030,"ax",%progbits
seg_802f030:
    b.w sampled_legacy

.section .seg_803e110,"ax",%progbits
seg_803e110:
    bl preset_focus

.section .seg_808dc00,"ax",%progbits
seg_808dc00:
// 刷新快捷菜单卡片与焦点。
refresh_cards:
    push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    sub sp, #4
    movw r1, #0xbe3
    movt r1, #0x2000
    ldr.w r5, [r1, #0xa5]
    ldrb r6, [r1]
    cmp r5, #0
    mov r8, r0
    beq loc_808dcae
    mov r0, r5
    bl fn_804cbe6
    cmp r0, #1
    blt loc_808dc84
    movw sb, #0xff84
    movw sl, #0xdd9d
    movw fp, #0xddaa
    adds r4, r0, #1
    movs r7, #0
    movt sb, #0x1000
    movt sl, #0x808
    movt fp, #0x808
loc_808dc40:
    subs r1, r4, #2
    mov r0, r5
    bl fn_804cbc0
    ldr r1, [r0, #0x1c]
    ands r1, r1, #0x60000000
    beq loc_808dc7c
    tst.w r6, #0xfd
    beq loc_808dc5c
    bl del_obj
    b loc_808dc7c
loc_808dc5c:
    cmp.w r1, #0x20000000
    orr.w r7, r7, r1
    bne loc_808dc7c
    movs r1, #0
    bl fn_804cbc0
    ldrb.w r1, [sb]
    cmp r1, #0xa5
    mov r1, fp
    it eq
    moveq r1, sl
    bl fn_804ab8c
loc_808dc7c:
    subs r4, #1
    cmp r4, #1
    bls loc_808dc86
    b loc_808dc40
loc_808dc84:
    movs r7, #0
loc_808dc86:
    and r4, r6, #0xfd
    and r0, r7, #0x20000000
    adds r0, r0, r4
    bne loc_808dc9c
    mov r0, r5
    mov.w r1, #0x20000000
    bl loc_808dcba
loc_808dc9c:
    and r0, r7, #0x40000000
    adds r0, r0, r4
    bne loc_808dcae
    mov r0, r5
    mov.w r1, #0x40000000
    bl loc_808dcba
loc_808dcae:
    mov r0, r8
    add sp, #4
    pop.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    b.w fn_809fca4
loc_808dcba:
    push {r4, r5, r6, r7, lr}
    sub sp, #0xc
    mov r7, r1
    cmp.w r1, #0x40000000
    mov.w r2, #0xa
    mov.w r1, #1
    mov.w r3, #0x36
    mov.w r6, #0x91
    it eq
    moveq r2, #0xa5
    strd r6, r3, [sp]
    str r1, [sp, #8]
    movs r1, #0
    mov.w r3, #0x144
    movs r6, #0
    bl new_tile
    cbz r0, loc_808dd26
    movw r1, #0x406
    mov r5, r0
    cmp.w r7, #0x40000000
    itt eq
    movweq r1, #0x404
    moveq r6, #2
    bl flag_clear
    orr.w r1, r6, r7
    mov r0, r5
    bl fn_804b792
    cmp.w r7, #0x40000000
    movw r0, #0x73ae
    it eq
    movweq r0, #0xffff
    bne loc_808dd2a
    movw r4, #0xdd98
    movt r4, #0x808
    b loc_808dd4a
loc_808dd26:
    add sp, #0xc
    pop {r4, r5, r6, r7, pc}
loc_808dd2a:
    movw r1, #0xff84
    movt r1, #0x1000
    ldrb r1, [r1]
    movw r4, #0xddaa
    movw r2, #0xdd9d
    movt r4, #0x808
    movt r2, #0x808
    cmp r1, #0xa5
    it eq
    moveq r4, r2
loc_808dd4a:
    movw r1, #0xffd0
    movt r1, #0x806
    strd r1, r0, [sp]
    mov r0, r5
    movs r1, #9
    movs r2, #0
    mov r3, r6
    str r4, [sp, #8]
    bl fn_805745c
    cbz r0, loc_808dd80
    movs r1, #2
    mov r6, r0
    bl flag_clear
    mov r0, r5
    cmp.w r7, #0x40000000
    bne loc_808dd8c
    add sp, #0xc
    pop.w {r4, r5, r6, r7, lr}
    b.w install_callback
loc_808dd80:
    mov r0, r5
    add sp, #0xc
    pop.w {r4, r5, r6, r7, lr}
    b.w del_obj
loc_808dd8c:
    mov r1, r6
    add sp, #0xc
    pop.w {r4, r5, r6, r7, lr}
    b.w fn_80972c4
    .asciz "Step","All-Shoot ON","All-Shoot OFF","ll-Shoot ON","All-Shoot OFF"

.section .seg_808f9d2,"ax",%progbits
seg_808f9d2:
    b.w check_wake

.section .seg_808fbde,"ax",%progbits
seg_808fbde:
    b.w resume_display

.section .seg_808fd00,"ax",%progbits
seg_808fd00:
    bl preset_click

.section .seg_80908f2,"ax",%progbits
seg_80908f2:
    b.w fn_8090904

.section .seg_8090be4,"ax",%progbits
seg_8090be4:
    b.w fn_8090bfa

.section .seg_8091320,"ax",%progbits
seg_8091320:
refresh_drawer:
    push {r4, lr}
    ldr r0, loc_8091334
    ldr r0, [r0]
    nop
    bl fn_80a07f2
    pop.w {r4, lr}
    b.w fn_803e0c8
loc_8091334:
    .word 0x20001058

.section .seg_8093c0e,"ax",%progbits
seg_8093c0e:
    b.w fn_8095e22

.section .seg_8095410,"ax",%progbits
seg_8095410:
    b.w fn_809741c

.section .seg_8095548,"ax",%progbits
seg_8095548:
    b.w fn_8095e08

.section .seg_80956d2,"ax",%progbits
seg_80956d2:
    ldr r3, [r6, #0x2c]
    lsls r3, r3, #8
    bpl #2
    lsls r3, r3, #0x15
    bmi #-30

.section .seg_8095d58,"ax",%progbits
seg_8095d58:
    b #8

.section .seg_8095d74,"ax",%progbits
seg_8095d74:
// 显示恢复，衔接原按键和睡眠处理。
resume_display:
    push {r2, r3}
    ldr r3, loc_8095df0
    ldrb r3, [r3]
    cbz r3, loc_8095d88
    sub.w r3, r3, #3
    cbz r3, loc_8095d88
    ldr r3, loc_8095df4
    b.w fn_808fbe2
loc_8095d88:
    b.w fn_808fbe8
    push {r4, lr}
    ldr r4, loc_8095df8
    ldr r4, [r4]
    bl fn_80abe14
    b loc_8095da2
    push {r4, lr}
    ldr r4, loc_8095df8
    ldr r4, [r4]
    bl fn_80abe1a
loc_8095da2:
    tst.w r4, #0x2000
    beq loc_8095dec
    ldr r4, [sp, #0x2c]
    ldr.w lr, loc_8095dfc
    cmp r4, lr
    bne loc_8095dec
    ldr r4, [sp, #0x54]
    addw lr, pc, #0xa0
    add.w lr, lr, #1
    cmp r4, lr
    bne loc_8095dec
    ldr r4, loc_8095df0
    ldrb r4, [r4]
    cbz r4, loc_8095dca
    cmp r4, #3
    bne loc_8095dec
loc_8095dca:
    ldr r4, loc_8095e00
    ldrb r4, [r4]
    tst.w r4, #0x10
    beq loc_8095dec
    ldr r4, loc_8095e04
    mov.w lr, #0
    strh.w lr, [r4]
    str.w lr, [r4, #0xc]
    ldr r4, loc_8095df4
    mov.w lr, #0xa7
    strb.w lr, [r4]
loc_8095dec:
    pop {r4, pc}
    nop
loc_8095df0:
    .word 0x20000828
loc_8095df4:
    .word 0x20000ab7
loc_8095df8:
    .word 0x40020810
loc_8095dfc:
    .word 0x08018059
loc_8095e00:
    .word 0x2000009d
loc_8095e04:
    .word 0x1000fa60
    ldr.w r1, loc_8095e00
    ldrb r2, [r1]
    tst.w r2, #0x10
    bne loc_8095e1e
    ldr.w r1, loc_8095e04
    movs r2, #0
    b.w fn_809554c
loc_8095e1e:
    b.w fn_8095550
    ldr.w r1, loc_8095e00
    ldrb r0, [r1]
    tst.w r0, #0x10
    bne loc_8095e38
    movs r0, #0
    ldr.w r1, loc_8095e04
    b.w fn_8093c12
loc_8095e38:
    b.w fn_8093c1a
    ldr.w r0, loc_8095df8
    ldr r0, [r0]
    tst.w r0, #0x2000
    beq loc_8095e5a
    ldr r0, loc_8095e60
    ldr r0, [r0]
    tst.w r0, #0x2000
    bne loc_8095e5a
    push {r4, lr}
    bl fn_8017f24
    pop {r4, pc}
loc_8095e5a:
    b.w fn_8017f24
    nop
loc_8095e60:
    .word 0x40013c14
check_wake:
    ldr.w r1, loc_8095df0
    ldrb r1, [r1]
    cmp r1, #3
    bne loc_8095e7c
    ldrb.w r1, [sb]
    cbnz r1, loc_8095e7c
    ldr.w r1, loc_8095e04
    ldrb r1, [r1, #4]
    cbz r1, loc_8095e80
loc_8095e7c:
    strh r5, [r6, #0xe]
    strb r5, [r6, #1]
loc_8095e80:
    ldrb r1, [r0]
    bx lr

.section .seg_809602e,"ax",%progbits
seg_809602e:
    mov r7, r0
    mov r6, r0
    mov r0, r4
    subs r1, r7, #1

.section .seg_809604a,"ax",%progbits
seg_809604a:
    subs r1, r6, #1

.section .seg_80960c0,"ax",%progbits
seg_80960c0:
    adds r7, r6, #1

.section .seg_809725c,"ax",%progbits
seg_809725c:
// 累计版本保留的抽屉处理例程，包含早期未使用片段。
role_gesture:
    push {r4, r5, r6, lr}
    movw r6, #0xbe3
    mov r4, r0
    movt r6, #0x2000
    bl add_to_group
    ldr.w r5, [r6, #0xa5]
    cbz r4, loc_8097298
    cbz r5, loc_8097298
    movw r1, #0x828
    movt r1, #0x2000
    ldrb r0, [r6]
    ldrb r1, [r1]
    uxtb r1, r1
    orr.w r2, r0, r1
    eor r0, r0, #2
    eor r1, r1, #4
    orrs r0, r1
    it ne
    movne r0, #1
    cbz r2, loc_809729a
    cbz r0, loc_809729a
loc_8097298:
    pop {r4, r5, r6, pc}
loc_809729a:
    mov r0, r5
    bl fn_804cbe6
    mov r6, r0
    nop
loc_80972a4:
    cmp r6, #1
    blt loc_8097298
    subs r6, #1
    mov r0, r5
    mov r1, r6
    bl fn_804cbc0
    mov r1, r0
    ldrb r0, [r0, #0x1f]
    lsls r0, r0, #0x19
    bpl loc_80972a4
    mov r0, r4
    pop.w {r4, r5, r6, lr}
    b.w add_to_group
    push {r4, r5, r7, lr}
    mov r4, r1
    movs r1, #0x80
    mov r5, r0
    bl add_state
    mov r0, r5
    movw r1, #0x841
    movs r2, #0x80
    bl set_bg
    mov r0, r5
    movs r1, #0x21
    movs r2, #0xff
    movs r3, #0x80
loc_80972e4:
    bl prop
    mov r0, r4
    movs r1, #0x80
    bl add_state
    mov r0, r4
    movs r1, #0x55
    movw r2, #0x73ae
    movs r3, #0x80
    bl prop
    mov r0, r4
    movs r1, #0x56
    movs r2, #0xff
    movs r3, #0x80
    pop.w {r4, r5, r7, lr}
    b.w prop
    movs r0, #1
    cmp r5, #0x33
    orr.w r1, r2, r1, lsl #16
    mov.w r2, #0
    mov.w r7, #0
    it lo
    movlo r2, #1
    sxth.w lr, r5
    cmp.w sl, #0x1b
    it lo
    movlo r7, #1
    sxth.w r3, sl
    and.w ip, r2, r7
    ubfx r2, lr, #0x1d, #2
    ubfx r3, r3, #0x1d, #2
    ldrb.w r7, [sb, #5]
    add r2, r5
    add r3, sl
    sxth r2, r2
    sxth r3, r3
    and r7, r7, #0xf
    ldrb.w r5, [sb, #5]
    asrs r3, r3, #2
    rsb r7, r7, r2, asr #2
    adds r7, #2
    sub.w r5, r3, r5, lsr #4
    cmp r7, #5
    mov.w r7, #0
    add.w r5, r5, #2
    sub.w fp, r0, r1
    mov.w r1, #0
    it lo
    movlo r7, #1
    cmp r5, #5
    it lo
    movlo r1, #1
    subs.w r5, r8, #2
    and.w lr, r7, r1
    bne loc_8097392
    cmp.w fp, #0x12c
    bls loc_8097392
    movs r1, #0
    strb.w r1, [sb]
    b loc_809739e
loc_8097392:
    tst.w r8, #0xfd
    bne loc_80973d8
    clz r1, r5
    lsrs r1, r1, #5
loc_809739e:
    cmp r6, #0
    beq loc_80972e4
    cmp.w ip, #0
    beq loc_80973d0
    tst.w r1, lr
    mov.w r1, #1
    asr.w r2, r2, #2
    it ne
    movne r1, #3
    strb.w r1, [sb]
    orr.w r1, r2, r3, lsl #4
    strb.w r1, [sb, #5]
    strh.w r0, [sb, #1]
    lsrs r0, r0, #0x10
    strh.w r0, [sb, #3]
    b loc_80972e4
loc_80973d0:
    movs r0, #4
    strb.w r0, [sb]
    b loc_80972e4
loc_80973d8:
    and.w r1, ip, lr
    cmp r1, #1
    bne.w fn_80972da
    cmp.w fp, #0xc9
    bhs.w fn_80972da
    cmp r6, #0
    bne.w loc_80972e4
    cmp.w r8, #1
    mov.w r1, #0
    it eq
    moveq r1, #2
    strb.w r1, [sb]
    strh.w r0, [sb, #1]
    lsrs r0, r0, #0x10
    cmp.w r8, #3
    strh.w r0, [sb, #3]
    bne.w loc_80972e4
    bl native_toggle
    bl refresh_shoe
    b loc_80972e4
    ldr r0, loc_8097470
    movs r1, #0
    strb r1, [r0]
    b.w heap_tail
    ldr r1, loc_8097474
    ldrb r1, [r1]
    cmp r1, #2
    bne loc_8097442
    ldr r1, loc_8097478
    ldrb r1, [r1]
    cmp r1, #4
    bne loc_8097442
    ldr r1, loc_809747c
    ldrb r1, [r1]
    and r1, r1, #3
    cmp r1, #1
    beq loc_8097448
loc_8097442:
    movw r1, #0x2945
    bx lr
loc_8097448:
    movw r1, #0xfce1
    bx lr
    ldr r0, loc_8097480
    ldrb r0, [r0]
    cbz r0, loc_809745e
    ldrb.w r0, [sp, #8]
    orr r0, r0, #0x20
    b loc_8097466
loc_809745e:
    ldrb.w r0, [sp, #8]
    bic r0, r0, #0x20
loc_8097466:
    strb.w r0, [sp, #8]
    ldrb.w r0, [fp, #0xe]
    bx lr
loc_8097470:
    .word 0x1000fa59
loc_8097474:
    .word 0x20000be3
loc_8097478:
    .word 0x20000828
loc_809747c:
    .word 0x20000af9
loc_8097480:
    .word 0x1000fa56
install_callback:
    movw r1, #0x7495
    movt r1, #0x809
    movs r2, #4
    movs r3, #0
    b.w register_event
    movw r0, #0xbe3
    movw r1, #0x828
    movt r0, #0x2000
    movt r1, #0x2000
    ldrb r0, [r0]
    ldrb r1, [r1]
    uxtb r1, r1
    orr.w r2, r0, r1
    eor r0, r0, #2
    eor r1, r1, #4
    orrs r0, r1
    it ne
    movne r0, #1
    cbz r2, loc_80974c0
    cbnz r0, loc_80974d8
loc_80974c0:
    movw r0, #0xdb4
    movt r0, #0x2000
    ldrb r0, [r0]
    cbz r0, loc_80974d8
    push {r7, lr}
    bl blocked
    pop.w {r7, lr}
    cbz r0, loc_80974da
loc_80974d8:
    bx lr
loc_80974da:
    movs r0, #2
    b.w fn_80a3aca
    push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    sub sp, #0xc
    movw r2, #0xfa59
    movt r2, #0x1000
    mov r4, r0
    ldrsh.w r5, [r0]
    ldrh.w sl, [r0, #2]
    ldrb r6, [r0, #0xe]
    ldrb r0, [r2]
    and r7, r0, #7
    cmp r7, #4
    it ne
    orrsne.w r0, r7, r6
    bne loc_8097514
    cmp r6, #0
    bne loc_80975b6
    movs r0, #0
    strb r0, [r2]
    b loc_80975b6
loc_8097514:
    movw r0, #0xaf9
    movw sb, #0x828
    movt r0, #0x2000
    movt sb, #0x2000
    ldrb.w r0, [r0, #0xea]
    ldrb.w r1, [sb]
    mov.w r8, #0
    uxtb r1, r1
    orr.w fp, r0, r1
    eor r0, r0, #2
    eor r1, r1, #4
    orrs r0, r1
    it eq
    moveq.w r8, #2
    cmp.w fp, #0
    it eq
    moveq.w r8, #1
    cmp.w r8, #0
    beq loc_80975ae
    bl blocked
    movw r2, #0xfa59
    movt r2, #0x1000
    cbnz r0, loc_80975ae
    movw r1, #0xc28
    movt r1, #0x2000
    ldrb.w r0, [r1, #0x18c]
    cbnz r0, loc_80975ae
    ldrb.w r0, [sb, #0x2cc]
    cbnz r0, loc_80975ae
    movw r0, #0xaf9
    movt r0, #0x2000
    ldrb r0, [r0]
    lsls r0, r0, #0x1e
    bmi loc_80975ae
    clz r0, fp
    lsr.w sb, r0, #5
    movs r0, #0
    mov fp, r1
    bl screen_active
    mov r1, fp
    cmp.w sb, #0
    it eq
    addeq r1, #0x30
    ldr r1, [r1]
    movw r2, #0xfa59
    movt r2, #0x1000
    cmp r0, r1
    beq loc_80975c2
loc_80975ae:
    cmp r6, #0
    it ne
    movne r6, #4
    strb r6, [r2]
loc_80975b6:
    mov r0, r4
    add sp, #0xc
    pop.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    b.w touch
loc_80975c2:
    ldr.w r0, [fp, #0x90]
    mov r3, fp
    cmp r0, #0
    beq loc_80975ae
    ldr.w r0, [r3, #0x90]
    mvn r2, #1
    ldrsh.w r1, [r0, #0x14]
    cmp.w sb, #0
    it ne
    mvnne r2, #7
    add r1, r2
    cmp r5, r1
    mov.w fp, #0
    str r1, [sp, #8]
    blt loc_809760c
    ldrsh.w r0, [r0, #0x18]
    adds r0, #8
    cmp r0, r5
    mov.w r0, #0
    it ge
    movge r0, #1
    cmp.w sl, #0x1b
    it lo
    movlo.w fp, #1
    and.w fp, fp, r0
loc_809760c:
    movw r0, #0xaf9
    movt r0, #0x2000
    ldrb r0, [r0]
    movs r1, #0x18
    and.w r0, r1, r0, lsl #3
    orr.w r8, r0, r8, lsl #4
    bl tick_clock
    movw lr, #0xfa59
    movt lr, #0x1000
    ldrh.w r1, [lr, #3]
    ldrh.w r2, [lr, #1]
    orr.w r1, r2, r1, lsl #16
    sub.w ip, r0, r1
    mov.w r3, #0
    str.w r8, [sp, #4]
    cbz r7, loc_809765c
    ldrb.w r1, [lr]
    ldr r2, [sp, #8]
    and r1, r1, #0xf8
    cmp r8, r1
    beq loc_8097660
    subs r7, #2
    it ne
    movne r7, #4
    b loc_8097660
loc_809765c:
    ldr r2, [sp, #8]
    movs r7, #0
loc_8097660:
    mov r1, r7
    cmp.w ip, #0x12c
    it hi
    movhi r1, #0
    cmp r7, #2
    it ne
    movne r1, r7
    subs r7, r5, r2
    add.w r8, r7, r7, lsr #30
    sxth.w r7, sl
    ubfx r7, r7, #0x1d, #2
    add r7, sl
    ldrb.w r2, [lr, #5]
    sxth r7, r7
    mov r5, lr
    asr.w lr, r7, #2
    and r2, r2, #0xf
    ldrb r7, [r5, #5]
    rsb r2, r2, r8, asr #2
    adds r2, #2
    sub.w r7, lr, r7, lsr #4
    cmp r2, #5
    mov.w r2, #0
    add.w r7, r7, #2
    it lo
    movlo r2, #1
    cmp r7, #5
    it lo
    movlo r3, #1
    mvn r7, #2
    tst r1, r7
    and.w r3, r3, r2
    bne loc_80976fa
    cmp r6, #0
    beq loc_809774e
    cmp.w fp, #0
    beq loc_8097762
    movs r7, #1
    lsls r3, r3, #0x1f
    it ne
    movne r7, #3
    movs r3, #1
    cmp r1, #2
    it ne
    movne r7, r3
    ldr r1, [sp, #4]
    movw r3, #0xfa59
    asr.w r2, r8, #2
    orrs r1, r7
    movt r3, #0x1000
    strb r1, [r3]
    orr.w r1, r2, lr, lsl #4
    strb r1, [r3, #5]
    strh.w r0, [r3, #1]
    lsrs r0, r0, #0x10
    strh.w r0, [r3, #3]
    b loc_80975b6
loc_80976fa:
    subs r2, r1, #4
    it ne
    movne r2, #1
    and.w r2, r2, fp
    ands r2, r3
    cmp r2, #1
    bne loc_8097770
    cmp.w ip, #0xc9
    bhs loc_8097770
    movw r3, #0xfa59
    cmp r6, #0
    movt r3, #0x1000
    bne.w loc_80975b6
    cmp r1, #1
    mov.w r2, #0
    ldr r7, [sp, #4]
    it eq
    orreq r2, r7, #2
    strb r2, [r3]
    strh.w r0, [r3, #1]
    lsrs r0, r0, #0x10
    cmp r1, #3
    strh.w r0, [r3, #3]
    bne.w loc_80975b6
    bl native_toggle
    cmp.w sb, #0
    beq loc_8097782
    bl refresh_shoe
    b loc_80975b6
loc_809774e:
    ldr r0, [sp, #4]
    cmp r1, #0
    it ne
    orrne r1, r0
    movw r0, #0xfa59
    movt r0, #0x1000
    strb r1, [r0]
    b loc_80975b6
loc_8097762:
    movw r1, #0xfa59
    movs r0, #4
    movt r1, #0x1000
    strb r0, [r1]
    b loc_80975b6
loc_8097770:
    movw r0, #0xfa59
    movt r0, #0x1000
    cmp r6, #0
    it ne
    movne r6, #4
    strb r6, [r0]
    b loc_80975b6
loc_8097782:
    bl refresh_receiver
    b loc_80975b6
blocked:
    movw r0, #0xab7
    movt r0, #0x2000
    ldrb.w r1, [r0, #0x126]
    cbnz r1, loc_80977d0
    movw r1, #0xbde
    movt r1, #0x2000
    ldrb r1, [r1]
    cbnz r1, loc_80977d0
    ldrb.w r1, [r0, #0xcf]
    cbnz r1, loc_80977d0
    ldrb.w r1, [r0, #0xb9]
    cbnz r1, loc_80977d0
    ldrb r0, [r0]
    cbnz r0, loc_80977d0
    movs r0, #0x9d
    movt r0, #0x2000
    ldrb r0, [r0]
    lsls r0, r0, #0x1b
    bmi loc_80977d0
    movw r0, #0xfda3
    movt r0, #0x1000
    ldrb r0, [r0]
    cmp r0, #0
    it ne
    movne r0, #1
    bx lr
loc_80977d0:
    movs r0, #1
    bx lr

.section .seg_80a05ee,"ax",%progbits
seg_80a05ee:
    bl role_gesture

.section .seg_80a07a8,"ax",%progbits
seg_80a07a8:
    bl shoot_available

.section .seg_80a0820,"ax",%progbits
seg_80a0820:
    bl shoot_available

.section .seg_80a08ca,"ax",%progbits
seg_80a08ca:
    bl menu_refresh

.section .seg_80a08f6,"ax",%progbits
seg_80a08f6:
    bl shoot_available

.section .seg_80a3ac6,"ax",%progbits
seg_80a3ac6:
    b.w drawer_open_finish

.section .seg_80a3ec8,"ax",%progbits
seg_80a3ec8:
    mov r0, r4
    movs r1, #0x26

.section .seg_80a547c,"ax",%progbits
seg_80a547c:
    movw r1, #0x828

.section .seg_80a54ba,"ax",%progbits
seg_80a54ba:
    movs r0, #0x84

.section .seg_80a54c2,"ax",%progbits
seg_80a54c2:
    movw r0, #0xb4

.section .seg_80a5da8,"ax",%progbits
seg_80a5da8:
    bl fn_8097426

.section .seg_80a7e0c,"ax",%progbits
seg_80a7e0c:
    bl fn_80a7c82

.section .seg_80a7edc,"ax",%progbits
seg_80a7edc:
    bl fn_80a3aca

.section .seg_80ab0fc,"ax",%progbits
seg_80ab0fc:
    bl fn_80a8f52

.section .seg_80ab10c,"ax",%progbits
seg_80ab10c:
    bl home_touch
