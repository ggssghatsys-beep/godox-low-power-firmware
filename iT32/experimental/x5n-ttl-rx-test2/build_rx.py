from pathlib import Path
import hashlib,sys
from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
PIN='09cb7487d25f4d5f73cd3a72d78a2cac4f5ecd340586437c3a0d3c7ad52277b2'
BASE=0x0800c000
CAVE=0x08095e84
SITE=0x08096928
# r0 group, r1 key, r2 value, r3 current group, r4 points at role.
# Auto RX only, after the native group filter. Save no new state outside
# the existing header byte. Never change the Nikon receiver brand.
ASM="""
    cmp r1,#0xe5
    beq energy
    cmp r1,#0xe0
    bhs high
    cmp r1,#0xc0
    beq clear
    cmp r1,#0xb3
    beq clear
    cmp r1,#0xb4
    beq clear
    cmp r1,#0xb9
    bne legacy
    cmp r0,#0x50
    beq legacy
    ldr r12,=0x1000fa53
    ldrb.w r12,[r12]
    bic r12,r12,#1
    cmp r12,#0x30
    bne legacy
    push {r0,r1}
    ldr r0,=0x1000fa53
    ldrb r1,[r0]
    orr r1,r1,#0x80
    strb r1,[r0]
    pop {r0,r1}
legacy:
    b.w #0x0809696e
clear:
    ldr r12,=0x1000fa53
    ldrb.w r12,[r12]
    bic r12,r12,#0x81
    cmp r12,#0x30
    bne legacy
    push {r0,r1}
    ldr r0,=0x1000fa53
    movs r1,#0
    strb r1,[r0]
    pop {r0,r1}
    b legacy
high:
    b.w #0x0809692c
energy:
    cmp r0,#0x50
    beq high
    ldr r12,=0x20000b87
    ldrb.w r12,[r12]
    cmp r12,#2
    beq nikon
    ldr r12,=0x1000fa53
    ldrb.w r12,[r12]
    bic r12,r12,#0x81
    cmp r12,#0x30
    bne high
    b.w #0x08026f04
nikon:
    push {r0,r1,r3,r5,r6,lr}
    ldr r5,=0x1000fa53
    ldrb r6,[r5]
    movs r0,#0
    strb r0,[r5]
    bic r0,r6,#0x81
    cmp r0,#0x30
    bne ignore
    ldr r0,=0x20000af9
    ldrb r0,[r0]
    tst r0,#3
    bne ignore
    ubfx r0,r0,#4,#1
    and r1,r6,#1
    cmp r0,r1
    bne ignore
    subs r2,#112
    add.w r2,r2,r2,lsl #1
    adds r2,#118
    cbz r1,normal
    adds r2,#32
    cmp r2,#127
    blt ignore
normal:
    cmp r2,#0
    blt ignore
    cmp.w r2,#512
    bge ignore
    lsls r1,r1,#7
    tst r6,#0x80
    beq unpaired
    ldr r0,=0x20000b3b
    ldrb r0,[r0]
    cmp r0,#16
    bhi ignore
    ldr r5,=0x1000ff48
    ldrb r0,[r5,r0]
    eors r0,r1
    lsls r5,r0,#1
    subs r5,r5,r2
    adds r5,#1
    cmp r5,#2
    bhi ignore
    subs r5,#1
    add r2,r5
    b encode
unpaired:
    adds r2,#1
encode:
    lsrs r2,r2,#1
    usat r2,#8,r2
    eors r2,r1
    pop.w {r0,r1,r3,r5,r6,lr}
    movs r1,#0xb9
    b.w #0x08095558
ignore:
    pop.w {r0,r1,r3,r5,r6,lr}
    b.w #0x08026f04
    .ltorg
"""
def build(raw):
 if hashlib.sha256(raw).hexdigest()!=PIN: raise ValueError('Requires X5N selective preflash Test1')
 ks=Ks(KS_ARCH_ARM,KS_MODE_THUMB)
 image=bytearray(raw)
 code=bytes(ks.asm(ASM,CAVE)[0])
 assert CAVE+len(code)<=0x08096000
 for a,old,new in [(CAVE,b'\xff'*len(code),code),(SITE,bytes.fromhex('e02920d3'),bytes(ks.asm('b.w #0x08095e84',SITE)[0]))]:
  i=a-BASE
  assert len(old)==len(new) and image[i:i+len(old)]==old
  image[i:i+len(new)]=new
 assert image[0xa0000:]==raw[0xa0000:]
 image[0xe1000:0xe1010]=hashlib.md5(image[:0xe1000]).digest()
 return bytes(image)
if __name__=='__main__':
 out=Path(sys.argv[2]);b=build(Path(sys.argv[1]).read_bytes())
 if out.exists() and out.read_bytes()!=b: raise FileExistsError(out)
 out.write_bytes(b);print(hashlib.sha256(b).hexdigest())


