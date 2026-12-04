from hashlib import sha256
from pathlib import Path
import json
import re

import firmware_work as stock
from ad200_duration_display import mark_ad_estimated_duration
from it32_r3_platform import power_table
from v100_group_touch import add_group_touch, add_sender_confirmation
from v100_sender_e import add_sender_rows
from v100_receiver_f import add_receiver_f


class VerifiedImage(stock.Image):
    """Resolve external Thumb branches after assembler layout is final."""

    def assemble(self, at, source):
        fixups = []

        def marker(match):
            tag = bytes((0x5a, 0xa6, len(fixups), 0xce))
            fixups.append((tag, match.group(1), int(match.group(2), 16)))
            return ".byte " + ",".join(hex(value) for value in tag)

        substituted = re.sub(r"(?m)^\s*(bl|b\.w)\s+(0x[\da-f]+)\s*$", marker, source)
        data = bytearray(super().assemble(at, substituted))
        for tag, opcode, target in fixups:
            assert data.count(tag) == 1
            offset = data.index(tag)
            branch = super().assemble(at + offset, f"{opcode} {target:#x}")
            instruction = next(stock.DIS.disasm(branch, self.base + at + offset))
            assert len(branch) == 4 and int(instruction.op_str[1:], 16) == target
            data[offset:offset + 4] = branch
        return bytes(data)


V100_VERSIONS = {"C": "1.11", "N": "1.05", "S": "1.06", "F": "1.03", "O": "1.04"}

# File offsets for the audited official versions, grouped by corresponding
# routines. Some builds inline or move their timing and settings routines.
V100_WIRELESS_SETTINGS = {
    "C": (0x7796, 0x77a4, 0x77ae, 0x77be, 0xc8be, 0xc8c2, 0xc8cc),
    "N": (0x7690, 0x769e, 0x76a8, 0x76b6, 0xcaf2, 0xcaf6, 0xcb00),
    "S": (0x82a2, 0x82b0, 0x82ba, 0x82ca, 0xd412, 0xd416, 0xd420),
    "F": (0x82ae, 0x82bc, 0x82c6, 0x82d6, 0xd688, 0xd68e, 0xd69a),
    "O": (0x7830, 0x783e, 0x7848, 0x7858, 0xcbf2, 0xcbf6, 0xcc00),
}
V100_TIMING = {
    # First stock table, its three sets of literal references, and three
    # reverse indices in each of the local and sender timing routines.
    "C": (0x4a61a, (0x6fe8, 0x7014, 0x1088), (0x6f64, 0x129c), (0x5ef0, 0x22b78),
          (0x6f3c, 0x6fca, 0x6ff6, 0xf7e, 0x1062, 0x120e), 0x5dca, 0x2287a),
    "N": (0x49b14, (0x6db0, 0x6ddc, 0xad60), (0x6d2c, 0xaf4c), (0x5e98, 0x223a8),
          (0x6d04, 0x6d92, 0x6dbe, 0xac28, 0xad4a, 0xaeb0), 0x5d72, 0x220aa),
    "S": (0x4a598, (0x783c, 0x7868, 0x10608), (0x77b8, 0x10828), (0x696c, 0x22d44),
          (0x7790, 0x781e, 0x784a, 0x10476, 0x105e0, 0x1079c), 0x6846, 0x22a46),
    "F": (0x4a5fe, (0x7994, 0x79c0, 0x68b4), (0x7910, 0x6b78), (0x651c, 0x22cdc),
          (0x78e8, 0x7976, 0x79a2, 0x6686, 0x688e, 0x6ad6), 0x63f6, 0x229de),
    "O": (0x498ba, (0x6f28, 0x6f54, 0xb11c), (0x6ea4, 0xb3ac), (0x5fd0, 0x221e0),
          (0x6e7c, 0x6f0a, 0x6f36, 0xaf32, 0xb0f6, 0xb30e), 0x5eaa, 0x21ee2),
}
# Offset from V100N for the named, disassembled UI/packet routines.
V100_UI_SHIFTS = {
    # Body, sender, RX, body slider, group slider, RX slider, serializer,
    # setting, rotary, menu, RX command, power bar, body format state (RAM).
    "C": (0x1c, 0x74, 0x114, -0x304, -0x318, 0xb5c, -0x2fe, 0x8c0, 0x8f2, 0x8f0, 0x7d4, 0x798, 0x20000816),
    "N": (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x200007da),
    "S": (0xb94, 0xbe8, 0xc70, 0x80c, 0x80c, 0xe00, 0x80c, 0xb44, 0xb44, 0xb48, 0x920, 0x978, 0x2000081a),
    "F": (0xe2c, 0xe58, 0xef8, 0xc20, 0xc0c, 0xcf4, 0xc0c, 0x9b4, 0x9b4, 0x9a8, 0x8b0, 0x8d8, 0x200007ca),
    "O": (-0xb0, -0xac, -0x6c, 0x124, 0x110, 0x1a0, 0x110, -0xd8, -0xd8, -0xe4, -0x24c, -0x254, 0x20000816),
}


