from pathlib import Path
import hashlib
import json
import re

import firmware_work as stock
from it32_r3_platform import lower_table_it32, stride_it32, patch_bars, patch_display, patch_ttl_link


def install_power_step(img, entry, tail, stock_max):
    source = """
        cmp r1, #70
        blo stock_step
        cmp r1, #255
        beq stock_step
        cmp r1, #100
        it hi
        movhi r1, #100
        cmp r2, #3
        beq third
        cmp r2, #1
        beq linear
        cmp r2, #10
        bne finish
    linear:
        cmp r0, #0
        beq brighter_linear
        adds r1, r1, r2
        cmp r1, #100
        it hi
        movhi r1, #100
        b finish
    brighter_linear:
        subs r1, r1, r2
        b finish
    third:
        push {r2,r3}
        adr r3, grid
        cbz r0, brighter
        movs r2, #0
    darker_loop:
        ldrb r0, [r3,r2]
        cmp r0, r1
        bhi choose
        adds r2, #1
        cmp r2, #11
        blo darker_loop
        b restore
    brighter:
        movs r2, #10
    brighter_loop:
        ldrb r0, [r3,r2]
        cmp r0, r1
        blo choose
        subs r2, #1
        bpl brighter_loop
        b restore
    choose:
        mov r1, r0
    restore:
        pop {r2,r3}
    finish:
        b.w 0x802e676
    stock_step:
        cmp r0, #0
        bne stock_darker
        b.w 0x802e518
    stock_darker:
        cmp r1, #255
        b.w 0x802e508
    .align 2
    grid:
        .byte 67,70,73,77,80,83,87,90,93,97,100
    """
    assert (entry, tail, stock_max) == (0x22504, 0x22676, 70)
    img.jump(entry, img.inject(source, "Extended adjustment preserves r2/r3"), "Manual power step entry")
    # The stock full-EV path below 70 already reaches the extension at 79.
    # The stock 1/3-EV negative branch must return through the original table.


