/* X5N Cortex-M0 0xB8 v0x11 (39B 16-group + Master val) + 4-page Pogo 0xB0 bridge.
 * Assembly origin is 0x08006ef0; only the 6 BL hooks and the 0x08009400 cave
 * are patched into the 32 KiB X5N slice (iT32/iT32R container [0xA0000:0xA8000],
 * X5N ROM base 0x08002000).
 *
 * Unused SRAM layout (above Initial SP 0x20000C10, below 4 KiB ceiling 0x20001000):
 *   EXT16_RX_BUF = 0x20000E00 (40B): raw 0xB8 frame bytes pkt[0..37]
 *   EXT16_STATE  = 0x20000E40 (64B):
 *     +0x00 u32 magic ("GX16" = 0x36315847)
 *     +0x04 u32 seq
 *     +0x08 u32 bad_crc_cnt
 *     +0x0C u8  version (0x11)
 *     +0x0D u8  ch (1..32)
 *     +0x0E u8  id (0..99)
 *     +0x0F u8  flags (bit7=wireless_on, bits3:0=master_mode)
 *     +0x10 u8  wireless_on
 *     +0x11 u8  dirty (4..1=pending Pogo 0xB0 pages 0..3, 0=idle)
 *     +0x12 u16 active_mask
 *     +0x14 u8[32] groups[16] = (mode, val) pairs (0=A..3=D, 4=E..15=9)
 *     +0x34 u8  master_val (Nikon B2[3]: Master M power / TTL FEC)
 */
.syntax unified
.cpu cortex-m0
.thumb
.text

/* Hook 6 @ 0x08006ef2: bl 0x08007a98 -> bl ext16_pogo_acked */
.org 0x6ef2 - 0x6ef0
    bl ext16_pogo_acked

/* Hook 1 @ 0x08007216: bl 0x080086f8 -> bl ext16_lookup */
.org 0x7216 - 0x6ef0
    bl ext16_lookup

/* Hook 2 @ 0x08007396: ldr r3, =0x20000379; adds r3, #0x2e -> bl rx_buf_mid */
.org 0x7396 - 0x6ef0
    bl rx_buf_mid

/* Hook 3 @ 0x0800742c: ldr r5, =0x20000379; adds r5, #0x2e -> bl rx_buf_last */
.org 0x742c - 0x6ef0
    bl rx_buf_last

/* Hook 5 @ 0x08007de6: ldr r3, [pc, #0x6c]; movs r2, #0 -> bl ext16_pogo_overlay */
.org 0x7de6 - 0x6ef0
    bl ext16_pogo_overlay

/* Hook 4 @ 0x08007eca: cmp r3, #0xe0; beq #0x8007fc0 -> bl ext16_dispatch */
.org 0x7eca - 0x6ef0
    bl ext16_dispatch

/* Free 0xFF ROM cave @ 0x08009400 */
.org 0x9400 - 0x6ef0

