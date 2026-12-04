"""Mark the extrapolated AD200 Pro II V1.05 t0.1 readout on the M screen."""

import struct


APPROXIMATION = "≈"
FIRST_ESTIMATED_CODE = 91
LAST_ESTIMATED_CODE = 100
STOCK_DURATION_FONT = 0x08043144


def add_approximation_glyph(image):
    # Two waves drawn at the weight of the digits in the original 21 px line.
    # Each hexadecimal digit is one pixel of 4-bit coverage.
    bitmap = bytes.fromhex("""
        026941000005
        4dfefd72104d
        8f7029efffe6
        52000036a610
        000000000000
        026941000005
        4dfefd72104d
        8f7029efffe6
        52000036a610
    """)
    assert len(bitmap) == 12 * 9 // 2

    # Use the native LVGL font fallback so all existing characters keep their
    # original metrics, kerning, and bitmaps.
    bitmap_address = image.base + image.reserve(bitmap, "AD200 t0.1 approximation bitmap")
    glyphs = bytes(8) + struct.pack("<IBBbb", 14 * 16 << 20, 12, 9, 0, 3)
    glyphs_address = image.base + image.reserve(glyphs, "AD200 approximation glyph metrics")
    # A single-entry FORMAT0_TINY map. This firmware compares the relative
    # codepoint to an inclusive upper bound, hence a range span of zero.
    cmap = struct.pack("<IHHIIHBB", ord(APPROXIMATION), 0, 1, 0, 0, 0, 2, 0)
    cmap_address = image.base + image.reserve(cmap, "AD200 approximation character map")
    descriptor = struct.pack("<IIIIHHI", bitmap_address, glyphs_address, cmap_address,
                             0, 0, (4 << 9) | 1, 0)
    descriptor_address = image.base + image.reserve(descriptor, "AD200 one-glyph font data")
    font_offset = STOCK_DURATION_FONT - image.base
    font = bytearray(image.original[font_offset:font_offset + 28])
    assert struct.unpack_from("<III", font, 16) == (0x0804312c, 0, 0)
    fallback = bytearray(font)
    struct.pack_into("<I", fallback, 16, descriptor_address)
    fallback_address = image.base + image.reserve(fallback, "AD200 t0.1 fallback font")
    struct.pack_into("<I", font, 20, fallback_address)
    duration_font = image.reserve(font, "AD200 t0.1 font with approximation glyph")
    assert struct.unpack_from("<I", image.original, 0x2f528)[0] == STOCK_DURATION_FONT
    image.ptr(0x2f528, duration_font, "Use the approximation fallback for the t0.1 label")


def mark_ad_estimated_duration(image):
    add_approximation_glyph(image)
    format_string = image.reserve(f"t0.1 {APPROXIMATION}1/%d\0".encode(),
                                  "AD200 estimated t0.1 format")

    # The native duration routine saves r6 but otherwise does not use it.
    # Carry its actual lookup input across the existing show/format calls.
    # When OFF immediately follows an estimate, remove the stale estimate.
    prefix_size = len(f"t0.1 {APPROXIMATION}".encode())
    lookup = image.inject(f"""
        mov r6, r0
        cmp r0, #255
        beq power_off
        b.w 0x0800fe40
    power_off:
        ldr r0, [r5]
        cbz r0, no_duration
        ldr r1, [r0, #0x24]
        cbz r1, no_duration
        ldr r2, ={image.addr(format_string)}
        add.w ip, r2, #{prefix_size}
    check_prefix:
        ldrb r3, [r1], #1
        ldrb r0, [r2], #1
        cmp r3, r0
        bne no_duration
        cmp r2, ip
        blo check_prefix
        ldr r0, [r5]
        push {{r3, lr}}
        movs r1, #1
        bl 0x0802f54a
        pop.w {{r3, lr}}
    no_duration:
        movs r0, #0
        bx lr
    """, "Keep the t0.1 power code and clear a previous estimate on OFF")
    formatter = image.inject(f"""
        cmp r6, #{FIRST_ESTIMATED_CODE}
        blo format_duration
        cmp r6, #{LAST_ESTIMATED_CODE}
        bhi format_duration
        ldr r1, ={image.addr(format_string)}
    format_duration:
        b.w 0x0802eb8e
    """, "Mark t0.1 as an estimate for the new tenth stops")
    for offset, old_target, entry, description in (
        (0x1eb8, 0x0800fe40, lookup, "Capture the native t0.1 lookup code"),
        (0x1ece, 0x0802eb8e, formatter, "Select the estimated t0.1 format when needed"),
    ):
        instruction = image.instruction(offset)
        assert instruction.mnemonic == "bl" and int(instruction.op_str[1:], 16) == old_target
        image.change(offset, image.assemble(offset, f"bl {image.addr(entry)}"), description)
