/* iT32R V1.02. Adapted from preset-page/entry/entry.S (active low PC1+PC14).
 * C ABI: return 1 if the current LVGL encoder sample has been consumed. */
.syntax unified
.cpu cortex-m4
.thumb
.text
.equ chord_state,0x1000fb40
.global chord_sample
.thumb_func
chord_sample:
    ldr r5,=0x200000a4
    ldr r7,=chord_state
    ldrb r2,[r7]
    cmp r4,#6
    beq both
    cbz r2,resume
    tst r4,#6
    beq reset
    bic r4,r4,#6
    b resume
reset:
    movs r2,#0
    strb r2,[r7]
resume:
    movs r7,#0
    ldr pc,=0x0801e165
both:
    cmp r2,#255
    beq consume
    adds r2,#1
    cmp r2,#4
    blo count
    movs r2,#255
    strb r2,[r7]
    ldr r0,=0x2000009d
    ldrb r0,[r0]
    tst r0,#16
    bne dark
    movs r2,#1
    strb r2,[r7,#1]
    ldr r0,=0x0802edc9
    blx r0
    b consume
dark:
    @ Complete R's own key debounce and use its normal display-wake path.
    ldr r0,=0x20000078
    movs r2,#6
    strh r2,[r0,#14]
    movs r2,#3
    strb r2,[r0,#2]
    movs r2,#0
    strb r2,[r0]
    b resume
count:
    strb r2,[r7]
consume:
    movs r4,#0
    b resume

.global chord_read
.thumb_func
chord_read:
    ldr r2,=chord_state
    ldrh r3,[r2]
    cbnz r3,latched
    @ Cover the input poll before the first debounce sample.
    ldr r2,=0x40020810
    ldr r2,[r2]
    movw r3,#0x4002
    tst r2,r3
    beq suppress
    movs r0,#0
    bx lr
latched:
    tst r3,#0x100
    beq suppress
    movs r3,#0
    strb r3,[r2,#1]
    push {r1,lr}
    bl toggle
    pop.w {r1,lr}
suppress:
    movs r2,#0
    strh r2,[r1,#12]
    strb r2,[r1,#14]
    ldr r3,=0x20000094
    str r2,[r3]
    movs r0,#1
    bx lr

.thumb_func
toggle:
    push {r4,lr}
    ldr r0,=0x20000b88
    ldrb r1,[r0]
    eor r1,r1,#1
    strb r1,[r0]
    ldr r0,=0x20001582
    strb r1,[r0]
    cbz r1,unlock
    ldr r0,=0x08036609
    blx r0
    pop {r4,pc}
unlock:
    ldr r4,=0x20000c84
    ldr r0,[r4]
    cbz r0,done
    ldr r2,=0x0804e43d
    blx r2
    cbz r0,forget
    ldr r0,[r4]
    ldr r2,=0x0804c181
    blx r2
forget:
    movs r0,#0
    str r0,[r4]
done:
    pop {r4,pc}
.ltorg
