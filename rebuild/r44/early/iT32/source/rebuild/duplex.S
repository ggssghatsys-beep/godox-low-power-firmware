// 由普通 iT32 V1.18 历史版本还原，入口地址见同名链接脚本。
.syntax unified
.thumb
.cpu cortex-m4

.section .seg_8014460,"ax",%progbits
seg_8014460:
    bl accepted

.section .seg_80168c2,"ax",%progbits
seg_80168c2:
    bl sample_irq

.section .seg_8016a5e,"ax",%progbits
seg_8016a5e:
    b.w touch_irq

.section .seg_801e1e6,"ax",%progbits
seg_801e1e6:
    bl accepted

.section .seg_8022faa,"ax",%progbits
seg_8022faa:
    b.w global_light

.section .seg_802690a,"ax",%progbits
seg_802690a:
    b.w rx

.section .seg_8028df6,"ax",%progbits
seg_8028df6:
    bl frame_activity

.section .seg_8028dfc,"ax",%progbits
seg_8028dfc:
    b.w shoe_frame

.section .seg_80292f4,"ax",%progbits
seg_80292f4:
    bl tx

.section .seg_8029402,"ax",%progbits
seg_8029402:
    bl tx

.section .seg_802961e,"ax",%progbits
seg_802961e:
    bl tx

.section .seg_8029c1e,"ax",%progbits
seg_8029c1e:
    bl tx

.section .seg_802d760,"ax",%progbits
seg_802d760:
    bl construct

.section .seg_802ee42,"ax",%progbits
seg_802ee42:
    b.w stop_request

.section .seg_802eeea,"ax",%progbits
seg_802eeea:
    bl fn_80959fe

.section .seg_802ef28,"ax",%progbits
seg_802ef28:
    bl arm

.section .seg_802ef4a,"ax",%progbits
seg_802ef4a:
    b.w decide

.section .seg_802f030,"ax",%progbits
seg_802f030:
    b.w sampled

.section .seg_802f034,"ax",%progbits
seg_802f034:
    b.w fn_8095a0e

.section .seg_802f102,"ax",%progbits
seg_802f102:
    b.w finish

.section .seg_802f220,"ax",%progbits
seg_802f220:
    b.w off_request

.section .seg_802f31e,"ax",%progbits
seg_802f31e:
    b.w tick

.section .seg_802f3ae,"ax",%progbits
seg_802f3ae:
    cmp r0, #2
    nop
    it ne
    strbne.w r2, [r12]

.section .seg_80308d4,"ax",%progbits
seg_80308d4:
    b.w packet

.section .seg_80317c4,"ax",%progbits
seg_80317c4:
    bl rx_multi

.section .seg_80317dc,"ax",%progbits
seg_80317dc:
    bl rx_flash

.section .seg_803b670,"ax",%progbits
seg_803b670:
    b.w encoder

.section .seg_804b366,"ax",%progbits
seg_804b366:
    b.w init