def install_v100_step(img, entry, tail):
    source = f"""
        cmp r1, #80
        blo original
        cmp r1, #255
        beq original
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
        cbz r0, brighter_linear
        adds r1, r1, r2
        cmp r1, #100
        it hi
        movhi r1, #100
        b finish
    brighter_linear:
        subs r1, r1, r2
        b finish
    third:
        push {{r2,r3}}
        adr r3, grid
        cbz r0, brighter
        movs r2, #0
    dark:
        ldrb r0, [r3,r2]
        cmp r0, r1
        bhi choose
        adds r2, #1
        cmp r2, #8
        blo dark
        b restore
    brighter:
        movs r2, #7
    bright:
        ldrb r0, [r3,r2]
        cmp r0, r1
        blo choose
        subs r2, #1
        bpl bright
        b restore
    choose:
        mov r1, r0
    restore:
        pop {{r2,r3}}
    finish:
        b.w {img.addr(tail)}
    original:
        cmp r0, #0
        bne original_darker
        b.w {img.addr(entry + 0x14)}
    original_darker:
        cmp r1, #255
        b.w {img.addr(entry + 4)}
    .align 2
    grid:
        .byte 77,80,83,87,90,93,97,100
    """
    img.jump(entry,img.inject(source,"Extended manual adjustment keeps caller registers"),"Manual power step")


def build_v100(model="V100N"):
    mount = model[-1]
    image = VerifiedImage(model)
    body, sender, rx, body_slider, group_slider, rx_slider, serializer, setting, rotary, menu, command, bar, state = V100_UI_SHIFTS[mount]

    def limits(old, new, shift, offsets, description):
        image.imm(old, new, [offset + shift for offset in offsets], description)

    *limits_at, saved_group = V100_WIRELESS_SETTINGS[mount]
    image.imm(80, 100, limits_at, "Manual wireless limits and saved settings")
    image.imm(61, 81, [saved_group], "Persistent manual group power range")
    limits(80, 100, body, (0x9698, 0x969e, 0x96a8), "Body readout limits")
    limits(80, 100, sender, (0x9e3e, 0x9e42), "Sender readout limits")
    limits(80, 100, rx, (0xa99c, 0xa9a4), "Receiver readout limits")
    limits(80, 100, serializer, (0xf51e, 0xf52a, 0xf534, 0xf540), "Group power serializer limits")
    limits(80, 100, setting, (0x14b8e, 0x14cc6), "Stored manual power limits")
    limits(80, 100, menu, (0x16448, 0x1644c), "Menu manual power limits")
    limits(80, 100, command, (0x39e9c, 0x39ea4, 0x39eae, 0x39ebe), "Radio command power limits")

    limits(80, 100, body_slider, (0xe628, 0xe692, 0xe69a, 0xe6c0, 0xe6c4, 0xe6c6), "Body slider bounds")
    limits(80, 100, group_slider, (0xedec, 0xee98, 0xee9c, 0xeeae, 0xeeb2, 0xeeb4, 0xef8a), "Sender slider bounds")
    limits(80, 100, rx_slider, (0x11f08, 0x11fb4, 0x11fb8, 0x11fca, 0x11fce, 0x11fd0, 0x120a6), "Receiver slider bounds")
    limits(81, 101, body_slider, (0xe7aa,), "Body slider's inclusive step count")
    limits(81, 101, group_slider, (0xee8a,), "Sender slider's inclusive step count")
    limits(81, 101, rx_slider, (0x11fa6,), "Receiver slider's inclusive step count")

    table, normal, packed, fixed, direct, local_fixed, radio_fixed = V100_TIMING[mount]
    power_table(image, image.base + table, 81, normal)
    power_table(image, image.base + table + 0x16c, 81, packed, packed=True)
    power_table(image, image.base + table + 0x2d8, 81, fixed, fixed_prefix=True)
    image.imm(80, 100, (local_fixed, *direct, radio_fixed), "Index expanded flash timing tables")
    install_v100_step(image, 0x14e48 + rotary, 0x14fba + rotary)

    limits(81, 101, bar, (0x3f332, 0x3f40e, 0x3f56e), "Power bar range")
    limits(80, 100, bar, (0x3f260, 0x3f342, 0x3f370, 0x3f378, 0x3f41e, 0x3f44c,
                           0x3f454, 0x3f57a, 0x3f5cc, 0x3f5d6), "Power bar and slider complement")
    limits(24, 30, bar, (0x3f266, 0x3f35e, 0x3f366, 0x3f43a, 0x3f442, 0x3f598, 0x3f5a2), "Third-EV power bar range")
    limits(24, 30, body_slider, (0xe63c, 0xe640, 0xe67e, 0xe686, 0xe766, 0xe76a, 0xe76c), "Third-EV body slider range")
    limits(24, 30, group_slider, (0xedfc, 0xee00, 0xee34, 0xee38, 0xee4a, 0xee4e, 0xee50), "Third-EV sender slider range")
    limits(24, 30, rx_slider, (0x11f18, 0x11f1c, 0x11f50, 0x11f54, 0x11f66, 0x11f6a, 0x11f6c), "Third-EV receiver slider range")
    wide = image.inject(f"""
        cmp r0, #90
        bhi lower
        rsb.w r0, r0, #90
        b.w {image.addr(0x96d8 + body)}
    lower:
        ldr r2, ={state:#x}
        rsb.w r1, r0, #100
        strb r1, [r2,#6]
        mov.w r0, #1024
        strh r0, [r2,#0xa]
        b.w {image.addr(0x9772 + body)}
    ""","Show denominator 1024 in the body and master renderer")
    image.jump(0x96d4 + body, wide, "Extend body and sender readout")
    wide = image.inject(f"""
        cmp r0, #90
        bhi lower
        rsb.w r0,r0,#90
        b.w {image.addr(0xa9c0 + rx)}
    lower:
        mov.w r0,#1024
        strh r0,[r1,#0xc]
        b.w {image.addr(0xaa54 + rx)}
    ""","Show denominator 1024 in receiver mode")
    image.jump(0xa9bc + rx, wide, "Extend receiver readout")
    confirm_sender_row = add_sender_confirmation(image, mount)
    add_sender_rows(image, mount, 0x14e48 + rotary, confirm_sender_row)
    add_group_touch(image, mount, confirm_sender_row)
    add_receiver_f(image, mount)
    return image


