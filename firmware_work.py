from pathlib import Path
import hashlib
import json
import struct

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB

ROOT = Path(__file__).resolve().parent
SPECS = {
    "AD200": (0x0800C000, 0x5E8B0, "30783860ede87b4bd30678cf820a8f2f6e0d8bc505344d42de1d3561c69f400b"),
    "V100N": (0x08008000, 0xF6000, "f0c033412ac92a062c59f664fb933203c93386da3c80f405988ff4d421ee7b00"),
    "iT32": (0x0800C000, 0xE0800, "34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2"),
}
DIS = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
ASM = Ks(KS_ARCH_ARM, KS_MODE_THUMB)


class Image:
    def __init__(self, model):
        self.model = model
        self.base, self.free, expected = SPECS[model]
        self.original = (ROOT / (model + ".bin")).read_bytes()
        assert hashlib.sha256(self.original).hexdigest() == expected
        self.data = bytearray(self.original)
        self.changes = []

    def change(self, at, data, desc):
        old = self.data[at:at+len(data)]
        assert old != data, (self.model, hex(at), desc)
        self.data[at:at+len(data)] = data
        self.changes.append([hex(at), old.hex(), bytes(data).hex(), desc])

    def instruction(self, at):
        return next(DIS.disasm(self.data[at:at+4], self.base + at, 1))

    def imm(self, old, new, offsets, desc):
        for at in offsets:
            i = self.instruction(at)
            assert "#" + hex(old) in i.op_str, (self.model,hex(at),i.mnemonic,i.op_str,old)
            b = bytearray(i.bytes)
            k = 0 if i.size == 2 else 2
            assert b[k] == old, (self.model,hex(at),b.hex(),old)
            b[k] = new
            j = next(DIS.disasm(b, self.base + at, 1))
            assert j.mnemonic == i.mnemonic and j.op_str == i.op_str.replace("#" + hex(old), "#" + hex(new)), (i.op_str,j.op_str)
            self.change(at,b,desc)

    def assemble(self, at, source):
        return bytes(ASM.asm(source, self.base + at)[0])

    def reserve(self, payload, desc):
        at = self.free
        if self.model == "AD200":
            assert at >= len(self.original)
            self.data.extend(b"\xff" * (at+len(payload)-len(self.data)))
        else:
            upper = 0xE1000 if self.model=="iT32" else len(self.original)
            assert at+len(payload) <= upper
        assert self.data[at:at+len(payload)] == b"\xff"*len(payload)
        self.change(at,payload,desc)
        self.free = (at+len(payload)+3)&~3
        return at

    def inject(self, source, desc):
        return self.reserve(self.assemble(self.free,source),desc)

    def jump(self, at, dest, desc):
        code = self.assemble(at,f"b.w {self.base+dest}")
        assert len(code)==4
        i = next(DIS.disasm(code,self.base+at,1))
        assert int(i.op_str[1:],16)==self.base+dest
        self.change(at,code,desc)

    def addr(self, offset):
        return hex(self.base + offset)

    def ptr(self, offset, new, desc):
        self.change(offset,struct.pack("<I",self.base+new),desc)

    def save(self):
        if self.model=="iT32":
            assert self.data[0xE1020:] == bytes.fromhex("aa55669977882233")
            assert self.original[0xE1000:0xE1010] == hashlib.md5(self.original[:0xE1000]).digest()
            self.change(0xE1000,hashlib.md5(self.data[:0xE1000]).digest(),"G3 trailer MD5")
        if len(self.data)%4:
            self.data.extend(b"\xff"*(-len(self.data)%4))
        assert self.data[:0x260] == self.original[:0x260]
        (ROOT/(self.model + "-candidate.bin")).write_bytes(self.data)
        (ROOT/(self.model + "-patches.json")).write_text(json.dumps(self.changes,indent=2),encoding="utf-8")
        print(self.model, len(self.changes), len(self.data), hashlib.sha256(self.data).hexdigest())








