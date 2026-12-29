"""Keep group shooting, lower bound and adjustment step in the existing validated record."""
import re
from power.manual_r import BASE,assemble
from it32_sender_memory import build_asm_source
from build_ring import branch
def install_options(img,relocate):
 src=build_asm_source(100)
 def edit(before,after):
  nonlocal src
  assert src.count(before)==1,before
  src=src.replace(before,after)
 # Low 12 bits of the auxiliary word are group enables. Bits 12..15
 # were zero in V2. Default 0 means 100, All-Shoot off, one third step.
 edit('pack_loop:', '''    ldr r6, =0x1000fda2
    ldrb r0, [r6]
    cmp r0, #70
    blo no_cap
    cmp r0, #100
    bhi no_cap
    rsb r0,r0,#100
    movs r6,#10
    udiv r0,r0,r6
    orr r5,r5,r0,lsl #12
no_cap:
    ldr r6, =0x1000ff84
    ldrb r0, [r6]
    cmp r0,#0xa5
    it eq
    orreq r5,r5,#0x4000
    ldr r6, =0x20000115
    ldrb r0, [r6]
    cmp r0,#0
    it eq
    orreq r5,r5,#0x8000
    tst r5,#0xf000
    it ne
    movne r3,#0
pack_loop:''')
 edit('lsrs r0, r7, #12','lsrs r0, r7, #16')
 edit('=0x56320'+chr(10),'=0x5632'+chr(10))
 edit('cmp_v1:\n    mov r0, sp','cmp_v1:\n    tst r8,#0xf000\n    bne cmp_trigger_write\n    mov r0, sp')
 edit('beq restore_v1','''beq restore_v1
    ubfx r0,r2,#12,#2
    movs r3,#10
    muls r0,r3,r0
    rsb r0,r0,#100
    ldr r1, =0x1000fda2
    strb r0,[r1]
    ldr r1, =0x1000ff84
    tst r2,#0x4000
    ite ne
    movne r0,#0xa5
    moveq r0,#0
    strb r0,[r1]
    ldr r1, =0x20000115
    tst r2,#0x8000
    ite ne
    movne r0,#0
    moveq r0,#1
    strb r0,[r1]
    ldr r1, =0x1000fd32
    eor r0,r0,#1
    strb r0,[r1]''')
 # R overwrites the step near the end of its own settings restore.
 edit('finish_restore_d:', '''finish_restore_d:
    ldr r0,=0x1000fd32
    ldrb r1,[r0]
    cbz r1,step_done
    movs r1,#0
    strb r1,[r0]
    ldr r0,=0x20000115
    strb r1,[r0]
step_done:''')
 edit('hook_reset:\n    push {r3, lr}', '''hook_reset:
    push {r3, lr}
    ldr r0,=0x1000fda2
    movs r1,#100
    strb r1,[r0]
    ldr r0,=0x1000ff84
    movs r1,#0
    strb r1,[r0]
    ldr r0,=0x20000115
    movs r1,#1
    strb r1,[r0]''')
 src=re.sub(r'0x(?:08|20)[0-9a-fA-F]{6}',relocate,src)
 src=re.sub(r'(?m)^(\s*(?:bl|b\.w) )(0x[0-9a-f]+)$',r'\1@\2',src)
 code=assemble(BASE+img.free,src)
 at=img.reserve(code,'R group memory, step, lower bound, All-Shoot')
 for n in range(5):
  x=0x931e0+4*n
  img.change(x,branch(x,at+4*n),'Use extended R journal')
 assert img.free<=0x95df4
