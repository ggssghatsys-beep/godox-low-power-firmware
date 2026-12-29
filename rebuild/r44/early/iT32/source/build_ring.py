"""iT32 circular main-control list using the existing group rows."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from pathlib import Path
import re
from struct import pack
from zipfile import ZipFile, ZIP_DEFLATED

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB


BASE = 0x0800C000
CAVE = BASE + 0x96698
BUILD = "800ac00b9161b760e8d85f92ccaa1a39b4854e7b10d6befc15d4938a83d200b4"
DIS = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
ASM = Ks(KS_ARCH_ARM, KS_MODE_THUMB)
README = """# iT32 V1.18 主控组滚筒测试版

- 慢拨一格切换一组。在两次滚轮输入间隔至少 110 毫秒时，跨出当前可见区域的单格滚动保留一次 72 毫秒动画。
- 快拨每次采样最多切换三组。连拨或反向时取消遗留的滚动动画。
- 黄色选框只要还有一部分露在画面内，拨轮就继续调光。整格离屏后，下一次拨轮先退出调光，再从最近的可见组接着切。
- 主控组列表支持触屏竖滑和滚轮双向循环。9 和 M 可同屏显示，连续经过 8、9、M、A、B、C。有些卡口以 A 为首组。

以带预设的高速滚轮测试版为基线。附有 BIN 校验值和构建源码。以上操作已离线验证，实机手感待测试。

用 Python 3、Capstone 和 Keystone Engine 重建。

