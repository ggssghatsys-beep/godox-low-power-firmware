/* V1.18 halfshutter-wake/hooks.S: camera_post_apply, R V1.02 bindings.
 * R validator at 0x0801fcc4 stacked r4-r11 and LR. Keep the native
 * validation path except for M settings on the exact B0 refresh call. */
.syntax unified
.thumb
.cpu cortex-m4
.global camera4_post_apply
.thumb_func
camera4_post_apply:
    tst.w r10,#0x10
    beq .Lgeneric
    ldr.w r12,[sp,#32]
    push {r2,r3}
    ldr r2,=0x0801d379
    cmp r12,r2
    bne .Lnative
    cbz r1,.Lsingle
    cmp r1,#3
    bne .Lnative
    ldr r2,=0x20000afc
    ldrb r2,[r2,r0]
    b .Lcheck
.Lsingle:
    and r2,r10,#3
.Lcheck:
    cmp r2,#1
    bne .Lnative
    pop {r2,r3}
.Lgeneric:
    ldr.w pc,.Lgeneric_addr
.Lnative:
    pop {r2,r3}
    ldr.w pc,.Lnative_addr
.balign 4
.Lgeneric_addr: .word 0x0801fe05
.Lnative_addr: .word 0x0801fdc5
.ltorg
