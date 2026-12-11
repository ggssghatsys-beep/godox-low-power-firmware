.syntax unified
.cpu cortex-m4
.thumb

.section .lamp.key_hook,"ax",%progbits
    b.w lamp_back_key

.section .text.lamp_back_key,"ax",%progbits
.thumb_func
lamp_back_key:
    bl rollout_lamp_back
    cbnz r0,1f
    b.w key_fallback
1:  b.w key_done
