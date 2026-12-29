.syntax unified
.thumb
.section .text.prepare_hook,"ax",%progbits
.global prepare_hook
.thumb_func
prepare_hook:
    mov r0, r7
    mov r1, r6
    bl prepare_image
    cbz r0, 1f
    ldr r0, [r7, #0x18]
    cmp r0, #0
    b.w stock_draw_decide
1:  mov r0, r7
    bl decoder_close
    movs r0, #0
    add sp, #0x54
    pop.w {r4-r11,pc}

.global row_hook
.thumb_func
row_hook:
    mov r1, r7
    b.w row_buffer

/* lv_mem_buf_get resets the board if its 16 slots or TLSF are exhausted.
 * These three rendering call sites can unwind cleanly. Preserve the OEM
 * failure path for every other caller. The 32-byte frame belongs to
 * lv_mem_buf_get and its saved LR identifies the opting-in caller. */
.thumb_func
try_temp:
    push {r4, lr}
    bl lv_mem_buf_get
.Ltry_return:
    pop {r4, pc}

.global temp_failure
.thumb_func
temp_failure:
    ldr r0, [sp, #28]
    adr r1, .Ltry_return
    adds r1, #1
    cmp r0, r1
    bne.w stock_assert
    movs r0, #0
    pop.w {r4-r10, pc}

.global glyph_mask_hook
.thumb_func
glyph_mask_hook:
    bl try_temp
    cmp r0, #0
    bne.w glyph_mask_continue
    add sp, #0x64
    pop.w {r4-r11, pc}

.global color_buffer_hook
.thumb_func
color_buffer_hook:
    bl try_temp
    cmp r0, #0
    bne.w color_buffer_continue
    b.w image_raster_return

.global alpha_buffer_hook
.thumb_func
alpha_buffer_hook:
    bl try_temp
    cmp r0, #0
    bne.w alpha_buffer_continue
    ldr r0, [sp, #0x1c]
    bl lv_mem_buf_release
    b.w image_raster_return

.global open_draw_hook
.thumb_func
open_draw_hook:
    add r3, sp, #0x24
    b.w open_for_draw

.global release_row_hook
.thumb_func
release_row_hook:
    mov r1, r7
    b.w release_row
