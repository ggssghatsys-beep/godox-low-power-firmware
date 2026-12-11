.syntax unified
.cpu cortex-m4
.thumb

.section .text.original_event,"ax",%progbits
.global original_event
.thumb_func
original_event:
    cmp r0,#0
    itt eq
    moveq r0,#1
    bxeq lr
    b.w original_event_body

.section .rollout.open_page_hook,"ax",%progbits
    b.w open_page_gate

.section .text.open_page_gate,"ax",%progbits
.thumb_func
open_page_gate:
    cmp r1,#1
    itt eq
    moveq r0,#0
    bxeq lr
    push.w {r4-r11,lr}
    b.w open_page_body

.section .rollout.menu_key_hook,"ax",%progbits
    b.w menu_key_zoom

.section .text.menu_key_zoom,"ax",%progbits
.thumb_func
menu_key_zoom:
    bl rollout_back
    cbnz r0,1f
    ldr r2,=RC9_SCENE
    ldrb r0,[r2]
    b.w menu_key_continue
1:  b.w menu_key_done
    .ltorg

.section .rollout.gr_drawer_hook,"ax",%progbits
    bl rollout_gr_drawer
