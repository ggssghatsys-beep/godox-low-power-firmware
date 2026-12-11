/* Native RGB565 rect callback. r4 = ctx, r5 = row data / triangle x,
 * r6,r7 = row centre or triangle bounds, r8 = row count, r9 = direction.
 * Stack holds rectangle (8), native draw descriptor (64), row pointer (4).
 */
.syntax unified
.thumb
.section .text.tracks,"ax",%progbits
.global tracks
.thumb_func
tracks:
    push {r4-r9,lr}
    sub sp,#76
    mov r4,r1
    ldrb r2,[r0,#25]
    adds r0,#176
    str r0,[sp,#72]
    movs r0,#0
    movs r1,#64
    add r3,sp,#8
.Lzero:
    subs r1,#4
    str r0,[r3,r1]
    bne .Lzero
    movs r0,#255
    strb r0,[r3,#3]
    movw r0,#65535
    str r0,[sp,#12]
    movw r5,#353
    movs r6,#1
    movs r7,#10
    cmp r2,#1
    beq .Lfirst
    adds r5,#7
    rsbs r6,r6,#0
    subs r7,#3
.Lfirst:
    mov r9,r6
    mov r8,r7
    movs r6,#20
    movs r7,#34
.Ltriangle:
    mov r0,r5
    mov r1,r6
    mov r2,r5
    mov r3,r7
    bl .Lrect
    add r5,r9
    adds r6,#1
    subs r7,#1
    cmp r6,r7
    ble .Ltriangle
    movs r5,#0
    movs r6,#39
    movs r7,#87
.Lrow:
    movw r0,#0x632c
    str r0,[sp,#12]
    add.w r2,r6,#120
    bl .Lline
    ldr r0,[sp,#72]
    ldrb r2,[r0,r5]
    cbz r2,.Lnext
    movw r0,#65535
    str r0,[sp,#12]
    subs r2,#1
    movs r1,#13
    mla r2,r1,r2,r6
    adds r2,#2
    mov r9,r2
    bl .Lline
    sub.w r0,r9,#2
    subs r1,r7,#6
    add.w r2,r9,#2
    adds r3,r7,#6
    bl .Lrect
.Lnext:
    adds r5,#1
    adds r7,#59
    cmp r5,#5
    itt eq
    addeq r6,#236
    moveq r7,#87
    cmp r5,r8
    blo .Lrow
    add sp,#76
    pop {r4-r9,pc}
.Lline:
    mov r0,r6
    subs r1,r7,#1
    adds r3,r7,#1
.Lrect:
    pkhbt r0,r0,r1,lsl #16
    pkhbt r2,r2,r3,lsl #16
    str r0,[sp]
    str r2,[sp,#4]
    mov r0,r4
    add r1,sp,#8
    mov r2,sp
    ldr r3,[r4,#16]
    bx r3

/* Probe 42 x 512 B. Stack the pointers and free every successful probe. */
.section .text.page_room,"ax",%progbits
.global page_room
.thumb_func
page_room:
    push {r4-r6,lr}
    sub sp,#168
    mov r5,sp
    movs r4,#0
    mov r6,r4
1:  mov.w r0,#512
    bl allocate
    cbz r0,2f
    stmia r5!,{r0}
    adds r4,#1
    cmp r4,#42
    bne 1b
    movs r6,#1
2:  cbz r4,4f
3:  subs r5,#4
    ldr r0,[r5]
    bl release
    subs r4,#1
    bne 3b
4:  mov r0,r6
    add sp,#168
    pop {r4-r6,pc}
