"""Render the stock Sender appearance for the extra V100 group rows."""

MOUNT_FONTS = {
    "C": (0x080538D0, 0x0805B318, 0x08064AE8, 0x0806E9AC),
    "N": (0x08052DC8, 0x0805A810, 0x08063FE0, 0x0806DEA4),
    "S": (0x0805384C, 0x0805B294, 0x08064A64, 0x0806E928),
    "F": (0x080538BC, 0x0805B304, 0x08064AD4, 0x0806E998),
    "O": (0x08052B78, 0x0805A5C0, 0x08063D90, 0x0806DC54),
}


def native_power_draw(mount: str, drag_target: int, caption_fonts=None, extra_letters: int = 2, *, compact=False, wheel_target=0) -> str:
    """Return Thumb-2 assembly fragment defining ``draw_number_power`` for *mount*."""
    if mount not in MOUNT_FONTS:
        raise ValueError(f"Unsupported V100 mount: {mount!r}")
    num_font, slash_font, denom_font, icon_font = MOUNT_FONTS[mount]
    keep_group_index = ""
    paint_captions = ""
    caption_glyph = ""
    if caption_fonts is not None:
        group_font, e_font = caption_fonts
        keep_group_index = "mov r10, r0"
        e_font_select = "" if extra_letters < 2 else f"""
    cmp r10, #0
    it eq
    ldreq r0, ={e_font:#x}"""
        paint_captions = f"""
    /* Draw the former label objects at their native glyph origins. */
    movs r0, #0
    str r0, [sp, #0]
    str r0, [sp, #16]
    str r0, [sp, #20]
    str r0, [sp, #24]
    str r0, [sp, #28]
    mvn r0, #0
    str r0, [sp, #4]
    str r0, [sp, #8]
    movw r0, #0xce59
    str r0, [sp, #12]
    movs r0, #127
    cmp r9, #1
    it eq
    moveq r0, #255
    strb r0, [sp, #26]
    movw r0, #0x0401
    strh r0, [sp, #28]
    add r0, r8, #23
    strh r0, [sp, #34]
    ldr r0, ={group_font:#x}{e_font_select}
    str r0, [sp, #0]
    cmp r10, #{extra_letters}
    ite lo
    addlo r3, r10, #{0x47 - extra_letters}
    addhs r3, r10, #{0x30 - extra_letters}
    add r0, r7, #14
    bl .Lcaption_glyph

    cmp r9, #1
    beq .Lmanual_caption_done
    ldr r0, ={denom_font:#x}
    str r0, [sp, #0]
    movw r0, #0xffff
    strh r0, [sp, #12]
    movs r0, #255
    strb r0, [sp, #26]
    add r0, r7, #208
    movs r3, #0x4f         /* O */
    bl .Lcaption_glyph
    add r0, r7, #240
    movs r3, #0x46         /* F */
    bl .Lcaption_glyph
    add r0, r7, #266
    movs r3, #0x46         /* F */
    bl .Lcaption_glyph
.Lmanual_caption_done:
        """
        caption_glyph = """
.Lcaption_glyph:
    strh r0, [sp, #32]
    mov r0, r5
    mov r1, sp
    add r2, sp, #32
    ldr ip, [r5, #0x20]
    bx ip
        """
    def draw_at_x(register, code):
        if compact:
            position = "" if register == "r0" else f"mov r0, {register}\n    "
            return f"{position}{code}\n    bl .Lcaption_glyph"
        return f"""strh {register}, [sp, #32]
    mov r0, r5
    mov r1, sp
    add r2, sp, #32
    {code}
    ldr ip, [r5, #0x20]
    blx ip"""

    draw_num = """
    mov r1, r0
    add r0, r8, #40
    strh r0, [sp, #34]
    mov r0, r1
    movs r3, #0x31
    bl .Lcaption_glyph
    """ if compact else """
    strh r0, [sp, #32]
    add r0, r8, #40
    strh r0, [sp, #34]
    mov r0, r5
    mov r1, sp
    add r2, sp, #32
    movs r3, #0x31              /* '1' */
    ldr ip, [r5, #0x20]
    blx ip
    """
    draw_slash = """
    mov r1, r0
    add r0, r8, #37
    strh r0, [sp, #34]
    mov r0, r1
    movs r3, #0x2f
    bl .Lcaption_glyph
    """ if compact else """
    strh r0, [sp, #32]
    add r0, r8, #37
    strh r0, [sp, #34]
    mov r0, r5
    mov r1, sp
    add r2, sp, #32
    movs r3, #0x2f              /* '/' */
    ldr ip, [r5, #0x20]
    blx ip
    """
    draw_digit = draw_at_x("r4", "ldrb r3, [r9, r7]") if compact else """
    strh r4, [sp, #32]
    ldrb r3, [r9, r7]
    mov r0, r5
    mov r1, sp
    add r2, sp, #32
    ldr ip, [r5, #0x20]
    blx ip
    """
    wheel_color = f"""
    ldr r6, ={wheel_target:#x}
    ldr r6, [r6]
    cmp r6, r4
    it eq
    movweq ip, #0xfce1
    """ if wheel_target else ""
    divide_tenths = """
    movs r1, #10
    udiv r6, r3, r1
    """ if compact else """
    movs r6, #0
.Ldiv10:
    cmp r3, #10
    blo .Ldiv10_done
    sub r3, r3, #10
    add r6, r6, #1
    b .Ldiv10
.Ldiv10_done:
    """
    prepare_rectangle = f"""
    strh r0, [sp, #56]
    strh r1, [sp, #58]
    strh r2, [sp, #60]
    strh r3, [sp, #62]
    movs r0, #0
    mov r1, r0
    mov r2, r0
    mov r3, r0
    mov r4, sp
    stmia r4!, {{r0-r3}}
    stmia r4!, {{r0-r3}}
    stmia r4!, {{r0-r3}}
    strd r0, r1, [r4]
    """ if compact else """
    movs r4, #0
    str r4, [sp, #0]
    str r4, [sp, #4]
    str r4, [sp, #8]
    str r4, [sp, #12]
    str r4, [sp, #16]
    str r4, [sp, #20]
    str r4, [sp, #24]
    str r4, [sp, #28]
    str r4, [sp, #32]
    str r4, [sp, #36]
    str r4, [sp, #40]
    str r4, [sp, #44]
    str r4, [sp, #48]
    str r4, [sp, #52]

    strh r0, [sp, #56]
    strh r1, [sp, #58]
    strh r2, [sp, #60]
    strh r3, [sp, #62]
    """
    return f"""
.align 2
draw_number_power:
    push {{r4-r11, lr}}
    sub sp, sp, #44

    ldr r4, [r0, #0x4]          /* target obj */
    ldr r5, [r0, #0x10]         /* draw_ctx */
    ldr r0, [r0, #0xc]          /* user_data = extra group index */
    {keep_group_index}
    bl added_group_state        /* r0 = mode ptr, r1 = power ptr */

    ldrb r9, [r0]               /* r9 = mode (1 = M, else OFF) */
    ldrb r11, [r1]              /* r11 = p in 0..100 tenths */
    cmp r11, #100
    it hi
    movhi r11, #100

    ldrsh r7, [r4, #0x14]       /* row_x */
    ldrsh r8, [r4, #0x16]       /* row_y */

    /* Native border colors in normal, focused, and edited states. */
    ldrh r0, [r4, #0x20]
    movw ip, #0
    tst r0, #2
    it ne
    movwne ip, #0xffff
    and r0, r0, #0xa
    cmp r0, #0xa
    it eq
    movweq ip, #0xfce1
    mov r0, r7
    mov r1, r8
    add r2, r7, #479
    add r3, r8, #81
    bl .Ldraw_rect

    /* 1. Stock nameplate: x2..45, y2..79; 0x528a in M, 0x4208 in OFF */
    add r0, r7, #2
    add r1, r8, #2
    add r2, r7, #45
    add r3, r8, #79
    movw ip, #0x4208
    cmp r9, #1
    it eq
    movweq ip, #0x528a
    bl .Ldraw_rect

    /* 2. Stock body: x46..477, y2..79; 0x2945 */
    add r0, r7, #46
    add r1, r8, #2
    add r2, r7, #477
    add r3, r8, #79
    movw ip, #0x2945
    bl .Ldraw_rect

    {paint_captions}
    /* OFF mode: no +/-, no rail, no manual fraction */
    cmp r9, #1
    bne .Ldone

    /* 3. Stock progress rail in M: x46..45+width, y72..79, radius=3, RGB565 0x39c7 */
    movs r0, #100
    sub r0, r0, r11             /* 100 - p */
    movw r1, #434
    mul r0, r0, r1
    add r0, r0, #99
    movs r1, #100
    udiv r0, r0, r1             /* round the native bar width up to a pixel */
    cmp r0, #0
    ble .Lno_rail
    cmp r0, #432
    it hi
    movhi r0, #432              /* cap at x477 (45 + 432 = 477) */
    add r2, r7, #45
    add r2, r2, r0              /* x2 = row_x + 45 + width */
    add r0, r7, #46             /* x1 = row_x + 46 */
    add r1, r8, #72             /* y1 = row_y + 72 */
    add r3, r8, #79             /* y2 = row_y + 79 */
    movw ip, #0x39c7
    {wheel_color}
    ldr r6, ={drag_target:#x}
    ldr r6, [r6]
    cbz r6, .Lrail_color_done
    ldr r10, [r6, #4]
    cmp r10, r4
    bne .Lrail_color_done
    ldrb r6, [r6, #0x74]
    tst r6, #0x20              /* native slider motion flag */
    it ne
    movwne ip, #0xfce1
.Lrail_color_done:
    movt ip, #3                 /* radius = 3 */
    bl .Ldraw_rect
.Lno_rail:

    mov r2, r11                 /* r2 = p in 0..100 tenths */

    add r3, r2, #9
    {divide_tenths}
    mov r3, r6                  /* n = (p + 9) // 10 */
    movs r6, #10
    mul r6, r3, r6
    sub r6, r6, r2              /* r6 = remainder = n * 10 - p */

    cmp r6, #0
    it ne
    subne r7, r7, #25           /* shift left by 25 when partial is drawn */

    /* Zero 32-byte lv_draw_label_dsc_t at [sp, #0..31] */
    movs r0, #0
    str r0, [sp, #0]
    str r0, [sp, #4]
    str r0, [sp, #8]
    str r0, [sp, #12]
    str r0, [sp, #16]
    str r0, [sp, #20]
    str r0, [sp, #24]
    str r0, [sp, #28]

    mov r0, #-1
    str r0, [sp, #4]            /* sel_start / sel_end = 0xffff */
    str r0, [sp, #8]
    movw r0, #0xffff
    strh r0, [sp, #12]          /* color = 0xffff */
    movs r0, #255
    strb r0, [sp, #26]          /* opa = 255 */
    movs r0, #2
    strb r0, [sp, #28]          /* align = 2 */
    movs r0, #4
    strb r0, [sp, #29]          /* flag = 4 */

    /* Preserve n (r3) and p (r2) across draw_letter calls */
    mov r10, r3
    mov r11, r2

    /* Draw native '-' (U+E69F) at (row_x + 78, row_y + 26) and '+' (U+E69E) at (row_x + 418, row_y + 26) */
    ldr r0, =0x{icon_font:08x}
    str r0, [sp, #0]
    add r0, r8, #26
    strh r0, [sp, #34]

    /* Minus glyph: always white (0xffff) */
    ldrsh r0, [r4, #0x14]
    add r0, r0, #78
    {draw_at_x("r0", "movw r3, #0xe69f")}

    /* Plus glyph: always white (0xffff) */
    ldrsh r0, [r4, #0x14]
    add r0, r0, #418
    {draw_at_x("r0", "movw r3, #0xe69e")}

    /* Restore white color (0xffff) and n (r3) for power label */
    movw r0, #0xffff
    strh r0, [sp, #12]
    mov r3, r10

    /* Look up 11x5 denominator table: r9 = entry ptr, r10 = digit_count */
    adr r9, .Ldenom_table
    add r9, r9, r3, lsl #2
    add r9, r9, r3
    ldrb r10, [r9, #0]

    /* denom_x = 243 - 14 * (digit_count - 1) */
    sub r0, r10, #1
    movs r1, #14
    mul r0, r0, r1
    movw r11, #243
    sub r11, r11, r0            /* r11 = denom_x (relative to shifted row_x) */

    /* 1. Numerator '1' at (row_x + denom_x - 26, row_y + 40) */
    ldr r0, =0x{num_font:08x}
    str r0, [sp, #0]
    add r0, r7, r11
    sub r0, r0, #26
{draw_num}

    /* 2. Slash '/' at (row_x + denom_x - 12, row_y + 37) */
    ldr r0, =0x{slash_font:08x}
    str r0, [sp, #0]
    add r0, r7, r11
    sub r0, r0, #12
{draw_slash}

    /* 3. Denominator digits at (row_x + denom_x, row_y + 23), 28px advance */
    ldr r0, =0x{denom_font:08x}
    str r0, [sp, #0]
    add r4, r7, r11             /* r4 = current x */
    add r0, r8, #23
    strh r0, [sp, #34]
    movs r7, #1                 /* r7 = index 1..digit_count */
.Ldenom_loop:
{draw_digit}
    add r4, r4, #28
    add r7, r7, #1
    cmp r7, r10
    ble .Ldenom_loop

    /* 4. Optional partial '+0.%u' at (r4, row_y + 37) with slash_font */
    cmp r6, #0
    beq .Ldone

    ldr r0, =0x{slash_font:08x}
    str r0, [sp, #0]
    add r0, r8, #37
    strh r0, [sp, #34]

    /* '+' (advance 13) */
    {draw_at_x("r4", "movs r3, #0x2b")}
    add r4, r4, #13

    /* '0' (advance 14) */
    {draw_at_x("r4", "movs r3, #0x30")}
    add r4, r4, #14

    /* '.' (advance 7) */
    {draw_at_x("r4", "movs r3, #0x2e")}
    add r4, r4, #7

    /* remainder digit '0' + r6 */
    {draw_at_x("r4", "add r3, r6, #0x30")}

.Ldone:
    add sp, sp, #44
    pop {{r4-r11, pc}}

    {caption_glyph}
/* Shared native draw_rect helper:
 *   r0..r3 = x1, y1, x2, y2
 *   r5     = draw_ctx
 *   ip     = (radius << 16) | rgb565
 * Allocates 56-byte zeroed lv_draw_rect_dsc_t + 8-byte lv_area_t on 8-byte aligned stack.
 */
.align 2
.Ldraw_rect:
    push {{r4, lr}}
    sub sp, sp, #64
    {prepare_rectangle}

    lsr r0, ip, #16
    strh r0, [sp, #0]           /* radius (+0) */
    movs r0, #255
    strb r0, [sp, #3]           /* bg_opa (+3) = 255 */
    strh ip, [sp, #4]           /* bg_color (+4) = rgb565 */

    mov r0, r5
    mov r1, sp
    add r2, sp, #56
    ldr ip, [r5, #0x10]
    blx ip

    add sp, sp, #64
    pop {{r4, pc}}

.align 2
.Ldenom_table:
    .byte 1, 0x31, 0, 0, 0
    .byte 1, 0x32, 0, 0, 0
    .byte 1, 0x34, 0, 0, 0
    .byte 1, 0x38, 0, 0, 0
    .byte 2, 0x31, 0x36, 0, 0
    .byte 2, 0x33, 0x32, 0, 0
    .byte 2, 0x36, 0x34, 0, 0
    .byte 3, 0x31, 0x32, 0x38, 0
    .byte 3, 0x32, 0x35, 0x36, 0
    .byte 3, 0x35, 0x31, 0x32, 0
    .byte 4, 0x31, 0x30, 0x32, 0x34
    .align 1
"""
