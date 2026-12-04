from hashlib import sha256
from pathlib import Path
import json
import re

import firmware_work as stock
from it32_r3_platform import power_table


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


class V100Image(VerifiedImage):
    def imm(self, old, new, offsets, desc):
        extended = {90: 100, 91: 101, 71: 81}
        return super().imm(old, extended.get(new, new), offsets, desc)


def install_v100_step(img, entry, tail, stock_max):
    assert (entry,tail,stock_max) == (0x14e48,0x14fba,80)
    source = """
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
        push {r2,r3}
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
        pop {r2,r3}
    finish:
        b.w 0x801cfba
    original:
        cmp r0, #0
        bne original_darker
        b.w 0x801ce5c
    original_darker:
        cmp r1, #255
        b.w 0x801ce4c
    .align 2
    grid:
        .byte 77,80,83,87,90,93,97,100
    """
    img.jump(entry,img.inject(source,"Extended manual adjustment keeps caller registers"),"Manual power step")


def build_v100():
    stock.Image = V100Image
    stock.lower_table = power_table
    stock.new_power_step = install_v100_step
    image=stock.build_v100()
    VerifiedImage.imm(image,81,101,[0x3f332,0x3f40e,0x3f56e],"Power bar range")
    VerifiedImage.imm(image,80,100,[0x3f260,0x3f342,0x3f370,0x3f378,0x3f41e,0x3f44c,
                                   0x3f454,0x3f57a,0x3f5cc,0x3f5d6],"Power bar and slider complement")
    VerifiedImage.imm(image,24,30,[0x3f266,0x3f35e,0x3f366,0x3f43a,0x3f442,0x3f598,
                                   0x3f5a2,0x0e63c,0x0e640,0x0e67e,0x0e686,0x0e766,0x0e76a,
                                   0x0e76c,0x0edfc,0x0ee00,0x0ee34,0x0ee38,0x0ee4a,0x0ee4e,
                                   0x0ee50,0x11f18,0x11f1c,0x11f50,0x11f54,0x11f66,0x11f6a,
                                   0x11f6c],"Third-EV slider range")
    wide = image.inject("""
        cmp r0, #90
        bhi lower
        rsb.w r0, r0, #90
        b.w 0x80116d8
    lower:
        ldr r2, =0x200007da
        rsb.w r1, r0, #100
        strb r1, [r2,#6]
        mov.w r0, #1024
        strh r0, [r2,#0xa]
        b.w 0x8011772
    ""","Show denominator 1024 in the body and master renderer")
    image.jump(0x096d4,wide,"Extend body and master readout")
    wide = image.inject("""
        cmp r0, #90
        bhi lower
        rsb.w r0,r0,#90
        b.w 0x80129c0
    lower:
        mov.w r0,#1024
        strh r0,[r1,#0xc]
        b.w 0x8012a54
    ""","Show denominator 1024 in receiver mode")
    image.jump(0x0a9bc,wide,"Extend receiver readout")
    return image


class ADImage(VerifiedImage):
    def inject(self, source, desc):
        if desc == "Display 1/1024 on secondary manual screen":
            source = source.replace("strh r1, [r0, #10]", "strh r1, [r0, #10]\n        movs r3, #10")
        return super().inject(source,desc)


def build_ad():
    stock.Image = ADImage
    image = stock.build_ad()
    image.imm(80,100,[0x87e2,0x8810,0x88f6,0x88fe,0x9776,0x977e],
              "Allow the expanded manual range on all normal head profiles")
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
