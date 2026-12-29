/* 原机造型任务中最后的开关测试。R7 为开关指针，原厂过温与限时均在前面；
 * 该状态由有效相机角色的实际探测建立，撤销与真实半按授权共用同一入口，禁止另建品牌白名单。
 * 原 on/off 出口第一条指令都会重装 R0。复用已有返回帧和关灯路径。
 * 6102c25: 普通 standby-fix/overlay.S:begin_probe 和 clear_probe；
 * R v4/energy.c:energy_stop 和 stop_carry。+2 保留至真实操作授权，
 * 或探测期限结束后背景电源任务决定重新休眠。普通 +1 在末拍过早清除。
 */
.syntax unified
.cpu cortex-m4
.thumb
.equ CARRY,2
.macro lamp name,probe,on,off
.section .text.\name,"ax",%progbits
.global \name
.thumb_func
\name:
    ldrb r0,[r7]
    cbz r0,1f
    ldr r0,=\probe
    ldrb r0,[r0,#CARRY]
    cbz r0,2f
1:  b.w \off
2:  b.w \on
    .ltorg
.endm
lamp normal,normal_probe,normal_on,normal_off
lamp round,round_probe,round_on,round_off
