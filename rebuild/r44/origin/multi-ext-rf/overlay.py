"""Stack on R2. The caller owns the package MD5."""
from pathlib import Path
from hashlib import sha256
from struct import pack

BASE=0x0800c000
START=0x0808e000
CODE=Path(__file__).with_name('radio.bin').read_bytes()
END=START+len(CODE)
SHA='5f197ca55c447fdbbe45781b1c75bef5b2cddc5a988f65475e45fad60bc076f4'
LINK_START=0x0808d500
LINK_CODE=Path(__file__).with_name('link.bin').read_bytes()
LINK_SHA='d2843a569937da878c3542d1a69b67bc6c50c437bf330413ad54b342e0495107'
# address, old bytes, jump-table offset, link
HOOKS=[
    (0x08030416,'1a48c021',60,False),
    (0x080253b4,'2de9f04f',56,False),
    (0x802739e,'4ff4fa700ff041bc',52,False),
    (0x8020ab0,'08707047',48,False),
    (0x8015cf6,'187008e0',44,False),
    (0x0804b36c,'3ff0acfe',8,True), (0x08055d6e,'35f071fc',12,True),
    (0x08022de4,'58709970',16,False), (0x08030bb0,'f1f73ebc',20,False),
    (0x08023104,'d5220349',24,False), (0x08022dc8,'4ff0a90c',28,False),
    (0x08030b62,'5cf0d6fb',40,True),
    (0x08022e08,'4ff0a90c',32,False), (0x08030c38,'70b5f1f70bfc',36,False),
]
ABI_RANGES=[
    (0x0808d312,0x0808d34e,'d32771e30b222b72880f6cba74fdea30648cc798713314a407e5559696ebc608'),
    (0x0808b0c8,0x0808b0ee,'816267d8cb0bb090a6c79856c27eda81084a7956521bae9942835c9fb04abd03'),
    (0x080a249c,0x080a24f4,'085cdbf6996b911121bb2e6f59ed5360a8f8ed3d174d7bfc02c93311eb33c513'),
    (0x0808b654,0x0808b66a,'66036c1c278113403aa773845da62e995ff4d4c6a45b35123465479a95831501'),
    (0x08022dcc,0x08022de4,'932b014ee36dd0af907c8ae5c983ec3467ef7b2644460b5983fd3220065ae9f3'),
]

def branch(src,target,link):
    delta=target-src-4
    if delta & 1 or not -(1<<24)<=delta<(1<<24):
        raise ValueError('Thumb branch displacement')
    sign=delta>>24 & 1
    return pack('<HH',0xf000|(sign<<10)|(delta>>12&1023),
                (0xd000 if link else 0x9000)|((1^sign^(delta>>23&1))<<13)|
                ((1^sign^(delta>>22&1))<<11)|(delta>>1&2047))

def apply(image):
    if not isinstance(image,bytearray) or len(image)!=0xe1028:
        raise ValueError('Expected mutable R2 iT32 V1.18 package')
    if sha256(CODE).hexdigest()!=SHA or END>0x0808e800:
        raise ValueError('RF module payload mismatch')
    if sha256(LINK_CODE).hexdigest()!=LINK_SHA or LINK_START+len(LINK_CODE)>0x0808db00:
        raise ValueError('RF link helper mismatch')
    for start,end,digest in ABI_RANGES:
        routine=image[start-BASE:end-BASE]
        if start==0x0808b654 and routine[:4]==branch(start,0x0808de50,False):
            # idle-fast keeps the public R2 service entry and tail-calls its native poll.
            idle=image[0x0808de20-BASE:0x0808dee0-BASE]
            if sha256(idle).hexdigest()!='88b77a54e354d615e62d9729572995315e7ff74f77593e57b00e6151c1c1de14':
                raise ValueError('Incompatible idle-fast service')
            routine=bytes.fromhex('2de9f047')+routine[4:]
        if sha256(routine).hexdigest()!=digest:
            raise ValueError(f"Incompatible R2 routine at {start:#010x}")
    edits=[(START,b'\xff'*len(CODE),CODE),(LINK_START,b'\xff'*len(LINK_CODE),LINK_CODE)]
    for site,old,offset,link in HOOKS:
        before=bytes.fromhex(old)
        edits.append((site,before,branch(site,START+offset,link)+b'\x00\xbf'*((len(before)-4)//2)))
    for site,before,_ in edits:
        if image[site-BASE:site-BASE+len(before)]!=before:
            raise ValueError(f'RF overlay preimage mismatch at {site:#010x}')
    for site,_,after in edits:
        image[site-BASE:site-BASE+len(after)]=after
