.syntax unified
.thumb
.cpu cortex-m4
.global sony_local
.thumb_func
sony_local:
 ldrb.w fp,[r5,#7]
 cmp.w r8,#3
 bne 1f
 cmp.w fp,#0
 bne 1f
 ldr lr,=0x20000828
 ldrb.w lr,[lr]
 cmp.w lr,#0
 bne 1f
 ldr lr,=0x20000be7
 ldrb.w lr,[lr]
 cmp.w lr,#0
 bne 1f
 ldrb.w lr,[ip]
 and lr,lr,#3
 cmp.w lr,#1
 bne 1f
 ldr pc,=0x0801d20b
1:
 ldr pc,=0x0801d1f5
.ltorg
