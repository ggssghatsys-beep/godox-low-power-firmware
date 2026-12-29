.syntax unified
.thumb
.cpu cortex-m4
/* iT32 V1.18 Test2. A display shadow, not a second FEC term.
   Mailbox[0..3] = mode/CH/group/ID with low byte replaced by tagged index.
   [4] active, [5] shadow raw, [6] local raw on entry, [7] reserved,
   [8] pending flag set in IRQ, [12..15] current display identity. */
.equ mbox, 0x1000fa24
.equ radio, 0x20000828
.equ local, 0x20000b2c
.macro sym n
.global \n
.type \n,%function
.thumb_func
\n:
.endm
sym init
    subs r1,#48
    ldr r3,=0x1000fa04
    movs r2,#0
    str r2,[r3]
    ldr r3,=mbox
    movs r2,#0
    str r2,[r3]
    str r2,[r3,#4]
    str r2,[r3,#8]
    str r2,[r3,#12]
    ldr pc,=0x808b0c9
.ltorg
sym receive
    cmp r1,#0xe6
    beq 1f
    cmp r1,#0xb1
    bne 9f
    cmp r2,#0
    beq 9f
    ldr r12,=mbox
    push {r0}
    movs r0,#0
    strb r0,[r12,#8]
    strb r0,[r12,#4]
    pop {r0}
9:  ldr pc,=0x8096919
1:  cmp r0,r3
    bne 2f
    subs r0,#10
    cmp r0,#3
    bhi 2f
    subs r2,#0xa0
    cmp r2,#18
    bhi 2f
    ldr r0,=0x1000fa4c
    ldrb r0,[r0]
    cmp r0,#1
    bne 2f
    ldr r0,=0x20000af9
    ldrb r0,[r0]
    tst r0,#3
    bne 2f
    ldr r0,=radio
    ldr r0,[r0]
    uxtb r1,r0
    cmp r1,#4
    bne 2f
    adds r2,#1
    bfi r0,r2,#0,#8
    ldr r1,=mbox
    str r0,[r1]
    movs r0,#1
    strb r0,[r1,#8]
2:  ldr pc,=0x8026f05
.ltorg
/* Update only in LVGL foreground. Render via the lamp's original numeric controls. */
sym poll
    push {r0,r4-r7,lr}
    bl service
    ldr r4,=mbox
    ldr r5,=radio
    ldr r5,[r5]
    movs r6,#0
    ldrb r7,[r4,#4]
    ldr r0,=0x20000be3
    ldrb r1,[r0]
    cmp r1,#2
    bne clear
    ldr r0,=0x20000bde
    ldrb r1,[r0]
    cmp r1,#0
    bne done
    uxtb r0,r5
    cmp r0,#4
    bne clear
    ldr r0,=0x20000af9
    ldrb r0,[r0]
    tst r0,#3
    bne clear
    ldr r0,=0x1000fa4c
    ldrb r0,[r0]
    cmp r0,#1
    bne retire
    ldr r0,=local
    ldrb r3,[r0]
    ldrb r0,[r4,#8]
    cbz r0,check
    strb r6,[r4,#8]
    ldr r0,[r4]
    eors r1,r0,r5
    lsrs r1,r1,#8
    bne retire
    uxtb r0,r0
    rsb r0,r0,#10
    lsls r0,r0,#1
    uxtb r0,r0
    ldrb r1,[r4,#5]
    strb r0,[r4,#5]
    strb r3,[r4,#6]
    str r5,[r4,#12]
    movs r6,#1
    cmp r0,r1
    bne refresh
    b change
check:
    cbz r7,done
    ldr r0,[r4,#12]
    cmp r0,r5
    bne retire
    ldrb r0,[r4,#6]
    cmp r0,r3
    beq done
retire:
    strb r6,[r4,#8]
change:
    cmp r7,r6
    beq done
refresh:
    strb r6,[r4,#4]
    ldr r0,=0x20001ba8
    ldr r0,[r0]
    cbz r0,done
    ldr r1,=0x8026035
    blx r1
    b done
clear:
    strb r6,[r4,#4]
    strb r6,[r4,#8]
done:
    pop.w {r0,r4-r7,lr}
    ldr pc,=0x80533e1
.ltorg
sym layout
    ldr r0,=mbox
    ldrb r0,[r0,#4]
    cbz r0,1f
    ldr pc,=0x80261fb
1:  ldr r0,=0x20000a23
    ldrb r0,[r0]
    ldr pc,=0x80261a3
.ltorg
sym number
    ldr r0,=mbox
    ldrb r1,[r0,#4]
    cbz r1,1f
    adds r5,r0,#5
    ldr pc,=0x80301bf
1:  ldr r0,=0x20000a23
    ldrb r0,[r0]
    ldr pc,=0x803018f
.ltorg
sym slider
    ldr r0,=mbox
    ldrb r1,[r0,#4]
    cmp r1,#0
    ite eq
    ldreq r0,=local
    addne r0,#5
    ldr.w r5,[fp,#0x18]
    ldr pc,=0x80594f9
.ltorg

sym dispatch
    cbz r0,1f
    cmp r0,#1
    mov r0,r8
    b.w  original
1:  mov r0,r5
    mov r1,r7
    mov r2,r9
    mov r3,r10
    bl drag
    b.w finish
sym release
    movw r1,#0xfce1
    bx lr
sym ext_release
    push {r0,lr}
    movs r2,#0
    blx r3
    pop.w {r0,lr}
    ldr r0,[r0,#16]
    cbz r0,8f
    movw r1,#0xfce1
    b.w tint
8:  bx lr
.ltorg
