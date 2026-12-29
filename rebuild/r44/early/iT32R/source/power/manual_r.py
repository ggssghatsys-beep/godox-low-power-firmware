"""iT32R V1.02 normal manual power. No iT32 data or code copied into the image."""
from hashlib import sha256, md5
from pathlib import Path
import argparse, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'upstream/iT32/source'))
from firmware_work import Image
from build_ring import assemble

BASE = 0x0800c000
SHA = '42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13'
TABLE = 0x5664a
REFS = [0x1e18,0xb724,0xcde0,0xce20,0x12b98,0x1567c,0x15fd8,0x1ba34]
PACKED = [0x1fc6,0xb94e,0xcd20,0x12d4c,0x157ce,0x161d6,0x1bc9e]
NORMAL = [0x1cd8,0x1de4,0xb4be,0xb6f8,0xcdae,0xcdee,0x129ba,0x12b6e,
          0x15548,0x15662,0x15dbe,0x15fae,0x1b7ac,0x1ba0e]
STRIDES = [(0x1cc2,0x1cc6,'r0','r4'),(0xb4b8,0xb4c2,'r2','sl'),
           (0xcdba,0xcdbe,'r0','r2'),(0xcdfa,0xcdfe,'r0','r2'),
           (0x129b4,0x129be,'r2','sl'),(0x15532,0x15538,'r0','ip'),
           (0x15db8,0x15dc2,'r2','sl'),(0x1b7a6,0x1b7b0,'r1','sl')]
LIMITS = [
 0x89ec,0x89f0,0x8a06,0x8a0a,0x11966,0x1196a,0x1197a,0x11998,0x1199c,
 0x13da6,0x13e08,0x13e1c,0x13e7e,0x14048,0x14050,0x15294,0x1529c,
 0x17b62,0x17b66,0x17f16,0x17f1a,0x19890,0x198a0,0x1999c,0x199a4,
 0x199ca,0x199da,0x199dc,0x19ab4,0x1a4fc,0x1a5b4,0x1a5b8,0x1a5ce,
 0x1a5d2,0x1a5d4,0x1adc8,0x1add0,
 0x1ae84,0x1eb90,0x1ec48,0x1ec4c,0x1ec62,0x1ec66,0x1ec68,
 0x22674,0x2267c,0x22696,0x23a32,0x23a36,0x4d24a,0x4d38c,
 0x4d3c0,0x4d3c8,0x4d506,0x4d532,0x4d53a,0x4d6ea,0x4d786,0x4d78e,0x4d792]
THIRDS = [0x198b2,0x198b6,0x198f6,0x198fe,0x19a7a,0x19a7e,0x19a80,
 0x1a50c,0x1a510,0x1a550,0x1a554,0x1a566,0x1a56a,0x1a56c,
 0x1eba0,0x1eba4,0x1ebe4,0x1ebe8,0x1ebfa,0x1ebfe,0x1ec00,
 0x4d24e,0x4d3aa,0x4d3b2,0x4d524,0x4d52c,0x4d708,0x4d710,0x4d714]
COUNTS = [0x1a5a0,0x1ec34,0x4d37e,0x4d4f8,0x4d6d8]

class RImage(Image):
    def __init__(self, stock):
        self.model, self.base, self.free = 'iT32R', BASE, 0x90000
        self.original, self.data, self.changes = stock, bytearray(stock), []