def build_v100():
    img=Image("V100N")
    img.imm(80,90,[
        0x7690,0x769E,0x76A8,0x76B6,0x9698,0x969E,0x96A8,
        0x9E3E,0x9E42,0xA99C,0xA9A4,0xCAF2,0xCAF6,
        0xF51E,0xF52A,0xF534,0xF540,0x14B8E,0x14CC6,0x16448,0x1644C,
        0x39E9C,0x39EA4,0x39EAE,0x39EBE,
    ],"Manual UI/settings and wireless power ceiling")
    img.imm(61,71,[0xCB00],"Persistent manual group power range")
    img.imm(80,90,[0xEE98,0xEE9C,0xEEAE,0xEEB2,0xEEB4,0x11FB4,0x11FB8,0x11FCA,0x11FCE,0x11FD0],"Manual slider's power range")
    img.imm(81,91,[0x11FA6],"Manual slider range origin")
    img.imm(80,90,[0xE628,0xE692,0xE69A,0xE6C0,0xE6C4,0xE6C6,0xEDEC,0xEF8A,0x11F08,0x120A6],"Slider and rotary manual power endpoints")
    img.imm(81,91,[0xE7AA,0xEE8A],"Slider's inclusive step count")
    lower_table(img,0x08051B14,81,[0x6DB0,0x6DDC,0xAD60])
    lower_table(img,0x08051C80,81,[0x6D2C,0xAF4C],packed=True)
    lower_table(img,0x08051DEC,81,[0x5E98,0x223A8],fixed_prefix=True)
    img.imm(80,90,[0x5D72,0x6D04,0x6D92,0x6DBE,0xAC28,0xAD4A,0xAEB0,0x220AA],"Index extended V100N flash timing tables")
    new_power_step(img,0x14E48,0x14FBA,80)
    return img





def build_it32():
    img=Image("iT32")
    img.imm(70,90,[
        0x14028,0x14030,0x1ADC4,0x1ADCC,0x1ADD6,0x1ADE2,
        0x17B4E,0x17B52,0x17B66,0x22694,0x2269C,0x226B6,
        0x8A80,0x8A84,0x8A9A,0x8A9E,0x119D2,0x119D6,0x119E6,
        0x11A04,0x11A08,0x23AC2,0x23AC6,
    ],"Manual UI/settings and wireless power ceiling")
    img.imm(51,71,[0x17B62],"Persistent strobe-group power range")
    img.imm(70,90,[0x18D70,0x18D82,0x1988C,0x1989C,0x19998,0x199A0,0x199C6,0x199D6,0x199D8,0x19AB0,0x1A4F8,0x1A5B0,0x1A5B4,0x1A5CA,0x1A5CE,0x1A5D0,0x1A7CE,0x1AE80,0x1AEBA,0x1EBA4,0x1EC5C,0x1EC60,0x1EC76,0x1EC7A,0x1EC7C,0x1EE7A],"iT32 manual power controls")
    img.imm(71,91,[0x1A59C,0x1EC48],"iT32 inclusive slider length")
    lower_table(img,0x080628C0,81,[0x1E18,0xB86C,0xCE40,0xCE80,0x12B64,0x155F0,0x15F4C,0x1BA70],rows=2,stride=96)
    lower_table(img,0x08062B98,81,[0x2058,0xBB34,0xCDA8,0x12DAC,0x157DC,0x161E8,0x1BD7C],packed=True)
    for first,second,s,d,t in [
        (0x1CC2,0x1CC6,"r0","r0","r4"),(0xB600,0xB60A,"r2","r2","sl"),
        (0xCE1A,0xCE1E,"r0","r0","r2"),(0xCE5A,0xCE5E,"r0","r0","r2"),
        (0x12980,0x1298A,"r2","r2","sl"), (0x154A6,0x154AC,"r0","r0","ip"),
        (0x15D2C,0x15D36,"r2","r2","sl"), (0x1B7B6,0x1B7C0,"r2","r2","sl"),
    ]:
        change_stride(img,s,d,t,first,second)
    img.imm(80,90,[
        0x1CD8,0x1DE4,0x1FBC,0xB606,0xB840,0xBA96,
        0xCD80,0xCE0E,0xCE4E,0x12986,0x12B3A,0x12D18,
        0x154BC,0x155D6,0x15742,0x15D32,0x15F22,0x1614A,
        0x1B7BC,0x1BA48,0x1BCDE,
    ],"Index extended iT32 flash timing tables")
    new_power_step(img,0x22504,0x22676,70)
    install_nikon_d_group(img)
    return img


