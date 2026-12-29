.syntax unified
.cpu cortex-m4
.thumb
.global fast
.thumb_func
fast:
    ldr r0, =0x1000fd14
    ldrb r1, [r0,#0x2b]
    lsls r1,r1,#31          // R2 080a369e: test bit 24 of fd3c, exclusively
    bne slow
    ldr r1, [r0]            // muted, active, closing
    ldrh r2, [r0,#0x27c]    // Gr work
    orrs r1,r2
    ldr r2, [r0,#0x8c]      // zoom mask (bits 0-15), cap, page
    bic r2,r2,#0x00ff0000
    orrs r1,r2
    bne slow                // conservative: service every nonzero page
    pop.w {r4-r12,pc}       // displaced caller frame, same as 080a24f0
slow:
    bl service_zoom
    b.w service_gr

// Keep the full aligned R2 frame for the native poll and slow continuation.
// Continue with the original tick + context code when there is model work.
.global model_idle
.thumb_func
model_idle:
    push.w {r4-r10,lr}
    ldr r6,=0x1000fc94
    bl native_poll
    ldrb r0,[r6,#100]
    cbz r0,model_done
    bl tick_get             // R2 tick sets the byte at 20001100 even on idle
    mov r4,r0
    ldm r6,{r0-r2}
    cbnz r0,model_slow
    cbnz r1,model_slow
    cbnz r2,model_slow
    ldrb r0,[r6,#84]        // active
    cbnz r0,model_slow
    ldrb r0,[r6,#107]       // transition frame
    cbnz r0,model_slow
    ldr r0,=0x20000828
    ldr r1,[r0]             // role, channel, unused by identity, id
    uxtb r2,r1
    cmp r2,#3
    bne model_slow
    ldrb.w r2,[r0,#0x2d1]   // mode at af9
    and r2,r2,#3
    cmp r2,#2
    beq model_slow
    ldr r2,=0x200000bc
    ldrb r3,[r2,#13]        // mount
    cmp r3,#1
    bhi model_slow
    ldrb r2,[r2]            // type
    ldr r0,[r6,#-4]         // saved {channel,id,type,mount}
    eor r0,r0,r3,lsl #24
    eor r0,r0,r2,lsl #16
    uxtb r2,r1,ror #8       // channel
    eors r0,r2
    lsrs r1,r1,#24          // id
    eors r0,r0,r1,lsl #8
    bne model_slow
    ldr r0,[r6,#128]         // selective-radio owner word
    ldrb r1,[r6,#133]        // busy
    cbnz r0,model_slow
    cbnz r1,model_slow
    ldrb r0,[r6,#271]        // page
    cmp r0,#4
    beq model_slow
model_done:
    pop.w {r4-r10,pc}
model_slow:
    b.w work_after_tick      // r4 holds the original tick, exactly one call
