"""Test3 -> R V4. Keep original radio, X5, HSS timing and power writers."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from

BASE=0x0800c000
ROOT=Path(__file__).resolve().parents[2]
TABLE=0x5678e
R_REFS=(0x1e50,0x2210,0xb758,0xbb10,0x12bc0,0x12f48,0x156cc,0x159e0,
        0x16008,0x163ac,0x16614,0x1ba74,0x1bf10)
VALIDATE=0x13dbe
OLD_HOOKS={0x11014:0x92d00,0x1107a:0x92d18,0x10ef4:0x92d2c,
           0x10f3e:0x92d42,0x10f84:0x92d58,0x10f8a:0x92d64,0x11362:0x92d76}


def install(img,syms):
    from build_ring import branch
    if not __debug__ or img.base!=BASE or sha256(img.original).hexdigest()!='42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13':
        raise ValueError('Expected R V1.02 with assertions')
    # Confirm the exact R3 B0 filter and native caller stack ABI.
    assert sha256(img.data[0x92d00:0x92e9c]).hexdigest()=='180beab007c71feb1da0b77f05923569041bfd58a01e5bd12f4846bef97f422a'
    for site,target in OLD_HOOKS.items():
        assert img.data[site:site+4]==branch(BASE+site,BASE+target),hex(site)
    assert img.data[0x11374:0x11378]==branch(BASE+0x11374,BASE+0x13cc4,True)
    assert sha256(img.data[0x13cc4:0x13ea4]).hexdigest()=='30a0e3b6b96e686525a4a1d3f3445fe8593be8fe7051c5e2fcc378086ccdf8a8'
    stock=(ROOT/'stock/iT32_V1.18.bin').read_bytes()
    release=(ROOT/'upstream/iT32/iT32_V1.18.bin').read_bytes()
    assert sha256(stock).hexdigest()=='34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'
    assert sha256(release).hexdigest()=='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
    src=0x56a04
    assert img.data[TABLE:TABLE+404]==img.original[TABLE:TABLE+404]==stock[src:src+404]
    for ref in R_REFS:
        assert unpack_from('<I',img.data,ref)[0]==BASE+TABLE,hex(ref)
    for row in (0,202):
        i=src+row
        assert release[i:i+20]==pack('<10H',14,14,15,15,16,16,17,17,18,18)
        assert release[i+20:i+202]==stock[i+20:i+202]
    dest=syms['camera4_post_apply']&~1
    assert BASE<=dest<BASE+0xa0000 and 'camera4_note' in syms
    for row in (0,202):
        img.change(TABLE+row,release[src+row:src+row+20],'V1.18 TTL main flash low counts on identical R stock row')
    img.change(VALIDATE,branch(BASE+VALIDATE,dest),'Keep M bank through B0 refresh; other HSS callers remain native')
    assert img.instruction(VALIDATE).op_str==f'#{dest:#x}'
