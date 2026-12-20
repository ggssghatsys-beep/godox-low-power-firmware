.syntax unified
.cpu cortex-m4
.thumb
.text
.global syncR, periodicR, rearmR
.thumb_func
syncR:
 movs r0,#1
 bl multi_rf
 ldr pc,=0x8027369
.thumb_func
periodicR:
 movs r0,#0
 bl multi_rf
#ifdef MASTER_UI
 ldr r3,=0x080a4827 // OEM lamp queue, with its busy and rate checks
 blx r3
#endif
 pop.w {r4-r11,ip,pc}
.thumb_func
rearmR:
 ldr r3,=0x1000f710
 mov.w ip,#0
 strb.w ip,[r3,#7]
 ldr pc,=0x80a7791
.ltorg
#ifdef MASTER_UI
// The synchronous style transition at 0x804fac0 keeps a 640-byte temporary
// in the LVGL buffer pool through the next image decode. Scope it to this
// call instead. Mirror the live locals and two saved arguments in a new
// aligned frame. Native early exits bypass both hooks, leaving SP unchanged.
.global transitionBeginR,transitionEndR
.thumb_func
transitionBeginR:
 ldr r1,[sp,#12]
 ldrd r2,r3,[sp,#28]
 sub.w sp,sp,#680
 str r1,[sp,#12]
 strd r2,r3,[sp,#28]
 add r0,sp,#40
 bx lr
.thumb_func
transitionEndR:
 add.w sp,sp,#680
 bx lr
#endif
// Match the Test7 master drawer. Skip temporary animated style allocations
// while two large screens are being exchanged. Keep the final native redraw.
.global drawerR
.thumb_func
drawerR:
 ldr r1,=0x20000be7
 ldrb r1,[r1]
 cmp r1,#1
 bne 1f
 ldr r1,=0x20000db0
 ldrb r1,[r1]
 cbz r1,1f
 ldr pc,=0x804fcd5
1: ldr pc,=0x80a25d1
.ltorg
// R: create extra Gr rows only when Gr is visible. Four native rows are
// retained for the OEM callbacks while Multi uses Test7's flat renderer.
.global baseRows,extraRows,hideRows,showRows
.thumb_func
baseRows:
 ldr r0,=0x20000afb
 ldrb r0,[r0]
 and r0,r0,#3
 cmp r0,#2
 bne 1f
 ldr pc,=0x8024fd5
1: ldr pc,=0x809d685
.thumb_func
extraRows:
 ldr r0,=0x20000afb
 ldrb r0,[r0]
 and r0,r0,#3
 cmp r0,#2
 it eq
 bxeq lr
 ldr pc,=0x809dbc7
.thumb_func
hideRows:
 push {r4-r6,lr}
 ldr r2,=0x804b71b
 blx r2
 ldr pc,=0x809db97
.thumb_func
showRows:
 push {r0,r1,r4,lr}
 ldr r2,=0x1000ffbc
 ldr r2,[r2]
 cbnz r2,2f
 ldr r2,=0x804cb6f
 blx r2
 cmp r0,#4
 bne 2f
 ldr r2,=0x200000bc
 ldrb r2,[r2]
 subs r3,r2,#1
 cmp r3,#6
 bhi 2f
 cmp r2,#6
 beq 2f
 cmp r2,#1
 ite eq
 moveq r3,#0
 movne r3,#1
 ldr r2,=0x200000c9
 ldrb r2,[r2]
 cmp r2,r3
 bne 2f
 ldr r2,=0x809dbc7
 blx r2
2: pop.w {r0,r1,r4,lr}
 ldr pc,=0x8097b81
.ltorg
.global maskR,fieldsR,toggleR
.thumb_func
maskR:
 ldr r0,=0x20000afb
 ldrb r0,[r0]
 and r0,r0,#3
 cmp r0,#2
 itt eq
 andeq r1,r1,#2
 orreq r1,r1,#1
 strb r1,[r6,#11]
 pop {r4,r5,r6,pc}
.thumb_func
fieldsR:
 ldrb r1,[r0,#36]
 tst r1,#128
 it ne
 andne r1,r1,#3
 bx lr
.thumb_func
toggleR:
 ldr r3,=0x20000afb
 ldrb r3,[r3]
 and r3,r3,#3
 cmp r3,#2
 bne 1f
 cmp r0,#1
 it ne
 movne r1,#0
1: lsl r0,r1,r0
 bx lr
.ltorg

