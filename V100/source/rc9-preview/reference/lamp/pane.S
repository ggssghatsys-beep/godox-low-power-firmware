/* Fixed Nikon modeling-light geometry. Page field offsets checked in lamp.c. */
.syntax unified
.thumb
.section .text.pane,"ax",%progbits
.global pane
.thumb_func
pane:
    push {r3-r9,lr}
    mov r4,r0
    mov r5,r1
    strb r1,[r4,#25]
    movs r1,#0
    strb r1,[r4,#51]
    str r1,[r4,#40]
    ldr r0,[r4]
    bl editing
    adds r4,#52                 /* key vector */
    movs r6,#0                  /* slot */
    movs r7,#6                  /* x */
    movs r0,#58
    cbz r5,1f
    movs r0,#60
1:  mov r8,r0                  /* y */
.Ltile:
    ldr.w r9,[r4,r6,lsl #2]
    movs r1,#1
    cbz r5,.Lvis
    cmp r6,#10
    bhs 2f
    cmp r5,#1
    b 3f
2:  cmp r6,#17
    bhs 4f
    cmp r5,#2
3:  beq .Lvis
4:  movs r1,#0
.Lvis:
    mov r0,r9
    str r1,[sp]
    bl visible
    ldr r1,[sp]
    cmp r1,#0
    beq .Lnext
    cbz r5,.Lon
    subs r0,r6,#1
    it mi
    movmi r0,#17
    bl state
    cmp r0,#0
    bgt .Lon
    mov r0,r9
    movs r1,#128
    bl add_state
    b .Llabel
.Lon:
    mov r0,r9
    movs r1,#128
    bl clear_state
.Llabel:
    mov r0,r9
    movs r1,#0
    bl child
    str r0,[sp]
    ldr r1,=0x0807c860
    cbnz r5,5f
    cmp r6,#17
    it ne
    ldrne r1,=0x08084db0
5:  movs r2,#0
    bl set_font
    ldr r0,[sp]
    movs r1,#9
    movs r2,#0
    cbz r5,6f
    movs r1,#7
    movs r2,#5
6:  movs r3,#0
    bl align_obj
    mov r0,r9
    mov r1,r7
    mov r2,r8
    cmp r5,#0
    ittee ne
    movne r3,#55
    movne r12,#230
    moveq r3,#70
    moveq r12,#74
    str r3,[sp]
    mov r3,r12
    bl box
    cbz r5,.Lquick
    add.w r8,r8,#59
    movw r0,#355
    cmp r8,r0
    itt eq
    moveq r8,#60
    moveq r7,#242
    b .Lnext
.Lquick:
    adds r7,#78
    cmp r7,#474
    itt eq
    moveq r7,#6
    addeq r8,r8,#76
.Lnext:
    adds r6,#1
    cmp r6,#18
    blo .Ltile
    movs r6,#0
    add.w r7,r4,#84             /* values */
.Lvalue:
    ldm r7!,{r0}
    movs r1,#0
    cbz r5,7f
    cmp r5,#1
    beq 8f
    cmp r6,#7
    bhs 7f
8:  movs r1,#1
7:  bl visible
    adds r6,#1
    cmp r6,#10
    blo .Lvalue
    ldr r6,[r4,#72]             /* power */
    ldr r7,[r4,#76]             /* back */
    mov r0,r6
    movs r1,#0
    bl child
    clz r1,r5
    lsrs r1,#5
    bl visible
    adr r0,.Lheaders
    cbnz r5,9f
    adds r0,#12
9:  mov r8,r0
    mov r0,r6
    bl .Lplace
    mov r0,r7
    bl .Lplace
    cbnz r5,.Lnavend
    ldr r6,[r4]
.Lnavend:
    ldr r0,[r4,#80]
    clz r1,r5
    lsrs r1,#5
    bl visible
    mov r0,r6
    bl focus
    subs r4,#52
    mov r0,r4
    movs r1,#0
    pop {r3-r9,lr}
    b.w paint
/* Stack argument goes into pane's reserved outbound area. */
.Lplace:
    ldrh r1,[r8],#2
    ldrh r2,[r8],#2
    ldrb r3,[r8],#1
    ldrb r12,[r8],#1
    str r12,[sp]
    b.w box
.p2align 2
.Lheaders:
    .hword 242,2
    .byte 230,51
    .hword 6,2
    .byte 230,51
    .hword 245,290
    .byte 220,60
    .hword 408,2
    .byte 66,48
.ltorg
