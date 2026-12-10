.syntax unified
.cpu cortex-m4
.thumb
// This block replaces the two arms of the native B6 sync selection.
// r0 = first B6 flag, [r8] = role. Preserve the parser's callee-saved registers.
.section .shoe,"ax"
.global shoe
.thumb_func
shoe:
 push {r4,r5}
 cmp r0,#1
 ite eq
 moveq r4,#1
 movne r4,#0
 ldrb.w r0,[r8]
 cmp r0,#3
 bne store_sync
 bl modes
 lsls r0,#30
 bpl b3
 add.w r2,r4,#HEADER
 movs r1,#0xe0
 bl broadcast_gap
 cmp r4,#0
 ite eq
 moveq r2,#0x3d
 movne r2,#0x25
 movs r1,#0xe1
 bl broadcast_gap
b3:
 mov r2,r4
 bl broadcast_b3
store_sync:
 ldr r1,[pc,#SHOE_SYNC_DELTA]  // OEM parser's existing SYNC literal
 lsls r0,r4,#4
 adds r0,#10
 strb r0,[r1]
#ifdef FUJI
 strb.w r4,[r1,#0x46]
#else
 strb.w r4,[r9]
#endif
 ldrb r0,[r6,#10]
 cmp r0,#2
 it eq
#ifdef FUJI
 strbeq.w r4,[r11,#15]
#else
 strbeq r4,[r5,#15]
#endif
 pop {r4,r5}
 // Fall through to the OEM role check and 200-unit delay.

// Relink inside the existing TX backend, stopping before the shared literal pool.
.section .tx,"ax"
.global tx,b1,b6
.thumb_func
tx:
 movs r3,#0   // ABI/tick: RC2 per-B9 header
 b enter
.thumb_func
b1:
 movs r3,#8   // B1 broadcast: check sync before setting cam_fec_applied
 b enter
.thumb_func
b6:
 movs r3,#2   // B6 has already emitted its session header at the native B3 site
enter:
 push {r4-r6,lr}
 mov r4,r0
 mov r5,r2
 ldr r0,[pc,#STATE_DELTA]
 ldrb r0,[r0]
 lsls r0,#30
 bpl legacy
 cmp r1,#0xb9
 bne legacy
 ldr r0,[pc,#SYNC_DELTA]
 ldrb r0,[r0]
 cmp r0,#0x1a
 ite eq
 moveq r6,#HSS_ZERO
 movne r6,#ZERO
 cmp r3,#2
 beq power
 cmp r0,#8
 it ne
 movne r3,#0
 add.w r2,r3,#HEADER
 cmp r0,#0x1a
 it eq
 addeq r2,#1
 movs r1,#0xe0
 bl broadcast_gap
power:
 mov r0,r4
 movs r1,#0xb9
 mov r2,r5
 cmp r4,#0x50
 beq tail_send
 bl send_gap
 subs r2,r5,r6
 lsls r2,#2
 ite mi
 submi r2,#2
 addpl r2,#2
 movs r3,#5
 sdiv r2,r2,r3
 adds r2,#112
 usat r2,#8,r2
 mov r0,r4
 movs r1,#0xe5
 b tail_send
legacy:
 mov r0,r4
tail_send:
 bl send
 pop {r4-r6,pc}
broadcast_b3:
 movs r0,#0x50
 movs r1,#0xb3
 b.w send

.section .gap,"ax"
.thumb_func
broadcast_gap:
 movs r0,#0x50
send_gap:
 push {r3,lr}
 bl send
 movs r0,#20
 bl delay
 pop {r3,pc}