```text
python build_ring.py Godox-iT32-V1.18-Presets-High-Speed-Dial-Test.zip group-ring-test.zip
```
"""


def branch(address, target, link=False):
    delta = target - address - 4
    assert delta % 2 == 0 and -(1 << 24) <= delta < 1 << 24
    s = (delta >> 24) & 1
    j1 = 1 ^ ((delta >> 23) & 1) ^ s
    j2 = 1 ^ ((delta >> 22) & 1) ^ s
    return pack("<HH", 0xF000 | (s << 10) | ((delta >> 12) & 0x3FF),
                (0xD000 if link else 0x9000) | (j1 << 13) | (j2 << 11) |
                ((delta >> 1) & 0x7FF))


def assemble(address, source):
    # Fix external Thumb branch displacement relative to PC+4.
    refs = [(m == "bl", int(t, 16)) for m, t in re.findall(r"(bl|b\.w) @(0x[0-9a-f]+)", source)]
    local = re.sub(r"(bl|b\.w) @0x[0-9a-f]+",
                   lambda m: ".word 0x%08x" % (0xd000f000 if m[1] == "bl" else 0x9000f000), source)
    image = bytearray(ASM.asm(local, address)[0])
    insns = iter(DIS.disasm(image, address))
    for link, target in refs:
        wanted = b"\x00\xf0" + (b"\x00\xd0" if link else b"\x00\x90")
        instruction = next(i for i in insns if bytes(i.bytes) == wanted)
        pos = instruction.address-address
        encoded = branch(instruction.address, target, link)
        assert int(next(DIS.disasm(encoded, instruction.address)).op_str[1:], 16) == target
        image[pos:pos+4] = encoded
    return bytes(image)


def patch(data):
    assert sha256(data).hexdigest() == BUILD
    # Runtime state occupies previously unused bytes 8..15 in the
    # preset RAM allocation header. It is outside the journal records.
    code = assemble(CAVE, """
        .cpu cortex-m4
        b.w decode_wheel
        b.w native_scroll_entry
        b.w added_scroll_entry
        b.w start_vertical_animation
        b.w wrap_forward
        b.w wrap_backward
        b.w prepare_touch_bounds
        b.w move_scrolled_rows
        b.w refresh_position
        b.w run_y_animation
        b.w save_scroll_phase
        b.w restore_scroll_phase

    decode_wheel:
        ldr r0, [r4]
        push {r0-r3,r5-r7,lr}
        ldr r7, =0x1000fdc8
        movs r2, #0
        strh r2, [r7,#4]
        cbz r0, original_decode
        ldr r0, =0x20000db4
        ldrb r0, [r0]
        cbnz r0, original_decode
        ldr r5, =0x20001058
        ldr r5, [r5]
        cbz r5, original_decode
        ldr r0, =0x20001050
        ldr r0, [r0]
        cbz r0, original_decode
        ldr r0, [r0,#0x54]
        cmp r0, r5
        bne original_decode
        bl @0x0804854c
        movs r6, r0
        beq original_decode
        bl @0x080a265c
        cbz r0, original_decode
        mov r0, r5
        bl @0x08048540
        cbz r0, check_animation
        mov r0, r5
        mov r1, r6
        bl handoff
        cbz r0, original_decode
        b remember_poll
    check_animation:
        ldr r0, [sp]
        cmp r0, #1
        beq isolated_step
        cmn r0, #1
        bne remember_poll
    isolated_step:
        ldr r1, =0x20001104
        ldr r1, [r1]
        ldr r2, [r7]
        subs r1, r1, r2
        cmp r1, #110
        itt hs
        movhs r2, #1
        strbhs r2, [r7,#4]
    remember_poll:
        movs r1, #1
        strb r1, [r7,#5]
        ldr r1, =0x20001104
        ldr r1, [r1]
        str r1, [r7]
        pop.w {r0-r3,r5-r7,lr}
        cmp r0, #3
        it gt
        movgt r0, #3
        cmn r0, #3
        it lt
        mvnlt r0, #2
        b.w @0x0803b68c
    original_decode:
        pop.w {r0-r3,r5-r7,lr}
        ldr r2, =0x08061fee
        b.w @0x0803b67e

    handoff:
        push.w {r4-r9,lr}
        sub sp, #4
        mov r4, r0
        mov r5, r1
        ldr r6, [r5,#4]
        ldrsh.w r8, [r6,#0x16]
        ldrsh.w r9, [r6,#0x1a]
        ldrsh r0, [r5,#0x1a]
        ldrsh r1, [r5,#0x16]
        cmp r0, r8
        blt above_view
        cmp r1, r9
        bgt below_view
        b handoff_no
    below_view:
        movs r0, #1
        b scan_view
    above_view:
        movs r0, #0
    scan_view:
        str r0, [sp]
        ldr r6, [r6,#8]
        cbz r6, handoff_no
        ldr r1, [r6]
        ldr r2, [r6,#4]
        cbz r1, handoff_no
        movs r3, #0
        movs r7, #0
    scan_row:
        cmp r3, r2
        bhs found_rows
        ldr.w r0, [r1,r3,lsl #2]
        cbz r0, next_row
        ldrsh.w r12, [r0,#0x1a]
        cmp r12, r8
        blt next_row
        ldrsh.w r12, [r0,#0x16]
        cmp r12, r9
        bgt next_row
        cbz r7, use_row
        ldrsh.w r12, [r0,#0x16]
        ldrsh lr, [r7,#0x16]
        subs.w r12, r12, lr
        ldr lr, [sp]
        cmp lr, #0
        it ne
        rsbne r12, r12, #0
        cmp r12, #0
        bge next_row
    use_row:
        mov r7, r0
    next_row:
        adds r3, #1
        b scan_row
    found_rows:
        cbz r7, handoff_no
        mov r0, r7
        bl @0x0804cd88
        cmp r0, r4
        bne handoff_no
        ldr r6, =0x1000fdcc
        movs r1, #4
        strb r1, [r6]
        movs r1, #0
        bl @0x080486f4
        mov r0, r7
        bl @0x0804842c
        movs r0, #0
        strb r0, [r6]
        movs r0, #1
        b handoff_done
    handoff_no:
        movs r0, #0
    handoff_done:
        add sp, #4
        pop.w {r4-r9,pc}

    wrap_forward:
        ldr r1, =0x08048401
        b wrap_group
    wrap_backward:
        ldr r1, =0x08048509
    wrap_group:
        push.w {r4-r8,lr}
        mov r4, r0
        mov r5, r1
        ldr r8, =0x1000fdcc
        ldrb.w r0, [r8,#1]
        cbz r0, native_direction
        bl @0x080a263e
        cbz r0, native_direction
        ldr r0, =0x20001058
        ldr r0, [r0]
        cmp r4, r0
        bne native_direction
        bl @0x0804854c
        cbz r0, native_direction
        bl @0x080a265c
        cbz r0, native_direction
        @ The native navigator still handles disabled rows and focus events.
        @ Restore the group's original wrap bit after this direction step.
        ldrb r7, [r4,#0x1c]
        orr r1, r7, #8
        strb r1, [r4,#0x1c]
        mov r0, r4
        blx r5
        ldr r1, =0x20001058
        ldr r1, [r1]
        cmp r4, r1
        bne direction_done
        ldrb r1, [r4,#0x1c]
        ubfx r7, r7, #3, #1
        bfi r1, r7, #3, #1
        strb r1, [r4,#0x1c]
    direction_done:
        pop.w {r4-r8,pc}
    native_direction:
        mov r0, r4
        mov r1, r5
        pop.w {r4-r8,lr}
        bx r1

    native_scroll_entry:
        ldr r2, =0x0804f7cf
        b selective_scroll
    added_scroll_entry:
        ldr r2, =0x0804f7b1
    selective_scroll:
        push {r0-r2,lr}
        bl @0x080a265c
        cbz r0, continue_scroll
        ldr r0, [sp]
        ldr r0, [r0,#4]
        bl prepare_ring
        bl @0x080a263e
        cbz r0, continue_scroll
        ldr r0, =0x1000fdcc
        ldrb r1, [r0]
        cmp r1, #3
        beq suppress_scroll
        cmp r1, #4
        beq suppress_scroll
        cmp r1, #1
        bne immediate_scroll
        movs r1, #2
        strb r1, [r0]
        ldr r0, [sp]
        movs r1, #1
        ldr r2, [sp,#8]
        blx r2
        ldr r0, =0x1000fdcc
        ldrb r1, [r0]
        cmp r1, #2
        it eq
        moveq r1, #1
        strb r1, [r0]
    suppress_scroll:
        pop {r0-r2,pc}
    immediate_scroll:
        ldr r0, =0x200019e8
        ldr r0, [r0]
        ldr r1, =0x0805a419
        bl @0x08040af0
        movs r1, #0
        str r1, [sp,#4]
    continue_scroll:
        pop.w {r0-r2,lr}
        bx r2

    start_vertical_animation:
        ldr r1, =0x1000fdcc
        ldrb r2, [r1]
        cmp r2, #2
        beq wheel_animation
        cmp r2, #3
        beq skip_extra_animation
    use_native_animation:
        b.w @0x08040c98
    wheel_animation:
        ldr r2, =0x200019e8
        ldr r2, [r2]
        ldr r3, [r0]
        cmp r2, r3
        bne use_native_animation
        movs r2, #3
        strb r2, [r1]
        movs r2, #72
        str r2, [r0,#0x2c]
        b use_native_animation
    skip_extra_animation:
        ldr r1, =0x200019e8
        ldr r1, [r1]
        ldr r2, [r0]
        cmp r1, r2
        bne use_native_animation
        movs r0, #0
        bx lr

    @ Only the complete master list has the circular geometry. Keep the
    @ original child array and the native group list in canonical order.
    ring_period:
        cbz r0, no_ring
        ldr r1, =0x200019e8
        ldr r1, [r1]
        cmp r1, r0
        bne no_ring
        ldr r1, =0x20000be3
        ldrb r1, [r1]
        cmp r1, #1
        bne no_ring
        ldr r1, [r0,#8]
        cbz r1, no_ring
        ldr r1, [r1,#4]
        subs r1, #16
        cmp r1, #1
        bhi no_ring
        adds r1, #16
        movs r0, #71
        muls r0, r1, r0
        bx lr
    no_ring:
        movs r0, #0
        bx lr

    prepare_touch_bounds:
        push {r0,lr}
        bl prepare_ring
        pop.w {r0,lr}
        b.w @0x0804ce5c

    prepare_ring:
        push {r4,lr}
        mov r4, r0
        bl ring_period
        cbz r0, prepare_done
        ldr r1, [r4,#8]
        ldrsh r1, [r1,#0x12]
        cmn r1, r0
        ble prepare_done
        mov r1, r0
        mov r0, r4
        bl position_ring
    prepare_done:
        pop {r4,pc}

    move_scrolled_rows:
        push {r4,lr}
        mov r4, r0
        bl @0x0804e5a4
        mov r0, r4
        bl ring_period
        cbz r0, move_done
        mov r1, r0
        mov r0, r4
        bl position_ring
    move_done:
        pop {r4,pc}

    @ r0 = root, r1 = circumference. Rebase the native offset by whole
    @ laps so it remains negative and safely within the signed range.
    @ Move existing offscreen rows and their descendants by whole laps.
    position_ring:
        push.w {r4-r8,lr}
        ldr r6, [r0,#8]
        ldrsh r2, [r6,#0x12]
        sdiv r3, r2, r1
        mls r2, r3, r1, r2
        cmp r2, #0
        it gt
        subgt r2, r2, r1
        subs r2, r2, r1
        strh r2, [r6,#0x12]
        ldrsh r5, [r0,#0x16]
        subw r5, r5, #426
        mov r7, r1
        ldr r8, [r6,#4]
        ldr r6, [r6]
    position_row:
        ldr r4, [r6],#4
        ldrsh r2, [r4,#0x16]
        subs r0, r2, r5
        cmp r0, r7
        blo position_next
        mov r1, r7
        bl positive_remainder
        adds r0, r0, r5
        subs r2, r0, r2
        strh r0, [r4,#0x16]
        ldrh r0, [r4,#0x1a]
        adds r0, r0, r2
        strh r0, [r4,#0x1a]
        mov r0, r4
        movs r1, #0
        movs r3, #0
        bl @0x0804e5a4
    position_next:
        subs.w r8, r8, #1
        bne position_row
        pop.w {r4-r8,pc}

    positive_remainder:
        sdiv r3, r0, r1
        mls r0, r3, r1, r0
        cmp r0, #0
        it lt
        addlt r0, r0, r1
        bx lr

    @ Maintain wrapped positions when native style/layout recomputes y.
    refresh_position:
        push {r0-r3,lr}
        cbz r5, finish_position
        mov r0, r5
        bl ring_period
        cbz r0, finish_position
        mov r1, r0
        ldr r0, [r5,#8]
        ldrsh r0, [r0,#0x12]
        cmn r0, r1
        bgt finish_position
        ldrsh r2, [r5,#0x16]
        subw r2, r2, #426
        subs r0, r6, r2
        bl positive_remainder
        adds r6, r0, r2
    finish_position:
        pop.w {r0-r3,lr}
        ldrh r0, [r4,#0x14]
        subs r0, r7, r0
        b.w @0x0804e690

    @ Native animations supply an absolute offset. After a rebase, use
    @ the equivalent relative delta nearest to zero for the next frame.
    run_y_animation:
        push {r0-r3,r4,lr}
        bl ring_period
        cbz r0, finish_animation
        mov r1, r0
        ldr r0, [sp,#8]
        bl positive_remainder
        cmp r0, r1, lsr #1
        it hi
        subhi r0, r0, r1
        str r0, [sp,#8]
    finish_animation:
        pop.w {r0-r3,r4,lr}
        b.w @0x080331b0

    save_scroll_phase:
        push {r0,lr}
        mov r0, r4
        bl ring_period
        mov r1, r0
        pop.w {r0,lr}
        rsbs r0, r0, #0
        cbz r1, save_stock_scroll
        bl positive_remainder
        b.w @0x0809d57e
    save_stock_scroll:
        cmp r0, #0
        b.w @0x0809d57a

    restore_scroll_phase:
        push {r4-r6,lr}
        mov r4, r0
        mov r5, r1
        mov r6, r2
        bl ring_period
        cbz r0, restore_stock_scroll
        mov r0, r4
        bl @0x0805005c
        mov r0, r4
        bl prepare_ring
        ldr r0, [r4,#8]
        ldrsh r2, [r0,#0x12]
        rsbs r2, r2, #0
        subs r2, r2, r5
        mov r0, r4
        movs r1, #0
        pop.w {r4-r6,lr}
        b run_y_animation
    restore_stock_scroll:
        mov r0, r4
        mov r1, r5
        mov r2, r6
        pop.w {r4-r6,lr}
        b.w @0x0804f844
    .ltorg
    """)
    image = bytearray(data)
    offset = CAVE-BASE
    assert offset+len(code) < 0xA0000
    assert image[offset:offset+len(code)] == b"\xff" * len(code)
    image[offset:offset+len(code)] = code
    patches = (
        (0x0803B67A, CAVE, bytes.fromhex("2068454a"), False),
        (0x080A25D4, CAVE+4, branch(0x080A25D4, 0x080A2620), False),
        (0x080A25D8, CAVE+8, branch(0x080A25D8, 0x080A2624), False),
        (0x0804F638, CAVE+12, branch(0x0804F638, 0x08040C98, True), True),
        (0x080A06AE, CAVE+16, branch(0x080A06AE, 0x08048400), False),
        (0x080A06B2, CAVE+20, branch(0x080A06B2, 0x08048508), False),
        (0x080327C8, CAVE+24, branch(0x080327C8, 0x0804CE5C, True), True),
        (0x080331E0, CAVE+28, branch(0x080331E0, 0x0804E5A4, True), True),
        (0x0804E68C, CAVE+32, bytes.fromhex("a08a381a"), False),
        (0x0805A428, CAVE+36, branch(0x0805A428, 0x080331B0), False),
        (0x0809D576, CAVE+40, bytes.fromhex("40420028"), False),
        (0x0809D628, CAVE+44, branch(0x0809D628, 0x0804F844, True), True),
    )
    for address, target, expected, link in patches:
        at = address-BASE
        assert image[at:at+4] == expected, hex(address)
        image[at:at+4] = branch(address, target, link)
    assert image[0xA0000:] == data[0xA0000:]
    image[0xE1000:0xE1010] = md5(image[:0xE1000]).digest()
    return bytes(image)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    cli = parser.parse_args()
    name = "iT32_V1.18.bin"
    with ZipFile(cli.baseline) as archive:
        data = patch(archive.read(name))
    digest = sha256(data).hexdigest()
    if cli.output.suffix == ".bin":
        with cli.output.open("xb") as out:
            out.write(data)
    else:
        with ZipFile(cli.output, "x", ZIP_DEFLATED) as out:
            out.writestr(name, data)
            out.writestr("SHA256SUMS.txt", f"{digest}  {name}\n")
            out.writestr("README.md", README)
            out.write(Path(__file__), "build_ring.py")
    print(digest)


if __name__ == "__main__":
    main()