ext16_lookup:
    ldr  r0, =0x200001ac       /* STATE */
    ldrb r3, [r0, #14]         /* STATE[0xe] = opcode */
    cmp  r3, #0xb8
    beq  handle_b8_lookup
    ldr  r3, =0x080086f9       /* original cmd_lookup */
    bx   r3

handle_b8_lookup:
    ldr  r1, =0x20000e00       /* EXT16_RX_BUF */
    strb r3, [r1, #0]          /* EXT16_RX_BUF[0] = 0xB8 */
    push {r4, lr}              /* match cmd_lookup stack frame for 0x08008714 */
    adr  r2, desc_b8
    movs r1, #0
    ldr  r3, =0x08008715       /* rejoin cmd_lookup match path */
    bx   r3

rx_buf_mid:
    cmp  r2, #0xb8
    beq  1f
    ldr  r3, =0x200003a7       /* stock RX_BUFFER */
    bx   lr
1:
    ldr  r3, =0x20000e00       /* EXT16_RX_BUF */
    bx   lr

rx_buf_last:
    cmp  r2, #0xb8
    beq  1f
    ldr  r5, =0x200003a7       /* stock RX_BUFFER */
    bx   lr
1:
    ldr  r5, =0x20000e00       /* EXT16_RX_BUF */
    bx   lr

ext16_dispatch:
    cmp  r3, #0xe0
    beq  do_e0
    cmp  r3, #0xb8
    bne  disp_ret
    push {r0, r1, r2, r3, r4, r5, r6, r7, lr}
    ldr  r5, =0x20000e40       /* EXT16_STATE */
    ldrb r1, [r0, #8]          /* STATE[8]: native checksum valid flag */
    cmp  r1, #1
    bne  b8_reject
    ldr  r4, =0x20000e00       /* EXT16_RX_BUF */
    ldrb r1, [r4, #0]
    cmp  r1, #0xb8
    bne  b8_reject
    ldrb r1, [r4, #1]          /* version */
    cmp  r1, #0x11
    beq  b8_ver_ok
    cmp  r1, #0x12
    bne  b8_reject
b8_ver_ok:

    ldr  r2, =0x36315847       /* "GX16" */
    str  r2, [r5, #0]
    ldr  r2, [r5, #4]          /* seq++ */
    adds r2, #1
    str  r2, [r5, #4]

    strb r1, [r5, #0x0c]       /* version */
    ldrb r1, [r4, #2]
    strb r1, [r5, #0x0d]       /* ch */
    ldrb r1, [r4, #3]
    strb r1, [r5, #0x0e]       /* id */
    movs r2, #36
    ldrb r1, [r4, r2]
    strb r1, [r5, #0x0f]       /* flags */
    lsrs r1, r1, #7
    strb r1, [r5, #0x10]       /* wireless_on */
    movs r2, #37
    ldrb r1, [r4, r2]
    movs r2, #0x34
    strb r1, [r5, r2]          /* master_val (B2[3]) */
    movs r1, #4
    strb r1, [r5, #0x11]       /* dirty = 4 (pages 0..3 pending) */

    mov  r0, r4
    adds r0, #4                /* &EXT16_RX_BUF[4] */
    mov  r3, r5
    adds r3, #0x14             /* &EXT16_STATE.groups[0] */
    movs r6, #0                /* 16-bit active_mask */
    movs r7, #0                /* group index g = 0..15 */
b8_grp_loop:
    lsls r2, r7, #1
    ldrb r1, [r0, r2]          /* mode */
    strb r1, [r3, r2]
    cmp  r1, #0
    beq  b8_grp_val
    movs r1, #1
    lsls r1, r7
    orrs r6, r1
b8_grp_val:
    adds r2, #1
    ldrb r1, [r0, r2]          /* val */
    strb r1, [r3, r2]
    adds r7, #1
    cmp  r7, #16
    blo  b8_grp_loop

    strb r6, [r5, #0x12]       /* active_mask_lo (groups 0..7) */
    lsrs r6, r6, #8
    strb r6, [r5, #0x13]       /* active_mask_hi (groups 8..15) */
    pop  {r0, r1, r2, r3, r4, r5, r6, r7, pc}

b8_reject:
    ldr  r2, [r5, #8]          /* bad_crc_cnt++ */
    adds r2, #1
    str  r2, [r5, #8]
    pop  {r0, r1, r2, r3, r4, r5, r6, r7, pc}

do_e0:
    ldr  r0, =0x08007fc1
    bx   r0

disp_ret:
    bx   lr

/* Called at 0x08007de6 in 0x08007c54 right before the 24B diff loop.
 * On entry: r1 = 0x20000334 (Pogo 0xB0 TX buffer), r0 must be preserved.
 * On exit:  r3 = 0x2000034c (shadow buffer), r2 = 0, r0/r1/r4-r7 preserved.
 *
 * Paging protocol (r1[1] bit 6 = Z63 valid; r1[12] < 0x80 = Page 0,
 * 0x81 = Page 1 [E..2], 0x82 = Page 2 [3..7], 0x83 = Page 3 [8..9]):
 *   dirty == 4 or 0: Page 0 (ch, id, master_val, flags, A..D); bit6=1 iff dirty!=0
 *   dirty == 3:      Page 1 (0x81, 0, groups[4..8] = E,F,0,1,2)
 *   dirty == 2:      Page 2 (0x82, 0, groups[9..13] = 3,4,5,6,7)
 *   dirty == 1:      Page 3 (0x83, 0, groups[14..15] = 8,9 + 6 zero bytes)
 */
ext16_pogo_overlay:
    push {r0, r4, r5, r6, r7, lr}
    ldr  r4, =0x20000e40       /* EXT16_STATE */
    ldr  r5, [r4, #0]
    ldr  r6, =0x36315847       /* "GX16" */
    cmp  r5, r6
    bne  overlay_done

    ldrb r5, [r1, #1]
    movs r6, #0x4c             /* clear bits 6, 3, 2 */
    bics r5, r6
    ldrb r6, [r4, #0x10]       /* wireless_on */
    cmp  r6, #0
    beq  1f
    movs r6, #0x04
    orrs r5, r6
1:
    ldrb r7, [r4, #0x11]       /* r7 = dirty (0..4) */
    cmp  r7, #0
    beq  2f
    movs r6, #0x40
    orrs r5, r6
    /* Force diff=1 on byte 0 so main loop immediately transmits 0xB0 */
    ldr  r0, =0x2000034c
    movs r6, #0
    strb r6, [r0, #0]
2:
    strb r5, [r1, #1]

    ldrb r5, [r1, #8]
    movs r6, #0x40             /* camera awake bit */
    orrs r5, r6
    strb r5, [r1, #8]

    cmp  r7, #0
    beq  emit_page0
    cmp  r7, #4
    beq  emit_page0

    /* Extended pages: p = 4 - dirty (1, 2, 3) */
    movs r5, #4
    subs r5, r5, r7            /* r5 = page (1..3) */
    movs r6, #0x80
    orrs r6, r5
    strb r6, [r1, #12]         /* r1[12] = 0x81 / 0x82 / 0x83 */
    ldrb r6, [r4, #0x0f]       /* mirror flags (bit5=raw_deci) to r1[13] */
    strb r6, [r1, #13]

    /* Compute src offset & byte count */
    cmp  r5, #1
    beq  ext_p1
    cmp  r5, #2
    beq  ext_p2
    /* Page 3: groups[14..15] (4 bytes @ +0x30), zero remaining 6 bytes */
    movs r6, #0x30
    movs r7, #4
    b    ext_copy
ext_p1:
    movs r6, #0x1c             /* groups[4..8] (10 bytes @ +0x1c) */
    movs r7, #10
    b    ext_copy
ext_p2:
    movs r6, #0x26             /* groups[9..13] (10 bytes @ +0x26) */
    movs r7, #10

ext_copy:
    adds r6, r4, r6            /* r6 = src ptr */
    mov  r2, r1
    adds r2, #14               /* r2 = dst ptr (r1 + 14) */
    movs r0, #0
3:
    cmp  r0, r7
    blo  4f
    movs r5, #0
    b    5f
4:
    ldrb r5, [r6, r0]
5:
    strb r5, [r2, r0]
    adds r0, #1
    cmp  r0, #10
    blo  3b
    b    overlay_done

emit_page0:
    ldrb r5, [r4, #0x0d]       /* ch */
    strb r5, [r1, #12]
    ldrb r5, [r4, #0x0e]       /* id */
    strb r5, [r1, #13]
    movs r6, #0x34
    ldrb r5, [r4, r6]          /* master_val (B2[3]) */
    strb r5, [r1, #14]
    ldrb r5, [r4, #0x0f]       /* flags (B2[2]) */
    strb r5, [r1, #15]

    /* Copy groups[0..3] (A/B/C/D: 8 bytes) from EXT16_STATE+0x14 to r1+16 */
    mov  r6, r4
    adds r6, #0x14
    mov  r2, r1
    adds r2, #16
    movs r0, #0
6:
    ldrb r5, [r6, r0]
    strb r5, [r2, r0]
    adds r0, #1
    cmp  r0, #8
    blo  6b

overlay_done:
    pop  {r0, r4, r5, r6, r7}
    ldr  r3, =0x2000034c       /* shadow buffer */
    movs r2, #0
    pop  {pc}

/* Called at 0x08006ef2 ONLY when iT32 echoes 0xB0 ACK.
 * Decrements EXT16_STATE.dirty (4 -> 3 -> 2 -> 1 -> 0).
 * When dirty reaches 0, clears bit 6 in shadow[1] so idle ticks have diff==0.
 */
ext16_pogo_acked:
    push {r4, r5, lr}
    ldr  r0, =0x08007a99       /* native shadow commit 0x20000334 -> 0x2000034c */
    blx  r0
    ldr  r4, =0x20000e40       /* EXT16_STATE */
    ldr  r5, [r4, #0]
    ldr  r0, =0x36315847       /* "GX16" */
    cmp  r5, r0
    bne  acked_done
    ldrb r5, [r4, #0x11]       /* dirty */
    cmp  r5, #0
    beq  acked_clear_bit6
    subs r5, #1
    strb r5, [r4, #0x11]
    cmp  r5, #0
    bne  acked_done
acked_clear_bit6:
    ldr  r4, =0x2000034c       /* shadow */
    ldrb r5, [r4, #1]
    movs r0, #0x40
    bics r5, r0
    strb r5, [r4, #1]
acked_done:
    pop  {r4, r5, pc}

.balign 4
/* 0xB8 v0x11: 37 data bytes + 1 checksum byte = 38 bytes after opcode (39B total), init sum = 0xB8+1 = 0xB9 */
desc_b8:
    .byte 0xb8, 37, 0xb9, 1, 0, 0

.ltorg
