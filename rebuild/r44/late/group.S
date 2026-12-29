/* 在 0801fd30 (R 0801fd50) 代入 BL，只有本轮实测过的物理转换会执行。
   入口是 0801fd1c 的 A8 bit0 检查和消费之后。原函数已存 LR，
   r7 在 0801fd9a 首次重写。旧3→新4才使用 r2（之后仅新3分支消费）。cbz 及 cmp 自行重定标志。
   原 r0 为本地补偿 B22 (R B24)，ip 为从属补偿 B2C (R B2E)。 */
.syntax unified
.cpu cortex-m4
.thumb
.text
.balign 2

.equ oldram,0x200000bb        /* 0801fcb4 装入 fp */
.equ present,0x20000a23       /* 0801ca86 */
.equ group,0x2000082a         /* 0801cb00 */
.equ saved,0x200000f8       /* 0801fcdc 存主控六组 */
.equ tx,0x1000ffc0            /* master-ui/quick.h 行距 6，08028768..080287a4 */
.equ levels,0x1000ff20        /* 0801fcb8 装入 r5 */
.equ local,0x20000b22
.equ remote,0x20000b2c
.equ mode,0x20000af9          /* R 的三者均比普通多 2 */
.macro part label
 .section .text.\label,"ax",%progbits
 .global \label
 .thumb_func
\label:
.endm
part gr_detach
 add.w ip,r0,#(remote-local)
 cmp r4,#3
 it eq
 cmpeq r1,#4
 bne 9f
 cmp r3,#1         /* 原生 c9，佳能 A 在0，其余 A 在1。 */
 bhi 9f
 ldrb r7,[fp,#(present-oldram)]
 cbnz r7,9f
 ldrb r7,[fp,#(group-oldram)]
 cmp r7,#10
 bne 9f
 /* 此处已知旧3新4，原流程于 0801fd3e 走 0801fd6c 后丢弃 r0。 */
 subs r0,#(local-mode)
 ldrb r7,[r0]
 lsls r7,#30
 bmi 9f
 b.w gr_row
9: bx lr

part gr_row
 /* AFA+槽 的 UI 和 D0 均须为手动，FFC3+槽*6 的最高位表明启用。 */
 adds r7,r0,r3
 ldrb r7,[r7,#1]
 cmp r7,#1
 bne 9f
 movs r7,#6
 muls r7,r3
 adds r7,r5
 adds r7,#(tx-levels)
 ldrb r2,[r7,#3]
 lsls r2,#24
 bpl 9f
 ldrb r2,[r7]
 subs r7,r2,#1
 b.w gr_saved
9: bx lr

part gr_saved
 cbnz r7,9f
 add r7,fp,r3
 ldrb r7,[r7,#(saved-oldram)]
 b.w gr_move
9: bx lr

part gr_move
 /* 原厂 0801fde4 正常上限100；非功率值（含 FF 关闭）不恢复。 */
 cmp r7,#100
 bhi 9f
 strb r7,[r5,r3]
 ldrb r7,[r0]
 orrs r7,r2
 strb r7,[r0]
9: bx lr