class ADImage(VerifiedImage):
    def inject(self, source, desc):
        if desc == "Display 1/1024 on secondary manual screen":
            source = source.replace("strh r1, [r0, #10]", "strh r1, [r0, #10]\n        movs r3, #10")
        return super().inject(source,desc)


def fit_ad_manual_fraction(image):
    # The M renderer positions each part of the fraction in its own label.
    # Use the Multi screen's horizontal offset for the four-digit fraction
    # and place the optional fine step just below its right edge.
    only_extended_fraction = """
        ldrb ip, [r4]
        cmp ip, #90
        bls stock_layout
        cmp ip, #100
        bhi stock_layout
        ldr ip, =0x200009ba
        ldrb ip, [ip]
        cmp ip, #0
        bne stock_layout
    """
    layouts = (
        (0x89dc, 0x0802f66a, "movs r2, #14",
         "Place the four-digit fraction inside the display"),
        (0x8a12, 0x0802f686, """
            movs r2, #15
            movs r3, #0
            movs ip, #2
            str ip, [sp]
        """, "Place the four-digit fraction's fine step below it"),
    )
    for call, align, layout, description in layouts:
        instruction = image.instruction(call)
        assert instruction.mnemonic == "bl" and int(instruction.op_str[1:], 16) == align
        entry = image.inject(f"""
            {only_extended_fraction}
            {layout}
        stock_layout:
            b.w {align:#x}
        """, description)
        image.change(call, image.assemble(call, f"bl {image.addr(entry)}"), description)


def build_ad():
    stock.Image = ADImage
    image = stock.build_ad()
    image.imm(80,100,[0x87e2,0x8810,0x88f6,0x88fe,0x9776,0x977e],
              "Allow the expanded manual range on all normal head profiles")
    fit_ad_manual_fraction(image)
    mark_ad_estimated_duration(image)
    return image


if __name__=="__main__":
    for tag,builder in (("V100N",build_v100),("AD200",build_ad)):
        image=builder()
        if len(image.data)%4:
            image.data.extend(b"\xff"*(-len(image.data)%4))
        assert image.data[:0x260]==image.original[:0x260]
        root=Path(__file__).resolve().parent
        (root/f"{tag}-r3.candidate.bin").write_bytes(image.data)
        (root/f"{tag}-r3.patches.json").write_text(json.dumps(image.changes,indent=2),encoding="utf-8")
        print(tag,len(image.data),sha256(image.data).hexdigest())
