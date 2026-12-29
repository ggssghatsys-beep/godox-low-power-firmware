// X5 共用的配置解析与 B9 双入口。各卡口提供寄存器、状态区、回调及各自的换算代码。
// 第 9 字节 bit 5 为协议标记，状态放在已核实的原配置字节之后 16 字节。
.macro config_entry packet, scratch, output, state, callback
.thumb_func
receive_config:
    ldrb \scratch, [\packet, #7]
    strb \scratch, [\output]
    push {r0, r1}
    ldrb r0, [\packet, #9]
    lsls r0, r0, #26
    bmi 1f
    movs r0, #0xff
    b 2f
1:  movs r0, #0xa5
2:  ldr r1, mode_address
    strb r0, [r1]
    pop {r0, r1}
    bx lr
.thumb_func
copy_config:
    ldr r0, config_address
    ldrb r1, [r0]
    strb r1, [r0, #16]
    ldr r0, native_callback
    bx r0
.thumb_func
channel_zero:
    movs r3, #0
    b convert_b9
.thumb_func
channel_one:
    movs r3, #1
    b convert_b9
mode_address:    .word \state + 16
config_address:  .word \state
native_callback: .word \callback
convert_b9:
.endm
