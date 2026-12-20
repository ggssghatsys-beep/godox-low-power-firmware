.syntax unified
.cpu cortex-m4
.thumb
.text

.global multi_sync
.thumb_func
multi_sync:
 movs r0,#1
 bl multi_rf
 ldr pc,=0x802737d
.global multi_periodic
.thumb_func
multi_periodic:
 movs r0,#0
 bl multi_rf
 pop.w {r4-r11,ip,pc}
.global multi_rearm
.thumb_func
multi_rearm:
    ldr r3,=0x1000f710
    mov.w ip,#0
    strb.w ip,[r3,#7]
    ldr pc,=0x8022dbd
.ltorg

.global multi_gr_periodic
.thumb_func
multi_gr_periodic:
    bl multi_restore
    strb r4,[r7,#17]
    ldrb.w r0,[r8]
    ldr pc,=0x80274b1
.global multi_gr_sync
.thumb_func
multi_gr_sync:
    bl multi_restore
    ldrb r0,[r5]
    movs r4,#0
    ldr pc,=0x8027257
.ltorg

.syntax unified
.thumb
.cpu cortex-m4
.global drawer_state
.thumb_func
drawer_state:
 ldr r1,=0x20000be3
 ldrb r1,[r1]
 cmp r1,#1
 bne normal
 ldr r1,=0x20000db4
 ldrb r1,[r1]
 cbz r1,normal
 ldr pc,=0x804fd4d
normal:
 ldr pc,=0x80a25d1
.ltorg

.global native_encoder
.thumb_func
native_encoder:
 push.w {r4-r10,lr}
 ldr pc,=0x0803b675
.ltorg
.global aux6
.thumb_func
aux6:
 ldrb r3,[r1,#24]
 cmp r3,#0xba
 beq aux_multi
 push {r4,r5,r6,lr}
 ldrb.w r3,[r1,#34]
 ldr pc,=0x8094993
.global action6
.thumb_func
action6:
#ifndef MASTER_UI
 // Test7 input iT32_V1.18.input, 0x0806a1fe..0x0806a211. The historical
 // Multi menu ignored action 3. Master UI routes it to clear6 instead.
 ldr r2,=0x20000af9
 ldrb r2,[r2]
 and r2,r2,#3
 cmp r2,#2
 bne 1f
 cmp r0,#3
 bne 1f
 movs r0,#0
 bx lr
1:
#endif
 cmp r0,#2
 bne nondelete
 ldr pc,=0x8090bd1
nondelete:
 ldr pc,=0x8090be3
.global savemask6
.thumb_func
savemask6:
 ldr r1,=0x20000af9
 ldrb r1,[r1]
 and r1,r1,#3
 cmp r1,#2
 ite eq
 moveq r1,#3
 ldrbne r1,[r6,#2]
 movs r0,#1
 ldr pc,=0x8090977
.global toggle6
.thumb_func
toggle6:
 ldr r2,=0x20000af9
 ldrb r2,[r2]
 and r2,r2,#3
 cmp r2,#2
 bne anyfield
 cmp r0,#1
 bne endtoggle
anyfield:
 movs r1,#1
 ldrb r2,[r6,#1]
 ldr pc,=0x809085f
endtoggle:
 pop {r4,r5,r6,pc}
.ltorg
.global queue6
.thumb_func
queue6:
 ldr r1,=0x20000af9
 ldrb r1,[r1]
 and r1,r1,#3
 cmp r1,#2
 bne normal6
 ldr r1,=0x20000828
 ldrb r1,[r1]
 cmp r1,#3
 bne normal6
 ldr r1,=0x1000fc5e
 movs r0,#0
 strb r0,[r1]
 bx lr
normal6:
 push {r4,r5,r6,lr}
 movw r6,#0xaf9
 ldr pc,=0x808d51f
.global shoot6
.thumb_func
shoot6:
 ldr r0,=0x20000af9
 ldrb r0,[r0]
 and r0,r0,#3
 cmp r0,#2
 bne allow6
 movs r0,#0
 bx lr
allow6:
 ldr pc,=0x8090e85
.ltorg
