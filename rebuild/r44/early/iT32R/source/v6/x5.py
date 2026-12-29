"""Separate X5-aligned package. The default R build leaves the original slots intact."""
from pathlib import Path
from hashlib import md5,sha256
import sys
sys.path.insert(0,str(Path('upstream/iT32/source/halfshutter-wake').resolve()))
import audit
def build(replay=True):
 folder=Path('engineering/v6')
 raw=(folder/'iT32R_V1.02.bin').read_bytes()
 ref=Path('upstream/iT32/iT32_V1.18.bin').read_bytes()
 r=Path('stock/iT32R_V1.02.bin').read_bytes()
 old=Path('stock/iT32_V1.18.bin').read_bytes()
 assert __debug__
 assert sha256(ref).hexdigest()=='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
 assert sha256(r).hexdigest()=='42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13'
 assert len(raw)==len(r) and md5(raw[:0xe1000]).digest()==raw[0xe1000:0xe1010]
 assert r[0xa0000:0xe1000]==old[0xa0000:0xe1000]==raw[0xa0000:0xe1000]
 assert r[0xdc800:0xe1000]==ref[0xdc800:0xe1000]
 other=bytearray(raw)
 for start,end,profile in zip(audit.SLOTS,audit.SLOTS[1:],audit.SHOES):
    delta=sum(a!=b for a,b in zip(raw[start:end],ref[start:end]))
    assert delta and raw[start:start+0xc0]==ref[start:start+0xc0]
    print(profile.name,hex(start),hex(end),delta)
    other[start:end]=ref[start:end]
 assert sum(x!=y for x,y in zip(raw,other))==1734
 assert raw[:0xa0000]==other[:0xa0000] and raw[0xdc800:]==other[0xdc800:]
 other[0xe1000:0xe1010]=md5(other[:0xe1000]).digest()
 if replay:audit.x5_audit(ref,bytes(other))
 dest=folder/'X5'
 dest.mkdir(exist_ok=True)
 (dest/'iT32R_V1.02.bin').write_bytes(other)
 print('main R',sha256(raw).hexdigest(),'X5',sha256(other).hexdigest())
if __name__=='__main__':build()
