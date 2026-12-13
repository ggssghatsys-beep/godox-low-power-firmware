"""iT32 V1.18 X5 N selective local metering pulse. Build with keystone-engine 0.9.2."""
import hashlib,sys
from pathlib import Path
from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
PIN='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
def build(raw):
    if hashlib.sha256(raw).hexdigest()!=PIN: raise ValueError('Expected it32-v1.18-mounted-idle ordinary BIN')
    img=bytearray(raw)
    ks=Ks(KS_ARCH_ARM,KS_MODE_THUMB)
    def patch(addr,src,old=None):
        x=bytes(ks.asm(src,addr)[0])
        i=addr-0x800c000
        assert x and raw[i:i+len(x)]==(bytes.fromhex(old) if old else b'\xff'*len(x))
        img[i:i+len(x)]=x
    # Only Nikon, after width calculation, before PC3 setup. Stack aligned at this site.
    # Original driver saves LR at 123fc. Native delay at 36c28 uses r0-r2 only
    # on both clocks in this pinned image. r12 is dead here and stays live across that delay.
    patch(0x8013394,'b.w #0x80abf44','00901b48')
    patch(0x80abf44,'''
        str r0,[sp]
        mov.w r12,#1
        movw r0,#0x828
        movt r0,#0x2000
        ldrb r0,[r0]
        cmp r0,#3
        bne done
        movw r0,#0xfda3
        movt r0,#0x1000
        ldrb r0,[r0]
        cmp r0,#4
        bne done
        movw r0,#0xfd10
        movt r0,#0x1000
        ldrb r1,[r0,#10]
        cbz r1,done
        ldrb r1,[r0,#6]
        cbz r1,done
        ldrb r1,[r0,#7]
        cbnz r1,done
        ldrb r1,[r0]
        and r12,r1,#1
        movw r0,#0xafa
        movt r0,#0x2000
        ldrb r0,[r0]
        cmp r0,#2
        it hs
        movhs.w r12,#0
    done:
        movw r0,#0x814
        movt r0,#0x4002
        b.w #0x8013398
    ''')
    # BSRR bit 0 is local light. Zero is a no-op. Keep the OEM reset and all delays.
    patch(0x80133ac,'str.w r12,[r1,#24]','c1f818a0')
    assert img[0xa0000:]==raw[0xa0000:] and img[0x9ffe0:]==raw[0x9ffe0:]
    img[0xe1000:0xe1010]=hashlib.md5(img[:0xe1000]).digest()
    return bytes(img)
if __name__=='__main__':
    b=build(Path(sys.argv[1]).read_bytes())
    out=Path(sys.argv[2])
    if out.exists() and out.read_bytes()!=b: raise FileExistsError(out)
    out.write_bytes(b)
    print(hashlib.sha256(b).hexdigest())
