.syntax unified
.thumb
.cpu cortex-m4
.global remote_fec
.thumb_func
remote_fec:
 ldr r0,=0x20000828
 ldrb r0,[r0]
 cmp r0,#4
 bne original
 ldr r0,=0x20000afb
 ldrb r0,[r0]
 tst r0,#3
 bne original
 ldr r0,=0x1000fc00
 ldrb r0,[r0]
 tst r0,#1
 beq neutral
 ldr r0,=0x20000a23
 ldrb r0,[r0]
 cbz r0,original
 cmp r0,#1
 bne neutral
 ldr r0,=0x20000843
 ldrb r0,[r0]
 cmp r0,#1
 bne neutral
original:
 ldr r0,=0x2000082a
 ldrb r0,[r0]
 ldr pc,=0x08025e8f
neutral:
 ldr pc,=0x08025eb7
.ltorg
