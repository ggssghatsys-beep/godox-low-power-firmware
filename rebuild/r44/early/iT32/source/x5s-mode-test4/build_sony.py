from pathlib import Path
from hashlib import sha256,md5
from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
import sys
PIN='c3182ee2eb9c7903b17209df05e0ea2d4bf14f3ecd95deeade682b34886607ce'
B=0x800c000
def build(raw):
 if sha256(raw).hexdigest()!=PIN:raise ValueError('Expected ordinary X5 Gr Test3')
 image=bytearray(raw)
 ks=Ks(KS_ARCH_ARM,KS_MODE_THUMB)
 def patch(at,asm,orig=None):
  code=bytes(ks.asm(asm,at)[0])
  i=at-B
  if orig is None:
   assert len(code)<=128 and not any(at<=int.from_bytes(raw[j:j+4],'little')<at+len(code) for j in range(0,0xa0000,2))
  expected=bytes.fromhex(orig) if orig else b'\xff'*len(code)
  assert len(expected)==len(code) and image[i:i+len(code)]==expected
  image[i:i+len(code)]=code
 # Keep the parser's own mode byte intact. Skip only cross-mode
 # Sony single-head FEC/power data. No branch into a live IT block.
 patch(0x801cf82,'b.w #0x8091338','f07910b1')
 patch(0x8091338,'''
  ldrb r0,[r6,#7]
  cmp r0,#1
  bhi resume
  ldr r12,=0x20000828
  ldrb.w r12,[r12]
  cmp r12,#0
  bne resume
  ldr r12,=0x20000a23
  ldrb.w r12,[r12]
  cmp r12,#1
  bne resume
  ldr r12,=0x20000af9
  ldrb.w r12,[r12]
  and r12,r12,#3
  cmp r12,#1
  bhi resume
  cmp r12,r0
  beq resume
  b.w #0x801d0c8
 resume:
  cmp r0,#0
  bne nonzero
  b.w #0x801cf8c
 nonzero:
  b.w #0x801cf86
  .ltorg
 ''')
 # Keep local M/TTL on an attached X5 S single-head report. Native
 # code still applies synchronization, status, same-mode data and Multi.
 patch(0x801d24c,'b.w #0x80913b8','95f807b0')
 patch(0x80913b8,'''
  ldrb.w r11,[r5,#7]
  cmp r8,#3
  bne resume
  cmp r11,#1
  bhi resume
  ldrb.w lr,[r5,#0x22]
  tst lr,#12
  bne resume
  ldr lr,=0x20000828
  ldrb.w lr,[lr]
  cmp lr,#0
  bne resume
  ldrb.w lr,[r12]
  and lr,lr,#3
  cmp lr,#1
  bhi resume
  b.w #0x801d266
 resume:
  b.w #0x801d250
  .ltorg
 ''')
 assert image[0xa0000:]==raw[0xa0000:] and len(image)==len(raw)
 image[0xe1000:0xe1010]=md5(image[:0xe1000]).digest()
 return bytes(image)
if __name__=='__main__':
 b=build(Path(sys.argv[1]).read_bytes())
 p=Path(sys.argv[2])
 if p.exists() and p.read_bytes()!=b:raise FileExistsError(p)
 p.write_bytes(b);print(sha256(b).hexdigest())
