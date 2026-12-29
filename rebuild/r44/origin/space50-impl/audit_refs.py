"""Reference checks specific to the pinned menu2 build."""
import struct

from resources import BASE

# Unaligned sliding four-byte values in executable areas. Each crosses or
# occupies instruction bytes, except 0x804875f (the stock TBB pixel-format table).
CODE_LOOKALIKES = {
    0x0801d2b5, 0x0801d2ba, 0x0802f31e, 0x0803bb77, 0x0803bdaf, 0x0804875f,
    0x0805f9b1, 0x080a4f3d, 0x080a7213, 0x080a9179,
}

def audit(app, assets, move, start, end):
    raw = app.raw
    spans = [(start,end)] + [(a.start,a.meta) for a in assets if a.handle not in move]
    def inside(v):
        return any(lo <= v < hi for lo,hi in spans)
    accidental = set()
    for i in range(len(raw)-3):
        if not i%4 or raw[i+3] != 8: continue
        val, = struct.unpack_from('<I',raw,i)
        assert val not in move, f'unaligned handle at {BASE+i:#x}'
        if inside(val) and not 0x08062dbe<=BASE+i<0x0809b3b8:
            accidental.add(BASE+i)
    assert accidental == CODE_LOOKALIKES
    # All Thumb MOVT instructions materializing one of the relevant high
    # halfwords in this image have an identifiable preceding MOVW to that reg.
    def imm(h,l):
        return ((h&15)<<12) | ((h&0x400)<<1) | ((l&0x7000)>>4) | (l&255)
    count=0
    for i in range(0,len(raw)-3,2):
        h,l=struct.unpack_from('<HH',raw,i)
        if h & 0xfbf0 != 0xf2c0 or l&0x8000: continue
        hi=imm(h,l)
        if hi not in (0x807,0x808,0x809): continue
        for j in range(i-2,max(i-160,-1),-2):
            a,b=struct.unpack_from('<HH',raw,j)
            if a&0xfbf0==0xf240 and not b&0x8000 and (b^l)&0xf00==0:
                assert not inside((hi<<16)|imm(a,b)), hex(BASE+i)
                count+=1
                break
        else:
            raise AssertionError(f'unresolved MOVT at {BASE+i:#x}')
    assert count == 18
    # A Thumb ADR or PC-relative data load reaches at most 4095 bytes.
    # The relocated window has immutable resource data on both sides.
    assert 0x08062dbe < start-4096 < end+4096 < 0x0809b3b8
    # Whole-application BL/B.W scan, including the later linked-in UI code.
    callers=[]
    for i in range(0,len(raw)-3,2):
        h,l=struct.unpack_from('<HH',raw,i)
        if h&0xf800!=0xf000 or l&0xd000 not in (0x9000,0xd000): continue
        s=h>>10&1
        displacement=((s<<24) | ((1^s^(l>>13&1))<<23) | ((1^s^(l>>11&1))<<22)
                      | ((h&1023)<<12) | ((l&2047)<<1)) - (s<<25)
        if BASE+i+4+displacement==0x080479c6:
            callers.append(BASE+i)
    assert callers==[0x08045f0e]
    assert all(struct.pack('<I',v) not in raw for v in (0x080479c6,0x080479c7))
