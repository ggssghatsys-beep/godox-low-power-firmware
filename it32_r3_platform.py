from pathlib import Path
import struct

from firmware_work import Image


def power_table(img, addr, length, refs, *, packed=False, fixed_prefix=False, rows=1, stride=None):
    start = addr - img.base
    data = bytearray()
    mask = 0x3ff if packed else 0xffff
    for row in range(rows):
        vals = struct.unpack_from(f"<{length}H", img.original, start + 2 * length * row)
        smallest, one_stop_up = vals[0] & mask, vals[10] & mask
        ratio = smallest / one_stop_up if 0 < smallest < one_stop_up else 0.78
        extension = [
            vals[0] if fixed_prefix else (vals[0] & ~mask) | max(1, round(smallest * ratio ** (step / 10)))
            for step in range(20, 0, -1)
        ]
        entries = extension + list(vals)
        if stride is not None:
            entries += [0] * (stride - len(entries))
        data.extend(struct.pack(f"<{len(entries)}H", *entries))
    table = img.reserve(data, "Two additional manual stops in flash timing table")
    for reference in refs:
        assert struct.unpack_from("<I", img.original, reference)[0] == addr
        img.ptr(reference, table, "Expanded timing table")


def lower_table_it32(img, addr, length, refs, **kwargs):
    if "stride" in kwargs:
        kwargs["stride"] = 112
    power_table(img, addr, length, refs, **kwargs)


def stride_it32(img, s, d, tmp, first, second):
    for at, patch in ((first, f"rsb {tmp}, {s}, {s}, lsl #3"), (second, f"lsl.w {d}, {tmp}, #4")):
        b = img.assemble(at, patch)
        assert len(b) == 4
        img.change(at, b, "112-entry timing row stride")


def patch_bars(img):
    # The thin yellow bar is 1+depth, while the interactive slider tracks
    # either deci-EV (100 positions) or third-EV (30 positions).
    Image.imm(img, 71, 101, [0x4d3fa,0x4d574,0x4d754], "Yellow manual-power bar range")
    Image.imm(img, 70, 100, [0x4d408,0x4d582,0x4d766,0x4d2c6,0x4d43c,0x4d444,
                            0x4d5ae,0x4d5b6,0x4d802,0x4d80a,0x4d80e], "Manual-power bar and slider bounds")
    Image.imm(img, 21, 30, [0x4d2ca,0x4d426,0x4d42e,0x4d5a0,0x4d5a8,
                           0x4d784,0x4d78c,0x4d790,0x198ae,0x198b2,0x198f2,0x198fa,
                           0x19a76,0x19a7a,0x19a7c,0x1a508,0x1a50c,0x1a54c,
                           0x1a550,0x1a562,0x1a566,0x1a568,0x1ebb4,0x1ebb8,
                           0x1ebf8,0x1ebfc,0x1ec0e,0x1ec12,0x1ec14], "Third-EV sliders track ten stops")


def patch_display(img):
    main = img.inject("""
        cmp r0, #90
        bhi small
        rsb.w r0, r0, #90
        b.w 0x8020078
    small:
        ldr r2, =0x20000e28
        rsb.w r1, r0, #100
        strb r1, [r2,#4]
        mov.w r0, #1024
        strh r0, [r2,#0x16]
        b.w 0x8020130
    """, "Display 1/1024 on body and master manual pages")
    img.jump(0x14074, main, "Extended manual denominator")
    rx = img.inject("""
        cmp r0, #90
        bhi small
        rsb.w r0, r0, #90
        b.w 0x802124a
    small:
        mov.w r0, #1024
        strh r0, [r1,#0x18]
        b.w 0x80212de
    """, "Display 1/1024 on radio receiver page")
    img.jump(0x15246, rx, "Extended receiver denominator")


def patch_ttl_link(img):
    # The immediately following SRAM block is the raw accessory command
    # buffer. Move the per-group six-byte working records to a dedicated area
    # reset by the firmware's scatter loader.
    base = 0x1000ffc0
    image_addr = struct.pack("<I",0x20001451)
    refs = [0xd074,0x11124,0x114e0,0x1171c,0x18014,0x1c960,0x1d20c,0x1d63c,0x1db0c,0x326a4]
    assert refs == [i for i in range(0,0x58a00,4) if img.original[i:i+4] == image_addr]
    for ref in refs:
        img.change(ref, struct.pack("<I",base), "Relocate the group records away from the hotshoe RX buffer")
    img.change(0x3f366, img.assemble(0x3f366,"movw r1, #0xffc0"), "Reserve 64 bytes after the display heap")

    # D1 has a fifth pair reserved before the original checksum byte. Add D
    # using the same mode and compensation encoding as M/A/B/C.
    out = img.inject("""
        cmp r2, #4
        bhs after_c
        b.w 0x8028768
    after_c:
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #2
        blo out_done
        cmp r0, #7
        bhi out_done
        cmp r0, #6
        beq out_done
        ldr r0, =0x200000c9
        ldrb r0, [r0]
        cmp r0, #1
        bne out_done
        ldr r0, =0x200000cf
        ldrb r0, [r0]
        cmp r0, #4
        bne out_done
        ldr r0, =0x20000afe
        ldrb r1, [r0]
        strb.w r1, [r8,#0x15]
        cmp r1, #0
        bne power_or_off
        ldr r0, =0x20000b2a
        ldrb r0, [r0]
        bl 0x8017280
        b write_arg
    power_or_off:
        ldr r0, =0x20000b09
        ldrb r0, [r0]
    write_arg:
        strb.w r0, [r8,#0x16]
    out_done:
        b.w 0x80287e2
    """, "Populate the fifth hotshoe group record")
    img.jump(0x1c7de, out, "Report D using the original hotshoe frame format")

    # The B7 handler expects nine bytes including checksum. Its byte seven is
    # the fifth metering slot when the stock local group starts at zero.
    setup = img.inject("""
        cmp r0, #4
        blo copy_next
        bhi reply_done
        cbnz r2, reply_done
        cmp r1, #2
        blo reply_done
        cmp r1, #7
        bhi reply_done
        cmp r1, #6
        beq reply_done
        ldr r3, =0x200000c9
        ldrb r3, [r3]
        cmp r3, #1
        bne reply_done
        ldr r3, =0x200000cf
        ldrb r3, [r3]
        cmp r3, #4
        bne reply_done
        add.w r3, sl, r2
    copy_next:
        b.w 0x80299ca
    reply_done:
        b.w 0x80299f2
    """, "Read D exposure from the fifth metering slot")
    assert img.instruction(0x1d9ee).size == 2
    assert img.instruction(0x1d9f0).size == 2
    img.jump(0x1d9ee, setup, "Include D in the hotshoe exposure response")
