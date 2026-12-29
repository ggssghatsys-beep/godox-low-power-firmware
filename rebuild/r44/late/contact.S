/* 上电零清的私有空隙见 codex21/capacity、it32r/证据/尾隙。
   只对实收的合法 B0 合体模式更新做记录，不改变原机身回写。 */
.syntax unified
.cpu cortex-m4
.thumb
.section .text.contact,"ax",%progbits
.balign 4
.equ scratch,0x1000f59f
.equ power,0x1000ff20
.equ role,0x20000828
.equ sense,0x200009ec
.equ count,0x20000a29-sense
.equ attached,0x20000a23-sense
.global sample,request,detach
/* 0801c9ee / R 0801c996，r0 原 GPIO，r4=0，r6=sense。
   任一高和每一轮首低失效，沿用 0x20000a29 计数，不增加时基。 */
.thumb_func
sample:
 mov.w r9,#2
 cbnz r0,1f
 ldrb r1,[r6,#count]
 cbnz r1,2f
1: ldr r1,=scratch
 strb r4,[r1]
2: bx lr
/* 0801d250 / R 0801d1f4。只有原路径 A23=1 且 r1=r2=0 才到此，
   r3=0 单灯请求，fp 是原未合并模式，ip 指向全局模式，r4=0。
   新 M 或 Multi 撤销旧记录；同 TTL 重报保留第一笔。 */
.thumb_func
request:
 ldrb r2,[r5,#count]
 cbz r2,4f
 ldr r1,=scratch
 orr.w r2,r3,fp
 cbnz r2,3f
 ldr r2,=role
 ldrb r2,[r2]
 cbnz r2,3f
 ldrb r2,[ip]
 lsls r2,#30
 beq 4f
 bmi 3f                     /* 低两位 0 已保留，2/3 退出，仅 1 合格。 */
 ldrb r2,[r1,#(power-scratch)]
 adds r2,#1
 strb r2,[r1]
 b 4f
3: strb r4,[r1]
4: mov r1,r4
 mov r2,r4
 cmp.w fp,#2
 bx lr
/* 0801ca86 / R 0801ca2a，已连续原生8次低且允许物理脱离。
   先原写 A23，取后即清，仍是单灯 TTL 才在原交接前复原 M 和功率。 */
.thumb_func
detach:
 strb r4,[r6,#attached]
 ldr r1,=scratch
 ldrb r0,[r1]
 strb r4,[r1]
 subs r0,#1
 cmp r0,#100
 bhi 5f
 ldr r2,=role
 ldrb r2,[r2]
 cbnz r2,5f
 ldr r2,=global_mode
 ldrb r3,[r2]
 tst r3,#3
 bne 5f
 adds r3,#1
 strb r3,[r2]
 strb r0,[r1,#(power-scratch)]
5: bx lr
.ltorg