.section .seg_808f500,"ax",%progbits
seg_808f500:
touch_gate:
    ldrb r0, [r7, #-0x3]
    tst.w r0, #0x10
    bne loc_808f514
    ldr r0, loc_808f54c
    ldrb r0, [r0]
    subs r0, #3
    cmp r0, #1
    bhi loc_808f518
loc_808f514:
    b.w fn_808fb4a
loc_808f518:
    b.w fn_808fb70
    ldr r3, loc_808f54c
    ldrb r3, [r3]
    subs r3, #3
    cmp r3, #1
    bhi loc_808f542
    cmp r7, #0
    bne loc_808f542
    ldr r3, loc_808f550
    ldrb r3, [r3]
    ldrb r3, [r6, r3]
    cbnz r3, loc_808f542
    ldr r3, loc_808f554
    ldrb r3, [r3]
    cbnz r3, loc_808f542
    ldr r3, loc_808f558
    ldrb r3, [r3]
    cbnz r3, loc_808f542
    b.w fn_802f3c4
loc_808f542:
    movs r0, #0xf9
    strh r0, [r4, #0xa]
    b.w fn_802f3ce
    movs r0, r0
loc_808f54c:
    .word 0x20000828
loc_808f550:
    .word 0x200000d4
loc_808f554:
    .word 0x20000ae3
loc_808f558:
    .word 0x20000b73

.section .seg_808fb40,"ax",%progbits
seg_808fb40:
    b.w touch_gate

.section .seg_808fb8a,"ax",%progbits
seg_808fb8a:
    b.w fn_808f51c

.section .seg_808fdf0,"ax",%progbits
seg_808fdf0:
    .word 0x08097020

.section .seg_808fe1c,"ax",%progbits
seg_808fe1c:
    .asciz "Preset"
    .balign 4,0xd4

.section .seg_8090000,"ax",%progbits
seg_8090000:
// 预设页 UI。绘制和存储调用见同名链接脚本，文本与字形见 fonts.py。
page_open:
    push {r4, r5, r6, lr}
    sub sp, #0x10
    movw r5, #0xfa78
    movt r5, #0x1000
    ldr r0, [r5]
    cbz r0, loc_8090014
loc_8090010:
    add sp, #0x10
    pop {r4, r5, r6, pc}
loc_8090014:
    movs r0, #0
    bl screen_active
    cmp r0, #0
    beq loc_8090010
    movs r1, #0xac
    mov.w r2, #0x140
    movs r6, #1
    strd r2, r1, [sp]
    movs r1, #0
    movs r2, #0
    movs r3, #0
    str r6, [sp, #8]
    bl new_tile
    cmp r0, #0
    beq loc_8090010
    movw r1, #0x95
    movt r1, #0x809
    movs r2, #0
    movs r3, #0
    mov r4, r0
    movs r6, #0
    bl register_event
    cbz r0, loc_8090088
    mov r0, r4
    movw r1, #0x414
    str r4, [r5]
    strb r6, [r5, #0xa]
    strb r6, [r5, #8]
    strh.w r6, [r5, #0xd]
    bl flag_clear
    ldrb.w r0, [r5, #0x348]
    and r0, r0, #7
    strb.w r0, [r5, #0x348]
    ldrb.w r0, [r5, #0x348]
    bl preset_fields
    strb r0, [r5, #0xc]
    mov r0, r4
    strb r6, [r5, #0xf]
    add sp, #0x10
    pop.w {r4, r5, r6, lr}
    b.w invalidate_obj
loc_8090088:
    mov r0, r4
    add sp, #0x10
    pop.w {r4, r5, r6, lr}
    b.w del_obj
    push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}
    sub sp, #0x14
    movw fp, #0xfa78
    movt fp, #0x1000
    ldr r1, [r0]
    ldr.w r2, [fp]
    cmp r1, r2
    bne.w loc_809056e
    ldr r2, [r0, #4]
    cmp r2, r1
    bne.w loc_809056e
    ldrb r1, [r0, #8]
    and r1, r1, #0x7f
    cmp r1, #0x21
    beq loc_8090110
    cmp r1, #0x16
    bne.w loc_809056e
    ldr r4, [r0, #0x10]
    cmp r4, #0
    beq.w loc_809056e
    movw r0, #0x13f
    movt r0, #0xab
    movs r6, #0
    str r0, [sp, #0x10]
    movs r7, #0xff
    add r1, sp, #0xc
    mov r0, r4
    movw r2, #0x1082
    movs r3, #0
    str r6, [sp, #0xc]
    strd r7, r6, [sp]
    bl fill_rect
    ldrb.w r5, [fp, #0xa]
    cbz r5, loc_8090120
    movw r8, #0xfe
    movs r6, #0xf
    movt r8, #0x30
    cmp r5, #4
    movt r6, #0xd
    bne.w loc_8090246
    add.w r8, r8, #0x32
    b loc_8090286
loc_8090110:
    movs r0, #0
    str.w r0, [fp]
    strb.w r0, [fp, #8]
    strb.w r0, [fp, #0xd]
    b loc_809056e
loc_8090120:
    ldrb.w r0, [fp, #0xf]
    movs r5, #0x64
    mvn sb, #1
    cmp r0, #0x1f
    it hi
    addhi.w r5, r0, #0x24
    nop
loc_8090134:
    cmp.w sb, #0
    mov r0, sb
    mov.w r1, #0x25
    it mi
    rsbmi.w r0, sb, #0
    cmp r0, #2
    it eq
    moveq r1, #0x22
    cmp r0, #1
    mov.w r0, #0x22
    mov.w r2, #8
    mla r1, r1, sb, r5
    it eq
    moveq r0, #0x32
    it eq
    moveq r2, #0xc
    movw r3, #0x2125
    movw sl, #0x6b8e
    it eq
    movweq r3, #0x4a69
    it eq
    movweq sl, #0xffff
    cmp.w sb, #0
    it eq
    moveq r0, #0x43
    it eq
    moveq r2, #0x11
    sub.w r7, r1, r2
    add r1, r2
    rsb r7, r0, r7, lsl #16
    orr.w r0, r0, r1, lsl #16
    add.w r6, r7, #0x56
    add.w r7, r0, #0x56
    movw r8, #0x261c
    movw r0, #0x2374
    movt r8, #0x809
    movt r0, #0x809
    it eq
    moveq r8, r0
    movw r0, #0x2125
    itt eq
    movweq r0, #0x3183
    movweq r3, #0xfea0
    mov.w r1, #5
    strd r0, r1, [sp]
    mov r0, r4
    mov r1, r6
    mov r2, r7
    it eq
    movweq sl, #0xfea0
    bl loc_8090b80
    movs r0, #0x50
    strb.w r0, [sp, #0xc]
    ldrb.w r0, [fp, #0x348]
    mov r1, r6
    add r0, sb
    and r0, r0, #7
    adds r0, #0x31
    strb.w r0, [sp, #0xd]
    movs r0, #0
    strb.w r0, [sp, #0xe]
    mov r0, r4
    mov r2, r7
    add r3, sp, #0xc
    strd r8, sl, [sp]
    bl loc_8090aa6
    add.w sb, sb, #1
    cmp.w sb, #3
    bne loc_8090134
    movw r8, #0x138
    movt r8, #0x1c
    add.w r0, r8, #7
    movs r7, #0
    str r0, [sp, #0x10]
    movs r6, #0xff
    add r1, sp, #0xc
    mov r0, r4
    movw r2, #0x1082
    movs r3, #0
    str r7, [sp, #0xc]
    strd r6, r7, [sp]
    bl fill_rect
    ldrb.w r0, [fp, #0xf]
    cmp r0, #1
    beq.w loc_80903ec
    cmp r0, #2
    bne.w loc_80903f6
    movw r3, #0xd42
    movt r3, #0x809
    b loc_8090410
loc_8090246:
    movs r0, #0x50
    strb.w r0, [sp, #0xc]
    ldrb.w r0, [fp, #0x348]
    movw lr, #0x2374
    and r0, r0, #7
    adds r0, #0x31
    strb.w r0, [sp, #0xd]
    movs r0, #0
    movs r1, #0x37
    movs r2, #0x91
    strb.w r0, [sp, #0xe]
    movw ip, #0xfea0
    movt lr, #0x809
    movt r1, #0xd
    movt r2, #0x30
    add r3, sp, #0xc
    mov r0, r4
    strd lr, ip, [sp]
    bl loc_8090aa6
    adds r6, #0x6b
loc_8090286:
    movw r0, #0xcd4
    movt r0, #0x809
    ldr.w r3, [r0, r5, lsl #2]
    movw r7, #0x174c
    movw ip, #0xfea0
    movt r7, #0x809
    mov r0, r4
    mov r1, r6
    mov r2, r8
    strd r7, ip, [sp]
    bl loc_8090aa6
    cmp r5, #1
    bne loc_8090374
    movw sl, #0xce8
    movw fp, #5
    movw r8, #0xfffd
    movs r5, #0
    mov.w sb, #0x68
    movt sl, #0x809
    movs r6, #1
    movt fp, #0x37
    movt r8, #0x37
loc_80902d0:
    movw r1, #0xfa78
    movt r1, #0x1000
    mul r0, r5, sb
    ldrb r1, [r1, #0xb]
    add.w r2, r0, #0x6a
    ldr.w r3, [sl, r5, lsl #2]
    lsl.w r7, r6, r5
    orr.w r0, r0, fp
    ands r7, r1
    and.w r1, r0, r8
    movt r2, #0x68
    mov r0, r4
    strd r7, r6, [sp]
    bl loc_8090afe
    adds r5, #1
    cmp r5, #3
    bne loc_80902d0
    movs r7, #8
    movw r8, #0x9d
    movt r7, #0x6f
    movt r8, #0xa0
    mov.w ip, #4
    movw r5, #0x2125
    mov r0, r4
    mov r1, r7
    mov r2, r8
    movw r3, #0x4a69
    strd r5, ip, [sp]
    bl loc_8090b80
    movw r6, #0xfa78
    movt r6, #0x1000
    ldrb r0, [r6, #0xa]
    movw r1, #0x1460
    movw r5, #0x174c
    movt r1, #0x809
    movt r5, #0x809
    movw r3, #0xd59
    cmp r0, #0
    it eq
    moveq r5, r1
    movw ip, #0xffff
    movt r3, #0x809
    mov r0, r4
    mov r1, r7
    mov r2, r8
    strd r5, ip, [sp]
    bl loc_8090aa6
    ldrb r7, [r6, #0xb]
    cmp r7, #0
    it ne
    movne r7, #1
    b loc_80903c8
loc_8090374:
    movs r5, #8
    movs r6, #0x9d
    movt r5, #0x6f
    movt r6, #0xa0
    mov.w ip, #4
    movw lr, #0x2125
    mov r0, r4
    mov r1, r5
    mov r2, r6
    movw r3, #0x4a69
    strd lr, ip, [sp]
    bl loc_8090b80
    ldrb.w r0, [fp, #0xa]
    movw r1, #0x1460
    movt r1, #0x809
    movw r3, #0xd59
    cmp r0, #0
    it eq
    moveq r7, r1
    movw ip, #0xffff
    movt r3, #0x809
    mov r0, r4
    mov r1, r5
    mov r2, r6
    strd r7, ip, [sp]
    bl loc_8090aa6
    movs r7, #1
loc_80903c8:
    movw r3, #0xd4e
    movs r1, #0xa2
    movw r2, #0x137
    movs r6, #0
    movt r3, #0x809
    movt r1, #0x6f
    movt r2, #0xa0
    mov r0, r4
    strd r6, r7, [sp]
    bl loc_8090afe
    b loc_809056e
loc_80903ec:
    movw r3, #0xd76
    movt r3, #0x809
    b loc_8090410
loc_80903f6:
    ldrb.w r1, [fp, #0xc]
    movw r3, #0xd7b
    movw r2, #0xd28
    movt r3, #0x809
    movt r2, #0x809
    cmp r1, #0
    it eq
    moveq r3, r2
loc_8090410:
    movw r6, #0x2080
    movs r1, #4
    movs r2, #0x43
    cmp r0, #2
    movw r7, #0xffff
    movt r6, #0x809
    movt r1, #1
    movt r2, #0x1a
    mov r0, r4
    movw sb, #0xffff
    it eq
    movweq r7, #0xfa88
    strd r6, r7, [sp]
    bl loc_8090aa6
    ldrb.w r0, [fp, #0xc]
    movw sl, #0xd84
    lsls r0, r0, #0x1f
    movw r3, #0xd24
    movw r1, #0x49
    movw r2, #0x5d
    movw r5, #0xfea0
    movt sl, #0x809
    movt r3, #0x809
    movt r1, #1
    movt r2, #0x1a
    mov r0, r4
    movw r6, #0xfea0
    it eq
    movweq r5, #0x6b8e
    strd sl, r5, [sp]
    bl loc_8090aa6
    ldrb.w r0, [fp, #0xc]
    movw r3, #0xd56
    lsls r0, r0, #0x1e
    movw r1, #0x62
    movw r2, #0x82
    movw r7, #0x261c
    movw r5, #0xfea0
    movt r3, #0x809
    movt r1, #1
    movt r2, #0x1a
    mov r0, r4
    movt r7, #0x809
    it pl
    movwpl r5, #0x6b8e
    strd r7, r5, [sp]
    bl loc_8090aa6
    ldrb.w r0, [fp, #0xc]
    movw r3, #0xd20
    lsls r0, r0, #0x1d
    movw r1, #0x88
    movw r2, #0x9c
    movt r3, #0x809
    movt r1, #1
    movt r2, #0x1a
    mov r0, r4
    it pl
    movwpl r6, #0x6b8e
    strd sl, r6, [sp]
    bl loc_8090aa6
    movw r3, #0xd1c
    movw r2, #0x13a
    movt r3, #0x809
    movt r2, #0x1b
    mov r0, r4
    movw r1, #0x10d
    strd sl, sb, [sp]
    bl loc_8090aa6
    movs r0, #7
    movt r0, #0x1c
    strd r0, r8, [sp, #0xc]
    movs r6, #0
    movs r7, #0xff
    add r1, sp, #0xc
    mov r0, r4
    movw r2, #0x4a69
    movs r3, #0
    strd r7, r6, [sp]
    bl fill_rect
    movw fp, #0xcf4
    mov.w sl, #0x40
    movt fp, #0x809
    movs r5, #0
loc_8090530:
    add.w r0, r5, r5, lsl #4
    movs r1, #0x23
    add.w r8, r1, r0, lsl #1
    ldr.w r6, [fp, r5, lsl #2]
    add.w sb, sl, r0, lsl #1
    mov r0, r5
    bl is_available
    mov r7, r0
    lsl.w r0, r8, #0x10
    add.w r1, r0, #0xb6
    lsl.w r0, sb, #0x10
    add.w r2, r0, #0x136
    mov r0, r4
    mov r3, r6
    movs r6, #0
    strd r6, r7, [sp]
    bl loc_8090afe
    adds r5, #1
    cmp r5, #4
    bne loc_8090530
loc_809056e:
    add sp, #0x14
    pop.w {r4, r5, r6, r7, r8, sb, sl, fp, pc}
page_touch:
    push {r4, r5, r6, r7, lr}
    sub sp, #4
    movw r5, #0xfa78
    movt r5, #0x1000
    mov r4, r0
    ldrb r0, [r5, #0xe]
    ldrb r6, [r4, #0xe]
    cbz r0, loc_8090590
loc_8090588:
    strb r6, [r5, #0xe]
loc_809058a:
    movs r0, #0
    strb r0, [r4, #0xe]
    b loc_80905d0
loc_8090590:
    ldr r2, [r5]
    ldrsh.w r0, [r4]
    ldrsh.w r1, [r4, #2]
    cbz r2, loc_80905d4
loc_809059c:
    movs r3, #0x9d
    movt r3, #0x2000
    ldrb r3, [r3]
    lsls r3, r3, #0x1b
    bmi loc_80905c2
    movw ip, #0xab7
    movt ip, #0x2000
    ldrb.w r3, [ip, #0xb9]
    cbnz r3, loc_80905c2
    ldrb.w r3, [ip]
    cbnz r3, loc_80905c2
    ldrb.w r3, [ip, #0xcf]
    cbz r3, loc_80905f6
loc_80905c2:
    movs r0, #0
    cmp r2, #0
    strb r0, [r5, #8]
    beq.w loc_80906e0
    strb r0, [r4, #0xe]
loc_80905ce:
    strb r6, [r5, #0xe]
loc_80905d0:
    add sp, #4
    pop {r4, r5, r6, r7, pc}
loc_80905d4:
    ldrb r3, [r5, #0xd]
    cmp r3, #0
    beq.w loc_80906e0
    movw r3, #0xab7
    movt r3, #0x2000
    ldrb.w r3, [r3, #0x12c]
    cmp r3, #1
    beq loc_809059c
    movs r1, #0
    strb r1, [r5, #8]
    mov r0, r4
    strb r1, [r5, #0xd]
    b loc_80906e2
loc_80905f6:
    ldrb r3, [r5, #8]
    cbz r6, loc_8090614
    cbnz r3, loc_8090618
    uxth r3, r0
    uxth.w ip, r1
    strh r3, [r5, #4]
    strh.w ip, [r5, #6]
    ldrb.w r3, [r5, #0x348]
    strb r3, [r5, #9]
    movs r3, #1
    strb r3, [r5, #8]
    b loc_8090618
loc_8090614:
    cmp r3, #0
    beq loc_80906da
loc_8090618:
    ldrsh.w r3, [r5, #4]
    ldrsh.w lr, [r5, #6]
    subs.w ip, r0, r3
    sub.w r3, r1, lr
    it mi
    rsbmi.w ip, ip, #0
    cmp r3, #0
    mov lr, r3
    bpl loc_8090638
    rsb.w lr, r3, #0
loc_8090638:
    cmp.w ip, #8
    it ls
    cmpls.w lr, #9
    itt hs
    movhs r7, #2
    strbhs r7, [r5, #8]
    cbz r2, loc_809068a
    movs r2, #0
    strb r2, [r4, #0xe]
    ldrb r2, [r5, #0xa]
    cbz r2, loc_80906b2
loc_8090652:
    cmp r6, #0
    bne loc_80905d0
    ldrb r2, [r5, #8]
    cmp r2, #1
    bne loc_809066c
    bl loc_80907e0
    ldr r0, [r5]
    cmp r0, #0
    beq.w loc_8090786
    bl invalidate_obj
loc_809066c:
    ldr r0, [r5]
    movs r1, #0
    cmp r0, #0
    strb r1, [r5, #8]
    beq loc_80905d0
    ldrb r1, [r5, #0xf]
    cmp r1, #0x20
    blo loc_80905d0
    movs r1, #0
    strb r1, [r5, #0xf]
    add sp, #4
    pop.w {r4, r5, r6, r7, lr}
    b.w invalidate_obj
loc_809068a:
    cmp r3, #0x1e
    blt loc_80906d2
    add.w r0, ip, #6
    cmp r3, r0
    bls loc_80906d2
    movw r0, #0x1854
    movt r0, #0x2000
    ldr r1, [r0]
    cbz r1, loc_80906ac
    ldr r0, [r0]
    movs r1, #0
    movs r2, #0
    bl scroll_y
loc_80906ac:
    bl page_open
    b loc_8090588
loc_80906b2:
    ldrsh.w r2, [r5, #4]
    cmp r2, #0xac
    blt loc_80906ec
    cmn.w r3, #0x1e
    bgt loc_80906ec
    rsbs r2, r3, #0
    add.w r3, ip, #6
    cmp r3, r2
    bhs loc_8090652
    movs r0, #1
    bl loc_809078c
    b loc_80905ce
loc_80906d2:
    cbnz r6, loc_80906e0
    movs r0, #0
    strb r0, [r5, #8]
    b loc_80906e0
loc_80906da:
    cmp r2, #0
    bne.w loc_809058a
loc_80906e0:
    mov r0, r4
loc_80906e2:
    add sp, #4
    pop.w {r4, r5, r6, r7, lr}
    b.w old_touch
loc_80906ec:
    cmp r2, #0xab
    bgt loc_8090652
    ldrsh.w r2, [r5, #6]
    cmp r2, #0x1d
    blt loc_8090652
    cmp.w lr, #0xd
    it hs
    cmphs lr, ip
    bls loc_8090652
    movw r1, #0x6667
    rsb r0, r3, r3, lsl #3
    movt r1, #0x6666
    smmul r0, r0, r1
    asrs r1, r0, #2
    add.w r1, r1, r0, lsr #31
    cmp r1, #0
    mov r0, r1
    bpl loc_8090720
    rsbs r0, r1, #0
loc_8090720:
    adds r0, #0xf
    uxth r0, r0
    movw r2, #0x8889
    muls r0, r2, r0
    lsrs r2, r0, #0x14
    cmp r3, #0
    ldrb r3, [r5, #9]
    mov.w r7, #0
    it gt
    subgt.w r2, r7, r0, lsr #20
    adds r0, r2, r3
    rsb r2, r2, r2, lsl #4
    add.w r1, r1, r2, lsl #1
    ldrb.w r2, [r5, #0x348]
    and r0, r0, #7
    cmp r6, #0
    mov r4, r6
    it ne
    addne.w r4, r1, #0x40
    cmp r0, r2
    bne loc_8090760
    ldrb r1, [r5, #0xf]
    cmp r4, r1
    beq loc_809077e
loc_8090760:
    ldrb.w r1, [r5, #0x348]
    cmp r0, r1
    beq loc_8090776
    strb.w r0, [r5, #0x348]
    ldrb.w r0, [r5, #0x348]
    bl preset_fields
    strb r0, [r5, #0xc]
loc_8090776:
    ldr r0, [r5]
    strb r4, [r5, #0xf]
    bl invalidate_obj
loc_809077e:
    cmp r6, #0
    bne.w loc_80905d0
    b loc_809066c
loc_8090786:
    movs r0, #0
    strb r0, [r5, #8]
loc_809078a:
    b loc_80905d0
loc_809078c:
    push {r4, r5, r6, lr}
    movw r6, #0xfa78
    movt r6, #0x1000
    mov r4, r0
    ldr r0, [r6]
    movw r5, #0x1854
    movt r5, #0x2000
    bl del_obj
    movs r0, #0
    str r0, [r6]
    strb r0, [r6, #8]
    strb r4, [r6, #0xd]
    ldr r0, [r5]
    cbz r0, loc_80907c2
    ldr r0, [r5]
    mov r1, r4
    movs r2, #0
    cmp r4, #0
    it ne
    movne r1, #0xac
    bl scroll_y
loc_80907c2:
    cbz r4, loc_80907c6
loc_80907c4:
    pop {r4, r5, r6, pc}
loc_80907c6:
    ldr r0, [r5, #0x54]
    cmp r0, #0
    beq loc_80907c4
    ldr r0, [r0, #4]
    cmp r0, #0
    beq loc_80907c4
    movs r1, #0xa2
    movs r2, #0
    pop.w {r4, r5, r6, lr}
    b.w scroll_y
    bmi loc_809078a
loc_80907e0:
    push {r4, r5, r6, lr}
    movw r6, #0xfa82
    movt r6, #0x1000
    ldrb r2, [r6]
    cbz r2, loc_809080a
    cmp r2, #1
    bne loc_8090868
    sub.w r3, r1, #0x69
    cmn.w r3, #0x32
    blo loc_8090822
    sub.w r4, r0, #0x6b
    cmn.w r4, #0x67
    bls loc_8090822
    movs r0, #0
    b loc_809085a
loc_809080a:
    movs r2, #0
    cmp.w r0, #0x104
    strb r2, [r6, #5]
    blt loc_8090836
    cmp r1, #0x1c
    bgt loc_8090836
    movs r0, #0
    pop.w {r4, r5, r6, lr}
    b.w loc_809078c
loc_8090822:
    cmn.w r3, #0x32
    blo loc_8090848
    sub.w r4, r0, #0xd3
    cmn.w r4, #0x67
    bls loc_8090848
    movs r0, #1
    b loc_809085a
loc_8090836:
    cmp r1, #0x1d
    blt loc_809088c
    cmp r0, #0xac
    bge loc_80908c0
    cmp r1, #0x33
    bhs.w loc_809095a
    movs r0, #0xfe
    b loc_809098a
loc_8090848:
    cmn.w r3, #0x32
    blo loc_8090868
    subw r3, r0, #0x13b
    cmn.w r3, #0x66
    blo loc_8090868
    movs r0, #2
loc_809085a:
    movs r1, #1
    ldrb r2, [r6, #1]
    lsl.w r0, r1, r0
    eors r0, r2
    strb r0, [r6, #1]
    pop {r4, r5, r6, pc}
loc_8090868:
    sub.w r3, r0, #0x9e
    cmn.w r3, #0x96
    sub.w r1, r1, #0xa1
    it hs
    cmnhs.w r1, #0x32
    bhs loc_809088e
    sub.w r0, r0, #0x138
    cmn.w r0, #0x96
    it hs
    cmnhs.w r1, #0x32
    bhs loc_8090894
loc_809088c:
    pop {r4, r5, r6, pc}
loc_809088e:
    movs r0, #0
loc_8090890:
    strb r0, [r6]
    pop {r4, r5, r6, pc}
loc_8090894:
    cmp r2, #3
    bne loc_80908f2
    movw r4, #0xfdc0
    movt r4, #0x1000
    ldrb r0, [r4]
    bl preset_delete
loc_80908a6:
    ldrb r1, [r4]
loc_80908a8:
    mov r4, r0
    mov r0, r1
    bl preset_fields
    strb r0, [r6, #2]
    movs r0, #0
    strb r0, [r6]
    movs r0, #2
    cmp r4, #0
    it eq
    moveq r0, #1
    b loc_80909a6
loc_80908c0:
    subw r0, r0, #0x137
    movs r4, #0
    movs r2, #0x23
    mov.w ip, #0x40
loc_80908cc:
    cmn.w r0, #0x81
    blo loc_80908ea
    add.w r3, r4, r4, lsl #4
    add.w r5, r2, r3, lsl #1
    uxth r5, r5
    cmp r1, r5
    blt loc_80908ea
    add.w r3, ip, r3, lsl #1
    uxth r3, r3
    cmp r1, r3
    ble loc_8090936
loc_80908ea:
    adds r4, #1
    cmp r4, #4
    bne loc_80908cc
    b loc_809088c
loc_80908f2:
    movs r0, #0xbc
    movt r0, #0x2000
    ldrb r0, [r0]
    cmp r0, #6
    beq loc_809091e
    subs r0, #1
    cmp r0, #6
    bhi loc_809091e
    movw r0, #0xaf9
    movt r0, #0x2000
    ldrb.w r1, [r0, #0xea]
    cmp r1, #1
    bne loc_809091e
    ldrb r0, [r0]
    and r0, r0, #3
    cmp r0, #2
    bne loc_80909aa
loc_809091e:
    movw r0, #0xfdc0
    movt r0, #0x1000
    ldrb r0, [r0]
    bl preset_fields
    strb r0, [r6, #2]
    movs r0, #0
    strb r0, [r6]
    movs r0, #2
    b loc_80909a6
loc_8090936:
    mov r0, r4
    bl is_available
    cmp r0, #0
    it eq
    popeq {r4, r5, r6, pc}
    tbb [pc, r4]
    .byte 2,22,18,20 // TBB，四个操作入口
    movw r4, #0xfdc0
    movt r4, #0x1000
    ldrb r0, [r4]
    bl preset_apply
    b loc_80908a6
loc_809095a:
    cmp r1, #0x51
    bhs loc_8090962
    movs r0, #0xff
    b loc_809098a
loc_8090962:
    cmp r1, #0x95
    bls loc_8090982
    movs r0, #2
    b loc_809098a
    movs r0, #3
    b loc_8090890
    movs r0, #4
    b loc_8090890
    ldrb r1, [r6, #2]
    movs r0, #1
    strb r0, [r6]
    cmp r1, #0
    it eq
    moveq r1, #3
    strb r1, [r6, #1]
    pop {r4, r5, r6, pc}
loc_8090982:
    movs r0, #0
    cmp r1, #0x77
    it hi
    movhi r0, #1
loc_809098a:
    movw r1, #0xfdc0
    movt r1, #0x1000
    ldrb r2, [r1]
    add r0, r2
    and r0, r0, #7
    strb r0, [r1]
    ldrb r0, [r1]
    bl preset_fields
    strb r0, [r6, #2]
    movs r0, #0
loc_80909a6:
    strb r0, [r6, #5]
    pop {r4, r5, r6, pc}
loc_80909aa:
    cmp r2, #1
    beq loc_80909da
    cmp r2, #4
    beq loc_80909ca
    cmp r2, #2
    bne.w loc_809088c
    ldrb r1, [r6, #1]
loc_80909ba:
    movw r4, #0xfdc0
    movt r4, #0x1000
    ldrb r0, [r4]
    bl preset_save
    b loc_80908a6
loc_80909ca:
    bl preset_clear
    movw r1, #0xfdc0
    movt r1, #0x1000
    ldrb r1, [r1]
    b loc_80908a8
loc_80909da:
    ldrb r1, [r6, #1]
    cmp r1, #0
    beq.w loc_809088c
    ldrb r0, [r6, #2]
    cmp r0, #0
    beq loc_80909ba
    movs r0, #2
    b loc_8090890
page_encoder:
    push.w {r4, r5, r6, r7, r8, sb, lr}
    sub sp, #4
    movw r5, #0xfa78
    movt r5, #0x1000
    ldr r2, [r5]
    mov r4, r1
    cbz r2, loc_8090a14
    ldrh.w r1, [r5, #0x360]
    cbnz r1, loc_8090a14
    movw r6, #0xab7
    movt r6, #0x2000
    ldrb.w r1, [r6, #0xcf]
    cbz r1, loc_8090a20
loc_8090a14:
    mov r1, r4
    add sp, #4
    pop.w {r4, r5, r6, r7, r8, sb, lr}
    b.w old_encoder
loc_8090a20:
    movs r1, #0x10
    movt r1, #0x4002
    ldr r2, [r1]
    lsls r2, r2, #0x16
    itt pl
    ldrpl.w r1, [r1, #0x800]
    lslspl.w r1, r1, #0x13
    bpl loc_8090a14
    movw sb, #0x94
    movt sb, #0x2000
    ldr.w r8, [sb]
    movs r7, #0
    mov r1, r4
    str.w r7, [sb]
    bl raw_encoder
    cmp.w r8, #0
    strh r7, [r4, #0xc]
    strb r7, [r4, #0xe]
    beq loc_8090a78
    ldrb r0, [r5, #0xa]
    cbnz r0, loc_8090a78
    ldrb r0, [r5, #8]
    cbnz r0, loc_8090a78
    ldrb.w r0, [sb, #9]
    lsls r0, r0, #0x1b
    bmi loc_8090a78
    ldrb.w r0, [r6, #0xb9]
    cbnz r0, loc_8090a78
    ldrb r0, [r6]
    cbnz r0, loc_8090a78
    ldrb.w r0, [r6, #0xcf]
    cbz r0, loc_8090a7e
loc_8090a78:
    add sp, #4
    pop.w {r4, r5, r6, r7, r8, sb, pc}
loc_8090a7e:
    ldrb.w r0, [r5, #0x348]
    add r0, r8
    and r0, r0, #7
    strb.w r0, [r5, #0x348]
    ldrb.w r0, [r5, #0x348]
    bl preset_fields
    strb r0, [r5, #0xc]
    ldr r0, [r5]
    movs r1, #0
    strb r1, [r5, #0xf]
    add sp, #4
    pop.w {r4, r5, r6, r7, r8, sb, lr}
    b.w invalidate_obj
loc_8090aa6:
    push.w {r4, r5, r6, r7, r8, lr}
    sub sp, #0x30
    ldrd r7, r8, [sp, #0x48]
    strd r1, r2, [sp, #0x28]
    mov r5, r0
    ldrsh.w r0, [r7, #8]
    mov r4, r3
    add.w r0, r0, r1, asr #16
    rsb r0, r0, r2, asr #16
    adds r0, #1
    lsrs r3, r1, #0x10
    add.w r0, r0, r0, lsr #31
    add.w r0, r3, r0, lsr #1
    add r6, sp, #8
    strh.w r0, [sp, #0x2a]
    mov r0, r6
    bl label_init
    movs r0, #2
    str r7, [sp, #8]
    strb.w r0, [sp, #0x24]
    movs r7, #0
    add r2, sp, #0x28
    mov r0, r5
    mov r1, r6
    mov r3, r4
    strh.w r8, [sp, #0x14]
    str r7, [sp]
    bl label_draw
    add sp, #0x30
    pop.w {r4, r5, r6, r7, r8, pc}
loc_8090afe:
    push.w {r4, r5, r6, r7, r8, sb, lr}
    sub sp, #0xc
    mov r6, r1
    mov r7, r0
    ldrd r1, r0, [sp, #0x28]
    mov r8, r3
    cmp r0, #0
    movw r4, #0xffff
    movw r3, #0xfea0
    movw r0, #0x31a2
    it eq
    movweq r4, #0x6b8e
    cmp r1, #0
    it eq
    movweq r3, #0x4a69
    it eq
    movweq r0, #0x2125
    mov.w r1, #4
    strd r0, r1, [sp]
    mov r0, r7
    mov r1, r6
    mov sb, r2
    movw ip, #0xfea0
    it ne
    movne r4, ip
    bl loc_8090b80
    movw r0, #0xfa82
    movt r0, #0x1000
    ldrb r0, [r0]
    movw r1, #0x1460
    movw r5, #0x174c
    movt r1, #0x809
    movt r5, #0x809
    cmp r0, #0
    it eq
    moveq r5, r1
    str r4, [sp, #0x2c]
    mov r0, r7
    mov r1, r6
    mov r2, sb
    mov r3, r8
    str r5, [sp, #0x28]
    add sp, #0xc
    pop.w {r4, r5, r6, r7, r8, sb, lr}
    b.w loc_8090aa6
loc_8090b80:
    push.w {r4, r5, r6, r7, r8, lr}
    sub sp, #0x18
    ldrd r8, r6, [sp, #0x30]
    strd r1, r2, [sp, #8]
    strd r1, r2, [sp, #0x10]
    movs r7, #0
    movs r4, #0xff
    add r1, sp, #0x10
    mov r2, r3
    mov r3, r6
    mov r5, r0
    strd r4, r7, [sp]
    bl fill_rect
    add r0, sp, #8
    movs r1, #1
    bl inset_area
    ldrd r0, r1, [sp, #8]
    subs r3, r6, #1
    strd r0, r1, [sp, #0x10]
    add r1, sp, #0x10
    mov r0, r5
    mov r2, r8
    strd r4, r7, [sp]
    bl fill_rect
    add sp, #0x18
    pop.w {r4, r5, r6, r7, r8, pc}
is_available:
    cmp r0, #2
    bne loc_8090be2
loc_8090bd0:
    movw r0, #0xfa84
    movt r0, #0x1000
    ldrb r0, [r0]
    cmp r0, #0
    it ne
    movne r0, #1
loc_8090be0:
    bx lr
loc_8090be2:
    mov r1, r0
    movs r0, #0xbc
    movt r0, #0x2000
    ldrb r2, [r0]
    movs r0, #0
    cmp r2, #6
    beq loc_8090be0
    subs r2, #1
    cmp r2, #6
    it hi
    bxhi lr
    movw r0, #0xaf9
    movt r0, #0x2000
    ldrb.w r2, [r0, #0xea]
    cmp r2, #1
    bne loc_8090c14
    ldrb r0, [r0]
    and r0, r0, #3
    cmp r0, #2
    bne loc_8090c18
loc_8090c14:
    movs r0, #0
    bx lr
loc_8090c18:
    cmp r1, #0
    beq loc_8090bd0
    movs r0, #1
    bx lr
fill_rect:
    push.w {r4, r5, r6, r7, r8, sb, lr}
    sub sp, #0x3c
    mov sb, r1
    ldrd r4, r8, [sp, #0x58]
    mov r5, r0
    add r0, sp, #4
    movs r1, #0x38
    mov r6, r3
    mov r7, r2
    bl zero_bytes
    ldr r3, [r5, #0x10]
    cmp.w r8, #0
    strh.w r6, [sp, #4]
    strb.w r4, [sp, #7]
    strh.w r7, [sp, #8]
    it eq
    cmpeq r3, #0
    beq loc_8090c5a
    add r1, sp, #4
    mov r0, r5
    mov r2, sb
    blx r3
loc_8090c5a:
    add sp, #0x3c
    pop.w {r4, r5, r6, r7, r8, sb, pc}
inset_area:
    ldrh r2, [r0]
    ldrh r3, [r0, #2]
    add r2, r1
    strh r2, [r0]
    adds r2, r3, r1
    ldrh r3, [r0, #4]
    strh r2, [r0, #2]
    subs r2, r3, r1
    ldrh r3, [r0, #6]
    strh r2, [r0, #4]
    subs r1, r3, r1
    strh r1, [r0, #6]
    bx lr
    push {r4, r5, r7, lr}
    sub sp, #0x10
    strd r1, r2, [sp, #8]
    movw r1, #0xfceb
    movt r1, #0x1000
    ldrb r1, [r1]
    mov r4, r0
    cmp r3, r1
    bne loc_8090cb6
    add r5, sp, #8
    mov.w ip, #0
    mov.w lr, #0xff
    mov r0, r4
    mov r1, r5
    movw r2, #0xffff
    movs r3, #6
    strd lr, ip, [sp]
    bl fill_rect
    mov r0, r5
    movs r1, #2
    bl inset_area
loc_8090cb6:
    mov.w ip, #0
    movs r5, #0xff
    add r1, sp, #8
    mov r0, r4
    movw r2, #0x18c3
    movs r3, #5
    strd r5, ip, [sp]
    bl fill_rect
    add sp, #0x10
    pop {r4, r5, r7, pc}

.section .seg_8092a00,"ax",%progbits
seg_8092a00:
// 保留原阶段早期休眠例程，历史整件也包含它。
idle_v1:
    ldr r0, loc_8092ab4
    movs r1, #0
    str r1, [r0]
    str r1, [r0, #4]
    movw r1, #0xfcb0
    b.w native_heap
    push.w {r0, r1, r2, r3, ip, lr}
    mrs r2, primask
    cpsid i
    push {r2, r3}
    bl loc_8092ac8
    pop {r2, r3}
    msr primask, r2
    cmp r0, #0
    pop.w {r0, r1, r2, r3, ip, lr}
    bne.w fn_802f3ce
    orr.w r8, r8, r7
    b.w fn_802f322
    ldr r1, loc_8092ab4
    movs r0, #0
    strh r0, [r1]
    b.w fn_802ede8
    push.w {r0, r1, r2, r3, ip, lr}
    add r0, sp, #0x18
    bl loc_8092b84
    pop.w {r0, r1, r2, r3, ip, lr}
    ldrb.w r0, [sp, #2]
    b.w fn_80308d8
    ldr r2, loc_8092ab4
    it eq
    strbeq r0, [r2, #3]
    ldr r2, loc_8092ab8
    ldrb r2, [r2]
    b.w fn_8016a62
    bl loc_8092c34
    cmp r0, #1
    beq.w fn_802f034
    cmp r0, #2
    beq.w fn_802ef72
    cmp r0, #3
    beq.w fn_802ef2c
    ldrb r0, [r6]
    cmp r0, #1
    b.w fn_802ef4e
    ldr r0, loc_8092abc
    ldrb r0, [r0]
    cmp r0, #3
    bne loc_8092a92
    ldrb.w r0, [sb]
    cbz r0, loc_8092a98
loc_8092a92:
    cmp r4, #2
    bhs.w fn_802f034
loc_8092a98:
    b.w fn_802eee8
    ldr r0, loc_8092ab4
    ldrb r1, [r0, #4]
    cbz r1, loc_8092aac
    movs r1, #0
    strb r1, [r0, #4]
    ldr r0, loc_8092ac0
    movs r1, #0xa7
    strb r1, [r0]
loc_8092aac:
    ldr r0, loc_8092ac4
    strb r5, [r0]
    b.w fn_802f106
loc_8092ab4:
    .word 0x1000fa60
loc_8092ab8:
    .word 0x20000b73
loc_8092abc:
    .word 0x20000828
loc_8092ac0:
    .word 0x20000ab7
loc_8092ac4:
    .word 0x20000bdd
loc_8092ac8:
    push {r4, lr}
    movs r0, #0x78
    movt r0, #0x2000
    ldrb.w r1, [r0, #0x7b0]
    cmp r1, #3
    movw r1, #0xfa60
    movt r1, #0x1000
    bne loc_8092b7e
    ldrb.w r2, [r0, #0x5c]
    movw r3, #0x152c
    movt r3, #0x2000
    ldrb r2, [r2, r3]
    cmp r2, #0
    bne loc_8092b7e
    movw r2, #0xb73
    movt r2, #0x2000
    ldrb r2, [r2]
    cmp r2, #0
    bne loc_8092b7e
    movw ip, #0x9ec
    movt ip, #0x2000
    ldrb.w r2, [ip]
    cmp r2, #2
    beq loc_8092b7e
    ldrsb.w r2, [r0, #0x2e]
    cmp.w r2, #-1
    ble loc_8092b7e
    ldrb.w r2, [r0, #0x5e]
    movw lr, #0x10
    ldrb r2, [r2, r3]
    movw r3, #0x128d
    cmp r2, #3
    movt lr, #0x4002
    it eq
    movweq r3, #0x2421
    cmp r2, #2
    ldr.w r2, [lr]
    it eq
    movweq r3, #0x1869
    mvns r4, r2
    ldr.w r2, [lr, #0x800]
    ubfx lr, r4, #8, #2
    mvns r2, r2
    movs r4, #4
    and.w r2, r4, r2, lsr #10
    adds.w r2, r2, lr
    beq loc_8092b60
    ldrb r0, [r0]
    cbz r0, loc_8092b60
    movs r0, #0
    strh r0, [r1]
loc_8092b60:
    ldrh r0, [r1]
    cmp r3, r0
    itt hi
    addhi r0, #1
    strhhi r0, [r1]
    cmp r0, r3
    mov.w r0, #1
    ittt hs
    movhs r1, #0
    strbhs.w r1, [ip]
    strbhs.w r0, [ip, #0x184]
    pop {r4, pc}
loc_8092b7e:
    movs r0, #0
    strh r0, [r1]
    pop {r4, pc}
loc_8092b84:
    push {r4, r5, r7, lr}
    movw r5, #0xfa60
    mov r4, r0
    movt r5, #0x1000
    bl loc_8092bb0
    cbz r0, loc_8092ba0
    movs r0, #1
loc_8092b98:
    movs r1, #0
    strh r1, [r5]
    strb r0, [r5, #2]
loc_8092b9e:
    pop {r4, r5, r7, pc}
loc_8092ba0:
    ldrb r0, [r5, #2]
    cmp r0, #0
    beq loc_8092b9e
    ldrb r0, [r4, #2]
    cmp r0, #0
    bne loc_8092b9e
    movs r0, #0
    b loc_8092b98
loc_8092bb0:
    ldrb r1, [r0, #2]
    subs r1, #3
    cmn.w r1, #2
    itt lo
    movlo r0, #0
    bxlo lr
    push {r7, lr}
    add.w ip, r0, #3
    movs r3, #0
    movs r2, #1
loc_8092bc8:
    add r3, ip
    ldrb r0, [r3, #2]
    cmp r0, #0x1f
    bhi loc_8092c1c
    ldrb r1, [r3]
    ldrb.w lr, [r3, #3]
    ldrb r3, [r3, #1]
    bfi lr, r0, #8, #4
    cmp r1, #0x3f
    mov.w r0, #0
    bfi r3, r1, #8, #4
    and r1, r1, #0xc0
    it hi
    movhi r0, #1
    subs r1, #0x80
    it ne
    movne r1, #1
    ands r0, r1
    movs r1, #0
    cmp r3, #0xab
    it hi
    movhi r1, #1
    orrs r0, r1
    lsr.w r1, lr, #6
    cmp r1, #4
    mov.w r1, #0
    it hi
    movhi r1, #1
    orrs r0, r1
    movs r3, #6
    tst r0, r2
    mov.w r2, #0
    bne loc_8092bc8
    b loc_8092c2e
loc_8092c1c:
    movs r0, #0
    lsls r1, r2, #0x1f
    mov.w r3, #6
    mov.w r2, #0
    it eq
    popeq {r7, pc}
    b loc_8092bc8
loc_8092c2e:
    eor r0, r0, #1
    pop {r7, pc}
loc_8092c34:
    push.w {r4, r5, r6, r7, r8, lr}
    sub sp, #0x10
    movw r5, #0x828
    movt r5, #0x2000
    ldrb r0, [r5]
    cmp r0, #3
    bne loc_8092c54
    movw r0, #0xb73
    movt r0, #0x2000
    ldrb r0, [r0]
    cbz r0, loc_8092c5c
loc_8092c54:
    movs r0, #0
loc_8092c56:
    add sp, #0x10
    pop.w {r4, r5, r6, r7, r8, pc}
loc_8092c5c:
    movs r4, #0x10
    movt r4, #0x4002
    ldr r0, [r4]
    ldr.w r1, [r4, #0x800]
    mvns r0, r0
    mvns r1, r1
    movs r6, #4
    ubfx r0, r0, #8, #2
    and.w r1, r6, r1, lsr #10
    adds r7, r1, r0
    mov.w r8, #0
    beq loc_8092c9e
    movs r0, #0xa
    bl delay_us
    ldr r0, [r4]
    ldr.w r1, [r4, #0x800]
    mvns r0, r0
    mvns r1, r1
    ubfx r0, r0, #8, #2
    and.w r1, r6, r1, lsr #10
    add r0, r1
    and.w r4, r0, r7
    b loc_8092ca0
loc_8092c9e:
    movs r4, #0
loc_8092ca0:
    movw r6, #0xfa60
    movt r6, #0x1000
    ldrb r0, [r6, #3]
    strb.w r8, [r6, #3]
    cbnz r4, loc_8092cd4
    cbz r0, loc_8092cd4
    movs r4, #0
    mov r2, sp
    movs r0, #0
    movs r1, #1
    movs r3, #0xf
    str.w r4, [sp, #0xb]
    str r4, [sp, #8]
    strd r4, r4, [sp]
    bl read_touch
    cbnz r0, loc_8092cd4
    mov r0, sp
    bl loc_8092bb0
    mov r4, r0
loc_8092cd4:
    cbz r4, loc_8092ce2
    movs r0, #0
    strh r0, [r6]
    strb r0, [r6, #2]
    movs r0, #1
    strb r0, [r6, #4]
    b loc_8092c56
loc_8092ce2:
    ldrh.w r0, [r5, #0x298]
    cmp r0, #0
    mov.w r0, #2
    it eq
    moveq r0, #3
    b loc_8092c56

.section .seg_8092d00,"ax",%progbits
seg_8092d00:
// 第二阶段休眠例程。正式策略由 power 下的源文件编译。
idle_v2:
    ldr r0, loc_8092db4
    movs r1, #0
    str r1, [r0]
    str r1, [r0, #4]
    movw r1, #0xfcb0
    b.w native_heap
    push.w {r0, r1, r2, r3, ip, lr}
    mrs r2, primask
    cpsid i
    push {r2, r3}
    bl loc_8092dc8
    pop {r2, r3}
    msr primask, r2
    cmp r0, #0
    pop.w {r0, r1, r2, r3, ip, lr}
    bne.w fn_802f3ce
    orr.w r8, r8, r7
    b.w fn_802f322
    ldr r1, loc_8092db4
    movs r0, #0
    strh r0, [r1]
    b.w fn_802ede8
    push.w {r0, r1, r2, r3, ip, lr}
    add r0, sp, #0x18
    bl loc_8092e84
    pop.w {r0, r1, r2, r3, ip, lr}
    ldrb.w r0, [sp, #2]
    b.w fn_80308d8
    ldr r2, loc_8092db4
    it eq
    strbeq r0, [r2, #3]
    ldr r2, loc_8092db8
    ldrb r2, [r2]
    b.w fn_8016a62
    bl loc_8092f34
    cmp r0, #1
    beq.w fn_802f034
    cmp r0, #2
    beq.w fn_802ef72
    cmp r0, #3
    beq.w fn_802ef2c
    ldrb r0, [r6]
    cmp r0, #1
    b.w fn_802ef4e
    ldr r0, loc_8092dbc
    ldrb r0, [r0]
    cmp r0, #3
    bne loc_8092d92
    ldrb.w r0, [sb]
    cbz r0, loc_8092d98
loc_8092d92:
    cmp r4, #2
    bhs.w fn_802f034
loc_8092d98:
    b.w fn_802eee8
    ldr r0, loc_8092db4
    ldrb r1, [r0, #4]
    cbz r1, loc_8092dac
    movs r1, #0
    strb r1, [r0, #4]
    ldr r0, loc_8092dc0
    movs r1, #0xa7
    strb r1, [r0]
loc_8092dac:
    ldr r0, loc_8092dc4
    strb r5, [r0]
    b.w fn_802f106
loc_8092db4:
    .word 0x1000fa60
loc_8092db8:
    .word 0x20000b73
loc_8092dbc:
    .word 0x20000828
loc_8092dc0:
    .word 0x20000ab7
loc_8092dc4:
    .word 0x20000bdd
loc_8092dc8:
    push {r4, lr}
    movs r0, #0x78
    movt r0, #0x2000
    ldrb.w r1, [r0, #0x7b0]
    cmp r1, #3
    movw r1, #0xfa60
    movt r1, #0x1000
    bne loc_8092e7e
    ldrb.w r2, [r0, #0x5c]
    movw r3, #0x152c
    movt r3, #0x2000
    ldrb r2, [r2, r3]
    cmp r2, #0
    bne loc_8092e7e
    movw r2, #0xb73
    movt r2, #0x2000
    ldrb r2, [r2]
    cmp r2, #0
    bne loc_8092e7e
    movw ip, #0x9ec
    movt ip, #0x2000
    ldrb.w r2, [ip]
    cmp r2, #2
    beq loc_8092e7e
    ldrsb.w r2, [r0, #0x2e]
    cmp.w r2, #-1
    ble loc_8092e7e
    ldrb.w r2, [r0, #0x5e]
    movw lr, #0x10
    ldrb r2, [r2, r3]
    movw r3, #0x128d
    cmp r2, #3
    movt lr, #0x4002
    it eq
    movweq r3, #0x2421
    cmp r2, #2
    ldr.w r2, [lr]
    it eq
    movweq r3, #0x1869
    mvns r4, r2
    ldr.w r2, [lr, #0x800]
    ubfx lr, r4, #8, #2
    mvns r2, r2
    movs r4, #4
    and.w r2, r4, r2, lsr #10
    adds.w r2, r2, lr
    beq loc_8092e60
    ldrb r0, [r0]
    cbz r0, loc_8092e60
    movs r0, #0
    strh r0, [r1]
loc_8092e60:
    ldrh r0, [r1]
    cmp r3, r0
    itt hi
    addhi r0, #1
    strhhi r0, [r1]
    cmp r0, r3
    mov.w r0, #1
    ittt hs
    movhs r1, #0
    strbhs.w r1, [ip]
    strbhs.w r0, [ip, #0x184]
    pop {r4, pc}
loc_8092e7e:
    movs r0, #0
    strh r0, [r1]
    pop {r4, pc}
loc_8092e84:
    push {r4, r5, r7, lr}
    movw r5, #0xfa60
    mov r4, r0
    movt r5, #0x1000
    bl loc_8092eb0
    cbz r0, loc_8092ea0
    movs r0, #1
loc_8092e98:
    movs r1, #0
    strh r1, [r5]
    strb r0, [r5, #2]
loc_8092e9e:
    pop {r4, r5, r7, pc}
loc_8092ea0:
    ldrb r0, [r5, #2]
    cmp r0, #0
    beq loc_8092e9e
    ldrb r0, [r4, #2]
    cmp r0, #0
    bne loc_8092e9e
    movs r0, #0
    b loc_8092e98
loc_8092eb0:
    ldrb r1, [r0, #2]
    subs r1, #3
    cmn.w r1, #2
    itt lo
    movlo r0, #0
    bxlo lr
    push {r7, lr}
    add.w ip, r0, #3
    movs r3, #0
    movs r2, #1
loc_8092ec8:
    add r3, ip
    ldrb r0, [r3, #2]
    cmp r0, #0x1f
    bhi loc_8092f1c
    ldrb r1, [r3]
    ldrb.w lr, [r3, #3]
    ldrb r3, [r3, #1]
    bfi lr, r0, #8, #4
    cmp r1, #0x3f
    mov.w r0, #0
    bfi r3, r1, #8, #4
    and r1, r1, #0xc0
    it hi
    movhi r0, #1
    subs r1, #0x80
    it ne
    movne r1, #1
    ands r0, r1
    movs r1, #0
    cmp r3, #0xab
    it hi
    movhi r1, #1
    orrs r0, r1
    lsr.w r1, lr, #6
    cmp r1, #4
    mov.w r1, #0
    it hi
    movhi r1, #1
    orrs r0, r1
    movs r3, #6
    tst r0, r2
    mov.w r2, #0
    bne loc_8092ec8
    b loc_8092f2e
loc_8092f1c:
    movs r0, #0
    lsls r1, r2, #0x1f
    mov.w r3, #6
    mov.w r2, #0
    it eq
    popeq {r7, pc}
    b loc_8092ec8
loc_8092f2e:
    eor r0, r0, #1
    pop {r7, pc}
loc_8092f34:
    push.w {r4, r5, r6, r7, r8, sb, lr}
    sub sp, #0x14
    movw r5, #0x828
    movt r5, #0x2000
    ldrb r0, [r5]
    cmp r0, #3
    bne loc_8092f54
    movw r0, #0xb73
    movt r0, #0x2000
    ldrb r0, [r0]
    cbz r0, loc_8092f5c
loc_8092f54:
    movs r0, #0
loc_8092f56:
    add sp, #0x14
    pop.w {r4, r5, r6, r7, r8, sb, pc}
loc_8092f5c:
    movw r6, #0xfa60
    movt r6, #0x1000
    bl loc_8093204
    cbz r0, loc_8092f72
    movs r0, #0
    strh r0, [r6]
    strb r0, [r6, #3]
    b loc_8092fea
loc_8092f72:
    movs r4, #0x10
    movt r4, #0x4002
    ldr r0, [r4]
    ldr.w r1, [r4, #0x800]
    mvns r0, r0
    mvns r1, r1
    mov.w sb, #4
    ubfx r0, r0, #8, #2
    and.w r1, sb, r1, lsr #10
    adds r7, r1, r0
    mov.w r8, #0
    beq loc_8092fb6
    movs r0, #0xa
    bl delay_us
    ldr r0, [r4]
    ldr.w r1, [r4, #0x800]
    mvns r0, r0
    mvns r1, r1
    ubfx r0, r0, #8, #2
    and.w r1, sb, r1, lsr #10
loc_8092fae:
    add r0, r1
    and.w r4, r0, r7
    b loc_8092fb8
loc_8092fb6:
    movs r4, #0
loc_8092fb8:
    ldrb r0, [r6, #3]
    strb.w r8, [r6, #3]
    cbnz r4, loc_8092fe4
    cbz r0, loc_8092fe4
    movs r4, #0
    add r2, sp, #4
    movs r0, #0
    movs r1, #1
    movs r3, #0xf
    str.w r4, [sp, #0xf]
    str r4, [sp, #0xc]
    strd r4, r4, [sp, #4]
    bl read_touch
    cbnz r0, loc_8092fe4
    add r0, sp, #4
    bl loc_8092eb0
    mov r4, r0
loc_8092fe4:
    cbz r4, loc_8092ff2
    movs r0, #0
    strh r0, [r6]
loc_8092fea:
    strb r0, [r6, #2]
    movs r0, #1
    strb r0, [r6, #4]
    b loc_8092f56
loc_8092ff2:
    ldrh.w r0, [r5, #0x298]
    cmp r0, #0
    mov.w r0, #2
    it eq
    moveq r0, #3
    b loc_8092f56
    bmi loc_8092fae
    push {r4, lr}
    bl rtc_rearm
    pop.w {r4, lr}
    b.w loc_8093058
    push.w {r0, r1, r2, r3, ip, lr}
    bl loc_809311a
    pop.w {r0, r1, r2, r3, ip, lr}
    b.w fn_808f9da
    push.w {r0, r1, r2, r3, ip, lr}
    bl loc_809311a
    pop.w {r0, r1, r2, r3, ip, lr}
    ldr r0, loc_8093054
    strb r5, [r0]
    b.w fn_802f038
    push.w {r4, r5, r6, r7, r8, lr}
    movs r0, #0
    bl loc_80931bc
    mov r8, r0
    b.w fn_8016870
    mov r0, r8
    bl loc_80931bc
    pop.w {r4, r5, r6, r7, r8, lr}
    b.w fn_8016910
loc_8093054:
    .word 0x20000b8e
loc_8093058:
    movw r0, #0xfa65
    movt r0, #0x1000
    ldrb r1, [r0]
    cmp r1, #0
    bne loc_8093118
    movw r1, #0x828
    movt r1, #0x2000
    ldrb r1, [r1]
    cmp r1, #3
    bne loc_8093118
    movw r1, #0xb73
    movt r1, #0x2000
    ldrb r1, [r1]
    cmp r1, #0
    bne loc_8093118
    movw r1, #0x3c00
    movt r1, #0x4001
    ldr r2, [r1]
    lsls r2, r2, #0x11
    bmi loc_8093118
    push {r4, lr}
    movw ip, #0xfc14
    movt ip, #0xffff
    ldr.w r3, [r1, ip]
    movs r2, #0xf0
    and.w lr, r2, r3, lsr #4
    movw r3, #0x400
    movt r3, #0x4002
    ldr r2, [r3, #0xc]
    movs r4, #0xc
    and.w r2, r4, r2, lsr #26
    ldr r4, [r3]
    add r2, lr
    ubfx r4, r4, #0x1c, #2
    add r2, r4
    strb r2, [r0, #3]
    ldr r2, [r1, #8]
    ldr r4, [r1, #0xc]
    mov.w lr, #2
    ubfx r2, r2, #0xe, #1
    and.w r4, lr, r4, lsr #13
    add r2, r4
    strb r2, [r0, #4]
    ldr r2, [r3]
    bic r2, r2, #0x30000000
    str r2, [r3]
    ldr r2, [r3, #0xc]
    bfi r2, lr, #0x1c, #2
    str r2, [r3, #0xc]
    ldr.w r2, [r1, ip]
    movs r3, #1
    bfi r2, r3, #8, #4
    str.w r2, [r1, ip]
    ldr r2, [r1, #8]
    orr r2, r2, #0x4000
    str r2, [r1, #8]
    ldr r2, [r1, #0xc]
    orr r2, r2, #0x4000
    str r2, [r1, #0xc]
    mov.w r2, #0x4000
    str r2, [r1, #0x14]
    strb r3, [r0]
    ldr r0, [r1]
    orr r0, r0, #0x4000
    str r0, [r1]
    dsb sy
    pop {r4, pc}
loc_8093118:
    bx lr
loc_809311a:
    movw r0, #0xfa65
    movt r0, #0x1000
    ldrb r1, [r0]
    cmp r1, #0
    beq loc_80931ba
    movw r1, #0x3c00
    movt r1, #0x4001
    ldr r2, [r1]
    movw ip, #0xfc14
    bic r2, r2, #0x4000
    str r2, [r1]
    ldr r2, [r1, #8]
    ldrb r3, [r0, #4]
    bic r2, r2, #0x4000
    and r3, r3, #1
    orr.w r2, r2, r3, lsl #14
    str r2, [r1, #8]
    ldr r2, [r1, #0xc]
    ldrb r3, [r0, #4]
    bic r2, r2, #0x4000
    and r3, r3, #2
    orr.w r2, r2, r3, lsl #13
    str r2, [r1, #0xc]
    movt ip, #0xffff
    ldr.w r3, [r1, ip]
    ldrb r2, [r0, #3]
    bic r3, r3, #0xf00
    and r2, r2, #0xf0
    orr.w r2, r3, r2, lsl #4
    str.w r2, [r1, ip]
    movw ip, #0x400
    movt ip, #0x4002
    ldr.w r3, [ip]
    ldrb r2, [r0, #3]
    bic r3, r3, #0x30000000
    and r2, r2, #3
    orr.w r2, r3, r2, lsl #28
    str.w r2, [ip]
    ldr.w r2, [ip, #0xc]
    ldrb r3, [r0, #3]
    bic r2, r2, #0x30000000
    ubfx r3, r3, #2, #2
    orr.w r2, r2, r3, lsl #28
    str.w r2, [ip, #0xc]
    mov.w r2, #0x4000
    str r2, [r1, #0x14]
    movs r1, #0
    strb r1, [r0, #1]
    strb r1, [r0]
loc_80931ba:
    bx lr
loc_80931bc:
    movw ip, #0xfa65
    movt ip, #0x1000
    ldrb.w r2, [ip]
    cbz r2, loc_8093200
    movw r2, #0x3c14
    movt r2, #0x4001
    ldr r3, [r2]
    and r1, r3, #0x2000
    lsls r3, r3, #0x11
    orr.w r0, r0, r1
    it pl
    bxpl lr
    mov.w r1, #0x4000
    str r1, [r2]
    cbnz r0, loc_80931f8
    movw r1, #0x810
    movt r1, #0x4002
    ldr r1, [r1]
    lsls r1, r1, #0x12
    bmi loc_8093200
loc_80931f8:
    movs r1, #1
    strb.w r1, [ip, #1]
    bx lr
loc_8093200:
    movs r0, #0
    bx lr
loc_8093204:
    movw r0, #0xfa65
    movt r0, #0x1000
    ldrb r1, [r0]
    cbz r1, loc_809321a
    ldrb r0, [r0, #1]
    cmp r0, #0
    it ne
    movne r0, #1
    bx lr
loc_809321a:
    movs r0, #0
    bx lr

.section .seg_8093c00,"ax",%progbits
seg_8093c00:
frame_activity:
    ldrb r0, [r4]
    cmp r0, #0xb6
    bne loc_8093c1a
    ldr r1, loc_8093c20
    ldrb r0, [r1]
    cmp r0, #3
    bne loc_8093c1a
    movs r0, #0
    ldr r1, loc_8093c24
    strh r0, [r1]
    ldr r1, loc_8093c28
    strb r0, [r1, #1]
    strh r0, [r1, #0xe]
loc_8093c1a:
    b.w fn_802ede8
    movs r0, r0
loc_8093c20:
    .word 0x20000828
loc_8093c24:
    .word 0x1000fa60
loc_8093c28:
    .word 0x20000ab0

.section .seg_80ab10c,"ax",%progbits
seg_80ab10c:
    bl touch
