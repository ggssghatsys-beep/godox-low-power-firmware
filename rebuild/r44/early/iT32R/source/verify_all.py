"""Short release check. No exhaustive or endurance suites are run."""
from pathlib import Path
from hashlib import sha256,md5
import sys
if not __debug__:raise RuntimeError("Run with assertions enabled")
original=Path("stock/iT32R_V1.02.bin").read_bytes()
out=Path(sys.argv[1] if len(sys.argv)>1 else "engineering/link.bin").read_bytes()
assert sha256(original).hexdigest()=="42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13"
assert sha256(out).hexdigest()=="27b7a75c0b06d0cbdde7060f08bdd546a5e62ddf40d038cd53710d0cb02d6f08"
assert len(out)==len(original)==921641
for start,end in [(0,0x2c0),(0x5664a,0x56b30),(0x8f994,0x8fee4),(0xa0000,0xe1000),(0xe1010,len(out))]:
 assert out[start:end]==original[start:end]
assert md5(out[:0xe1000]).digest()==out[0xe1000:0xe1010]
print("R version, startup, original timing tables, init, X5, G3 MD5 and SHA-256 OK")