def install(img):
    if not __debug__ or img.base != BASE or sha256(img.original).hexdigest()!=SHA:
        raise ValueError('Requires iT32R stock V1.02 and assertions enabled')
    def hook(at, code, label):
        assert img.data[at:at+4]==img.original[at:at+4]
        payload=assemble(BASE+img.free, code)
        img.jump(at, img.reserve(payload,label), label)
    # Re-derive the prefix from each R row's own lowest measured decade.
    data=bytearray()
    for row in range(2):
        vals=struct.unpack_from('<81H',img.original,TABLE+162*row)
        prefix=[round(vals[0]*(vals[0]/vals[10])**(n/10)) for n in range(20,0,-1)]
        assert min(prefix)>0 and sorted(prefix)==prefix and max(prefix)<=vals[0]
        data.extend(struct.pack('<101H22x',*prefix,*vals))
    table=img.reserve(data,'R normal M rows, 101 populated entries per 112')
    for at in REFS:
        assert struct.unpack_from('<I',img.data,at)[0]==BASE+TABLE
        img.ptr(at,table,'R normal M table')
    for i,j,r,t in STRIDES:
        assert img.instruction(i).op_str==f'{t}, {r}, {r}, lsl #4'
        assert img.instruction(j).op_str==f'{r}, {t}, {r}, lsl #6'
        for at,op in [(i,f'rsb {t}, {r}, {r}, lsl #3'),(j,f'lsl.w {r}, {t}, #4')]:
            code=img.assemble(at,op)
            assert len(code)==4
            img.change(at,code,'R normal M row stride 112')
    img.imm(80,100,NORMAL,'R normal M reverse index')
    # Preserve the packed table and both fields. Non-flag-setting clamp avoids
    # unsigned byte wrap on extended values entering this separate path.
    for at in PACKED + [0xaf00,0x30448]:
        assert img.instruction(at).op_str=='r0, r0, #0x50'
        hook(at,f"""
          rsb.w r0, r0, #80
          bic.w r0, r0, r0, asr #31
          b.w @{BASE+at+4:#x}
        """,'Bound packed or auxiliary index to factory range')
    # Only M uses 100. r7 is initialized to 70 before the M/strobe split.
    # Keep r4=3, r6=7 for the native thirds conversion.
    for at in (0x1a4ea,0x1eb7e):
        code=img.assemble(at,"""
            ldrb r7,[r3,r1]
            cmp r7,#255
            itt eq
            moveq r7,#100
            strbeq r7,[r3,r1]
            nop
        """)
        assert len(code)==12
        img.change(at,code,'M-only slider empty slot floor')
    img.imm(70,100,LIMITS,'M input, restore, validation and display')
    img.imm(71,101,COUNTS,'M inclusive slider length')
    img.imm(21,30,THIRDS,'M third-stop slider')
    assert struct.unpack_from('<I',img.data,0x14320)[0]==0x20000e24
    hook(0x14094,"""
        cmp r0, #90
        bhi deep
        rsb.w r0,r0,#90
        b.w @0x8020098
    deep:
        ldr r2, =0x20000e24
        rsb.w r1,r0,#100
        mov.w r0,#1024
        strb r1,[r2,#4]
        strh r0,[r2,#0x16]
        b.w @0x8020150
    """,'R body and sender denominator')
    hook(0x152d2,"""
        cmp r0,#90
        bhi deep
        rsb.w r0,r0,#90
        b.w @0x80212d6
    deep:
        mov.w r0,#1024
        strh r0,[r1,#0x18]
        b.w @0x802136a
    """,'R receiver denominator')
    hook(0x224e4,"""
        cmp r1,#70
        blo native
        cmp r1,#255
        beq empty
        cmp r1,#100
        it hi
        movhi r1,#100
        cmp r2,#3
        beq third
        cmp r2,#1
        beq linear
        cmp r2,#10
        bne done
    linear:
        cbz r0,up
        adds r1,r1,r2
        cmp r1,#100
        it hi
        movhi r1,#100
        b done
    up:
        subs r1,r1,r2
        b done
    third:
        push {r2,r3}
        adr r3,grid
        cbz r0,brighter
        movs r2,#0
    next:
        ldrb r0,[r3,r2]
        cmp r0,r1
        bhi found
        adds r2,#1
        cmp r2,#11
        blo next
        b restore
    brighter:
        movs r2,#10
    prev:
        ldrb r0,[r3,r2]
        cmp r0,r1
        blo found
        subs r2,#1
        bpl prev
        b restore
    found:
        mov r1,r0
    restore:
        pop {r2,r3}
    done:
        b.w @0x802e656
    empty:
        cmp r0,#0
        it eq
        moveq r1,#100
        b done
    native:
        cmp r0,#0
        bne darker
        b.w @0x802e4f8
    darker:
        cmp r1,#255
        b.w @0x802e4e8
        .align 2
    grid:
        .byte 67,70,73,77,80,83,87,90,93,97,100
    """,'R manual step, preserve r2/r3 and native mode caps')
    return table

def build(stock):
    img=RImage(stock)
    install(img)
    img.change(0xe1000,md5(img.data[:0xe1000]).digest(),'G3 MD5')
    return img

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    image=build((ROOT/'stock/iT32R_V1.02.bin').read_bytes())
    print(len(image.changes), hex(image.free),sha256(image.data).hexdigest())
    if args.output:
        with args.output.open('xb') as f:
            f.write(image.data)
