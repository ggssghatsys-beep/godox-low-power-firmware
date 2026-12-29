.syntax unified
.cpu cortex-m4
.thumb
.text
.global preset_card_hook
.thumb_func
preset_card_hook:
    bl r3_shortcut
    add sp,#0x14
    pop.w {r4-r11,pc}
