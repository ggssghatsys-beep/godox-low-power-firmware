.syntax unified
.cpu cortex-m4
.thumb
.global group_modes
.thumb_func
group_modes:
    // r0=count from the native load. r4 is reset on all fallback paths.
    subs r4,r0,#3
    cmp r4,#1
    bhi slow
    ldrb r4,[r5]
    cbz r4,from_zero
    cmp r4,#1
    bne slow
    // Slots 1..3. All word and halfword accesses are naturally aligned.
    ldr r2,[r6]
    ldrh.w r1,[r9,#2]
    ldrb.w r4,[r9,#1]
    orr r1,r4,r1,lsl #8
    cmp.w r1,r2,lsr #8
    bne slow
    cmp r0,#4
    bne last_in_middle
    ldrb.w r1,[r9,#4]
    ldrb r2,[r6,#4]
    cmp r1,r2
    bne slow
    b confirm_one
last_in_middle:
    lsrs r1,#16
confirm_one:
    ldrb r4,[r5]
    cmp r4,#1
    bne restart
    b confirm_count
from_zero:
    ldrh.w r1,[r9]
    ldrh.w r2,[r9,#2]
    orr r1,r1,r2,lsl #16
    ldr r2,[r6]
    cmp r0,#3
    itt eq
    lsleq r1,#8
    lsleq r2,#8
    cmp r1,r2
    bne slow
    lsrs r1,#24
    ldrb r4,[r5]
    cbnz r4,restart
confirm_count:
    ldrb.w r4,[r8]
    cmp r4,r0
    bne restart
    mov r2,r1                   // r4=r0=count and NZCV already match native exit
    b.w after_modes
restart:
    ldrb.w r0,[r8]
slow:
    movs r4,#0
    cmp r0,#0
    b.w count_branch
