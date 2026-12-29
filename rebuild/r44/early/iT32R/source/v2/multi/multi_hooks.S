.syntax unified
.cpu cortex-m4
.thumb
.text
/* Entry points are reached only from the original Multi branches.
   Leave the sender call and BE/BF sequencing to the native R code. */
.global multi_sync
.thumb_func
multi_sync:
    movs r0,#1
    bl multi_rf
    ldr r0,=0x20000ae2
    movs r1,#0xbe
    ldr pc,=0x080272fb
.global multi_periodic
.thumb_func
multi_periodic:
    movs r0,#0
    bl multi_rf
    ldr r4,=0x20000ae2
    ldrb r0,[r7,#15]
    ldr pc,=0x08027659
.global multi_rearm
.thumb_func
multi_rearm:
    ldr r3,=0x1000fc60
    mov.w ip,#0
    strb.w ip,[r3,#7]
    ldr pc,=0x08022e81
.ltorg

.global multi_popup
.thumb_func
multi_popup:
    add sp,#12
    pop.w {r4-r11,lr}
    b.w multi_install
.global multi_close
.thumb_func
multi_close:
    push {r4-r6,lr}
    ldr pc,=0x0802ebc1
.global multi_caption
.thumb_func
multi_caption:
    mov r0,sp
    bl multi_summary
    lsrs r5,r0,#1
    ldr pc,=0x08058d93
.ltorg

.global multi_gr_periodic
.thumb_func
multi_gr_periodic:
    bl multi_restore
    strb r4,[r7,#17]
    ldrb.w r0,[r8]
    ldr pc,=0x0802749d
.global multi_gr_sync
.thumb_func
multi_gr_sync:
    bl multi_restore
    ldrb r0,[r5]
    movs r4,#0
    ldr pc,=0x08027243
.ltorg
