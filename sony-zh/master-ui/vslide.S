#include "vabi.h"
.syntax unified
.cpu cortex-m4
.thumb
.section .text.slide_native,"ax",%progbits
.global slide_native
.thumb_func
// r0 new position, r2 previous, r1 current value. Keep single detents.
slide_native:
 subs r0,r0,r2
 cmp r0,#0
 ite lt
 rsblt r4,r0,#0
 movge r4,r0
 cmp r4,#3
 it hi
 lslhi r0,r0,#1
 adds r0,r1,r0
 cmp r0,#0
 it lt
 movlt r0,#0
 bx lr

// Gr: r1 is the current grid position, r2 the new input position. Return
// through the native conversion and cap, keeping small deltas one-to-one.
.section .text.gr_travel,"ax",%progbits
.global gr_thirds, gr_tenths
.thumb_func
gr_thirds:
 movs r4,#30
 b 1f
.thumb_func
gr_tenths:
 movs r4,#100
1:
 ldrb.w ip,[r5,r0]
 subs.w r2,r2,ip
 cmp r2,#0
 ite lt
 rsblt ip,r2,#0
 movge ip,r2
 cmp ip,#3
 it hi
 lslhi r2,r2,#1
 add r1,r2
 cmp r1,#0
 it lt
 movlt r1,#0
 // TX Gr never owns the local Multi slider. Clamp the relative travel
 // here and leave the native conversion and power cap in control.
 cmp r1,r4
 it gt
 movgt r1,r4
 cmp r4,#30
 beq.w grid_thirds
 b.w grid_tenths

.section .text.preset_hooks,"ax",%progbits
.global preset_render, preset_validate, preset_store
.thumb_func
preset_render:
 mov r1,fp
 b.w preset_menu
.thumb_func
preset_validate:
 mov r0,r8
 b.w preset_hash
.thumb_func
preset_store:
 tst r8,#MULTI_SAVE
 bne 1f
 ldr r2,=PRESET_CACHE
 ldrb r0,[r2,#PRESET_INDEX]
 // Erase this slot's Multi extension on native deletion or Gr save.
 and r1,r0,#SLOT_MASK
 movs r3,#EXT_TAIL
 mla r1,r1,r3,sl
 adds r1,#EXT_NATIVE
 mov ip,r0
 movs r0,#255
2:
 subs r3,#1
 strb r0,[r1,r3]
 bne 2b
 mov r0,ip
 b.w preset_gr_store
1:
 mov r0,sl
 mov r1,r8
 bl preset_pack
 b.w preset_finish
.global preset_checksum
.thumb_func
preset_checksum:
 movs r1,#EXT_NATIVE
 mov r2,r8
 b.w preset_hash

.section .text.v100_multi_dec_tramp,"ax",%progbits
.global v100_multi_dec_tramp
.thumb_func
v100_multi_dec_tramp:
 push {r4,lr}
 bl lv_label_set_text_native
 mov r0,r8
 ldrb r1,[r6]
 bl v100_multi_dec
 pop {r4,pc}

// Displaced prologue of the shared Gr link transaction routine.
.section .text.gr_link_operation,"ax",%progbits
.global gr_link_operation
.thumb_func
gr_link_operation:
 push.w {r4-r11,lr}
 b.w gr_link_tail

.section .text.gr_menu_key,"ax",%progbits
.global gr_menu_key
.thumb_func
gr_menu_key:
 push {r4,lr}
 ldr r4,=screen_number
 b.w gr_menu_tail

// Release a still-open modal before LVGL allocates the next screen.
.section .text.selection_nav,"ax",%progbits
.global selection_nav
.thumb_func
selection_nav:
 push.w {r3-r11,lr}
 push {r0,r1}
 bl selection_depart
 pop {r0,r1}
 b.w nav_tail
