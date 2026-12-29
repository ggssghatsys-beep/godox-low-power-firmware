.syntax unified
.thumb
.cpu cortex-m4
.section .text.hooks,"ax",%progbits
/* Each caller is a normal master shot dispatch to the OEM TTL/manual head.
 * Tail-call the OEM no-local-head sequence when M is excluded. It performs
 * mount-specific shutter handshakes and can itself dispatch the RF trigger. */
.global ttl,manual,remote
.thumb_func
ttl:
 ldr r12,=0x0800ed1d
 b local
.thumb_func
manual:
 ldr r12,=0x08010889
local:
 push.w {r0-r3,r12,lr}
 ldr r0,=0x1000fda3
 ldrb r0,[r0]
 cmp r0,#4
 bne native
 movs r0,#1
 movs r1,#0
 bl output_gate
 cbnz r0,native
 pop.w {r0-r3,r12,lr}
 b.w head_off
native:
 pop.w {r0-r3,r12,lr}
 bx r12
/* Called inside the existing trigger wrapper. Its saved LR identifies the
 * original D5 caller. Only the paired shutter dispatch and its OEM drivers
 * may share the TEST remote mask; other opcodes/callers keep the old gate. */
.thumb_func
remote:
 cmp r0,#0x19
 bne normal
 ldr r1,=0x1000fda3
 ldrb r1,[r1]
 cmp r1,#4
 bne normal
 ldr r1,[sp,#20]
 ldr r2,=0x0800ed1c
 cmp r1,r2
 blo normal
 ldr r2,=0x080122f0
 cmp r1,r2
 blo selected
 ldr r2,=0x080139dc
 cmp r1,r2
 blo normal
 ldr r2,=0x080141c8
 cmp r1,r2
 bhs normal
selected:
 movs r0,#0
 movs r1,#0
 b.w output_gate
normal:
 b.w old_trigger_gate
