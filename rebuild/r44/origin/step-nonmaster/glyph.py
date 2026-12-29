"""Generate one 18px Chinese glyph from the iT32 native 24px cell."""
import hashlib
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent

def generate():
    data = (HERE.parent/'drawer50/menu2.bin').read_bytes()
    assert hashlib.sha256(data).hexdigest() == '45602cd3a1814554ad3616718cfb37dec1c5c09ad8184e389ddba76f8a8b6456'
    def read(fmt, addr):
        return struct.unpack_from('<'+fmt,data,addr-0x0800c000)
    desc, = read('I',0x080747a8+16)
    bits, records, maps = read('III',desc)
    flags, = read('H',desc+18)
    for i in range(flags & 511):
        start,length,first,table,_,count,kind = read('IHHIIHB',maps+20*i)
        codes = list(range(length) if kind==2 else read(f'{count}H',table))
        if ord('长')-start in codes:
            gid=first+codes.index(ord('长')-start)
            break
    else:
        raise ValueError('missing stock glyph')
    index,advance,w,h,left,bottom = read('IIHHhh',records+16*gid)
    assert (advance,w,h,left,bottom)==(384,22,23,1,-2)
    raw=read(f'{(w*h+1)//2}s',bits+index)[0]
    # Normalize to the target's 18px ideographic cell. Stock top = 26-5-h-bottom.
    src=[[0]*24 for _ in range(24)]
    for y in range(h):
        for x in range(w):
            p=y*w+x
            src[y][x+left]=(raw[p//2] >> (4 if p%2==0 else 0)) & 15
    vals=[]
    for y in range(18):
        for x in range(18):
            # 3/4 area filter, sixteen equal subpixel samples per output pixel.
            total=sum(src[(4*y+j)//3][(4*x+i)//3] for j in range(4) for i in range(4))
            vals.append((total+8)//16)
    mask=bytes(hi*16+lo for hi,lo in zip(vals[::2],vals[1::2]))
    return '\n'.join('.byte '+','.join(map(str,mask[i:i+18])) for i in range(0,len(mask),18))+'\n'

if __name__=='__main__':
    (HERE/'chang.inc').write_text(generate())