def ad_tables(img):
    src = [0x342DE,0x35562,0x356CE,0x345B6,0x34722,0x3488E,0x349FA]
    shapes = [(2,4),(2,2),(2,1),(4,1),(4,1),(4,1),(4,1)]
    offsets = [
        [0x3F38,0x4064,0x40D4], [0x3F3C], [0x3F40],
        [0x3780,0x3F44,0x4068], [0x378C,0x3F48,0x406C], [0x3794,0x3F4C,0x4070], [0x3798,0x3F50,0x4074],
    ]
    for first,(size,tables),refs in zip(src,shapes,offsets):
        replacement=bytearray()
        for k in range(tables):
            at=first+91*size*k
            existing=img.original[at:at+91*size]
            entries=[struct.unpack_from("<"+"H"*(size//2),existing,i) for i in range(0,len(existing),size)]
            near,above=entries[0],entries[10]
            for deci_ev in range(10,0,-1):
                # Continue the measured stock table's local slope, in log-duration space.
                values=tuple(max(1,min(65535,round(a*(a/b)**(deci_ev/10)))) if a and b else a for a,b in zip(near,above))
                replacement.extend(struct.pack("<"+"H"*len(values),*values))
            replacement.extend(existing)
        new_at=img.reserve(replacement,"Extend AD flash-duration table by one stop")
        for ref in refs:
            assert struct.unpack_from("<I",img.original,ref)[0] == img.base+first
            img.ptr(ref,new_at,"Point to extended AD flash-duration table")
    img.imm(90,100,[0x34FC,0x3E5A,0x3E7C,0x3FCA,0x3FF4,0x407E,0x4092],"Index expanded AD timing tables")
    for old,new,off in [
        (0xB6,0xCA,[0x3EE6,0x3F18,0x4034,0x40AC]),
        (0x16C,0x194,[0x3EFC,0x403E,0x40BA]),
        (0x222,0x25E,[0x3F02,0x4044,0x40C0]),
    ]:
        for at in off:
            i=img.instruction(at)
            assert f"#{old:#x}" in i.op_str
            data=img.assemble(at,i.mnemonic+" "+i.op_str.replace(f"#{old:#x}",f"#{new:#x}"))
            assert len(data)==i.size
            img.change(at,data,"Extended table stride")


def build_ad():
    img=Image("AD200")
    img.imm(90,100,[
        0x199A,0x1C32,0x2BBA,0x2BD2,0x623A,0x623E,0x684C,0x6B28,
        0x6BE6,0x87E4,0x8804,0x8904,0x9786,0x978E,
        0xAC02,0xAC0C,0xAC18,0xAC22,0xAC2E,0xAC34,
        0xB7CE,0xB7D2,0xBC8C,0xBC96,0xBCA2,0xBCAC,0xBCB8,0xBCBE,
        0x2A280,0x2A288,
    ],"Manual controls and wireless power ceiling")
    ad_tables(img)
    img.jump(0x8914,img.inject(f"""
        ldrb r3, [r4]
        mov.w ip, #10
        cmp r3, #90
        bhi wider
        b.w {img.addr(0x891A)}
    wider:
        ldr r1, =0x20000554
        rsb.w r2, r3, #100
        strb r2, [r1, #1]
        mov.w r2, #1024
        strh r2, [r1, #8]
        b.w {img.addr(0x8952)}
    ""","Display 1/1024 with existing fraction formatter"),"Extend AD manual display")
    img.jump(0x979C,img.inject(f"""
        uxtb r2, r0
        cmp r2, #90
        bhi wider
        rsb.w r0, r2, #90
        b.w {img.addr(0x97A2)}
    wider:
        ldr r0, =0x20000554
        mov.w r1, #1024
        strh r1, [r0, #10]
        b.w {img.addr(0x97CC)}
    ""","Display 1/1024 on secondary manual screen"),"Extend AD secondary display")
    return img

# The version-specific builders provide these routines before applying presets.
new_power_step = lower_table = change_stride = install_nikon_d_group = None
