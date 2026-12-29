.syntax unified
.cpu cortex-m4
.thumb
.text
.global lamp_card_hook
.thumb_func
lamp_card_hook:
    push.w {r0-r3,r12,lr}
    bl r2_lamp_card
    cmp r0,#0
    pop.w {r0-r3,r12,lr}
    beq 1f
    add sp,#0x14
    pop.w {r4-r11,pc}
1:
    movs r0,#1
    str r0,[sp,#0x10]
    ldr pc,=0x08015e33
.ltorg