def install_native_d(img):
    source = """
    start_row:
        cmp r4, #5
        beq finish_row
        push {r0-r3,r5,lr}
        ldr r0, =0x200000bc
        ldrb r0, [r0]
        cmp r0, #2
        blo no_row
        cmp r0, #7
        bhi no_row
        cmp r0, #6
        beq no_row
        ldr r0, =0x200000c9
        ldrb r0, [r0]
        cmp r0, #1
        bne no_row
        movw r0, #0x10c
        bl 0x804b18c
        cbz r0, no_row
        ldr r1, [r6]
        mov r6, r0
        str r1, [r6]
        pop {r0-r3,r5,lr}
        b.w 0x802517a
    no_row:
        pop {r0-r3,r5,lr}
        b.w 0x8024fd0

    finish_row:
        push {r4-r6,lr}
        mov r4, r6
        ldr r5, [r4, #0x14]
        adr.w r1, d_event
        adds r1, #1
        mov r0, r5
        movs r2, #0
        mov r3, r4
        bl 0x804b6f0

        ldr r0, [r4, #0x34]
        movs r1, #2
        bl 0x804b792
        ldr r0, [r4, #0x34]
        bl attach_click
        ldr r0, [r4, #0xd4]
        adr.w r1, d_event
        adds r1, #1
        movs r2, #0x1c
        mov r3, r4
        bl 0x804b6f0
        ldr r0, [r4, #0xd4]
        bl attach_click
        ldr r0, [r4, #0xe4]
        bl attach_click
        ldr r0, [r4, #0x104]
        bl attach_click

        ldr r0, =0x20000afe
        ldrb r1, [r0]
        cmp r1, #2
        bhi init_off
        cbnz r1, init_mode
        ldr r2, =0x20000b40
        ldrb r2, [r2]
        cbnz r2, init_mode
    init_off:
        movs r1, #2
    init_mode:
        strb r1, [r0]
        ldr r0, =0x20000b09
        ldrb r1, [r0]
        cmp r1, #100
        itt hi
        movhi r1, #70
        strbhi r1, [r0]
        ldr r0, =0x20000b2a
        ldrb r1, [r0]
        cbnz r1, init_comp_done
        ldr r1, =0x200000e7
        ldrb r1, [r1]
        strb r1, [r0]
    init_comp_done:
        bl d_count
        mov r0, r4
        bl render
        ldr r6, =0x200019e8
        ldr r0, [r6, #16]
        bl 0x804cd88
        cbz r0, init_done
        mov r1, r5
        bl 0x8048330
    init_done:
        pop {r4-r6,lr}
        ldr r6, =0x200019e8
        b.w 0x8024fd0

    attach_click:
        adr.w r1, d_event
        adds r1, #1
        movs r2, #4
        mov r3, r4
        b.w 0x804b6f0

    d_count:
        ldr r0, =0x200000cf
        ldrb r1, [r0]
        cmp r1, #3
        itt eq
        moveq r1, #4
        strbeq r1, [r0]
        ldr r0, =0x1000ffdb
        ldrb r1, [r0]
        orr r1, r1, #0x80
        strb r1, [r0]
        bx lr

    find_table:
        push {r4,lr}
        ldr r0, =0x200019e8
        ldr r0, [r0]
        cbz r0, absent
        movs r1, #4
        bl 0x804cbc0
        cbz r0, absent
        ldr r0, [r0,#8]
        cbz r0, absent
        ldr r0, [r0,#12]
        cbz r0, absent
        ldr r2, [r0]
        adr.w r1, d_event
        adds r1, #1
        cmp r1, r2
        bne absent
        ldr r0, [r0,#4]
        pop {r4,pc}
    absent:
        movs r0, #0
        pop {r4,pc}

    add_to_stock_focus:
        bl add_focus
        b.w 0x803e1b0
    add_focus:
        push {r4,lr}
        bl find_table
        cbz r0, focus_done
        ldr r1, [r0, #0x14]
        ldr r0, =0x20001058
        ldr r0, [r0]
        bl 0x8048330
    focus_done:
        pop {r4,pc}

    refresh_screen:
        push {r4,lr}
        bl 0x8024fd0
        bl find_table
        cbz r0, refresh_done
        bl render
    refresh_done:
        pop {r4,pc}

    render:
        push {r4-r6,lr}
        sub sp, #24
        mov r4, r0
        ldr r0, =0x20000afe
        ldrb r5, [r0]
        cbz r5, ttl_render
        ldr r0, =0x20000b09
        ldrb r0, [r0]
        cmp r5, #1
        it ne
        movne r0, #255
        str r0, [sp,#16]
        add r0, sp, #16
        str r0, [sp,#12]
        ldrd r1, r2, [r4,#0xd4]
        strd r1, r2, [sp]
        ldr r0, [r4,#0xdc]
        str r0, [sp,#8]
        add.w r0, r4, #0xc4
        ldm r0, {r0,r1,r2,r3}
        bl 0x8020010
        b render_bars
    ttl_render:
        ldr r0, =0x20000b2a
        str r0, [sp,#12]
        ldrd r1, r2, [r4,#0xd4]
        strd r1, r2, [sp]
        ldr r0, [r4,#0xdc]
        str r0, [sp,#8]
        add.w r0, r4, #0xc4
        ldm r0, {r0,r1,r2,r3}
        bl 0x80300f8
    render_bars:
        mov r0, r4
        mov r1, r5
        bl set_d_bars
        movw r6, #0x39c7
        cmp r5, #2
        it eq
        movweq r6, #0x2945
        ldr r0, [r4,#0x24]
        mov r1, r6
        movs r2, #0
        bl 0x804fdc8
        ldr r0, [r4,#0x34]
        mov r1, r6
        movs r2, #0
        bl 0x804fdc8
        add sp, #24
        pop {r4-r6,pc}

    set_d_bars:
        push {r4-r7,lr}
        sub sp, #4
        mov r4, r0
        mov r5, r1
        cbz r5, ttl_bars
        cmp r5, #2
        beq off_bars
        ldr r0, =0x20000b09
        ldrb r0, [r0]
        rsb.w r7, r0, #100
        movs r6, #101
        ldr r0, [r4,#0xd8]
        mov r1, r6
        adds r2, r7, #1
        bl bar_value
        ldr r0, =0x20000115
        ldrb r0, [r0]
        cbz r0, tenth_bar
        movs r0, #77
        muls r7, r0, r7
        adds r7, #128
        lsrs r7, r7, #8
        movs r6, #30
        b write_slider
    tenth_bar:
        movs r6, #100
        b write_slider
    ttl_bars:
        ldr r0, =0x20000b2a
        ldrb r0, [r0]
        bl 0x8017490
        mov r7, r0
        movs r6, #18
        ldr r0, [r4,#0xd8]
        mov r1, r6
        mov r2, r7
        bl bar_value
        b write_slider
    off_bars:
        movs r6, #100
        movs r7, #0
        ldr r0, [r4,#0xd8]
        mov r1, r6
        mov r2, r7
        bl bar_value
    write_slider:
        ldr r0, [r4,#0xd4]
        mov r1, r6
        mov r2, r7
        bl bar_value
        add sp, #4
        pop {r4-r7,pc}
    bar_value:
        push {r4,r5,r6,lr}
        mov r4, r0
        mov r5, r2
        mov r2, r1
        movs r1, #0
        bl 0x804193c
        mov r0, r4
        mov r1, r5
        movs r2, #0
        pop.w {r4-r6,lr}
        b.w 0x80419d8

    d_event:
        push.w {r4-r8,lr}
        mov r8, r0
        ldr r4, [r0,#12]
        bl 0x8047854
        mov r6, r0
        mov r0, r8
        bl 0x804785c
        ldr r5, [r4,#0x14]
        cmp r0, r5
        bne child_click
        cmp r6, #0x21
        beq delete
        cmp r6, #14
        beq focused
        cmp r6, #15
        beq defocused
        cmp r6, #4
        beq click_row
        cmp r6, #5
        beq toggle_mode
        cmp r6, #13
        bne event_done
        ldr r0, [r8,#16]
        cbz r0, event_done
        ldr r0, [r0]
        cmp r0, #19
        beq darker
        cmp r0, #20
        beq brighter_power
        cmp r0, #10
        beq click_row
        b event_done
    delete:
        mov r0, r5
        bl 0x804860c
        mov r0, r4
        bl 0x804b33c
        b event_done
    focused:
        mov r0, r5
        movs r1, #6
        bl 0x804b806
        mov r0, r5
        movs r1, #1
        bl 0x804f7b0
        b event_done
    defocused:
        mov r0, r5
        movs r1, #6
        bl 0x804c138
        b event_done
    click_row:
        mov r0, r5
        bl 0x804cd88
        movs r7, r0
        beq event_done
        bl 0x804854c
        cmp r0, r5
        bne set_focus
        mov r0, r7
        bl 0x8048540
        eor r1, r0, #1
        mov r0, r7
        bl 0x80486f4
        b event_done
    set_focus:
        bl select_d
        b event_done
    child_click:
        cmp r6, #0x1c
        beq slide_event
        cmp r6, #4
        bne event_done
        ldr r1, [r4,#0xe4]
        cmp r0, r1
        beq touch_darker
        ldr r1, [r4,#0x104]
        cmp r0, r1
        beq touch_brighter
        bl select_d
        b toggle_mode
    touch_darker:
        bl select_d
    darker:
        movs r1, #1
        b adjust
    touch_brighter:
        bl select_d
    brighter_power:
        movs r1, #0
    adjust:
        mov r0, r4
        bl power_change
        b event_done
    slide_event:
        ldr r1, [r4,#0xd4]
        cmp r0, r1
        bne.w event_done
        bl 0x8041918
        mov r6, r0
        ldr r0, =0x20000afe
        ldrb r0, [r0]
        cbz r0, slide_ttl
        cmp r0, #1
        bne event_done
        ldr r0, =0x20000115
        ldrb r0, [r0]
        cbz r0, slide_tenth
        cmp r6, #30
        it hi
        movhi r6, #30
        adr.w r0, slide_depths
        ldrb r6, [r0,r6]
    slide_tenth:
        cmp r6, #100
        it hi
        movhi r6, #100
        rsb.w r6, r6, #100
        ldr r0, =0x20000b09
        strb r6, [r0]
        mov r0, r4
        bl render
        mov r2, r6
        bl send_power
        b event_done
    slide_ttl:
        cmp r6, #18
        it hi
        movhi r6, #18
        mov r0, r6
        bl 0x805f3a0
        ldr r1, =0x20000b2a
        strb r0, [r1]
        mov r0, r4
        bl render
        b event_done
    toggle_mode:
        mov r0, r4
        bl mode_change
    event_done:
        pop.w {r4-r8,pc}

    select_d:
        push {r4,lr}
        mov r0, r5
        bl 0x804cd88
        movs r4, r0
        beq select_done
        bl 0x804854c
        cmp r0, r5
        beq select_done
        mov r0, r4
        movs r1, #0
        bl 0x80483ec
        ldr r0, =0x20000b1a
        movs r1, #0
        strb r1, [r0]
        mov r0, r5
        bl 0x804842c
    select_done:
        pop {r4,pc}

    power_change:
        push {r4-r6,lr}
        mov r4, r0
        mov r0, r1
        ldr r1, =0x20000afe
        ldrb r1, [r1]
        cbz r1, adjust_ttl
        cmp r1, #1
        bne adjusted
        ldr r5, =0x20000b09
        ldr r2, =0x20000115
        ldrb r1, [r5]
        ldrb r2, [r2]
        cmp r2, #0
        ite eq
        moveq r2, #1
        movne r2, #3
        bl 0x802e504
        strb r0, [r5]
        bl d_count
        mov r0, r4
        bl render
        ldrb r2, [r5]
        bl send_power
        b adjusted
    adjust_ttl:
        ldr r5, =0x20000b2a
        ldrb r1, [r5]
        bl 0x802e2d8
        strb r0, [r5]
        mov r0, r4
        bl render
    adjusted:
        pop {r4-r6,pc}

    mode_change:
        push {r4-r6,lr}
        mov r4, r0
        ldr r0, =0x20000afe
        ldrb r5, [r0]
        adds r5, #1
        cmp r5, #2
        it hi
        movhi r5, #0
        strb r5, [r0]
        cmp r5, #2
        ite eq
        moveq r2, #0
        movne r2, #1
        ldr r0, =0x20000b40
        strb r2, [r0]
        ldr r0, =0x200009fa
        ldrb r1, [r0]
        cbz r2, disable_d
        orr r1, r1, #16
        b save_mask
    disable_d:
        bic r1, r1, #16
    save_mask:
        strb r1, [r0]
        bl d_count
        mov r0, r4
        bl render
        movs r0, #4
        movs r1, #0xb1
        cmp r5, #0
        ite eq
        moveq r2, #0
        movne r2, #1
        bl 0x8022dbc
        movs r0, #200
        bl 0x8036c28
        ldr r0, =0x20000b09
        cmp r5, #1
        ite eq
        ldrbeq r2, [r0]
        movne r2, #255
        bl send_power
        pop {r4-r6,pc}

    send_power:
        movs r0, #4
        movs r1, #0xbc
        b.w 0x8022dbc
    .align 2
    slide_depths:
        .byte 0,3,7,10,13,17,20,23,27,30,33,37,40,43,47,50
        .byte 53,57,60,63,67,70,73,77,80,83,87,90,93,97,100
    .align 2
    """
    end_cave = img.free
    img.free = 0xdc030
    origin = img.free
    # Assemble a small branch table to recover the internal entry points.
    entries = ("start_row", "add_to_stock_focus", "refresh_screen")
    table = "".join(f"b.w {entry}\n" for entry in entries)
    at = img.inject(table + source, "Build the fifth row with the stock Gr constructor")
    assert at == origin

    def hook_call(offset, dest, target, note):
        assert img.instruction(offset).op_str == f"#{img.addr(target)}"
        img.change(offset, img.assemble(offset, f"bl {img.addr(dest)}"), note)

    hook_call(0x1935A, at, 0x18FD0, "Build D after M, A, B and C")
    hook_call(0x195F8, at + 8, 0x18FD0, "Refresh D when refreshing the Gr panel")
    # Use the existing two-byte gap before the alternate Multi handler by
    # replacing the branch and preceding conditional branch as a pair.
    assert img.instruction(0x32172).mnemonic == "blo"
    assert img.instruction(0x32174).op_str == "#0x803e1b0"
    trampoline = img.inject(f"""
        bhs append_d
        b.w 0x803e160
    append_d:
        b.w {img.addr(at + 4)}
    """, "After registering M/A/B/C in the native focus group, register D")
    img.jump(0x32172, trampoline, "Keep native focus loop and append D after C")
    # At the continuation, the function restores the saved caller LR.
    assert img.instruction(0x321B6).mnemonic.startswith("pop")
    assert img.free <= 0xdc800
    img.free = end_cave


