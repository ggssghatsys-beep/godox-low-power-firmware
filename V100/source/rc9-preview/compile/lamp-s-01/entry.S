.syntax unified
.thumb
.section .entry,"ax",%progbits
.global quick_table
.thumb_func
quick_table:
    b.w listen
    b.w drawer_return
    b.w radio_open_tile
.thumb_func
drawer_return:
    push {r0-r4,lr}
    bl register_lamp
    pop {r0-r4,lr}
    movs r3,#40
    str r4,[sp]
    ldr pc,=drawer_continue