def build():
    original_image = stock.Image

    class It32Image(original_image):
        def __init__(self, model):
            assert model == "iT32"
            super().__init__(model)
            self.free = 0xe0678

        def assemble(self, at, source):
            fixups = []

            def mark(match):
                placeholder = bytes((0x5a, 0xa6, len(fixups), 0xce))
                fixups.append((placeholder, match.group(1), int(match.group(2), 16)))
                return ".byte " + ",".join(hex(x) for x in placeholder)

            code = re.sub(r"(?m)^\s*(bl|b\.w)\s+(0x[0-9a-f]+)\s*$", mark, source)
            data = bytearray(super().assemble(at, code))
            for placeholder, opcode, destination in fixups:
                assert data.count(placeholder) == 1
                offset = data.index(placeholder)
                branch = super().assemble(at + offset, f"{opcode} {destination:#x}")
                assert len(branch) == 4
                ins = next(stock.DIS.disasm(branch, self.base + at + offset))
                assert int(ins.op_str[1:],16) == destination
                data[offset:offset+4] = branch
            return bytes(data)

        def imm(self, old, new, offsets, desc):
            offsets = [p for p in offsets if p not in (0x18d70,0x18d82,0x17b62,0x17b66)]
            target = {90:100,91:101}.get(new,new)
            return super().imm(old,target,offsets,desc)

    stock.Image = It32Image
    stock.new_power_step = install_power_step
    stock.install_nikon_d_group = install_native_d
    stock.lower_table = lower_table_it32
    stock.change_stride = stride_it32
    image = stock.build_it32()
    image.imm(70, 90, [0x13d86, 0x13de8, 0x13dfc, 0x13e5e], "Periodic manual power validation")
    image.imm(70, 90, [0x15208, 0x15210], "Manual radio receiver power display")
    image.imm(70, 90, [0x17f02, 0x17f06], "Restore saved local manual power")
    patch_bars(image)
    patch_display(image)
    patch_ttl_link(image)
    digest_offset = 0xe1000
    image.change(digest_offset, hashlib.md5(image.data[:digest_offset]).digest(), "G3 trailer MD5")
    assert len(image.data) == len(image.original)
    assert image.data[:0x260] == image.original[:0x260]
    assert image.data[0xe1010:] == image.original[0xe1010:]
    return image


if __name__ == "__main__":
    result = build()
    output = Path(__file__).resolve().parent
    (output / "iT32-r3.candidate.bin").write_bytes(result.data)
    (output / "iT32-r3.patches.json").write_text(json.dumps(result.changes, indent=2), encoding="utf-8")
    print(hex(result.free), hashlib.sha256(result.data).hexdigest())
